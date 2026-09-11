from app.schemas.auth import (
    LoginRequest,
    MessageResponse,
    RegisterRequest,
    UserOut,
)
from app.schemas.comment import CommentCreate
from app.schemas.course import (
    CourseOut,
    CoursePairOut,
    CoursePairsResponse,
    GradingItem,
    SummaryOut,
)
from app.schemas.course import (
    RatingsOut as CourseRatingsOut,
)
from app.schemas.error_report import (
    ErrorReportCreate,
    ErrorReportCreated,
    ErrorReportOut,
    ErrorReportPage,
    ErrorReportUpdate,
)
from app.schemas.review import (
    CourseCommentOut,
    RatingsIn,
    ReviewCreate,
)
from app.schemas.review import (
    RatingsOut as ReviewRatingsOut,
)
from app.schemas.wishlist import WishCourseOut

__all__ = [
    "LoginRequest",
    "MessageResponse",
    "RegisterRequest",
    "UserOut",
    "CourseOut",
    "CoursePairOut",
    "CoursePairsResponse",
    "CourseRatingsOut",
    "SummaryOut",
    "GradingItem",
    "ReviewCreate",
    "CourseCommentOut",
    "RatingsIn",
    "ReviewRatingsOut",
    "CommentCreate",
    "ErrorReportCreate",
    "ErrorReportCreated",
    "ErrorReportOut",
    "ErrorReportPage",
    "ErrorReportUpdate",
    "WishCourseOut",
]
