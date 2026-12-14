"""Starting and following a hearing over HTTP (stream spec): the routes in main.py.

Fake client only; nothing here reaches the network. TestClient and httpx's ASGITransport read the
whole body before returning, so they cannot follow a stream that is still open. The Request
helper below calls the ASGI app directly instead and reads each message as it arrives, in the
test's own event loop, so the runner's hearings and the requests share one loop.

No test can hang: every wait runs inside HANG_GUARD_S, a Request always sends a disconnect when
it is left, and hearings are held with the fake client's Hold and released by the test, never
by a sleep.
"""

import asyncio
import json
import logging

import pytest
from fastapi.testclient import TestClient
from pydantic import TypeAdapter
from sqlalchemy import create_engine, text
from test_runner import (
    HANG_GUARD_S,
    CrashingClient,
    events_of,
    held,
    make_runner,
    settings,
    wait_for_saves,
    wait_until,
)
from test_storage import contradictory

from verdikt import main
from verdikt.case import CASE
from verdikt.config import HearingMode
from verdikt.labels import LABELS
from verdikt.lineup import ModelCatalog
from verdikt.llm import Fail, FailureKind, FakeClient
from verdikt.main import (
    BAD_LAST_EVENT_ID_MESSAGE,
    DEMO_ONLY_MESSAGE,
    KEEPALIVE_COMMENT,
    RETRY_AFTER_S,
    SETUP_FAILED_MESSAGE,
    app,
)
from verdikt.runner import KEEP_FINISHED_HEARINGS, RunnerEvent, RunState, UnknownHearing
from verdikt.storage import HearingStore, StorageState, engine_url, make_engine, open_store

EVENTS = TypeAdapter(RunnerEvent)
ADVOCATES = [rep.key for rep in CASE.representatives]
JUDGES = [judge.key for judge in CASE.judges]


# --- A request against the app, read as it arrives ---------------------------------------------


class Request:
    """One HTTP request to the ASGI app. Use as `async with Request(...) as reply:`.

    On entry it waits for the reply's status and headers. Leaving always sends a disconnect and
    waits for the app to finish the request, all within the hang guard.
    """

    def __init__(self, method: str, path: str, *, json_body=None, headers=None):
        # A query (the past hearings page's ?page=N, #85) goes in its own scope field.
        self.method = method
        self.path, _, self.query = path.partition("?")
        self.body = b"" if json_body is None else json.dumps(json_body).encode()
        self.request_headers = [(b"host", b"test")]
        if json_body is not None:
            self.request_headers.append((b"content-type", b"application/json"))
        for name, value in (headers or {}).items():
            self.request_headers.append((name.lower().encode(), value.encode()))
        self.messages: asyncio.Queue = asyncio.Queue()
        self.left = asyncio.Event()
        self.ended = False
        self._buffer = b""

    async def __aenter__(self) -> "Request":
        scope = {
            "type": "http",
            "asgi": {"version": "3.0"},  # spec 2.0: Starlette listens for the disconnect
            "http_version": "1.1",
            "method": self.method,
            "scheme": "http",
            "path": self.path,
            "raw_path": self.path.encode(),
            "query_string": self.query.encode(),
            "root_path": "",
            "headers": self.request_headers,
            "client": ("127.0.0.1", 50000),
            "server": ("test", 80),
        }
        body_sent = False

        async def receive():
            nonlocal body_sent
            if not body_sent:
                body_sent = True
                return {"type": "http.request", "body": self.body, "more_body": False}
            await self.left.wait()
            return {"type": "http.disconnect"}

        self.task = asyncio.create_task(app(scope, receive, self.messages.put))
        start = await self._message()
        self.status = start["status"]
        self.headers = {k.decode().lower(): v.decode() for k, v in start["headers"]}
        return self

    async def __aexit__(self, *exc_info) -> None:
        self.left.set()
        async with asyncio.timeout(HANG_GUARD_S):
            await self.task

    async def _message(self) -> dict:
        async with asyncio.timeout(HANG_GUARD_S):
            get = asyncio.ensure_future(self.messages.get())
            await asyncio.wait({get, self.task}, return_when=asyncio.FIRST_COMPLETED)
            if get.done():
                return get.result()
            get.cancel()
            self.task.result()  # the app failed: raise its error
            raise AssertionError("the app ended the request without sending a reply")

    async def chunk(self) -> bytes | None:
        """The next piece of the body, or None once the reply has ended."""
        if self.ended:
            return None
        message = await self._message()
        self.ended = not message.get("more_body", False)
        return message.get("body", b"")

    async def body_bytes(self) -> bytes:
        parts = []
        while (part := await self.chunk()) is not None:
            parts.append(part)
        return b"".join(parts)

    async def json(self):
        return json.loads(await self.body_bytes())

    async def next_block(self) -> str | None:
        """The next SSE block (an event or a comment), or None when the stream has ended."""
        while b"\n\n" not in self._buffer:
            part = await self.chunk()
            if part is None:
                return None
            self._buffer += part
        block, self._buffer = self._buffer.split(b"\n\n", 1)
        return block.decode()

    async def next_event(self) -> dict | None:
        """The next SSE event as {"id", "event", "data"}, skipping comments; None at the end."""
        while (block := await self.next_block()) is not None:
            if block.startswith(":"):
                continue
            fields = {}
            for line in block.split("\n"):
                name, _, value = line.partition(": ")
                fields[name] = value
            return fields
        return None

    async def events_until(self, condition) -> list[dict]:
        """Events up to and including the first one that meets the condition."""
        got = []
        while (event := await self.next_event()) is not None:
            got.append(event)
            if condition(event):
                return got
        raise AssertionError(f"the stream ended before the condition was met: {got}")

    async def all_events(self) -> list[dict]:
        got = []
        while (event := await self.next_event()) is not None:
            got.append(event)
        return got


def parsed(sse_events: list[dict]) -> list:
    return [EVENTS.validate_json(event["data"]) for event in sse_events]


def is_type(event_type: str, keys=None):
    def check(event: dict) -> bool:
        return event["event"] == event_type and (
            keys is None or json.loads(event["data"]).get("speaker_key") in keys
        )

    return check


async def read_until_count(reply: Request, check, count: int) -> list[dict]:
    """Events up to the one that makes `count` events meet `check`."""
    got: list[dict] = []
    while sum(map(check, got)) < count:
        got += await reply.events_until(check)
    return got


# --- The app with a test runner ----------------------------------------------------------------


@pytest.fixture
async def serve():
    """Put a fresh runner and settings on the app, and restore the old ones after the test.

    With a store, the runner saves to it and the routes read from it, and storage is "on"
    unless another state is given. Calling it again with the same store is a restart: a new,
    empty runner on the same database. With no store, storage is "off", as with no
    DATABASE_URL.
    """
    saved = dict(app.state._state)
    made = []

    def use(client=None, s=None, catalog=None, *, store=None, storage=None):
        s = s if s is not None else settings()
        runner = make_runner(client, s, catalog, saver=store)
        app.state.runner, app.state.settings = runner, s
        app.state.store = store
        if storage is None:
            storage = StorageState.ON if store is not None else StorageState.OFF
        app.state.storage = storage
        made.append(runner)
        return runner

    yield use
    for runner in made:
        await runner.aclose()
    app.state._state.clear()
    app.state._state.update(saved)


def held_judges(release: asyncio.Event):
    """A fake client whose judges wait for `release` (advocates answer at once)."""
    return held(settings().judge_models, release)


class ReaderSpy:
    """Wraps a hearing's reader to record whether it was closed."""

    def __init__(self, inner):
        self.inner = inner
        self.closed = False

    def __aiter__(self):
        return self

    async def __anext__(self):
        return await self.inner.__anext__()

    async def aclose(self):
        self.closed = True
        await self.inner.aclose()


def spy_on_readers(runner) -> list[ReaderSpy]:
    """Make the runner's follow hand out spies; returns the list they are added to."""
    spies: list[ReaderSpy] = []
    original = runner.follow

    def follow(hearing_id, *, start=0):
        spy = ReaderSpy(original(hearing_id, start=start))
        spies.append(spy)
        return spy

    runner.follow = follow
    return spies


async def start(mode: str = "multi") -> str:
    async with Request("POST", "/hearings", json_body={"mode": mode}) as reply:
        assert reply.status == 201, await reply.body_bytes()
        return (await reply.json())["id"]


async def finished(runner, mode: str = "multi") -> tuple[str, list]:
    """Start a hearing through the route, wait for its end, and return its id and events."""
    hearing_id = await start(mode)
    return hearing_id, await events_of(runner, hearing_id)


# --- The helper itself --------------------------------------------------------------------------


async def test_the_request_helper_reads_a_stream_and_always_disconnects(serve):
    runner = serve()
    hearing_id, events = await finished(runner)

    async with Request("GET", f"/hearings/{hearing_id}/events") as reply:
        first = await reply.next_event()
    # Leaving disconnected and waited for the request (within the hang guard).
    assert reply.left.is_set() and reply.task.done()
    assert first["event"] == "hearing_started"


# --- A hearing is started over HTTP with a mode only ------------------------------------------


async def test_a_multi_mode_start(serve):
    runner = serve()

    async with Request("POST", "/hearings", json_body={"mode": "multi"}) as reply:
        body = await reply.json()

    assert reply.status == 201
    assert set(body) == {"id", "url"}
    assert body["url"] == f"/hearings/{body['id']}"
    assert reply.headers["location"] == body["url"]
    events = await events_of(runner, body["id"])
    assert events[0].type == "hearing_started"
    assert events[0].mode is HearingMode.MULTI


async def test_a_single_mode_start(serve):
    s = settings()
    runner = serve(s=s)

    hearing_id, events = await finished(runner, "single")

    assert events[0].mode is HearingMode.SINGLE
    assert set(events[0].models.values()) == {s.single_models[0]}


@pytest.mark.parametrize(
    "body",
    [
        {},
        None,
        {"mode": "both"},
        {"mode": "single", "model": "fake/single-model-2"},
        {"mode": "multi", "seed": 1},
    ],
    ids=["empty object", "no body", "unknown mode", "a model", "a seed"],
)
async def test_a_bad_start_is_refused_and_starts_nothing(serve, body):
    runner = serve()

    async with Request("POST", "/hearings", json_body=body) as reply:
        await reply.body_bytes()

    assert reply.status == 422
    assert runner.running == 0
    assert runner._runs == {}


async def test_a_lineup_that_cannot_be_drawn(serve, caplog):
    caplog.set_level(logging.ERROR)

    async def lists_nothing() -> set[str]:
        return set()

    runner = serve(s=settings(check_catalog=True), catalog=ModelCatalog(fetch=lists_nothing))

    async with Request("POST", "/hearings", json_body={"mode": "multi"}) as reply:
        body = await reply.json()

    assert reply.status == 500
    assert body == {"detail": SETUP_FAILED_MESSAGE}
    assert "could not be set up" in caplog.text
    assert runner.running == 0 and runner._runs == {}


# --- A busy or closing app answers 503 with Retry-After ---------------------------------------


async def test_too_busy(serve):
    release = asyncio.Event()
    runner = serve(held_judges(release), settings(max_running_hearings=1))
    held_id = await start()

    async with Request("POST", "/hearings", json_body={"mode": "multi"}) as reply:
        body = await reply.json()

    assert reply.status == 503
    assert reply.headers["retry-after"] == str(RETRY_AFTER_S) == "30"
    assert "limit 1" in body["detail"]
    assert runner.status(held_id) is RunState.RUNNING
    release.set()
    assert (await events_of(runner, held_id))[-1].type == "hearing_finished"


async def test_shutting_down(serve):
    runner = serve()
    await runner.aclose()

    async with Request("POST", "/hearings", json_body={"mode": "multi"}) as reply:
        body = await reply.json()

    assert reply.status == 503
    assert reply.headers["retry-after"] == "30"
    assert "shutting down" in body["detail"]


# --- Starting a hearing needs demo mode ----------------------------------------------------------


def test_a_key_is_set(monkeypatch):
    # Any request would fail the test: conftest.py blocks the network.
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-not-a-real-key")

    with TestClient(app) as started:
        reply = started.post("/hearings", json={"mode": "multi"})
        runner = app.state.runner

        assert reply.status_code == 403
        assert reply.json() == {"detail": DEMO_ONLY_MESSAGE}
        assert runner.running == 0 and runner._runs == {}


def test_demo_mode_starts():
    with TestClient(app) as started:
        reply = started.post("/hearings", json={"mode": "multi"})

    assert reply.status_code == 201


# --- Events are sent as Server-Sent Events, unchanged ---------------------------------------------


async def test_a_finished_hearing_streams_every_event(serve):
    runner = serve()
    hearing_id, events = await finished(runner)

    async with Request("GET", f"/hearings/{hearing_id}/events") as reply:
        got = await reply.all_events()

    assert reply.status == 200
    assert [e["id"] for e in got] == [str(i) for i in range(len(events))]
    assert [e["event"] for e in got] == [e.type for e in events]
    assert [e["data"] for e in got] == [e.model_dump_json() for e in events]  # unchanged
    assert parsed(got) == events
    assert got[-1]["event"] == "hearing_finished"


async def test_the_headers_stop_proxy_buffering(serve):
    runner = serve()
    hearing_id, _ = await finished(runner)

    async with Request("GET", f"/hearings/{hearing_id}/events") as reply:
        await reply.all_events()

    assert reply.headers["content-type"].startswith("text/event-stream")
    assert reply.headers["cache-control"] == "no-cache"
    assert reply.headers["x-accel-buffering"] == "no"


async def test_events_arrive_while_the_hearing_runs(serve):
    release = asyncio.Event()
    runner = serve(held_judges(release))
    hearing_id = await start()

    async with Request("GET", f"/hearings/{hearing_id}/events") as reply:
        before = await read_until_count(reply, is_type("argument_done"), len(ADVOCATES))
        assert not release.is_set()
        release.set()
        after = await reply.all_events()

    assert before[0]["event"] == "hearing_started"
    assert after[-1]["event"] == "hearing_finished"
    assert parsed(before + after) == await events_of(runner, hearing_id)


async def test_a_crashed_hearing_ends_with_hearing_stopped(serve):
    runner = serve(CrashingClient())
    hearing_id = await start()
    await wait_until(lambda: runner.status(hearing_id) is RunState.CRASHED)

    async with Request("GET", f"/hearings/{hearing_id}/events") as reply:
        got = await reply.all_events()

    assert got[-1]["event"] == "hearing_stopped"
    assert json.loads(got[-1]["data"])["reason"] == "crashed"


# --- A stream resumes after the last event the client got --------------------------------------


async def test_resume_without_repeats_or_gaps(serve):
    release = asyncio.Event()
    runner = serve(held_judges(release))
    hearing_id = await start()

    async with Request("GET", f"/hearings/{hearing_id}/events") as reply:
        first_part = await reply.events_until(is_type("argument_done"))
    k = int(first_part[-1]["id"])
    release.set()
    events = await events_of(runner, hearing_id)

    path = f"/hearings/{hearing_id}/events"
    async with Request("GET", path, headers={"Last-Event-ID": str(k)}) as reply:
        second_part = await reply.all_events()

    assert second_part[0]["id"] == str(k + 1)
    ids = [int(e["id"]) for e in first_part + second_part]
    assert ids == list(range(len(events)))
    assert parsed(first_part + second_part) == events


@pytest.mark.parametrize(
    "value", ["abc", "-1", "1.5", "", "1" * 19, "9" * 5000], ids=lambda v: v[:8] or "empty"
)
async def test_a_bad_last_event_id_opens_no_reader(serve, value):
    runner = serve()
    hearing_id, _ = await finished(runner)
    spies = spy_on_readers(runner)

    path = f"/hearings/{hearing_id}/events"
    async with Request("GET", path, headers={"Last-Event-ID": value}) as reply:
        body = await reply.json()

    assert reply.status == 400
    assert body == {"detail": BAD_LAST_EVENT_ID_MESSAGE}
    assert spies == []  # checked before any reader was opened


async def test_a_too_long_last_event_id_is_400_before_404(serve):
    # B96: 5000 digits once reached int(), which refuses them, and gave 500 with a traceback.
    serve()

    path = f"/hearings/{'0' * 32}/events"  # no such hearing
    async with Request("GET", path, headers={"Last-Event-ID": "9" * 5000}) as reply:
        body = await reply.json()

    assert reply.status == 400
    assert body == {"detail": BAD_LAST_EVENT_ID_MESSAGE}


async def test_an_18_digit_last_event_id_is_accepted(serve):
    runner = serve()
    hearing_id, _ = await finished(runner)

    path = f"/hearings/{hearing_id}/events"
    async with Request("GET", path, headers={"Last-Event-ID": "9" * 18}) as reply:
        body = await reply.body_bytes()

    assert reply.status == 204  # read as a number: far past the hearing's last event
    assert body == b""


@pytest.mark.parametrize("past_the_end", [0, 6])
async def test_an_ended_hearing_read_to_the_end_gets_204(serve, past_the_end):
    runner = serve()
    hearing_id, events = await finished(runner)
    last_event_id = len(events) - 1 + past_the_end  # N - 1, then N + 5

    path = f"/hearings/{hearing_id}/events"
    async with Request("GET", path, headers={"Last-Event-ID": str(last_event_id)}) as reply:
        body = await reply.body_bytes()

    assert reply.status == 204
    assert body == b""
    assert "text/event-stream" not in reply.headers.get("content-type", "")


async def test_a_204_reply_closes_the_reader_it_opened(serve):
    runner = serve()
    hearing_id, events = await finished(runner)
    spies = spy_on_readers(runner)

    path = f"/hearings/{hearing_id}/events"
    async with Request("GET", path, headers={"Last-Event-ID": str(len(events) - 1)}) as reply:
        await reply.body_bytes()

    assert reply.status == 204
    assert len(spies) == 1 and spies[0].closed


async def test_an_ended_hearing_not_yet_read_to_the_end(serve):
    runner = serve()
    hearing_id, events = await finished(runner)
    n = len(events)

    path = f"/hearings/{hearing_id}/events"
    async with Request("GET", path, headers={"Last-Event-ID": str(n - 3)}) as reply:
        got = await reply.all_events()

    assert reply.status == 200
    assert [e["id"] for e in got] == [str(n - 2), str(n - 1)]
    assert parsed(got) == events[-2:]


async def test_a_running_hearing_read_up_to_date_stays_open(serve):
    release = asyncio.Event()
    runner = serve(held_judges(release))
    hearing_id = await start()

    # Up to date: every judge has started its held attempt; nothing more comes until release.
    async with Request("GET", f"/hearings/{hearing_id}/events") as reply:
        seen = await read_until_count(reply, is_type("attempt_started", JUDGES), len(JUDGES))
    k = int(seen[-1]["id"])

    path = f"/hearings/{hearing_id}/events"
    async with Request("GET", path, headers={"Last-Event-ID": str(k)}) as reply:
        assert reply.status == 200  # not 204: the hearing is still running
        assert runner.status(hearing_id) is RunState.RUNNING
        release.set()
        rest = await reply.all_events()

    assert rest[0]["id"] == str(k + 1)
    assert rest[-1]["event"] == "hearing_finished"


# --- An unknown or forgotten hearing is not found -----------------------------------------------


async def assert_not_found(hearing_id: str) -> None:
    async with Request("GET", f"/hearings/{hearing_id}/events") as reply:
        body = await reply.body_bytes()

    assert reply.status == 404
    assert reply.headers["content-type"] == "application/json"
    assert "detail" in json.loads(body)
    assert b"data:" not in body


async def test_an_id_that_was_never_started(serve):
    serve()

    await assert_not_found("0" * 32)


async def test_a_dropped_hearing(serve):
    runner = serve()
    first_id, _ = await finished(runner)
    for _ in range(KEEP_FINISHED_HEARINGS):
        await finished(runner)

    await assert_not_found(first_id)


# --- A quiet stream sends keep-alive comments ---------------------------------------------------


async def test_a_held_hearing_gets_a_keep_alive(serve, monkeypatch):
    monkeypatch.setattr("verdikt.main.KEEPALIVE_S", 0.05)
    release = asyncio.Event()
    runner = serve(held_judges(release))
    hearing_id = await start()

    async with Request("GET", f"/hearings/{hearing_id}/events") as reply:
        got = []
        while (block := await reply.next_block()) != KEEPALIVE_COMMENT.decode().strip("\n"):
            got.append(block)  # events before the quiet spell
        assert not release.is_set()  # the comment came while the hearing was held
        release.set()
        rest = await reply.all_events()

    events = [b for b in got if not b.startswith(":")]
    assert len(events) + len(rest) == len(await events_of(runner, hearing_id))  # no extra event


def test_the_keep_alive_interval_is_15_s():
    assert main.KEEPALIVE_S == 15.0


# --- A client leaving closes its reader and leaves nothing running -----------------------------


async def test_disconnect_mid_hearing(serve):
    release = asyncio.Event()
    runner = serve(held_judges(release))
    hearing_id = await start()
    spies = spy_on_readers(runner)
    tasks_before = len(asyncio.all_tasks())

    async with Request("GET", f"/hearings/{hearing_id}/events") as reply:
        await reply.events_until(lambda event: event["id"] == "2")
    # Left: the helper sent a disconnect and the request has ended.

    assert len(spies) == 1
    await wait_until(lambda: spies[0].closed)  # closed by the reader task
    await wait_until(lambda: len(asyncio.all_tasks()) == tasks_before)
    assert runner.status(hearing_id) is RunState.RUNNING  # the hearing did not stop
    release.set()
    events = await events_of(runner, hearing_id)
    assert events[-1].type == "hearing_finished"

    async with Request("GET", f"/hearings/{hearing_id}/events") as reply:
        assert parsed(await reply.all_events()) == events


async def test_many_early_disconnects_log_no_error(serve, caplog):
    # The reproduction that dropped fastapi.sse (design D6): a client that leaves while events
    # are still queued. A finished hearing hands over all its events at once, so each request
    # leaves with most of them still waiting to be sent.
    caplog.set_level(logging.DEBUG)
    runner = serve()
    hearing_id, events = await finished(runner)
    spies = spy_on_readers(runner)
    tasks_before = len(asyncio.all_tasks())

    for _ in range(20):
        async with Request("GET", f"/hearings/{hearing_id}/events") as reply:
            assert (await reply.next_event())["id"] == "0"
        # Leaving waited for the request: an error in the app would have been raised here.

    await wait_until(lambda: all(spy.closed for spy in spies))
    await wait_until(lambda: len(asyncio.all_tasks()) == tasks_before)
    assert len(spies) == 20
    assert [r for r in caplog.records if r.levelno >= logging.ERROR] == []
    assert "Traceback" not in caplog.text
    assert len(events) > 20  # most events were still queued when each client left


def test_the_api_description_still_builds():
    # A custom response class broke /openapi.json (and so /docs) once; this keeps it working.
    with TestClient(app) as started:
        reply = started.get("/openapi.json")

    assert reply.status_code == 200
    events = reply.json()["paths"]["/hearings/{hearing_id}/events"]["get"]
    assert "text/event-stream" in events["responses"]["200"]["content"]
    assert "/hearings" in reply.json()["paths"]


def test_the_api_docs_page_answers():
    # B99: /docs is built from /openapi.json, so it broke with it.
    with TestClient(app) as started:
        reply = started.get("/docs")

    assert reply.status_code == 200
    assert reply.headers["content-type"].startswith("text/html")


# --- Reopening a saved hearing (reopen-hearings, #84) -------------------------------------------
# A restart is serve() again with the same store: a new runner with an empty memory, on the
# same SQLite file. test_a_real_restart_reopens_a_saved_hearing does it through the lifespan.


@pytest.fixture
async def store(tmp_path):
    opened, state = await open_store(settings(database_url=f"sqlite:///{tmp_path}/v.db"))
    assert state is StorageState.ON
    yield opened
    opened.close()


async def stream_bytes(hearing_id: str, last_event_id: str | None = None) -> tuple[int, bytes]:
    headers = {} if last_event_id is None else {"Last-Event-ID": last_event_id}
    async with Request("GET", f"/hearings/{hearing_id}/events", headers=headers) as reply:
        return reply.status, await reply.body_bytes()


def sse_events(body: bytes) -> list[dict]:
    """The events of a whole SSE body, as {"id", "event", "data"}."""
    found = []
    for block in body.decode().split("\n\n"):
        if block and not block.startswith(":"):
            found.append(dict(line.partition(": ")[::2] for line in block.split("\n")))
    return found


async def saved_then_restarted(serve, store, client=None) -> tuple[str, bytes]:
    """A hearing run to its end and saved; its stream before the restart; then a restart."""
    runner = serve(client, store=store)
    hearing_id, _ = await finished(runner)
    await wait_for_saves(runner)
    status, body = await stream_bytes(hearing_id)
    assert status == 200
    serve(store=store)
    return hearing_id, body


def edit_rows(store_url: str, sql: str, **params) -> None:
    engine = create_engine(store_url)
    with engine.begin() as connection:
        connection.execute(text(sql), params)
    engine.dispose()


@pytest.fixture
def store_url(tmp_path) -> str:
    return f"sqlite:///{tmp_path}/v.db"  # the store fixture's file


async def test_a_saved_hearing_streams_every_event_after_a_restart(serve, store):
    hearing_id, before = await saved_then_restarted(serve, store)

    status, after = await stream_bytes(hearing_id)

    assert status == 200
    assert after == before
    assert sse_events(after)[-1]["event"] == "hearing_finished"


async def test_every_end_state_reopens(serve, store):
    s = settings()
    auth = FakeClient({m: [Fail(FailureKind.AUTH, status=401)] for m in s.representative_models})
    failed_runner = serve(auth, store=store)
    failed_id, failed_events = await finished(failed_runner)
    crashed_runner = serve(CrashingClient(), store=store)
    crashed_id, crashed_events = await finished(crashed_runner)
    release = asyncio.Event()
    stopped_runner = serve(held_judges(release), store=store)
    stopped_id = await start()
    await asyncio.sleep(0.01)
    await stopped_runner.aclose()  # stopped at shutdown, and saved before aclose returns
    stopped_events = await events_of(stopped_runner, stopped_id)
    for runner in (failed_runner, crashed_runner):
        await wait_for_saves(runner)

    serve(store=store)  # the restart
    for hearing_id, expected in (
        (failed_id, failed_events),
        (crashed_id, crashed_events),
        (stopped_id, stopped_events),
    ):
        status, body = await stream_bytes(hearing_id)
        assert status == 200
        assert parsed(sse_events(body)) == expected
    assert parsed(sse_events((await stream_bytes(failed_id))[1]))[-1].type == "hearing_failed"
    crashed_last = parsed(sse_events((await stream_bytes(crashed_id))[1]))[-1]
    stopped_last = parsed(sse_events((await stream_bytes(stopped_id))[1]))[-1]
    assert (crashed_last.type, crashed_last.reason) == ("hearing_stopped", "crashed")
    assert (stopped_last.type, stopped_last.reason) == ("hearing_stopped", "shutdown")


def spy_on_store_reads(monkeypatch) -> list[str]:
    reads: list[str] = []
    original = HearingStore.find

    def find(self, hearing_id):
        reads.append(hearing_id)
        return original(self, hearing_id)

    monkeypatch.setattr(HearingStore, "find", find)
    return reads


async def test_memory_comes_first(serve, store, monkeypatch):
    runner = serve(store=store)
    hearing_id, events = await finished(runner)
    await wait_for_saves(runner)
    reads = spy_on_store_reads(monkeypatch)

    status, body = await stream_bytes(hearing_id)

    assert status == 200
    assert parsed(sse_events(body)) == events
    assert reads == []


async def test_resume_and_204_on_a_saved_hearing(serve, store):
    hearing_id, before = await saved_then_restarted(serve, store)
    n = len(sse_events(before))

    status, body = await stream_bytes(hearing_id, str(n - 3))
    assert status == 200
    got = sse_events(body)
    assert [e["id"] for e in got] == [str(n - 2), str(n - 1)]
    assert got == sse_events(before)[-2:]
    for past_the_end in (n - 1, n + 5):
        status, body = await stream_bytes(hearing_id, str(past_the_end))
        assert (status, body) == (204, b"")


async def test_a_bad_last_event_id_never_reaches_the_store(serve, store, monkeypatch):
    serve(store=store)
    reads = spy_on_store_reads(monkeypatch)

    status, _ = await stream_bytes("0" * 32, "abc")

    assert status == 400
    assert reads == []


async def test_a_dropped_hearing_that_was_saved_streams_from_the_store(serve, store):
    runner = serve(store=store)
    first_id, first_events = await finished(runner)
    for _ in range(KEEP_FINISHED_HEARINGS):
        await finished(runner)
    await wait_for_saves(runner)

    status, body = await stream_bytes(first_id)

    assert status == 200
    assert parsed(sse_events(body)) == first_events


async def not_found_detail() -> str:
    async with Request("GET", f"/hearings/{'0' * 32}/events") as reply:
        assert reply.status == 404
        assert reply.headers["content-type"] == "application/json"
        return (await reply.json())["detail"]


async def test_the_404_message_follows_the_storage_state(serve, store):
    serve()  # storage off
    off = await not_found_detail()
    serve(storage=StorageState.ERROR)  # the database could not be opened: no store
    error = await not_found_detail()
    serve(store=store)  # storage on
    on = await not_found_detail()

    assert off == error == LABELS.not_found_body
    assert on == LABELS.not_found_body_saved
    assert "memory" not in on


async def error_reply(hearing_id: str) -> tuple[Request, dict, bytes]:
    async with Request("GET", f"/hearings/{hearing_id}/events") as reply:
        body = await reply.body_bytes()
    return reply, json.loads(body), body


def storage_errors(caplog) -> list[logging.LogRecord]:
    return [r for r in caplog.records if r.name.startswith("verdikt.storage") and r.levelno >= 40]


async def test_a_row_that_fails_validation_gets_500(serve, store, store_url, caplog):
    hearing_id, _ = await saved_then_restarted(serve, store)
    row = store.load(hearing_id)
    broken = contradictory(row.result.model_dump_json())
    edit_rows(store_url, "UPDATE hearings SET result = :r", r=broken)

    reply, body, raw = await error_reply(hearing_id)

    assert reply.status == 500
    assert reply.headers["content-type"] == "application/json"
    assert body == {"detail": LABELS.reopen_unreadable_body}
    assert b"data:" not in raw
    [record] = storage_errors(caplog)
    assert hearing_id in record.getMessage()
    async with Request("GET", "/healthz") as health:
        assert health.status == 200


async def test_a_row_from_an_unknown_storage_version_gets_500(serve, store, store_url):
    hearing_id, _ = await saved_then_restarted(serve, store)
    edit_rows(store_url, "UPDATE hearings SET storage_version = 2")

    reply, body, _ = await error_reply(hearing_id)

    assert reply.status == 500
    assert body == {"detail": LABELS.reopen_unreadable_body}


async def test_a_database_that_fails_while_loading_gets_503(serve, store, store_url):
    serve(store=store)
    edit_rows(store_url, "DROP TABLE hearings")

    reply, body, _ = await error_reply("0" * 32)

    assert reply.status == 503
    assert reply.headers["retry-after"] == str(RETRY_AFTER_S) == "30"
    assert body == {"detail": LABELS.reopen_unavailable_body}


async def test_a_load_errors_log_never_holds_the_password(serve, store_url, monkeypatch, caplog):
    password = "fake-" + "pw" * 4 + "-7Q"
    raw = "postgresql://verdikt:" + password + "@db.example:5432/verdikt"
    store = HearingStore(make_engine(engine_url(store_url)), raw)

    def fail(self, hearing_id):
        raise RuntimeError(f"could not reach {raw} (password {password})")

    monkeypatch.setattr(HearingStore, "load", fail)
    serve(store=store)

    reply, _, _ = await error_reply("0" * 32)

    assert reply.status == 503
    assert storage_errors(caplog)
    assert password not in caplog.text
    store.close()


def test_a_real_restart_reopens_a_saved_hearing(tmp_path, monkeypatch):
    # Through the lifespan: two apps, one after the other, on the same SQLite file.
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path}/v.db")
    with TestClient(app) as first:
        hearing_id = first.post("/hearings", json={"mode": "multi"}).json()["id"]
        before = first.get(f"/hearings/{hearing_id}/events")  # read to the end
        page_before = first.get(f"/hearings/{hearing_id}")
    # Leaving stopped the app: the runner waited for the save.

    with TestClient(app) as second:
        assert second.get("/healthz").json() == {"status": "ok", "storage": "on"}
        with pytest.raises(UnknownHearing):
            app.state.runner.status(hearing_id)  # not in the new app's memory
        after = second.get(f"/hearings/{hearing_id}/events")
        page_after = second.get(f"/hearings/{hearing_id}")

    assert after.status_code == 200
    assert after.content == before.content
    assert sse_events(after.content)[-1]["event"] == "hearing_finished"
    assert page_after.status_code == 200
    assert page_after.text == page_before.text


# --- B143: an id that can't be a hearing's never reaches the runner or the store -----------------


class RecordingStore:
    """A store that only records the ids it is asked for (and saves nothing)."""

    def __init__(self):
        self.finds: list[str] = []

    def find(self, hearing_id):
        self.finds.append(hearing_id)
        return None

    def save(self, ended) -> None:
        pass


# Percent-encoded as a browser sends them: a NUL byte, too long, upper case, not hex, too short.
JUNK_IDS = ["%00", "a%00b", "a" * 33, "A" * 32, "g" * 32, "does-not-exist", "0" * 31]


@pytest.mark.parametrize("junk", JUNK_IDS)
async def test_a_junk_id_is_404_without_asking_the_runner_or_the_store(serve, junk, monkeypatch):
    recording = RecordingStore()
    runner = serve(store=recording)
    asked = []
    monkeypatch.setattr(runner, "status", lambda i: asked.append(i))
    monkeypatch.setattr(runner, "follow", lambda i, start=0: asked.append(i))
    client = TestClient(app)  # no "with": the lifespan does not run, so serve's state stays

    page = client.get(f"/hearings/{junk}")
    events = client.get(f"/hearings/{junk}/events")
    export = client.get(f"/hearings/{junk}/export.json")

    assert page.status_code == 404 and page.headers["content-type"].startswith("text/html")
    assert LABELS.not_found_body_saved in page.text
    for reply in (events, export):
        assert reply.status_code == 404
        assert reply.headers["content-type"] == "application/json"
        assert reply.json() == {"detail": LABELS.not_found_body_saved}
    assert recording.finds == []
    assert asked == []


async def test_a_junk_id_keeps_the_last_event_id_400_first(serve):
    recording = RecordingStore()
    serve(store=recording)

    status, _ = await stream_bytes("does-not-exist", "abc")

    assert status == 400
    assert recording.finds == []


async def test_a_well_formed_unknown_id_still_asks_the_store(serve):
    recording = RecordingStore()
    serve(store=recording)

    status, _ = await stream_bytes("0" * 32)

    assert status == 404
    assert recording.finds == ["0" * 32]
