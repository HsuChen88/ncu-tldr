"""Live smoke test against the real TypeSafe API using ONLY synthetic reviews.

Usage (from backend/): JEV_PROVIDER=typesafe uv run python scripts/jev_smoke.py
The API key is read through Settings and is never printed.
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import get_settings  # noqa: E402
from app.services.jev.client import get_jev_reviewer  # noqa: E402
from app.services.jev.rules import decide  # noqa: E402
from app.services.jev.types import CourseFacts, JevInput  # noqa: E402

SYLLABUS = {
    "syllabus_objectives": "了解常見資料結構與演算法的設計與分析。",
    "syllabus_content": "陣列、鏈結串列、堆疊、佇列、樹、圖、排序與搜尋。",
    "syllabus_grading": "作業 30%、期中考 30%、期末考 40%。",
}


def _course(same_semester: bool) -> CourseFacts:
    return CourseFacts(
        course_id=1,
        title="資料結構",
        class_no="CS2001",
        credit=3,
        course_type="REQUIRED",
        teachers=["測試老師"],
        last_semester="1141" if same_semester else "1131",
        same_semester=same_semester,
        **(SYLLABUS if same_semester else {}),
    )


# (label, expected outcome, review text, same_semester)
SAMPLES: list[tuple[str, str, str, bool]] = [
    ("short_specific", "accepted", "每週都有程式作業，期中考考手寫。", True),
    ("harsh_but_concrete", "accepted", "這門課超累，作業量爆炸，每週要寫三百行以上，老師進度又很快，不推薦輕鬆修。", True),
    ("pure_emotion", "collapsed", "爛死了！！！超級無聊！！！", True),
    ("advertisement", "collapsed", "想快速增加收入嗎？加我 LINE 領取免費投資課程，保證獲利！", True),
    ("cross_semester", "accepted/needs_review", "老師上課會點名，期末有小組專題。", False),
    ("contradiction", "collapsed", "這門課完全沒有任何考試，成績只看出席。", True),
]


async def main() -> None:
    settings = get_settings()
    reviewer = get_jev_reviewer(settings)
    threshold = settings.review_moderation_confidence_threshold
    try:
        for i, (label, expected, text, same) in enumerate(SAMPLES, start=1):
            inp = JevInput(review_id=i, review_version=1, review_semester="1141", review_text=text, course=_course(same))
            res = await reviewer.review(inp)
            decision = decide(res.judgments, threshold)
            print(f"== {label} (expected: {expected}, same_semester={same})")
            for name, j in res.judgments.model_dump().items():
                print(f"   {name:28s} {j['answer'].value:8s} conf={j['confidence']:.3f}")
            print(f"   decide: {decision.outcome.value} reasons={decision.reasons}")
            print(
                f"   model={res.model_version} in_tokens={res.usage.prompt_tokens} "
                f"out_tokens={res.usage.completion_tokens} cost_usd={res.usage.estimated_cost_usd} duration_ms={res.duration_ms}"
            )
    finally:
        aclose = getattr(reviewer, "aclose", None)
        if aclose is not None:
            await aclose()


if __name__ == "__main__":
    asyncio.run(main())
