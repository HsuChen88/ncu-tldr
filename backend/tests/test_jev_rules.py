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


def test_q1_to_q3_do_not_affect_outcome() -> None:
    for kwargs in (
        {"q1": (N, 0.9)},
        {"q2": (N, 0.9), "q3": (Y, 0.9)},
        {"q1": (N, 1), "q2": (N, 1), "q3": (Y, 1)},
        {"q1": (U, 0.0), "q2": (U, 0.0), "q3": (U, 0.0)},
    ):
        d = decide(make(**kwargs), T)
        assert d.outcome is Outcome.ACCEPTED
        assert d.reasons == ["accepted"]
        assert d.suggest_credit_penalty is False


def test_confident_contradiction_flags_review() -> None:
    d = decide(make(q5=(Y, 0.9)), T)
    assert d.outcome is Outcome.NEEDS_REVIEW
    assert d.reasons == ["flag:contradicts_same_semester"]
    assert d.suggest_credit_penalty is False


def test_contradiction_beats_confident_not_irrelevant_only() -> None:
    d = decide(make(q1=(N, 1), q5=(Y, 1)), T)
    assert d.reasons == ["flag:contradicts_same_semester"]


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
    assert decide(make(q4=(N, T)), T).outcome is Outcome.ACCEPTED


def test_uncertain_irrelevance_needs_review() -> None:
    for q4 in ((U, 0.0), (N, 0.5), (Y, 0.5)):
        d = decide(make(q4=q4), T)
        assert d.outcome is Outcome.NEEDS_REVIEW
        assert d.reasons == ["uncertain:irrelevant_or_ad"]
        assert d.suggest_credit_penalty is False


def test_contradiction_checked_before_uncertain_irrelevance() -> None:
    d = decide(make(q4=(U, 0.0), q5=(Y, 0.5)), T)
    assert d.reasons == ["uncertain:contradicts_same_semester"]


def test_penalty_only_for_collapsed() -> None:
    assert decide(make(), T).suggest_credit_penalty is False
    assert decide(make(q4=(Y, 1)), T).suggest_credit_penalty is True
