import json
from types import SimpleNamespace

import httpx
import pytest

from app.services.jev.client import get_jev_reviewer
from app.services.jev.errors import JevPermanentError, JevTransientError
from app.services.jev.rules import Outcome, decide
from app.services.jev.types import Answer, CourseFacts, JevInput
from app.services.jev.typesafe import TypeSafeJevReviewer

KEY = "test-key"


def _inp(same_semester: bool = True) -> JevInput:
    return JevInput(
        review_id=7,
        review_version=2,
        review_semester="1141",
        review_text="作業每週一次，期中考很難",
        course=CourseFacts(
            course_id=1,
            title="資料結構",
            class_no="CS1001",
            credit=3,
            course_type="REQUIRED",
            teachers=["王老師"],
            last_semester="1141" if same_semester else "1131",
            same_semester=same_semester,
            syllabus_objectives="OBJ-TEXT" if same_semester else None,
            syllabus_content="CONTENT-TEXT" if same_semester else None,
            syllabus_grading="GRADING-TEXT" if same_semester else None,
        ),
    )


def _answers(q1=0.9, q2=0.95, q3=0.05, q4=0.02, q5=("consistent", 0.9)) -> dict:
    return {
        "comprehensible_substantive": {"type": "noul", "noul": q1},
        "course_related_info": {"type": "noul", "noul": q2},
        "emotion_only": {"type": "noul", "noul": q3},
        "irrelevant_or_ad": {"type": "noul", "noul": q4},
        "contradicts_same_semester": {"type": "choice", "choice": q5[0], "confidence": q5[1], "probabilities": {}},
    }


def _ok(answers: dict | None = None) -> dict:
    return {
        "model": "jev-1.16.0",
        "answers": answers if answers is not None else _answers(),
        "usage": {"input_tokens": 1000, "output_tokens": 12},
    }


def _reviewer(handler) -> tuple[TypeSafeJevReviewer, list[httpx.Request]]:
    seen: list[httpx.Request] = []

    def wrapped(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return handler(request)

    client = httpx.AsyncClient(transport=httpx.MockTransport(wrapped))
    return TypeSafeJevReviewer(KEY, client=client), seen


def _json_handler(status: int = 200, body=None, headers=None):
    return lambda request: httpx.Response(status, json=body if body is not None else _ok(), headers=headers)


async def test_request_shape() -> None:
    reviewer, seen = _reviewer(_json_handler())
    await reviewer.review(_inp())
    req = seen[0]
    assert str(req.url) == "https://api.typesafe.ai/v1/systemone"
    assert req.method == "POST"
    assert req.headers["authorization"] == f"Bearer {KEY}"
    body = json.loads(req.content)
    assert body["model"] == "jev-1.16.0"
    assert set(body["questions"]) == {
        "comprehensible_substantive",
        "course_related_info",
        "emotion_only",
        "irrelevant_or_ad",
        "contradicts_same_semester",
    }
    for name, q in body["questions"].items():
        assert q["type"] == ("choice" if name == "contradicts_same_semester" else "noul")
    for q in body["questions"].values():
        assert "甜＝給分高" in q["instructions"] and "涼＝負擔輕" in q["instructions"]
    assert set(body["questions"]["contradicts_same_semester"]["criteria"]) == {"contradicts", "consistent", "cannot_determine"}
    state = body["state"]
    assert state["review_text"] == "作業每週一次，期中考很難"
    assert state["course"]["same_semester"] is True
    assert state["course"]["syllabus"]["content"] == "CONTENT-TEXT"
    dumped = json.dumps(state, ensure_ascii=False)
    for forbidden in ("review_id", "user", "account", "email", "like"):
        assert forbidden not in dumped


async def test_syllabus_omitted_cross_semester() -> None:
    reviewer, seen = _reviewer(_json_handler())
    await reviewer.review(_inp(same_semester=False))
    state = json.loads(seen[0].content)["state"]
    assert state["course"]["same_semester"] is False
    assert "syllabus" not in state["course"]
    assert "TEXT" not in json.dumps(state)


async def test_answer_mapping_and_usage() -> None:
    reviewer, _ = _reviewer(_json_handler(body=_ok(_answers(q1=0.9, q3=0.2, q5=("contradicts", 0.7)))))
    res = await reviewer.review(_inp())
    j = res.judgments
    assert (j.comprehensible_substantive.answer, j.comprehensible_substantive.confidence) == (Answer.YES, 0.9)
    assert j.emotion_only.answer is Answer.NO
    assert j.emotion_only.confidence == pytest.approx(0.8)
    assert (j.contradicts_same_semester.answer, j.contradicts_same_semester.confidence) == (Answer.YES, 0.7)
    assert j.comprehensible_substantive.reason == ""
    assert res.model_version == "jev-1.16.0"
    assert res.usage.prompt_tokens == 1000
    assert res.usage.completion_tokens == 12
    assert str(res.usage.estimated_cost_usd) == "0.000042"
    assert res.duration_ms is not None


async def test_boundary_probability_half_is_yes() -> None:
    reviewer, _ = _reviewer(_json_handler(body=_ok(_answers(q1=0.5))))
    res = await reviewer.review(_inp())
    assert res.judgments.comprehensible_substantive.answer is Answer.YES
    assert res.judgments.comprehensible_substantive.confidence == 0.5


async def test_choice_mapping() -> None:
    for choice, expected in (("consistent", Answer.NO), ("cannot_determine", Answer.UNKNOWN), ("contradicts", Answer.YES)):
        reviewer, _ = _reviewer(_json_handler(body=_ok(_answers(q5=(choice, 0.6)))))
        res = await reviewer.review(_inp())
        assert res.judgments.contradicts_same_semester.answer is expected


async def test_cross_semester_forces_unknown() -> None:
    reviewer, _ = _reviewer(_json_handler(body=_ok(_answers(q5=("contradicts", 0.99)))))
    res = await reviewer.review(_inp(same_semester=False))
    assert res.judgments.contradicts_same_semester.answer is Answer.UNKNOWN


@pytest.mark.parametrize(
    ("status", "exc", "code"),
    [
        (429, JevTransientError, "jev_rate_limited"),
        (529, JevTransientError, "jev_provider_5xx"),
        (500, JevTransientError, "jev_provider_5xx"),
        (503, JevTransientError, "jev_provider_5xx"),
        (401, JevPermanentError, "jev_auth_failed"),
        (403, JevPermanentError, "jev_auth_failed"),
        (400, JevPermanentError, "jev_invalid_input"),
        (413, JevPermanentError, "jev_invalid_input"),
        (415, JevPermanentError, "jev_invalid_input"),
        (422, JevPermanentError, "jev_invalid_input"),
    ],
)
async def test_status_mapping(status: int, exc: type, code: str) -> None:
    reviewer, _ = _reviewer(_json_handler(status=status, body={"detail": "secret review text"}, headers={"retry-after": "3"}))
    with pytest.raises(exc) as info:
        await reviewer.review(_inp())
    assert info.value.code == code
    assert "secret" not in str(info.value)


async def test_timeout_and_network_errors() -> None:
    def timeout(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow", request=request)

    def network(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down", request=request)

    reviewer, _ = _reviewer(timeout)
    with pytest.raises(JevTransientError) as t:
        await reviewer.review(_inp())
    assert t.value.code == "jev_timeout"
    reviewer, _ = _reviewer(network)
    with pytest.raises(JevTransientError) as n:
        await reviewer.review(_inp())
    assert n.value.code == "jev_network_error"


@pytest.mark.parametrize(
    "body",
    [
        {"model": "jev-1.16.0"},
        {"model": "jev-1.16.0", "answers": {}},
        {"answers": _answers()},
        {"model": "jev-1.16.0", "answers": _answers(q1=1.5)},
        {"model": "jev-1.16.0", "answers": _answers(q5=("bogus", 0.5))},
        {"model": "jev-1.16.0", "answers": {**_answers(), "emotion_only": {"type": "choice", "choice": "x", "confidence": 1}}},
        ["not", "an", "object"],
    ],
)
async def test_malformed_response(body) -> None:
    reviewer, _ = _reviewer(_json_handler(body=body))
    with pytest.raises(JevPermanentError) as info:
        await reviewer.review(_inp())
    assert info.value.code == "jev_invalid_response"


async def test_non_json_response() -> None:
    reviewer, _ = _reviewer(lambda request: httpx.Response(200, content=b"<html>"))
    with pytest.raises(JevPermanentError) as info:
        await reviewer.review(_inp())
    assert info.value.code == "jev_invalid_response"


def test_factory() -> None:
    with pytest.raises(ValueError):
        get_jev_reviewer(SimpleNamespace(jev_provider="typesafe", typesafe_api_key=None))
    r = get_jev_reviewer(SimpleNamespace(jev_provider="typesafe", typesafe_api_key=KEY))
    assert isinstance(r, TypeSafeJevReviewer)


async def test_decide_on_mapped_output() -> None:
    reviewer, _ = _reviewer(_json_handler(body=_ok(_answers(q1=0.95, q2=0.95, q3=0.03, q4=0.02, q5=("cannot_determine", 0.9)))))
    assert decide((await reviewer.review(_inp())).judgments, 0.8).outcome is Outcome.ACCEPTED
    reviewer, _ = _reviewer(_json_handler(body=_ok(_answers(q1=0.9, q2=0.05, q3=0.97, q4=0.02))))
    d = decide((await reviewer.review(_inp())).judgments, 0.8)
    assert d.outcome is Outcome.ACCEPTED
    reviewer, _ = _reviewer(_json_handler(body=_ok(_answers(q4=0.97))))
    assert decide((await reviewer.review(_inp())).judgments, 0.8).outcome is Outcome.COLLAPSED


async def test_review_raw_exposes_provider_answers() -> None:
    answers = _answers(q1=0.91, q5=("contradicts", 0.7))
    reviewer, _ = _reviewer(_json_handler(body=_ok(answers)))
    res, raw = await reviewer.review_raw(_inp())
    assert raw == answers
    assert res.judgments.comprehensible_substantive.confidence == 0.91
    assert (await reviewer.review(_inp())).judgments == res.judgments
