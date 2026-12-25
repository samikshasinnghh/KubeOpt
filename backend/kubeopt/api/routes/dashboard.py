"""Serves the read-only dashboard page."""

from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import FileResponse

router = APIRouter(tags=["dashboard"])

PAGE = Path(__file__).resolve().parents[2] / "static" / "dashboard.html"


@router.get("/dashboard", include_in_schema=False)
def dashboard() -> FileResponse:
    return FileResponse(PAGE, media_type="text/html")
