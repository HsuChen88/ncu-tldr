from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from app.models.course import Course
from app.models.review import Review
from app.services.jev.client import FakeJevReviewer, get_jev_reviewer
from app.services.jev.errors import JevPermanentError
from app.services.jev.input_builder import build_jev_input
from app.services.jev.rules import Outcome, decide
from app.services.jev.types import Answer, JevInput, Judgment, compute_input_hash


def _inp() -> JevInput:
    review = Review(id=1, version=1, course_id=1, semester="1141", content="  作業很多但學到東西  ")
    course = Course(id=1, class_no="CS1001", title="資料結構", credit=3, course_type="REQUIRED", last_semester="1141")
    return build_jev_input(review, course, ["王老師"])


async def test_fake_uncertain_needs_review() -> None:
    res = await get_jev_reviewer(SimpleNamespace()).review(_inp())
    assert res.model_version == "fake-jev/uncertain"
    assert decide(res.judgments, 0.8).outcome is Outcome.NEEDS_REVIEW


async def test_fake_accept_accepted() -> None:
    res = await get_jev_reviewer(SimpleNamespace(jev_provider="fake", jev_fake_mode="accept")).review(_inp())
    assert res.model_version == "fake-jev/accept"
    assert res.usage.prompt_tokens is None
    assert decide(res.judgments, 0.8).outcome is Outcome.ACCEPTED


def test_unknown_provider_raises() -> None:
    with pytest.raises(ValueError):
        get_jev_reviewer(SimpleNamespace(jev_provider="openai"))


def test_unknown_fake_mode_raises() -> None:
    with pytest.raises(ValueError):
        FakeJevReviewer("bogus")  # type: ignore[arg-type]


@pytest.mark.parametrize("conf", [-0.1, 1.1])
def test_confidence_validation(conf: float) -> None:
    with pytest.raises(ValidationError):
        Judgment(answer=Answer.YES, confidence=conf, reason="x")


def test_reason_max_length() -> None:
    with pytest.raises(ValidationError):
        Judgment(answer=Answer.YES, confidence=0.5, reason="x" * 501)


def test_same_semester_includes_syllabus() -> None:
    review = Review(id=1, version=1, course_id=1, semester="1141", content="好")
    course = Course(
        id=1, class_no="A", title="T", credit=3, course_type="REQUIRED", last_semester="1141",
        syllabus_objectives="obj", syllabus_content="cnt", syllabus_grading="grd",
    )  # fmt: skip
    f = build_jev_input(review, course, []).course
    assert f.same_semester is True
    assert (f.syllabus_objectives, f.syllabus_content, f.syllabus_grading) == ("obj", "cnt", "grd")


def test_cross_semester_omits_syllabus() -> None:
    review = Review(id=1, version=1, course_id=1, semester="1132", content="好")
    course = Course(
        id=1, class_no="A", title="T", credit=3, course_type="REQUIRED", last_semester="1141",
        syllabus_objectives="obj", syllabus_content="cnt", syllabus_grading="grd",
    )  # fmt: skip
    f = build_jev_input(review, course, []).course
    assert f.same_semester is False
    assert f.syllabus_objectives is f.syllabus_content is f.syllabus_grading is None


@pytest.mark.parametrize("content", [None, "", "  \n\t "])
def test_blank_text_raises(content: str | None) -> None:
    review = Review(id=1, version=1, course_id=1, semester="1141", content=content)
    course = Course(id=1, class_no="A", title="T", credit=3, course_type="REQUIRED")
    with pytest.raises(JevPermanentError) as ei:
        build_jev_input(review, course, [])
    assert ei.value.code == "jev_invalid_input"


def test_text_stripped_and_no_user_fields() -> None:
    inp = _inp()
    assert inp.review_text == "作業很多但學到東西"
    assert inp.review_version == 1
    dumped = inp.model_dump_json()
    for forbidden in ("user", "likes", "gain", "easiness", "rating"):
        assert forbidden not in dumped


def test_input_hash_stable_and_sensitive() -> None:
    a, b = _inp(), _inp()
    assert compute_input_hash(a) == compute_input_hash(b)
    assert len(compute_input_hash(a)) == 64
    changed = a.model_copy(update={"review_text": "不同內容"})
    assert compute_input_hash(changed) != compute_input_hash(a)
