from __future__ import annotations

import hashlib
import json
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

QUESTION_SET_VERSION = "jev-review-questions/v1"


class Answer(StrEnum):
    YES = "yes"
    NO = "no"
    UNKNOWN = "unknown"


class Judgment(BaseModel):
    model_config = ConfigDict(frozen=True)

    answer: Answer
    confidence: float = Field(ge=0.0, le=1.0)
    reason: str = Field(max_length=500)


class JevJudgments(BaseModel):
    model_config = ConfigDict(frozen=True)

    comprehensible_substantive: Judgment  # Q1
    course_related_info: Judgment  # Q2
    emotion_only: Judgment  # Q3
    irrelevant_or_ad: Judgment  # Q4
    contradicts_same_semester: Judgment  # Q5; missing evidence -> UNKNOWN


class JevUsage(BaseModel):
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    estimated_cost_usd: Decimal | None = None


class JevResult(BaseModel):
    judgments: JevJudgments
    model_version: str
    usage: JevUsage = Field(default_factory=JevUsage)
    duration_ms: int | None = None


class CourseFacts(BaseModel):
    course_id: int
    title: str
    class_no: str
    credit: int
    course_type: str
    teachers: list[str]
    last_semester: str | None
    same_semester: bool
    syllabus_objectives: str | None = None
    syllabus_content: str | None = None
    syllabus_grading: str | None = None


class JevInput(BaseModel):
    review_id: int
    review_version: int
    review_semester: str
    review_text: str
    course: CourseFacts
    question_set_version: str = QUESTION_SET_VERSION


def compute_input_hash(inp: JevInput) -> str:
    data = inp.model_dump(mode="json")
    text = json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
