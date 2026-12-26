"""Serves the static live-evaluation dashboard."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import FileResponse, RedirectResponse

router = APIRouter()
DASHBOARD_HTML = Path(__file__).resolve().parent / "static" / "dashboard.html"


@router.get("/", include_in_schema=False)
def dashboard() -> FileResponse:
    return FileResponse(str(DASHBOARD_HTML), media_type="text/html")


@router.get("/ui/live-apps", include_in_schema=False)
def legacy_live_apps_redirect() -> RedirectResponse:
    return RedirectResponse(url="/")
