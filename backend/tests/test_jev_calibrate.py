import pytest

from app.services.jev.calibration import (
    best_safe_thresholds,
    build_input,
    evaluate,
    make_record,
    parse_thresholds,
)
from app.services.jev.types import Answer, JevJudgments, JevResult, Judgment


def _j(answer: Answer, conf: float) -> Judgment:
    return Judgment(answer=answer, confidence=conf, reason="")


def _record(sid: str, q1=(Answer.YES, 0.9), q2=(Answer.YES, 0.9), q3=(Answer.NO, 0.9), q4=(Answer.NO, 0.9)) -> dict:
    judgments = JevJudgments(
        comprehensible_substantive=_j(*q1),
        course_related_info=_j(*q2),
        emotion_only=_j(*q3),
        irrelevant_or_ad=_j(*q4),
        contradicts_same_semester=_j(Answer.UNKNOWN, 0.0),
    )
    return make_record(sid, JevResult(judgments=judgments, model_version="m"), {"raw": 1})


def _sample(last: str | None, sem: str = "114-1") -> dict:
    return {
        "id": "s",
        "review_semester": sem,
        "review_text": "t",
        "course": {
            "course_id": 1, "title": "T", "class_no": "C", "credit": 3, "course_type": "REQUIRED",
            "teachers": ["x"], "last_semester": last,
            "syllabus_objectives": "o", "syllabus_content": "c", "syllabus_grading": "g",
        },
    }  # fmt: skip


def test_build_input_same_semester_keeps_syllabus() -> None:
    inp = build_input(_sample("114-1"), 4)
    assert inp.course.same_semester is True
    assert inp.course.syllabus_content == "c"
    assert (inp.review_id, inp.review_version) == (4, 1)


@pytest.mark.parametrize("last", ["113-2", None])
def test_build_input_cross_semester_drops_syllabus(last) -> None:
    inp = build_input(_sample(last), 0)
    assert inp.course.same_semester is False
    assert inp.course.syllabus_objectives is None and inp.course.syllabus_grading is None


def test_false_collapse_depends_on_threshold() -> None:
    # Q3 emotion YES 0.7 + Q2 related NO 0.7 -> collapsed at <=0.7, needs_review above.
    weak = _record("weak", q2=(Answer.NO, 0.7), q3=(Answer.YES, 0.7))
    good = _record("good")
    labels = {"weak": "accepted", "good": "accepted"}
    low, high = evaluate([weak, good], labels, [0.6, 0.8])
    assert low.false_collapse_ids == ["weak"]
    assert low.outcomes["weak"] == "collapsed"
    assert high.false_collapse_ids == []
    assert high.outcomes["weak"] == "needs_review"
    assert high.auto_decided_rate == 0.5
    assert low.auto_decided_rate == 1.0
    assert high.confusion[("accepted", "needs_review")] == 1


def test_missed_collapse_and_best_safe() -> None:
    bad = _record("bad", q2=(Answer.NO, 0.7), q3=(Answer.YES, 0.7))
    reports = evaluate([bad], {"bad": "collapsed"}, [0.6, 0.8, 0.9])
    assert [r.missed_collapse_ids for r in reports] == [[], ["bad"], ["bad"]]
    assert best_safe_thresholds(reports) == [0.6]


def test_best_safe_empty_when_all_false_collapse() -> None:
    weak = _record("weak", q2=(Answer.NO, 0.9), q3=(Answer.YES, 0.9))
    assert best_safe_thresholds(evaluate([weak], {"weak": "accepted"}, [0.6, 0.9])) == []


def test_invalid_label_and_thresholds() -> None:
    with pytest.raises(ValueError):
        evaluate([_record("a")], {"a": "bogus"}, [0.8])
    assert parse_thresholds("0.6, 0.8") == [0.6, 0.8]
    with pytest.raises(ValueError):
        parse_thresholds("1.5")
