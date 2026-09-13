import pytest
from pydantic import ValidationError

from app.schemas.review import ReviewCreate


@pytest.mark.parametrize(
    "detail",
    [
        {},
        {"ratings": {}},
        {"ratings": {"gain": 0}},
        {"content": " \n", "textbook": "  "},
    ],
)
def test_review_create_rejects_empty_detail(detail: dict) -> None:
    with pytest.raises(ValidationError, match="請至少填寫一項評價內容"):
        ReviewCreate.model_validate({"semester": "114-1", **detail})


@pytest.mark.parametrize(
    "detail",
    [
        {"ratings": {"gain": 4}},
        {"weeklyHours": 5},
        {"textbook": "自編講義"},
        {"content": "課程心得"},
    ],
)
def test_review_create_accepts_one_detail(detail: dict) -> None:
    review = ReviewCreate.model_validate({"semester": "114-1", **detail})
    assert review.semester == "114-1"
