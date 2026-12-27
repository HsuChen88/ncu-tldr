from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from app.services.jev.types import Answer, JevJudgments, Judgment

RULE_VERSION = "review-moderation-rules/v3"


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

    # Evaluation-first policy: any evaluation of the course is accepted, even emotion only.
    # Only irrelevant/advertising content (incl. gibberish) collapses. Q1-Q3 are kept for audit.
    if is_(j.irrelevant_or_ad, Answer.YES):
        return Disposition(Outcome.COLLAPSED, ["irrelevant_or_ad"], True)

    # Q5: any YES (even non-confident) routes to human review; missing evidence never counts against.
    if j.contradicts_same_semester.answer == Answer.YES:
        reason = "flag" if is_(j.contradicts_same_semester, Answer.YES) else "uncertain"
        return Disposition(Outcome.NEEDS_REVIEW, [f"{reason}:contradicts_same_semester"], False)

    if is_(j.irrelevant_or_ad, Answer.NO):
        return Disposition(Outcome.ACCEPTED, ["accepted"], False)
    return Disposition(Outcome.NEEDS_REVIEW, ["uncertain:irrelevant_or_ad"], False)
