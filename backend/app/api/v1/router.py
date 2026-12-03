from fastapi import APIRouter

from app.api.v1.endpoints import auth, conversions, health, images

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(images.router)
api_router.include_router(conversions.router)