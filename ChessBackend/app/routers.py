from fastapi import APIRouter

from app.auth.endpoint.auth import router as auth_router
from app.game.endpoint.figures import router as figures_router
from app.game.endpoint.lobbies import router as lobbies_router
from app.health.endpoint.health import router as health_router

# API приложения под общим префиксом /api
router = APIRouter(prefix="/api")
router.include_router(auth_router)
router.include_router(figures_router)
router.include_router(lobbies_router)

__all__ = ["health_router", "router"]
