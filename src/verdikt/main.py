"""FastAPI app and routes."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from verdikt.case import CASE
from verdikt.config import Settings
from verdikt.lineup import ModelCatalog
from verdikt.llm import get_client
from verdikt.runner import HearingRunner

PACKAGE_DIR = Path(__file__).parent


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Create the shared resources once when the app starts, and close them when it stops.

    Settings are read here, never when the module is imported. One model client (the fake one
    when no key is set) and one model catalog serve every hearing (B11, B46).
    """
    settings = Settings()
    client = get_client(settings)
    runner = HearingRunner(client, settings, ModelCatalog())
    app.state.settings = settings
    app.state.runner = runner
    try:
        yield
    finally:
        await runner.aclose()  # stop running hearings first, so no stream is cut mid-record
        await client.aclose()


app = FastAPI(title="Verdikt", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=PACKAGE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=PACKAGE_DIR / "templates")


@app.get("/", response_class=HTMLResponse)
def index(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(request, "index.html", {"case": CASE})


@app.get("/healthz")
def healthz() -> dict[str, str]:
    """Liveness check. CI calls it after starting the container; the image has no HEALTHCHECK."""
    return {"status": "ok"}
