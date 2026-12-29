import logging

from fastapi import APIRouter

from app.api.v1.endpoints import (
    admin,
    admin_credit,
    admin_moderation,
    admin_points,
    auth,
    comments,
    courses,
    error_reports,
    maintenance,
    reviews,
    shop,
    wishlist,
)

api_router = APIRouter(prefix="/v1")
logger = logging.getLogger(__name__)

api_router.include_router(admin.router, prefix="/admin", tags=["admin"])
api_router.include_router(admin_credit.router, prefix="/admin", tags=["admin"])
api_router.include_router(admin_moderation.router, prefix="/admin", tags=["admin"])
api_router.include_router(admin_points.router, prefix="/admin", tags=["admin"])
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(courses.router, prefix="/courses", tags=["courses"])
api_router.include_router(reviews.router, prefix="/courses", tags=["reviews"])
api_router.include_router(comments.router, prefix="/courses", tags=["comments"])
api_router.include_router(wishlist.router, prefix="/wishlist", tags=["wishlist"])
api_router.include_router(shop.router, prefix="/shop", tags=["shop"])
api_router.include_router(error_reports.router, prefix="/error-reports", tags=["error-reports"])
api_router.include_router(maintenance.router, prefix="/maintenance", tags=["maintenance"])

logger.debug("API v1 routers registered")

# Forum routes are temporarily unmounted; stored posts and comments are preserved.
