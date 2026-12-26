import pytest

from app.services.jev.rules import Outcome, decide
from app.services.jev.types import Answer, JevJudgments, Judgment

T = 0.8
Y, N, U = Answer.YES, Answer.NO, Answer.UNKNOWN


def j(answer: Answer, conf: float = 1.0) -> Judgment:
    return Judgment(answer=answer, confidence=conf, reason="t")


def make(q1=(Y, 1.0), q2=(Y, 1.0), q3=(N, 1.0), q4=(N, 1.0), q5=(U, 0.0)) -> JevJudgments:
    return JevJudgments(
        comprehensible_substantive=j(*q1),
        course_related_info=j(*q2),
        emotion_only=j(*q3),
        irrelevant_or_ad=j(*q4),
        contradicts_same_semester=j(*q5),
    )


def test_clean_review_accepted() -> None:
    d = decide(make(), T)
    assert d.outcome is Outcome.ACCEPTED
    assert d.reasons == ["accepted"]
    assert d.suggest_credit_penalty is False


def test_irrelevant_or_ad_collapses_alone() -> None:
    d = decide(make(q4=(Y, 0.9)), T)
    assert d.outcome is Outcome.COLLAPSED
    assert d.reasons == ["irrelevant_or_ad"]
    assert d.suggest_credit_penalty is True


def test_irrelevant_or_ad_wins_over_other_flags() -> None:
    d = decide(make(q1=(N, 1), q2=(N, 1), q3=(Y, 1), q4=(Y, 1), q5=(Y, 1)), T)
    assert d.outcome is Outcome.COLLAPSED
    assert d.reasons == ["irrelevant_or_ad"]


@pytest.mark.parametrize(
    ("kwargs", "reasons"),
    [
        ({"q1": (N, 0.9)}, ["flag:no_substance"]),
        ({"q3": (Y, 0.9), "q2": (N, 0.9)}, ["flag:emotion_only"]),
        ({"q5": (Y, 0.9)}, ["flag:contradicts_same_semester"]),
    ],
)
def test_former_collapse_reasons_need_review(kwargs: dict, reasons: list[str]) -> None:
    d = decide(make(**kwargs), T)
    assert d.outcome is Outcome.NEEDS_REVIEW
    assert [r for r in d.reasons if r.startswith("flag:")] == reasons
    assert d.suggest_credit_penalty is False


def test_flags_listed_before_uncertain_blockers() -> None:
    d = decide(make(q1=(N, 1), q2=(N, 1), q3=(Y, 1), q5=(Y, 1)), T)
    assert d.outcome is Outcome.NEEDS_REVIEW
    assert d.reasons == [
        "flag:no_substance",
        "flag:emotion_only",
        "flag:contradicts_same_semester",
        "uncertain:comprehensible_substantive",
        "uncertain:course_related_info",
        "uncertain:emotion_only",
        "uncertain:contradicts_same_semester",
    ]


def test_short_but_specific_accepted() -> None:
    assert decide(make(q1=(Y, 0.9), q2=(Y, 0.9)), T).outcome is Outcome.ACCEPTED


def test_strong_emotion_with_course_info_accepted() -> None:
    assert decide(make(q3=(N, 0.9), q2=(Y, 0.9)), T).outcome is Outcome.ACCEPTED
    assert decide(make(q3=(Y, 0.3), q2=(Y, 0.9)), T).outcome is Outcome.ACCEPTED


def test_q5_unknown_never_collapses_or_blocks() -> None:
    for conf in (0.0, 0.5, 1.0):
        d = decide(make(q5=(U, conf)), T)
        assert d.outcome is Outcome.ACCEPTED


def test_q5_yes_below_threshold_needs_review() -> None:
    d = decide(make(q5=(Y, 0.5)), T)
    assert d.outcome is Outcome.NEEDS_REVIEW
    assert d.reasons == ["uncertain:contradicts_same_semester"]
    assert d.suggest_credit_penalty is False


def test_q5_confident_no_accepted() -> None:
    assert decide(make(q5=(N, 0.9)), T).outcome is Outcome.ACCEPTED


def test_q5_low_confidence_no_does_not_block() -> None:
    assert decide(make(q5=(N, 0.55)), T).outcome is Outcome.ACCEPTED


def test_confidence_at_threshold_is_confident() -> None:
    assert decide(make(q4=(Y, T)), T).outcome is Outcome.COLLAPSED
    assert decide(make(q4=(Y, T - 0.01)), T).outcome is Outcome.NEEDS_REVIEW


def test_inconsistent_q3_yes_with_q2_yes_needs_review() -> None:
    d = decide(make(q3=(Y, 0.9), q2=(Y, 0.9)), T)
    assert d.outcome is Outcome.NEEDS_REVIEW
    assert d.reasons == ["uncertain:emotion_only"]


def test_all_unknown_lists_blockers() -> None:
    u = (U, 0.0)
    d = decide(make(q1=u, q2=u, q3=u, q4=u, q5=u), T)
    assert d.outcome is Outcome.NEEDS_REVIEW
    assert d.reasons == [
        "uncertain:comprehensible_substantive",
        "uncertain:course_related_info",
        "uncertain:irrelevant_or_ad",
    ]
    assert d.suggest_credit_penalty is False


def test_penalty_only_for_collapsed() -> None:
    assert decide(make(), T).suggest_credit_penalty is False
    assert decide(make(q4=(Y, 1)), T).suggest_credit_penalty is True
