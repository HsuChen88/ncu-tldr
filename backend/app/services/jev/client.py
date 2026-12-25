from __future__ import annotations

from typing import Any, Literal, Protocol

from app.services.jev.types import (
    Answer,
    JevInput,
    JevJudgments,
    JevResult,
    JevUsage,
    Judgment,
)


class JevReviewer(Protocol):
    async def review(self, inp: JevInput) -> JevResult: ...


def _j(answer: Answer, confidence: float, reason: str) -> Judgment:
    return Judgment(answer=answer, confidence=confidence, reason=reason)


class FakeJevReviewer:
    """Deterministic reviewer for development and tests; never touches the network."""

    def __init__(self, mode: Literal["uncertain", "accept"] = "uncertain") -> None:
        if mode not in ("uncertain", "accept"):
            raise ValueError(f"unknown fake jev mode: {mode}")
        self.mode = mode

    async def review(self, inp: JevInput) -> JevResult:
        if self.mode == "accept":
            judgments = JevJudgments(
                comprehensible_substantive=_j(Answer.YES, 1.0, "fake"),
                course_related_info=_j(Answer.YES, 1.0, "fake"),
                emotion_only=_j(Answer.NO, 1.0, "fake"),
                irrelevant_or_ad=_j(Answer.NO, 1.0, "fake"),
                contradicts_same_semester=_j(Answer.UNKNOWN, 0.0, "fake"),
            )
        else:
            unknown = _j(Answer.UNKNOWN, 0.0, "fake")
            judgments = JevJudgments(
                comprehensible_substantive=unknown,
                course_related_info=unknown,
                emotion_only=unknown,
                irrelevant_or_ad=unknown,
                contradicts_same_semester=unknown,
            )
        return JevResult(
            judgments=judgments,
            model_version=f"fake-jev/{self.mode}",
            usage=JevUsage(),
            duration_ms=None,
        )


def get_jev_reviewer(settings: Any) -> JevReviewer:
    provider = getattr(settings, "jev_provider", "fake")
    if provider == "typesafe":
        from app.services.jev.typesafe import TypeSafeJevReviewer

        api_key = getattr(settings, "typesafe_api_key", None)
        if not api_key:
            raise ValueError("TYPESAFE_API_KEY is required when JEV_PROVIDER=typesafe")
        return TypeSafeJevReviewer(
            api_key,
            model=getattr(settings, "jev_model", "jev-1.16.0"),
            base_url=getattr(settings, "typesafe_base_url", "https://api.typesafe.ai"),
            timeout_seconds=getattr(settings, "jev_request_timeout_seconds", 60.0),
            input_cost_per_million_usd=getattr(settings, "jev_input_cost_per_million_usd", 0.042),
        )
    if provider != "fake":
        raise ValueError(f"unsupported jev provider: {provider}")
    mode = getattr(settings, "jev_fake_mode", "uncertain")
    return FakeJevReviewer(mode)
