"""Pure helpers for threshold calibration of the Jev moderation rules (no network)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.services.jev.rules import Outcome, decide
from app.services.jev.types import CourseFacts, JevInput, JevJudgments, JevResult

DEFAULT_THRESHOLDS = (0.6, 0.65, 0.7, 0.75, 0.8, 0.85, 0.9, 0.95)
LABELS = tuple(o.value for o in Outcome)


def build_input(sample: dict[str, Any], index: int) -> JevInput:
    """Build a JevInput from a sample line; syllabus is kept only for same-semester courses."""
    course = dict(sample["course"])
    semester = sample["review_semester"]
    same = course.get("last_semester") is not None and course["last_semester"] == semester
    course["same_semester"] = same
    if not same:
        for key in ("syllabus_objectives", "syllabus_content", "syllabus_grading"):
            course[key] = None
    return JevInput(
        review_id=index,
        review_version=1,
        review_semester=semester,
        review_text=sample["review_text"],
        course=CourseFacts(**course),
    )


def make_record(sample_id: str, result: JevResult, answers: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": sample_id,
        "model": result.model_version,
        "answers": answers,
        "judgments": result.judgments.model_dump(mode="json"),
        "input_tokens": result.usage.prompt_tokens,
        "output_tokens": result.usage.completion_tokens,
        "duration_ms": result.duration_ms,
    }


def judgments_of(record: dict[str, Any]) -> JevJudgments:
    return JevJudgments.model_validate(record["judgments"])


@dataclass(frozen=True)
class ThresholdReport:
    threshold: float
    outcomes: dict[str, str]  # id -> predicted outcome
    confusion: dict[tuple[str, str], int]  # (label, predicted) -> count
    false_collapse_ids: list[str]
    missed_collapse_ids: list[str]
    auto_decided_rate: float


def evaluate_threshold(records: list[dict[str, Any]], labels: dict[str, str], threshold: float) -> ThresholdReport:
    outcomes: dict[str, str] = {}
    confusion: dict[tuple[str, str], int] = {}
    false_collapse: list[str] = []
    missed: list[str] = []
    for rec in records:
        sid = rec["id"]
        if sid not in labels:
            continue
        label = labels[sid]
        if label not in LABELS:
            raise ValueError(f"invalid label for {sid}: {label}")
        pred = decide(judgments_of(rec), threshold).outcome.value
        outcomes[sid] = pred
        confusion[(label, pred)] = confusion.get((label, pred), 0) + 1
        if pred == Outcome.COLLAPSED and label != Outcome.COLLAPSED:
            false_collapse.append(sid)
        if label == Outcome.COLLAPSED and pred != Outcome.COLLAPSED:
            missed.append(sid)
    n = len(outcomes)
    auto = sum(1 for p in outcomes.values() if p != Outcome.NEEDS_REVIEW)
    return ThresholdReport(threshold, outcomes, confusion, false_collapse, missed, auto / n if n else 0.0)


def evaluate(records: list[dict[str, Any]], labels: dict[str, str], thresholds: list[float]) -> list[ThresholdReport]:
    return [evaluate_threshold(records, labels, t) for t in thresholds]


def best_safe_thresholds(reports: list[ThresholdReport]) -> list[float]:
    """Thresholds with zero false collapses that share the highest auto-decided rate."""
    safe = [r for r in reports if not r.false_collapse_ids]
    if not safe:
        return []
    top = max(r.auto_decided_rate for r in safe)
    return [r.threshold for r in safe if r.auto_decided_rate == top]


def parse_thresholds(text: str) -> list[float]:
    values = [float(x) for x in text.split(",") if x.strip()]
    if not values or any(not 0.0 < v <= 1.0 for v in values):
        raise ValueError("thresholds must be comma-separated numbers in (0, 1]")
    return values
