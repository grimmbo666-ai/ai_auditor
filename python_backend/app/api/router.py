from fastapi import APIRouter

from app.api.routes.health import router as health_router
from app.api.routes.version import router as version_router
from app.api.routes.documents import router as documents_router

router = APIRouter()

router.include_router(health_router)
router.include_router(version_router)
router.include_router(documents_router)
