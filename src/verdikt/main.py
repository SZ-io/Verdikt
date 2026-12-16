"""FastAPI app and routes.

The home page shows the charge sheet and the start form (#76), whose script POSTs to /hearings.
Above them is a card to GET /characters (#93), the seven speakers drawn on the server, with no
script; neither page asks the store.
Besides the home page, a hearing has its own page, and two routes start a hearing and follow it
live (step 10):

- GET /hearings/{id} is the hearing's page (#68), drawn from verdikt.page's data. An unknown id
  gets an HTML not-found page from inside that route; every other 404 stays JSON.

The page and the event stream find a hearing in memory first and then, when storage is on, in
the store (verdikt.reopen, #84): a saved hearing reopens as an ended one. The not-found text
follows the storage state (B135). A saved hearing that can't be read gets 500, and a database
that can't be read gets 503 with Retry-After: HTML on the page, JSON on the stream.

- POST /hearings with {"kind": "real", "mode": "multi" | "single"} or {"kind": "offline"} starts
  one and replies 201 with its id and the URL of its page. An offline hearing can always be
  started. A real one that isn't possible gets 403 with {"reason": ...} (verdikt.real).
- GET /real-hearings tells the home page whether a real hearing can start: {"state": ...}, never
  an amount.
- GET /hearings/{id}/events sends its events as Server-Sent Events: each event's id is its
  index, its event name its type, and its data the event's JSON exactly as the runner holds it.
  A Last-Event-ID header picks up after the last event a browser got.

Every status code of the stream (400, 404, 500, 503, 204) is decided in open_stream, before the
stream's 200 is sent. The engine does not change for this.

GET /hearings is the past hearings page (#85): saved hearings, 20 a page, newest first, drawn
from the store's summary columns only. Its `page` value is checked before the store is asked,
and any value that isn't a page this list has gets 200 with a plain message. With storage off or
error the page says so (200) without asking the store; a database that can't be read gets 503
with Retry-After, as reopening does. It does not clash with POST /hearings (another method) or
with /hearings/{id} (another path).

GET /hearings/{id}/export.json gives an ended hearing, in memory or saved, as a JSON download
(verdikt.reopen.HearingExport): 409 while it runs, and 404, 500 or 503 as the stream gives them.

GET /favicon.ico and the two /apple-touch-icon addresses give the site icon (#103): browsers ask
for them by themselves. The pages link the files under /static/icons.

GET /healthz answers 200 with the storage state: "on" (ended hearings are saved), "off" (no
DATABASE_URL) or "error" (the database could not be opened at startup; nothing is saved).

The stream is our own small Server-Sent Events response, not FastAPI's fastapi.sse: in FastAPI
0.148 a client that left while events were still queued made fastapi.sse log "Exception in ASGI
application" (a BrokenResourceError) every time (design D6 of the hearing-stream change).
"""

import asyncio
import logging
import re
from collections.abc import AsyncIterator
from contextlib import aclosing, asynccontextmanager
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Body, Depends, FastAPI, Header, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, ConfigDict

from verdikt.case import CASE
from verdikt.config import HearingKind, HearingMode, Settings, offline_settings
from verdikt.labels import LABELS
from verdikt.lineup import LineupError, ModelCatalog
from verdikt.llm import CreditCheck, fetch_credit, get_client
from verdikt.page import (
    AVATARS_DIR,
    PAGE_SIZE,
    NoCacheStaticFiles,
    PastKind,
    build_characters_data,
    build_message_data,
    build_not_found_data,
    build_page_data,
    build_past_data,
    build_speakers,
    build_start_data,
    not_found_text,
    parse_page,
)
from verdikt.real import RealHearingRefused, RealHearings, RealState
from verdikt.reopen import FoundHearing, HearingNotFound, find_hearing
from verdikt.runner import (
    HearingRunner,
    RunnerBusy,
    RunnerClosed,
    RunnerEvent,
)
from verdikt.storage import StorageState, StorageUnavailable, UnreadableHearing, open_store

log = logging.getLogger(__name__)

PACKAGE_DIR = Path(__file__).parent

# How long a refused start is told to wait (the Retry-After header). An offline hearing takes about
# 14 s on the live site (DEMO_PACE_S=0.1 in the image); a real one takes minutes. Revisit at
# step 13, with real models.
RETRY_AFTER_S = 30

SETUP_FAILED_MESSAGE = "The hearing could not be set up: the model settings need fixing."
EXPORT_RUNNING_MESSAGE = "The hearing is still running. It can be exported once it has ended."
# A comment line sent after this many seconds without an event, so a proxy or browser does not
# drop a quiet stream (a judge can think for minutes). Tests make it short.
KEEPALIVE_S = 15.0
KEEPALIVE_COMMENT = b": ping\n\n"
# no-cache: never store the stream. X-Accel-Buffering: tell a proxy (nginx) not to hold events.
SSE_HEADERS = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}

BAD_LAST_EVENT_ID_MESSAGE = "Last-Event-ID must be a whole number of 0 or more, at most 18 digits."
# ASCII digits only, at most 18 of them: far more events than a hearing has, and short enough
# for int(), which refuses strings of more than 4300 digits with a ValueError (B96).
_WHOLE_NUMBER = re.compile(r"[0-9]{1,18}")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Create the shared resources once when the app starts, and close them when it stops.

    Settings are read here, never when the module is imported. Each kind of hearing has its own
    runner, client and settings: offline always, real only when a key is set (B11, B46). The
    store is opened here too (none when storage is off or the database can't be opened); both
    runners hand it every hearing that ends, and the routes read saved hearings from it (#84).
    """
    settings = Settings()
    store, storage = await open_store(settings)
    clients = []

    def make_runner(kind: HearingKind, its_settings: Settings) -> HearingRunner:
        client = get_client(kind, its_settings)
        clients.append(client)
        return HearingRunner(client, its_settings, ModelCatalog(), kind=kind, saver=store)

    offline = make_runner(HearingKind.OFFLINE, offline_settings(settings))
    runners = [offline]
    if settings.has_key:
        real_runner = make_runner(HearingKind.REAL, settings)
        runners.append(real_runner)
        credit = CreditCheck(partial(fetch_credit, settings.openrouter_api_key))
        real = RealHearings(settings, real_runner, credit)
    else:
        real = RealHearings(settings)
    app.state.settings = settings
    app.state.runner = offline
    app.state.real = real
    app.state.store = store
    app.state.storage = storage
    try:
        yield
    finally:
        # The runners first, together so that two take no longer than one: they stop running
        # hearings, so no stream is cut mid-record, and wait for their saves. Then the store,
        # then the clients.
        await asyncio.gather(*(runner.aclose() for runner in runners))
        if store is not None:
            await asyncio.to_thread(store.close)
        for client in clients:
            await client.aclose()


app = FastAPI(title="Verdikt", lifespan=lifespan)
# Every static reply says Cache-Control: no-cache, so a deploy shows at once (B125).
static_files = NoCacheStaticFiles(directory=PACKAGE_DIR / "static")
app.mount("/static", static_files, name="static")
templates = Jinja2Templates(directory=PACKAGE_DIR / "templates")

# Browsers ask for these addresses by themselves, whatever the page links (#103).
ROOT_ICONS = {
    "/favicon.ico": "icons/favicon.ico",
    "/apple-touch-icon.png": "icons/apple-touch-icon.png",
    "/apple-touch-icon-precomposed.png": "icons/apple-touch-icon.png",
}


@app.get("/favicon.ico", include_in_schema=False)
@app.get("/apple-touch-icon.png", include_in_schema=False)
@app.get("/apple-touch-icon-precomposed.png", include_in_schema=False)
async def root_icon(request: Request) -> Response:
    """The site icon at the root addresses, served by the same object as /static, so it gets the
    same ETag, 304 and Cache-Control: no-cache."""
    return await static_files.get_response(ROOT_ICONS[request.url.path], request.scope)


@app.get("/", response_class=HTMLResponse)
def index(request: Request) -> HTMLResponse:
    """The home page: the Characters card with its portraits (#93), the charge sheet, then the
    start form (#76), drawn from the start data. The portraits come from the shared speaker
    list, in the template only: the start data's JSON does not carry them."""
    data = build_start_data(request.app.state.settings)
    context = {
        "case": CASE,
        "labels": LABELS,
        "data": data,
        "speakers": build_speakers(CASE, LABELS, AVATARS_DIR),
        "seats": [seat.value for seat in CASE.seats],
    }
    return templates.TemplateResponse(request, "index.html", context)


@app.get("/characters", response_class=HTMLResponse)
def characters(request: Request) -> HTMLResponse:
    """The Characters page (#93): the seven speakers in three groups, drawn on the server from
    the case. It has no script and never asks the store or the runner."""
    data = build_characters_data(case=CASE, labels=LABELS, avatars_dir=AVATARS_DIR)
    context = {"labels": LABELS, "data": data}
    return templates.TemplateResponse(request, "characters.html", context)


@app.get("/healthz")
def healthz(request: Request) -> dict[str, str]:
    """Liveness check, with the storage state decided at startup (on, off or error). CI calls
    it after starting the container and needs only the 200; the image has no HEALTHCHECK."""
    return {"status": "ok", "storage": request.app.state.storage}


# --- Starting a hearing ------------------------------------------------------------------------


class StartReal(BaseModel):
    """What a visitor sends for a real hearing: the mode only. Any other field (a model, a seed)
    is refused."""

    model_config = ConfigDict(extra="forbid")

    kind: Literal[HearingKind.REAL]
    mode: HearingMode  # required: no fallback to HEARING_MODE


class StartOffline(BaseModel):
    """What a visitor sends for an offline hearing: nothing to choose, so not even a mode."""

    model_config = ConfigDict(extra="forbid")

    kind: Literal[HearingKind.OFFLINE]


class StartReply(BaseModel):
    id: str
    url: str  # the hearing's page


@app.post("/hearings", status_code=201)
async def start_hearing(
    body: Annotated[StartReal | StartOffline, Body(discriminator="kind")],
    request: Request,
    response: Response,
) -> StartReply:
    state = request.app.state
    try:
        if body.kind is HearingKind.REAL:
            hearing_id = await state.real.start(body.mode)
        else:  # always multi-model, so all seven made-up voices differ
            hearing_id = await state.runner.start(mode=HearingMode.MULTI)
    except RealHearingRefused as exc:
        raise HTTPException(403, {"reason": exc.state.value}) from None
    except (RunnerBusy, RunnerClosed) as exc:
        headers = {"Retry-After": str(RETRY_AFTER_S)}
        raise HTTPException(503, str(exc), headers=headers) from None
    except (LineupError, ValueError):  # the settings are wrong, not the request
        log.exception("A hearing could not be set up")
        raise HTTPException(500, SETUP_FAILED_MESSAGE) from None
    url = f"/hearings/{hearing_id}"
    response.headers["Location"] = url
    return StartReply(id=hearing_id, url=url)


class RealHearingsReply(BaseModel):
    state: RealState


@app.get("/real-hearings")
async def real_hearings(request: Request, response: Response) -> RealHearingsReply:
    """Whether a real hearing can start, for the home page's script. The state and nothing else:
    no amount leaves the server. It never asks the database."""
    response.headers["Cache-Control"] = "no-store"
    return RealHearingsReply(state=await request.app.state.real.state())


# --- The past hearings page (#85) ----------------------------------------------------------------


@app.get("/hearings", response_class=HTMLResponse)
async def past_hearings(request: Request, page: str | None = None) -> HTMLResponse:
    """The saved hearings, newest first, a page at a time (design D1-D4 of past-hearings).

    `page` is read as plain text, so FastAPI never answers it with a JSON 422: parse_page
    decides, before the store is asked. Storage off or error gets one shared message, and the
    store is not asked. A database that fails while listing gets the 503 page of #84.
    """
    state = request.app.state
    number = parse_page(page)
    if state.storage is not StorageState.ON or state.store is None:
        data = build_past_data(PastKind.UNAVAILABLE)
    elif number is None:
        data = build_past_data(PastKind.OUT_OF_RANGE)
    else:
        try:
            # One row more than a page: if it is there, an older page exists.
            rows = await asyncio.to_thread(
                state.store.summaries, limit=PAGE_SIZE + 1, offset=(number - 1) * PAGE_SIZE
            )
        except StorageUnavailable:
            message = build_message_data(
                LABELS.reopen_unavailable_title, LABELS.reopen_unavailable_body
            )
            return _message_page(request, message, 503, {"Retry-After": str(RETRY_AFTER_S)})
        if rows:
            data = build_past_data(
                PastKind.LIST,
                rows=rows[:PAGE_SIZE],
                page=number,
                has_older=len(rows) > PAGE_SIZE,
            )
        else:
            data = build_past_data(PastKind.EMPTY if number == 1 else PastKind.OUT_OF_RANGE)
    context = {"labels": LABELS, "data": data}
    return templates.TemplateResponse(request, "hearings.html", context)


# --- A hearing's page --------------------------------------------------------------------------


def _storage_on(request: Request) -> bool:
    """Whether ended hearings are saved in this run (decided at startup): it picks the
    not-found text. Storage "error" counts as off: nothing is saved or read in this run."""
    return request.app.state.storage is StorageState.ON


async def _find(request: Request, hearing_id: str) -> FoundHearing:
    """The hearing, from memory first, then from the store (none when storage is not on)."""
    state = request.app.state
    runners = [r for r in (state.runner, state.real.runner) if r is not None]
    return await find_hearing(runners, state.store, hearing_id)


async def find_for_api(request: Request, hearing_id: str) -> FoundHearing:
    """The hearing, or the API's JSON error: 404 (not found), 500 (saved, but can't be read) or
    503 with Retry-After (saved hearings can't be reached). The words are the pages' own."""
    try:
        return await _find(request, hearing_id)
    except HearingNotFound:
        raise HTTPException(404, not_found_text(saved=_storage_on(request))) from None
    except UnreadableHearing:
        raise HTTPException(500, LABELS.reopen_unreadable_body) from None
    except StorageUnavailable:
        headers = {"Retry-After": str(RETRY_AFTER_S)}
        raise HTTPException(503, LABELS.reopen_unavailable_body, headers=headers) from None


def _message_page(
    request: Request, data: dict, status_code: int, headers: dict | None = None
) -> HTMLResponse:
    context = {"labels": LABELS, "data": data}
    return templates.TemplateResponse(
        request, "message.html", context, status_code=status_code, headers=headers
    )


@app.get("/hearings/{hearing_id}", response_class=HTMLResponse)
async def hearing_page(hearing_id: str, request: Request) -> HTMLResponse:
    """The hearing's page: the cast from case.py, every card waiting; the page's scripts fill it
    from the event stream. The same page for a hearing in memory and a saved one.

    An unknown id gets the HTML not-found page, and a saved hearing that can't be reopened gets
    an HTML error page (500, or 503 with Retry-After). They are answered here rather than by an
    app-wide handler, so the API's JSON errors stay as they are."""
    try:
        found = await _find(request, hearing_id)
    except HearingNotFound:
        return _message_page(request, build_not_found_data(saved=_storage_on(request)), 404)
    except UnreadableHearing:
        data = build_message_data(LABELS.reopen_unreadable_title, LABELS.reopen_unreadable_body)
        return _message_page(request, data, 500)
    except StorageUnavailable:
        data = build_message_data(LABELS.reopen_unavailable_title, LABELS.reopen_unavailable_body)
        return _message_page(request, data, 503, {"Retry-After": str(RETRY_AFTER_S)})
    data = build_page_data(hearing_id, found.kind)
    context = {"case": CASE, "labels": LABELS, "data": data}
    return templates.TemplateResponse(request, "hearing.html", context)


# --- Following a hearing -----------------------------------------------------------------------


@dataclass
class _Stream:
    events: AsyncIterator[RunnerEvent]  # the hearing's reader, from index `start`
    start: int
    first: RunnerEvent | None = None  # an event already read while checking for 204


async def open_stream(
    hearing_id: str,
    request: Request,
    last_event_id: Annotated[str | None, Header()] = None,
) -> _Stream:
    """Decide the reply before any stream starts: 400, then 404, 500 or 503, then 204; else a
    reader.

    The header is checked before the hearing is looked up, in memory or in the store. Once a
    reader is open, any early exit (the 204, or an error) closes it; after this returns, the
    event stream owns it and closes it.
    """
    start = 0
    if last_event_id is not None:
        if not _WHOLE_NUMBER.fullmatch(last_event_id):
            raise HTTPException(400, BAD_LAST_EVENT_ID_MESSAGE)
        start = int(last_event_id) + 1

    found = await find_for_api(request, hearing_id)
    # No await between the lookup and here, so a hearing found in memory is still there.
    events = found.follow(start)

    try:
        first = None
        # An ended hearing's reader never waits: it gives what is left and stops. Nothing left
        # means the browser already has every event, and 204 tells it to stop reconnecting.
        # A saved hearing is always ended.
        if not found.running:
            first = await anext(events, None)
            if first is None:
                raise HTTPException(204)
    except BaseException:
        await events.aclose()
        raise
    return _Stream(events=events, start=start, first=first)


def sse_bytes(index: int, event: RunnerEvent) -> bytes:
    """One event in the Server-Sent Events format. The JSON is compact, so it has no line breaks
    and fits on one data line, unchanged."""
    return (f"id: {index}\nevent: {event.type}\ndata: {event.model_dump_json()}\n\n").encode()


_END = None  # put on the queue when the follower has no more events


async def _read_into(events: AsyncIterator[RunnerEvent], queue: asyncio.Queue) -> None:
    """The reader task: move each event from the follower to the queue, then _END.

    Only this task touches the follower, and it closes it however it ends (canceled included).
    """
    try:
        async with aclosing(events):
            async for event in events:
                queue.put_nowait(event)
    finally:
        queue.put_nowait(_END)


async def _event_stream(stream: _Stream) -> AsyncIterator[bytes]:
    """The events from `stream.start`, with a keep-alive comment after each quiet KEEPALIVE_S.

    A reader task fills a queue and this waits on the queue, never on the follower itself, so a
    quiet spell cannot cut the follower off mid-read. Ending in any way (the last event, the
    client leaving, a shutdown) cancels the reader task, which closes the follower.
    """
    queue: asyncio.Queue = asyncio.Queue()
    if stream.first is not None:
        queue.put_nowait(stream.first)
    reader = asyncio.create_task(_read_into(stream.events, queue))
    index = stream.start
    try:
        while True:
            try:
                event = await asyncio.wait_for(queue.get(), timeout=KEEPALIVE_S)
            except TimeoutError:
                yield KEEPALIVE_COMMENT
                continue
            if event is _END:
                break
            yield sse_bytes(index, event)
            index += 1
    finally:
        reader.cancel()
        # Wait for it to close the follower. If this wait is itself canceled (the server
        # cancels again at every await once a client has left), the task still finishes alone.
        await asyncio.wait({reader})
    if not reader.cancelled() and reader.exception() is not None:
        raise reader.exception()


class EventStreamResponse(StreamingResponse):
    """A text/event-stream reply that always closes its event stream when it ends.

    Starlette stops reading the body when the client leaves but does not close it; closing it
    here ends the reader at once instead of whenever the garbage collector gets to it.
    """

    media_type = "text/event-stream"

    def __init__(self, stream: _Stream):
        super().__init__(_event_stream(stream), headers=SSE_HEADERS)

    async def __call__(self, scope, receive, send) -> None:
        try:
            await super().__call__(scope, receive, send)
        finally:
            await self.body_iterator.aclose()


# Not response_class=EventStreamResponse: FastAPI 0.148 cannot build /openapi.json from a
# response class whose __init__ takes no content. The 200 reply is described here instead.
@app.get(
    "/hearings/{hearing_id}/events",
    responses={200: {"description": "The hearing's events", "content": {"text/event-stream": {}}}},
)
async def hearing_events(stream: Annotated[_Stream, Depends(open_stream)]) -> EventStreamResponse:
    """The hearing's events, then the stream ends. A client leaving closes the reader; the
    hearing keeps running."""
    return EventStreamResponse(stream)


# --- Exporting a hearing -----------------------------------------------------------------------


def export_filename(hearing_id: str) -> str:
    return f"verdikt-hearing-{hearing_id}.json"


@app.get(
    "/hearings/{hearing_id}/export.json",
    responses={200: {"description": "The ended hearing", "content": {"application/json": {}}}},
)
async def export_hearing(hearing_id: str, request: Request) -> Response:
    """An ended hearing as a JSON download: id, state, created_at, ended_at, events and result,
    the same whether it is read from memory or from the store. 409 while it runs; 404, 500 or
    503 as the event stream answers them."""
    found = await find_for_api(request, hearing_id)
    export = found.export()  # no await since the lookup: a hearing in memory is still there
    if export is None:
        raise HTTPException(409, EXPORT_RUNNING_MESSAGE)
    disposition = f'attachment; filename="{export_filename(export.id)}"'
    return Response(
        export.model_dump_json(),
        media_type="application/json",
        headers={"Content-Disposition": disposition},
    )
