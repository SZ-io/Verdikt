"""FastAPI app and routes."""

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from verdikt.case import CASE

PACKAGE_DIR = Path(__file__).parent

app = FastAPI(title="Verdikt")
app.mount("/static", StaticFiles(directory=PACKAGE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=PACKAGE_DIR / "templates")


@app.get("/", response_class=HTMLResponse)
def index(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(request, "index.html", {"case": CASE})


@app.get("/healthz")
def healthz() -> dict[str, str]:
    """Liveness check. CI calls it after starting the container; the image has no HEALTHCHECK."""
    return {"status": "ok"}
