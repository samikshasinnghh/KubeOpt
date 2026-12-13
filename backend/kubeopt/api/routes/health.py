from fastapi import APIRouter

from kubeopt.config import get_settings
from kubeopt.db.session import check_database

router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> dict:
    """Liveness: is the API process up? Does not touch any dependency."""
    settings = get_settings()
    return {
        "status": "ok",
        "app": settings.app_name,
        "environment": settings.environment,
    }


@router.get("/health/ready")
def ready() -> dict:
    """Readiness: can the API reach the things it needs (the database)?"""
    check_database()
    return {"status": "ready", "database": "ok"}
