import asyncio
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from markupsafe import escape
from pydantic import ValidationError

from verdikt.case import CASE
from verdikt.config import Settings
from verdikt.lineup import ModelCatalog
from verdikt.llm import FakeClient, OpenRouterClient
from verdikt.main import app
from verdikt.runner import HearingRunner, RunnerClosed, RunState


def get(path: str):
    """GET a path from the app with its lifespan run, as the server always does: the home page
    reads the settings from the app's state (#76)."""
    with TestClient(app) as started:
        return started.get(path)


def test_healthz_reports_ok():
    response = get("/healthz")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_index_shows_the_charge_sheet():
    response = get("/")
    sheet = CASE.charge_sheet

    assert response.status_code == 200
    texts = (sheet.case_id, sheet.title, sheet.defendant, sheet.deceased, sheet.what_happened)
    for text in (*texts, CASE.about_the_judges):
        assert escape(text) in response.text


def test_index_shows_every_agreed_fact():
    response = get("/")

    assert len(CASE.agreed_facts) == 8
    for fact in CASE.agreed_facts:
        assert escape(fact) in response.text


def test_index_shows_the_question_and_the_start_form():
    response = get("/")

    assert escape(CASE.charge_sheet.question) in response.text
    assert '<form class="start-form"' in response.text
    assert "Hearings are not available yet." not in response.text


@pytest.mark.parametrize("sheet", ["tokens.css", "page.css"])
def test_stylesheet_is_served(sheet):
    response = get(f"/static/{sheet}")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/css")


def test_index_uses_the_base_layout():
    response = get("/")

    assert '<meta name="viewport" content="width=device-width, initial-scale=1">' in response.text
    assert '<meta name="color-scheme" content="dark">' in response.text
    assert "/static/tokens.css" in response.text
    assert "/static/page.css" in response.text
    assert "<title>Verdikt</title>" in response.text


def test_the_old_stylesheet_is_gone():
    assert get("/static/style.css").status_code == 404


# --- The lifespan: shared resources created and closed with the app (B11, B46) -------------


async def collect(runner, hearing_id):
    return [event async for event in runner.follow(hearing_id)]


def test_demo_mode_at_startup():
    with TestClient(app) as started:
        runner = app.state.runner
        assert isinstance(runner._client, FakeClient)
        assert isinstance(runner._catalog, ModelCatalog)
        assert app.state.settings.demo_mode

        hearing_id = started.portal.call(lambda: runner.start(seed=1))
        events = started.portal.call(collect, runner, hearing_id)

    assert events[-1].type == "hearing_finished"
    assert runner.status(hearing_id) is RunState.FINISHED


def test_a_key_at_startup_gives_the_real_client(monkeypatch):
    # Any request would fail the test: conftest.py blocks the network.
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-not-a-real-key")

    with TestClient(app):
        client = app.state.runner._client
        assert isinstance(client, OpenRouterClient)
        assert not app.state.settings.demo_mode

    assert client._http.is_closed


class RecordingClient(FakeClient):
    """The fake client, noting when it is closed."""

    def __init__(self, log):
        super().__init__()
        self.log = log

    async def aclose(self) -> None:
        self.log.append("client closed")


def test_shutdown_closes_the_runner_then_the_client(monkeypatch):
    log = []
    monkeypatch.setattr("verdikt.main.get_client", lambda settings: RecordingClient(log))
    original_aclose = HearingRunner.aclose

    async def noting_aclose(self):
        await original_aclose(self)
        log.append("runner closed")

    monkeypatch.setattr(HearingRunner, "aclose", noting_aclose)

    with TestClient(app) as started:
        runner = app.state.runner
        assert started.get("/healthz").status_code == 200

    assert log == ["runner closed", "client closed"]
    with pytest.raises(RunnerClosed):
        asyncio.run(runner.start(seed=1))


def test_the_app_does_not_start_with_one_single_model(monkeypatch):
    # B87: two entries, but only one different model.
    monkeypatch.setenv("SINGLE_MODELS", '["a/x", "a/x"]')

    with pytest.raises(ValidationError, match="needs at least 2 different models"):
        with TestClient(app):
            pass


def test_pages_still_work_with_the_lifespan():
    with TestClient(app) as started:
        assert started.get("/").status_code == 200
        assert started.get("/healthz").json() == {"status": "ok"}


# --- DEMO_PACE_S: the demo pace (demo-pace) ---------------------------------------------------


def test_demo_pace_defaults_to_0():
    assert Settings(_env_file=None).demo_pace_s == 0


@pytest.mark.parametrize(("value", "pace"), [("0", 0), ("0.1", 0.1), ("1", 1)])
def test_demo_pace_accepts_0_to_1(monkeypatch, value, pace):
    monkeypatch.setenv("DEMO_PACE_S", value)

    assert Settings(_env_file=None).demo_pace_s == pace


@pytest.mark.parametrize("value", ["junk", "-0.1", "nan", "inf", "1.5"])
def test_demo_pace_refuses_bad_values(monkeypatch, value):
    monkeypatch.setenv("DEMO_PACE_S", value)

    with pytest.raises(ValidationError, match="demo_pace_s"):
        Settings(_env_file=None)


def test_the_app_does_not_start_with_a_bad_demo_pace(monkeypatch):
    monkeypatch.setenv("DEMO_PACE_S", "-1")

    with pytest.raises(ValidationError, match="demo_pace_s"):
        with TestClient(app):
            pass


def test_demo_mode_uses_the_pace(monkeypatch):
    monkeypatch.setenv("DEMO_PACE_S", "0.1")

    with TestClient(app):
        client = app.state.runner._client
        assert isinstance(client, FakeClient)
        assert client._pace_s == 0.1


def test_the_real_client_is_not_paced(monkeypatch):
    # Any request would fail the test: conftest.py blocks the network.
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-not-a-real-key")
    monkeypatch.setenv("DEMO_PACE_S", "0.1")

    with TestClient(app):
        client = app.state.runner._client
        assert isinstance(client, OpenRouterClient)
        assert not hasattr(client, "_pace_s")


DOCKERFILE = Path(__file__).parents[1] / "Dockerfile"


def test_the_images_demo_pace_is_valid(monkeypatch):
    # The image sets the live site's pace (Render has no environment variables). The app would
    # not start with a value it refuses, so read the line and load it as the app would.
    values = re.findall(r"^ENV DEMO_PACE_S=(\S+)$", DOCKERFILE.read_text(), re.MULTILINE)
    assert len(values) == 1
    monkeypatch.setenv("DEMO_PACE_S", values[0])

    assert Settings(_env_file=None).demo_pace_s == 0.1
