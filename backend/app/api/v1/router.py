import logging

from fastapi import APIRouter

from app.api.v1.endpoints import (
    admin,
    admin_moderation,
    auth,
    comments,
    courses,
    error_reports,
    maintenance,
    post_comments,
    posts,
    reviews,
    wishlist,
)

api_router = APIRouter(prefix="/v1")
logger = logging.getLogger(__name__)

api_router.include_router(admin.router, prefix="/admin", tags=["admin"])
api_router.include_router(admin_moderation.router, prefix="/admin", tags=["admin"])
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(courses.router, prefix="/courses", tags=["courses"])
api_router.include_router(reviews.router, prefix="/courses", tags=["reviews"])
api_router.include_router(comments.router, prefix="/courses", tags=["comments"])
api_router.include_router(wishlist.router, prefix="/wishlist", tags=["wishlist"])
api_router.include_router(error_reports.router, prefix="/error-reports", tags=["error-reports"])
api_router.include_router(maintenance.router, prefix="/maintenance", tags=["maintenance"])
api_router.include_router(posts.router, prefix="/posts", tags=["posts"])
api_router.include_router(post_comments.router, prefix="/posts", tags=["post-comments"])

logger.debug("API v1 routers registered")
