"""TypeSafe "System One" (Jev) adapter.

Logging policy: only status codes, model id, error codes, durations and token counts.
Never log the API key, request bodies, review text or response bodies.
"""

from __future__ import annotations

import logging
import time
from decimal import Decimal
from typing import Any

import httpx

from app.services.jev.errors import JevPermanentError, JevTransientError
from app.services.jev.types import (
    Answer,
    JevInput,
    JevJudgments,
    JevResult,
    JevUsage,
    Judgment,
)

logger = logging.getLogger(__name__)

ENDPOINT_PATH = "/v1/systemone"

Q1 = "comprehensible_substantive"
Q2 = "course_related_info"
Q3 = "emotion_only"
Q4 = "irrelevant_or_ad"
Q5 = "contradicts_same_semester"

OPT_CONTRADICTS = "contradicts"
OPT_CONSISTENT = "consistent"
OPT_CANNOT_DETERMINE = "cannot_determine"

_COMMON_RULES = (
    "你是大學課程評論的審核助手。state 內含一則學生對課程的評論（review_text）、評論所屬學期（review_semester）與課程基本資料（course）。"
    "規則：一、不要推測評論作者是否真的修過這門課，也不要評估其身分。"
    "二、簡短但具體的描述（例如作業量、考試方式、點名、教學風格）都算課程資訊。"
    "三、評論的立場、正負面、語氣強弱與長短都不是品質訊號，嚴厲或負面但具體的評論不應被扣分。"
    "四、校園慣用語本身就是課程資訊，不是單純情緒：甜＝給分高／分數好拿，涼＝負擔輕／作業少，"
    "硬＝負擔重／難度高，雷＝不推薦（通常因負擔、給分或教學），營養＝輕鬆好過，點名＝出席要求，"
    "佛＝老師寬鬆隨和，水課＝輕鬆容易過的課。"
)

_NOUL_TRUE_FALSE = {
    Q1: (
        "判斷這則評論是否『可以被理解且有實質內容』：文字通順可讀，並且表達了可供其他學生參考的具體內容。",
        "評論可被理解，且有實質內容（即使很短，只要具體就算）。",
        "評論無法理解（亂碼、無意義重複、與語意無關的字元）或完全沒有實質內容。",
    ),
    Q2: (
        "判斷這則評論是否包含與該課程相關的資訊，例如課程內容、作業、考試、評分、授課方式、老師教學、負擔或收穫。簡短但具體的資訊也算，校園慣用語（如甜、涼、硬、雷、營養、點名）也算課程資訊。",
        "評論包含與該課程相關的具體資訊。",
        "評論沒有任何與該課程相關的具體資訊。",
    ),
    Q3: (
        "判斷這則評論是否『只有情緒表態、沒有任何可供參考的課程資訊』，"
        "例如只有『好爛』『超讚』『推』之類。『甜』『涼』『硬』『雷』『營養』等校園慣用語屬於課程資訊，不算純情緒；"
        "若含有具體課程資訊則為 false。",
        "評論只有情緒或態度表達，沒有任何課程資訊。",
        "評論含有課程資訊，或不屬於純情緒表達。",
    ),
    Q4: (
        "判斷這則評論是否為與課程無關的內容或廣告，例如商品推銷、招攬、外部連結宣傳、與本課程完全無關的話題。",
        "評論是無關內容或廣告。",
        "評論不是無關內容或廣告。",
    ),
}

_Q5_INSTRUCTIONS = (
    "判斷評論中對課程的具體陳述，是否與 state 中提供的『同學期、可確認』課程資料（course，含 syllabus 欄位）明確矛盾。"
    "只能以 state 內提供的資料作為依據。"
    "若 course.same_semester 為 false（評論學期與課程資料學期不同），或資料不足以判斷，或評論沒有可對照的陳述，一律回答 cannot_determine。"
    "評論與資料只是側重點不同、或評論描述主觀感受時，不算矛盾。"
)

_Q5_CRITERIA = {
    OPT_CONTRADICTS: "course.same_semester 為 true，且評論的具體陳述與同學期課程資料明確衝突。",
    OPT_CONSISTENT: "course.same_semester 為 true，且評論的具體陳述與同學期課程資料一致或不衝突。",
    OPT_CANNOT_DETERMINE: "course.same_semester 為 false、資料不足、或無可對照之處，無法判定。",
}


def build_questions() -> dict[str, dict[str, Any]]:
    questions: dict[str, dict[str, Any]] = {}
    for name, (instr, true_c, false_c) in _NOUL_TRUE_FALSE.items():
        questions[name] = {
            "type": "noul",
            "instructions": f"{_COMMON_RULES}\n問題：{instr}",
            "criteria": {"true": true_c, "false": false_c},
        }
    questions[Q5] = {
        "type": "choice",
        "instructions": f"{_COMMON_RULES}\n問題：{_Q5_INSTRUCTIONS}",
        "criteria": dict(_Q5_CRITERIA),
    }
    return questions


def build_state(inp: JevInput) -> dict[str, Any]:
    c = inp.course
    course: dict[str, Any] = {
        "title": c.title,
        "class_no": c.class_no,
        "credit": c.credit,
        "course_type": c.course_type,
        "teachers": list(c.teachers),
        "last_semester": c.last_semester,
        "same_semester": c.same_semester,
    }
    if c.same_semester:
        course["syllabus"] = {
            "objectives": c.syllabus_objectives,
            "content": c.syllabus_content,
            "grading": c.syllabus_grading,
        }
    return {"review_text": inp.review_text, "review_semester": inp.review_semester, "course": course}


def _invalid() -> JevPermanentError:
    return JevPermanentError("jev_invalid_response")


def _prob(value: Any) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0.0 <= value <= 1.0:
        raise _invalid()
    return float(value)


def _map_noul(answer: Any) -> Judgment:
    if not isinstance(answer, dict) or answer.get("type") != "noul":
        raise _invalid()
    p = _prob(answer.get("noul"))
    return Judgment(answer=Answer.YES if p >= 0.5 else Answer.NO, confidence=max(p, 1.0 - p), reason="")


def _map_choice(answer: Any, same_semester: bool) -> Judgment:
    if not isinstance(answer, dict) or answer.get("type") != "choice":
        raise _invalid()
    choice = answer.get("choice")
    confidence = _prob(answer.get("confidence"))
    mapping = {OPT_CONTRADICTS: Answer.YES, OPT_CONSISTENT: Answer.NO, OPT_CANNOT_DETERMINE: Answer.UNKNOWN}
    if choice not in mapping:
        raise _invalid()
    result = mapping[choice]
    if not same_semester:
        result = Answer.UNKNOWN
    return Judgment(answer=result, confidence=confidence, reason="")


def _status_error(status: int) -> JevTransientError | JevPermanentError:
    if status == 429:
        return JevTransientError("jev_rate_limited")
    if status == 529 or status >= 500:
        return JevTransientError("jev_provider_5xx")
    if status in (401, 403):
        return JevPermanentError("jev_auth_failed")
    if status in (400, 413, 415, 422):
        return JevPermanentError("jev_invalid_input")
    return JevPermanentError("jev_invalid_response")


class TypeSafeJevReviewer:
    def __init__(
        self,
        api_key: str,
        *,
        model: str = "jev-1.16.0",
        base_url: str = "https://api.typesafe.ai",
        timeout_seconds: float = 60.0,
        input_cost_per_million_usd: float = 0.042,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        if not api_key:
            raise ValueError("TYPESAFE_API_KEY is required for the typesafe jev provider")
        self._api_key = api_key
        self.model = model
        self._price = Decimal(str(input_cost_per_million_usd))
        self._url = base_url.rstrip("/") + ENDPOINT_PATH
        self._timeout = timeout_seconds
        self._client = client or httpx.AsyncClient(timeout=timeout_seconds)
        self._owns_client = client is None

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    async def review(self, inp: JevInput) -> JevResult:
        result, _ = await self.review_raw(inp)
        return result

    async def review_raw(self, inp: JevInput) -> tuple[JevResult, dict[str, Any]]:
        """Like review(), but also returns the raw provider `answers` dict (for calibration tooling)."""
        payload = {"model": self.model, "state": build_state(inp), "questions": build_questions()}
        headers = {"Authorization": f"Bearer {self._api_key}", "Content-Type": "application/json"}
        started = time.monotonic()
        try:
            resp = await self._client.post(self._url, json=payload, headers=headers, timeout=self._timeout)
        except httpx.TimeoutException:
            logger.warning("jev request failed code=jev_timeout model=%s", self.model)
            raise JevTransientError("jev_timeout") from None
        except httpx.TransportError:
            logger.warning("jev request failed code=jev_network_error model=%s", self.model)
            raise JevTransientError("jev_network_error") from None
        duration_ms = int((time.monotonic() - started) * 1000)

        if resp.status_code != 200:
            err = _status_error(resp.status_code)
            logger.warning(
                "jev request failed status=%s code=%s model=%s retry_after=%s duration_ms=%s",
                resp.status_code,
                err.code,
                self.model,
                resp.headers.get("retry-after"),
                duration_ms,
            )
            raise err

        try:
            body = resp.json()
            answers = body["answers"]
            judgments = JevJudgments(
                comprehensible_substantive=_map_noul(answers[Q1]),
                course_related_info=_map_noul(answers[Q2]),
                emotion_only=_map_noul(answers[Q3]),
                irrelevant_or_ad=_map_noul(answers[Q4]),
                contradicts_same_semester=_map_choice(answers[Q5], inp.course.same_semester),
            )
            model_version = body["model"]
            usage_raw = body.get("usage") or {}
        except JevPermanentError:
            logger.warning("jev response invalid model=%s duration_ms=%s", self.model, duration_ms)
            raise
        except (ValueError, KeyError, TypeError, AttributeError):
            logger.warning("jev response invalid model=%s duration_ms=%s", self.model, duration_ms)
            raise _invalid() from None
        if not isinstance(model_version, str) or not model_version:
            raise _invalid()

        in_tok = usage_raw.get("input_tokens") if isinstance(usage_raw, dict) else None
        out_tok = usage_raw.get("output_tokens") if isinstance(usage_raw, dict) else None
        in_tok = in_tok if isinstance(in_tok, int) and not isinstance(in_tok, bool) else None
        out_tok = out_tok if isinstance(out_tok, int) and not isinstance(out_tok, bool) else None
        cost = (Decimal(in_tok) * self._price / Decimal(1_000_000)).quantize(Decimal("0.000001")) if in_tok is not None else None
        logger.info("jev review ok model=%s input_tokens=%s output_tokens=%s duration_ms=%s", model_version, in_tok, out_tok, duration_ms)
        result = JevResult(
            judgments=judgments,
            model_version=model_version,
            usage=JevUsage(prompt_tokens=in_tok, completion_tokens=out_tok, estimated_cost_usd=cost),
            duration_ms=duration_ms,
        )
        return result, answers
