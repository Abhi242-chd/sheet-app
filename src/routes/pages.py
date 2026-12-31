"""The home page and simple checks."""
from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import FileResponse

router = APIRouter()
STATIC = Path(__file__).parent.parent / "static"


@router.get("/")
def home_page():
    return FileResponse(STATIC / "index.html")


@router.get("/health")
def health():
    return {"status": "ok"}
