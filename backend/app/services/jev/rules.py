from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from app.services.jev.types import Answer, JevJudgments, Judgment

RULE_VERSION = "review-moderation-rules/v1"


class Outcome(StrEnum):
    ACCEPTED = "accepted"
    COLLAPSED = "collapsed"
    NEEDS_REVIEW = "needs_review"


@dataclass(frozen=True)
class Disposition:
    outcome: Outcome
    reasons: list[str]
    suggest_credit_penalty: bool


def _confident(j: Judgment, answer: Answer, threshold: float) -> bool:
    return j.answer == answer and j.confidence >= threshold


def decide(j: JevJudgments, threshold: float) -> Disposition:
    def is_(q: Judgment, a: Answer) -> bool:
        return _confident(q, a, threshold)

    collapse: list[str] = []
    if is_(j.irrelevant_or_ad, Answer.YES):
        collapse.append("irrelevant_or_ad")
    if is_(j.comprehensible_substantive, Answer.NO):
        collapse.append("no_substance")
    if is_(j.emotion_only, Answer.YES) and is_(j.course_related_info, Answer.NO):
        collapse.append("emotion_only")
    if is_(j.contradicts_same_semester, Answer.YES):
        collapse.append("contradicts_same_semester")
    if collapse:
        return Disposition(Outcome.COLLAPSED, collapse, True)

    blockers: list[str] = []
    if not is_(j.comprehensible_substantive, Answer.YES):
        blockers.append("comprehensible_substantive")
    if not is_(j.course_related_info, Answer.YES):
        blockers.append("course_related_info")
    if is_(j.emotion_only, Answer.YES):
        blockers.append("emotion_only")
    if not is_(j.irrelevant_or_ad, Answer.NO):
        blockers.append("irrelevant_or_ad")
    # Q5: only a (non-confident) YES blocks. A weak "consistent" is no worse evidence than
    # "cannot determine", and missing evidence must never count against a review.
    if j.contradicts_same_semester.answer == Answer.YES:
        blockers.append("contradicts_same_semester")

    if blockers:
        return Disposition(Outcome.NEEDS_REVIEW, [f"uncertain:{b}" for b in blockers], False)
    return Disposition(Outcome.ACCEPTED, ["accepted"], False)
