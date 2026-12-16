"""Real and offline hearings side by side, over HTTP (stream, runner and real-hearings specs).

A "real" hearing here is a real-kind runner with the fake client, or the real client on a fake
network (httpx.MockTransport). The credit is always a stand-in: no test makes a request.
"""

import asyncio
import json
import logging
import re
import time

import httpx
import pytest
from fastapi.testclient import TestClient
from test_llm_openrouter import USAGE, Sleeps, sse
from test_real import KEY, REAL_LISTS, Credit, held_everyone, real_settings
from test_runner import (
    StubbornClient,
    events_of,
    held,
    make_runner,
    settings,
    wait_for_saves,
    wait_until,
)
from test_stream import (
    OFFLINE,
    Request,
    finished,
    serve,  # noqa: F401 (a fixture)
    start,
    store,  # noqa: F401 (a fixture: a store on a SQLite file in tmp_path)
    store_url,  # noqa: F401 (a fixture: that store's URL)
)

from verdikt.config import HearingKind, HearingMode, offline_settings
from verdikt.hearing import FailureReason
from verdikt.llm import CreditCheck, FakeClient, OpenRouterClient
from verdikt.main import RETRY_AFTER_S, app, lifespan
from verdikt.outputs import ADVOCATE_FORMAT
from verdikt.real import RealHearings
from verdikt.runner import HearingRunner

REAL = {"kind": "real", "mode": "multi"}


@pytest.fixture
async def serve_real(serve):  # noqa: F811
    """Put both kinds on the app: the offline runner, and real hearings with this much credit
    (None: unknown). Returns the real runner."""
    made = []

    def use(left=5.0, client=None, s=None, *, offline=None, store=None):  # noqa: F811
        s = s if s is not None else real_settings()
        serve(offline, offline_settings(s), store=store)
        runner = make_runner(client, s, kind=HearingKind.REAL, saver=store)
        app.state.real = RealHearings(s, runner, CreditCheck(Credit(left)))
        made.append(runner)
        return runner

    yield use
    for runner in made:
        await runner.aclose()


async def post(body) -> tuple[Request, bytes]:
    async with Request("POST", "/hearings", json_body=body) as reply:
        return reply, await reply.body_bytes()


async def get(path: str) -> tuple[Request, bytes]:
    async with Request("GET", path) as reply:
        return reply, await reply.body_bytes()


# --- A real start ------------------------------------------------------------------------------


async def test_a_multi_mode_start(serve_real):
    runner = serve_real()

    reply, body = await post(REAL)
    body = json.loads(body)

    assert reply.status == 201
    assert set(body) == {"id", "url"}
    assert body["url"] == reply.headers["location"] == f"/hearings/{body['id']}"
    events = await events_of(runner, body["id"])
    assert events[0].mode is HearingMode.MULTI
    assert set(events[0].models.values()) <= {m for models in REAL_LISTS.values() for m in models}


async def test_a_single_mode_start(serve_real):
    runner = serve_real()

    _, events = await finished(runner, {"kind": "real", "mode": "single"})

    assert events[0].mode is HearingMode.SINGLE
    assert set(events[0].models.values()) == {REAL_LISTS["single_models"][0]}


@pytest.mark.parametrize(
    "body",
    [
        {"kind": "real"},
        {"kind": "real", "mode": "both"},
        {"kind": "real", "mode": "single", "model": "vendor-a/one"},
        {"kind": "real", "mode": "multi", "seed": 1},
    ],
    ids=["no mode", "unknown mode", "a model", "a seed"],
)
async def test_a_bad_real_start_is_refused_and_starts_nothing(serve_real, body):
    runner = serve_real()

    reply, _ = await post(body)

    assert reply.status == 422
    assert runner._runs == {} and app.state.runner._runs == {}


# --- A real start that isn't possible ----------------------------------------------------------


async def test_not_open_without_a_key(serve):  # noqa: F811
    runner = serve()

    reply, body = await post(REAL)

    assert reply.status == 403
    assert json.loads(body) == {"detail": {"reason": "not_open"}}
    assert runner._runs == {}


@pytest.mark.parametrize(("left", "reason"), [(0, "budget"), (0.42, "budget"), (None, "unchecked")])
async def test_each_reason_with_no_amount_and_offline_still_starts(serve_real, left, reason):
    runner = serve_real(left)

    reply, body = await post(REAL)

    assert reply.status == 403
    assert json.loads(body) == {"detail": {"reason": reason}}  # exactly: so no amount
    assert runner._runs == {}
    _, events = await finished(app.state.runner)
    assert events[-1].type == "hearing_finished"


async def test_credit_needed_by_a_running_hearing_is_busy(serve_real):
    release = asyncio.Event()
    runner = serve_real(1.50, held_everyone(release))
    held_id = await start(REAL)

    reply, body = await post(REAL)

    assert reply.status == 503
    assert reply.headers["retry-after"] == str(RETRY_AFTER_S)
    assert b"1.5" not in body and b"1.0" not in body
    assert runner.running == 1
    release.set()
    assert (await events_of(runner, held_id))[-1].type == "hearing_finished"


# --- The browser learns only the state ---------------------------------------------------------


@pytest.mark.parametrize(("left", "state"), [(7.31, "open"), (0.42, "budget"), (None, "unchecked")])
async def test_the_state_and_nothing_else(serve_real, left, state):
    serve_real(left)

    reply, body = await get("/real-hearings")

    assert reply.status == 200
    assert json.loads(body) == {"state": state}
    assert reply.headers["cache-control"] == "no-store"


async def test_the_state_without_a_key(serve):  # noqa: F811
    serve()

    _, body = await get("/real-hearings")

    assert json.loads(body) == {"state": "not_open"}


async def test_the_home_page_does_not_wait_for_the_check(serve_real):
    serve_real()
    never = asyncio.Event()

    async def held_check() -> float:
        await never.wait()

    app.state.real = RealHearings(real_settings(), app.state.real.runner, CreditCheck(held_check))
    asking = asyncio.create_task(get("/real-hearings"))
    await asyncio.sleep(0)

    async with asyncio.timeout(5):
        reply, body = await get("/")

    assert reply.status == 200 and b'data-start="real"' in body
    assert not asking.done()
    asking.cancel()
    await asyncio.wait({asking})


async def test_the_database_is_not_asked(serve_real):
    class Unusable:
        def __getattr__(self, name):
            raise RuntimeError("the database was asked")

    serve_real()
    app.state.store = Unusable()

    reply, body = await get("/real-hearings")

    assert (reply.status, json.loads(body)) == (200, {"state": "open"})


# --- The two kinds side by side ----------------------------------------------------------------


async def test_three_real_hearings_leave_offline_free(serve_real):
    release = asyncio.Event()
    real = serve_real(50.0, held_everyone(release))
    for _ in range(3):
        await start(REAL)

    for _ in range(3):
        _, events = await finished(app.state.runner)
        assert events[-1].type == "hearing_finished"
    reply, body = await post(REAL)

    assert reply.status == 503 and b"limit 3" in body
    assert real.running == 3
    release.set()


async def test_three_offline_hearings_leave_real_free(serve_real):
    release = asyncio.Event()
    s = settings()
    offline = held([*s.judge_models, *s.representative_models], release, times=3)
    real = serve_real(offline=offline)
    for _ in range(3):
        await start()
    reply, _ = await post(OFFLINE)

    _, events = await finished(real, REAL)

    assert reply.status == 503
    assert events[-1].type == "hearing_finished"
    release.set()


async def test_each_kind_after_a_restart(serve_real, store):  # noqa: F811
    real = serve_real(store=store)
    real_id, _ = await finished(real, REAL)
    offline_id, _ = await finished(app.state.runner)
    await wait_for_saves(real)
    await wait_for_saves(app.state.runner)

    seen = []
    for _ in range(2):  # from memory, then from the store after a "restart"
        for hearing_id, kind in ((real_id, "real"), (offline_id, "offline")):
            _, export = await get(f"/hearings/{hearing_id}/export.json")
            _, page = await get(f"/hearings/{hearing_id}")
            assert json.loads(export)["kind"] == kind
            assert (b"notice-offline" in page) is (kind == "offline")
            # Every card's model line, before any event: no model is ever named for an offline one.
            assert page.count(b">Ready-made text, no AI</p>") == 7 * (kind == "offline")
            assert page.count(b">Model: not chosen yet</p>") == 7 * (kind == "real")
            seen.append(export)
        serve_real(store=store)
    assert seen[:2] == seen[2:]


async def test_both_kinds_in_the_past_hearings(serve_real, store):  # noqa: F811
    real = serve_real(store=store)
    await finished(app.state.runner)
    for mode in ("multi", "single"):
        await finished(real, {"kind": "real", "mode": mode})
    await wait_for_saves(real)
    await wait_for_saves(app.state.runner)

    _, page = await get("/hearings")
    cells = re.findall(r'<td class="past-(kind|cost)" role="cell">(.*?)</td>', page.decode())

    kinds = {"Offline", "Real · Multi-model", "Real · Single-model"}
    assert {text for name, text in cells if name == "kind"} == kinds
    # The fake client's $0.00 is a total like any other in a real hearing's row.
    assert sorted(text for name, text in cells if name == "cost") == ["$0.00", "$0.00", "no cost"]


# --- Through the lifespan ----------------------------------------------------------------------


@pytest.fixture
def a_key(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", KEY)
    for name, models in REAL_LISTS.items():
        monkeypatch.setenv(name.upper(), json.dumps(models))
    monkeypatch.setenv("REQUIRE_DISTINCT_FAMILIES", "true")
    monkeypatch.setenv("CHECK_CATALOG", "true")


def test_an_offline_hearing_uses_no_real_setting_and_no_network(a_key):
    # conftest.py fails the test on any request: a catalog fetch or a model call would be one.
    with TestClient(app) as started:
        hearing_id = started.post("/hearings", json=OFFLINE).json()["id"]
        started.get(f"/hearings/{hearing_id}/events")  # read to the end
        export = started.get(f"/hearings/{hearing_id}/export.json").json()

    assert export["state"] == "finished" and export["kind"] == "offline"
    models = {a["model"] for s in export["result"]["speakers"] for a in s["attempts"]}
    assert len(models) == 7 and all(model.startswith("fake/") for model in models)


def test_the_lifespan_gives_the_check_the_key(a_key, monkeypatch, caplog):
    caplog.set_level(logging.DEBUG)
    asked = []

    async def fetch(key):
        asked.append(key.get_secret_value())
        return 7.31

    monkeypatch.setattr("verdikt.main.fetch_credit", fetch)

    with TestClient(app) as started:
        assert asked == []  # nothing is asked at startup
        replies = [started.get("/real-hearings") for _ in range(2)]

    assert [r.json() for r in replies] == [{"state": "open"}] * 2
    assert asked == [KEY]
    assert KEY not in caplog.text and "7.31" not in caplog.text


def test_a_key_alone_is_not_open(monkeypatch, caplog):
    monkeypatch.setenv("OPENROUTER_API_KEY", KEY)

    with TestClient(app) as started:
        state = started.get("/real-hearings").json()
        reply = started.post("/hearings", json=REAL)

    assert state == {"state": "not_open"}
    assert (reply.status_code, reply.json()) == (403, {"detail": {"reason": "not_open"}})
    assert "JUDGE_MODELS, REPRESENTATIVE_MODELS, SINGLE_MODELS" in caplog.text
    assert KEY not in caplog.text


async def test_two_runners_stop_in_the_time_of_one(a_key, monkeypatch):
    wait_s = 0.5
    monkeypatch.setitem(HearingRunner.__init__.__kwdefaults__, "shutdown_wait_s", wait_s)
    monkeypatch.setenv("CHECK_CATALOG", "false")
    clients = []

    def stubborn(kind, its_settings):
        clients.append(StubbornClient())
        return clients[-1]

    async def plenty(key):
        return 50.0

    monkeypatch.setattr("verdikt.main.get_client", stubborn)
    monkeypatch.setattr("verdikt.main.fetch_credit", plenty)

    async with lifespan(app):
        await start(REAL)
        await start(OFFLINE)
        runners = [app.state.real.runner, app.state.runner]
        tasks = [run.task for runner in runners for run in runner._runs.values()]
        await asyncio.sleep(0.01)
        began = time.monotonic()
    took = time.monotonic() - began

    assert len(tasks) == 2
    assert wait_s * 0.9 <= took < wait_s * 1.8  # one after the other would take twice wait_s
    for client in clients:
        client.let_go.set()
    await asyncio.wait(tasks, timeout=10)


# --- The key runs out during a hearing ---------------------------------------------------------


async def an_argument() -> str:
    """A valid argument's text, from the fake client."""
    pieces = FakeClient().stream(
        "fake/a", [], max_tokens=1, max_reasoning_tokens=1, output_format=ADVOCATE_FORMAT
    )
    return "".join([piece async for piece in pieces if isinstance(piece, str)])


async def test_a_spent_key_ends_the_hearing_and_keeps_what_was_written(serve_real, store, caplog):  # noqa: F811
    caplog.set_level(logging.DEBUG)
    argument = await an_argument()
    requests = []

    def arguments_done() -> int:
        runs = app.state.real.runner._runs.values()
        return sum(e.type == "argument_done" for run in runs for e in run.events)

    async def openrouter(request):
        """Two advocates answer, the third is refused for the key's limit, the fourth waits."""
        requests.append(request)
        number = len(requests)
        if number <= 2:
            text = {"choices": [{"delta": {"content": argument}}]}
            return httpx.Response(200, content=sse(text, {"usage": USAGE}))
        if number == 3:
            await wait_until(lambda: arguments_done() == 2)
            message = f"Key limit exceeded for {KEY}: $10.02 of $10.00 used"
            limit = {"limit_source": "openrouter_key_limit"}
            error = {"code": 403, "message": message, "metadata": limit}
            return httpx.Response(403, json={"error": error})
        await asyncio.Event().wait()

    client = OpenRouterClient(KEY, transport=httpx.MockTransport(openrouter), sleep=Sleeps())
    real = serve_real(5.0, client, store=store)

    hearing_id, events = await finished(real, REAL)
    await wait_for_saves(real)
    _, before = await get(f"/hearings/{hearing_id}/export.json")
    serve_real(0, store=store)  # the restart
    _, after = await get(f"/hearings/{hearing_id}/export.json")
    await client.aclose()

    assert len(requests) == 4  # no retry, no spare, no judge
    assert events[-1].type == "hearing_failed"
    assert events[-1].failure.reason is FailureReason.CREDIT
    assert not [e for e in events if e.type == "substitution"]
    assert after == before
    export = json.loads(after)
    assert (export["kind"], export["state"]) == ("real", "failed")
    done = [e for e in export["events"] if e["type"] == "argument_done"]
    assert len(done) == 2 and all(e["given"] and e["answer"] for e in done)
    given = [s for s in export["result"]["speakers"] if s["status"] == "given"]
    assert [s["raw_text"] for s in given] == [argument] * 2
    assert export["result"]["total_cost_usd"] == pytest.approx(2 * USAGE["cost"])
    for text in (after.decode(), caplog.text):
        assert KEY not in text and "10.02" not in text and "10.00" not in text
