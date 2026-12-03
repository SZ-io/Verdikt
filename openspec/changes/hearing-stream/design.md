# Design

## Context

See proposal.md (Why). What this change builds on, unchanged unless a decision says so:

- `runner.py`: `HearingRunner.start(*, mode, model, seed) -> str` raises `RunnerBusy`, `RunnerClosed`, or a `LineupError` (or the catalog's `ValueError`). `follow(id, *, start=0)` is a plain `def`: it calls `self._get(id)` first, which raises `UnknownHearing` at the call, and only then returns the async generator `_follow`. `status(id) -> RunState`; every state but `RUNNING` means the hearing has ended, and an ended hearing never runs again. A reader of a hearing that is then dropped from memory still gets all of its events (runner spec).
- `main.py`: the lifespan puts `settings` and the runner on `app.state`; routes `/` and `/healthz`.
- FastAPI 0.148 (pinned in `uv.lock`) has `fastapi.sse`, which this change first used and then dropped (D6). Whatever sends the stream, its body only starts after the 200 has gone out, so anything that must change the status code has to happen in a dependency. A dependency that raises `HTTPException(204)` gets an empty-body reply.
- Starlette 1.9's `StreamingResponse`: under uvicorn (ASGI spec 2.3) it listens for the client's disconnect and then cancels the task sending the body, through an anyio cancel scope that cancels again at every later `await` in that task. It never closes the body iterator itself.
- `llm/openrouter.py`: `stream()` sets `start = time.monotonic()` once, before its retry loop, and `_usage_from(model, reported, start)` measures `latency_s` from there (B12). The client already takes `sleep=` for tests.
- `config.py` imports nothing from the app (an import rule checked by `tests/test_architecture.py`). `lineup/types.py` has `MIN_SPARES = 1` and `MIN_SINGLE_MODELS = 1 + MIN_SPARES`.

## Goals / Non-Goals

**Goals:**
- Two routes in `main.py`, small and readable, on top of the runner as it is.
- Every scenario in `specs/` tested offline with the fake client. No stream test can hang: each runs inside a hang guard and always disconnects. Timing checks have wide margins only.

**Non-Goals:**
- No change to the runner or to the engine's code. `hearing/records.py` gains one field with a default (D9).
- No page, template or JavaScript (#68). The `url` in the start reply points at the page #68 adds; until then it is a 404.
- No per-visitor limit, no cap on open streams, no cost ceiling (step 11).

## Decisions

### D1. Two routes and their bodies
```python
RETRY_AFTER_S = 30  # revisit at step 13, when real hearings take minutes

class StartRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")  # a visitor chooses the mode only
    mode: HearingMode                           # required: no fallback to HEARING_MODE

class StartReply(BaseModel):
    id: str
    url: str

@app.post("/hearings", status_code=201, dependencies=[Depends(require_demo_mode)])
async def start_hearing(body: StartRequest, request: Request, response: Response) -> StartReply

@app.get("/hearings/{hearing_id}/events", responses={200: {"content": {"text/event-stream": {}}, …}})
async def hearing_events(stream: Annotated[_Stream, Depends(open_stream)]) -> EventStreamResponse
```
`start_hearing` calls `runner.start(mode=body.mode)`; it never passes `model` or `seed`. It sets `Location` to `url`. `RunnerBusy` and `RunnerClosed` become `HTTPException(503, message, headers={"Retry-After": str(RETRY_AFTER_S)})`. A `LineupError` or the catalog's `ValueError` is logged and becomes a 500 with a plain message: it means the settings are wrong, not the request.

*Alternatives:* a form post with a 303 redirect (no JavaScript needed). Not chosen: the page needs JavaScript to stream anyway; #68 can add a form. `HEARING_MODE` as a fallback for an empty body: not chosen (owner's decision 10). A visitor always says which mode they want.

### D2. The demo-only guard
`require_demo_mode(request)` raises `HTTPException(403, …)` when `request.app.state.settings.demo_mode` is false. It is a dependency on the start route only: following a hearing spends nothing. It runs before the body's hearing is started, so nothing is drawn and no client is called. Removed or relaxed at step 11, when the limits exist.

### D3. Opening a stream: every status code decided in a dependency
```python
@dataclass
class _Stream:
    events: AsyncIterator[RunnerEvent]
    start: int                     # the index of the first event in `events`
    first: RunnerEvent | None = None  # an event already read while checking for 204

async def open_stream(hearing_id: str, request: Request,
                      last_event_id: Annotated[str | None, Header()] = None) -> _Stream
```
1. `start = 0` without the header; otherwise the header must be a whole number of 0 or more in at most 18 digits (ASCII digits only, `re.fullmatch(r"[0-9]{1,18}", value)`, so `-1`, `1.5`, `abc` and anything longer fail; Python's `int()` refuses more than 4300 digits with a `ValueError`, which gave 500 before the cap, B96) and `start = n + 1`; otherwise 400.
2. `events = runner.follow(hearing_id, start=start)`. `follow` is a plain `def` that looks the id up before it returns the generator, so `UnknownHearing` is raised here, at the call, and becomes a 404 JSON reply (fix A checked: it is not an async generator function). No runner change is needed.
3. 204: only when the hearing has ended, checked with the public `runner.status(id)`. An ended hearing's reader never waits: it yields what is left from `start` and returns. So the dependency reads one event, `await anext(events, None)`. `None` means `start` is at or past the number of events: `HTTPException(204)`. Otherwise that event is kept in `first`, and the route sends it before the rest. A running hearing is never read here, so the dependency never waits.

The order is fixed: the header is parsed before any reader is opened (so a 400 opens nothing), then the reader is opened (404), then the peek (204). From the moment the reader is opened until the dependency returns, any exit, the 204 or an error, closes it (`await events.aclose()` in an `except BaseException` block that re-raises). After the dependency returns, the event stream owns it (D6).

The route returns `EventStreamResponse(stream)`, which sends `first` if any, then each event from `stream.events`, as `id: <start + i>`, `event: <event.type>` and `data: <event.model_dump_json()>`, the JSON unchanged. `model_dump_json()` writes no raw newline, so each event is one `data:` line.

*Alternative:* a new runner method such as `event_count(id)`. Not needed: `status()` plus one non-waiting read gives the same answer for an ended hearing, and the runner stays unchanged as #67 requires.

### D4. A client leaving
When the client disconnects, Starlette cancels the task sending the body, and `EventStreamResponse` closes its body generator in any case. Either way the generator's `finally` cancels its reader task; the cancellation arrives at the follower's `await run.changed.wait()`, and the reader task's `aclosing` closes the follower. The generator then waits for the reader task, but if that wait is canceled again (anyio's cancel scope), the reader task still finishes on its own, so the test polls for the follower to be closed rather than checking at once. The request's tasks end. The hearing's own task is untouched, so it runs on (runner spec: "A reader leaving does not stop the hearing").

### D5. A hearing dropped while a client follows it
Nothing to do: the reader holds the hearing's record, so it gets every event to the end (runner spec, "A reader of a dropped hearing finishes"). Only a new request, such as a reconnect, gets 404. #68's page closes its `EventSource` on the last event, so it does not reconnect; the 204 rule is the backstop if it forgets.

### D6. Our own SSE response, keep-alive and proxy headers
The first build used FastAPI's `fastapi.sse` (owner's decision 1). It was dropped during the build: in FastAPI 0.148, when a client disconnects while events are still queued, `fastapi.sse` closes its internal memory stream (the `receive_keepalive` end) before it cancels its own task group, so the `_keepalive_inserter` task, blocked sending into that stream, raises `anyio.BrokenResourceError`. It escapes as an `ExceptionGroup`, and uvicorn logs "Exception in ASGI application" with a traceback. Reproduced under real uvicorn: 10 early `curl -N … | head -c 300` disconnects gave 12 tracebacks; the stream tests also failed at random. The hearing was not harmed, but every visitor leaving mid-stream would log a server error. The owner chose our own response over a guard that hides the error, an upgrade, or accepting the logs. It is FastAPI's bug in code we no longer use, so it has no entry in `docs/bug-report.md`.

`main.py` now has:
- `EventStreamResponse(StreamingResponse)`: media type `text/event-stream`, headers `Cache-Control: no-cache` (never store the stream) and `X-Accel-Buffering: no` (nginx-style proxies must not hold events back). Its `__call__` always closes the body generator in a `finally`, because Starlette does not.
- `sse_bytes(index, event)`: `id: …\nevent: …\ndata: <model_dump_json()>\n\n`, the wire format planned for `fastapi.sse`.
- `KEEPALIVE_S = 15.0` and `KEEPALIVE_COMMENT = b": ping\n\n"`, our own named constants.
- A reader task plus a queue: the reader task alone touches the follower, inside `aclosing`, and puts each event on an `asyncio.Queue`, then an end marker. The body generator waits on `queue.get()` with `asyncio.wait_for(…, KEEPALIVE_S)`; a timeout cancels only that `get`, never a read of the follower, and sends `KEEPALIVE_COMMENT`. On any exit the generator cancels the reader task (D4). An error in the reader task is raised again, not swallowed.

The live-site check in this PR is `curl -N` against the deployed site: the headers arrive, and the events of a demo hearing arrive one by one rather than all at the end. A demo hearing ends in milliseconds, so it is never quiet for 15 s; the true keep-alive check on the live site moves to step 13 (owner's decision 3), noted in the roadmap and the verification file.

### D7. Testing streams: a small ASGI helper
`TestClient` and httpx's `ASGITransport` both read the whole body before returning, so they cannot follow a stream that is still open. `tests/test_stream.py` gets a helper (about 40 lines) that calls the ASGI app directly:
- `receive()` gives the request body once, then waits for a `disconnect` event the test can set.
- `send()` puts each message on an `asyncio.Queue`, so the test reads the status, headers and body chunks as they arrive, and parses SSE events from the chunks.
- It is an async context manager. On exit it always sets `disconnect` and awaits the app's task, all inside `asyncio.timeout(HANG_GUARD_S)` (10 s, as in `test_runner.py`).

Each test puts a fresh runner and settings on `app.state` through a fixture that restores the old values. Hearings are held with the fake client's `Hold` and released by the test, never by a sleep. Finished-hearing tests that need no live stream can use `TestClient`.

- **Keep-alive:** `monkeypatch.setattr("verdikt.main.KEEPALIVE_S", 0.05)`, our own constant. The test holds the hearing and waits, inside the hang guard, for a block that is the comment line. The "interval is 15 s" scenario reads `main.KEEPALIVE_S`.
- **Early disconnects:** the uvicorn reproduction, made permanent: 20 requests to a finished hearing, each reading one event and leaving with the rest queued. No error is raised to the helper, `caplog` has no ERROR record and no traceback, every follower is closed and the task count is polled back to its start, inside the hang guard.
- **Disconnect:** take `len(asyncio.all_tasks())` after the held hearing has started and before the request; read a few events; disconnect; poll (a `wait_until` loop with `asyncio.sleep(0)` steps, inside the hang guard) until the count is back to that number. No fixed sleeps. That the reader was closed is checked by wrapping `runner.follow` in the test so the returned generator's `aclose` is recorded.
- **404:** the reply's first message has status 404 and a JSON content type; no `text/event-stream` header and no `data:` line is ever sent.

### D8. Events only grow: the pinned list
`tests/data/event_fields.json` holds, for each of the 13 types, the sorted list of field paths in its data, walked from the JSON schema of `RunnerEvent` (`TypeAdapter(RunnerEvent).json_schema()`), following `$ref`, lists (`[]`) and nested models: for example `hearing_finished.result.speakers[].attempts[].usage.client_attempts`. Paths follow the wire format, so renaming a Python class does not break the check, but renaming a field does. The test:
1. every pinned type and path still exists;
2. every current path not in the list is not required in the schema (it has a default);
3. the pinned types are exactly the 13.

When check 2 fails, its message prints the new paths, so a deliberate addition updates the file in the same PR, where the review sees it. The rule also goes into `docs/architecture.md` section 5. This change itself adds one path, `usage.client_attempts` (D9), under every place a usage appears; it has a default.

### D9. B12: latency per attempt, and the number of attempts
- `llm/types.py`: `Usage` gains `client_attempts: int = 1`, how many times the client sent the request for this call; the `latency_s` comment says "from the start of the attempt that produced this reply; retry waits are left out". The client's `attempts` are not the engine's attempts (`AttemptRecord`, one per call the engine makes): one engine attempt can hold several client attempts.
- `llm/openrouter.py`: `OpenRouterClient(..., clock: Callable[[], float] = time.monotonic)`. Inside the retry loop each attempt makes its own `_AttemptState(number, clock, start=self._clock())`, and its `usage(model)` passes that attempt's latency and number to `_usage_from`. The call's overall deadline (`loop.time()`) does not change.
- `hearing/records.py`: `UsageRecord` gains `client_attempts: int = 1`, and `UsageRecord.of` copies it. Old data without the field reads back with 1.
- `AttemptRecord.latency_s` (the engine's own measure, from the call to its end, retry waits included) does not change, and the engine's code does not change. `docs/architecture.md` section 5 says which latency is which; the page (#66 contract) shows the usage one.
- Test: a fake clock and a fake `sleep(d)` that moves it forward by `d`, through `httpx.MockTransport`: a 503 with `Retry-After: 5`, then a good reply. Exact numbers, no real waiting.

*Alternative:* keep `latency_s` as the whole call and add `try_latency_s`. Not chosen: the page and the usage line want the model's own time, and B12's fix says so.

### D10. B87: two distinct single models, checked in settings
`config.py` gets `MIN_SINGLE_MODELS = 2  # one model for the hearing plus at least one spare` and a `field_validator` on `single_models` that counts distinct ids and raises with "needs at least 2 different models". `lineup/types.py` imports `MIN_SINGLE_MODELS` from `config.py` instead of defining it (lineup may import config; config may not import lineup), and a test checks `MIN_SINGLE_MODELS == 1 + MIN_SPARES`. The lineup's own check stays: the catalog check can drop entries after settings load. `Field(min_length=1)` goes, since the validator covers it.

Checked for breakage (fix B): CI sets `SINGLE_MODELS: junk`, an invalid value that `tests/conftest.py` clears before any test reads it; `tests/test_offline_settings.py` uses two ids; `tests/test_catalog.py`'s `single_settings` always passes two or three; `draw_single_lineup` tests pass lists directly, not settings. One test builds settings with one id: `tests/test_lineup.py::test_the_single_list_is_not_needed_in_multi_mode` (`["x/only"]`); it moves to two ids that are in neither pool, matching the modified scenario. `.env.example` leaves `SINGLE_MODELS` empty, which means the default.

### D11. Graceful shutdown on redeploy
On SIGTERM, uvicorn waits for open connections before running the lifespan's shutdown, and an open stream of a running hearing only ends when that shutdown cancels the hearing. The Dockerfile's command gets `--timeout-graceful-shutdown 10`: after 10 s, open connections are closed, then the runner shuts down. Trade-off: a client following a hearing during a redeploy is cut off without seeing "hearing stopped", and its reconnect gets 404, because memory is lost on restart until step 9. Documented in the Dockerfile comment, `docs/how-it-works.md` and `docs/architecture.md` section 4.

### D12. B91
B83, B84 and B85 move, unchanged, from "Open" to the end of "Fixed" in `docs/bug-report.md`.

## Risks / Trade-offs

- [Our own SSE response is code we now maintain] → about 60 lines, every path tested (events, keep-alive, resume, disconnect, many early disconnects), and checked by hand under uvicorn: 10 early disconnects, no error logged.
- [A public start route before step 11] → demo mode only (403 otherwise), `MAX_RUNNING_HEARINGS` caps the work, the last 20 hearings cap the memory. Open streams are not capped until step 11; each costs little.
- [B87 can stop the deployed app from starting] → pre-merge check of Render's environment: `SINGLE_MODELS` is unset or has at least two distinct ids.
- [A redeploy cuts open streams] → D11; acceptable while hearings live in memory.
- [A big `hearing_finished` event, the whole result in one `data:` line] → tens of kilobytes for a demo hearing; fine for SSE and the browser.
- [The start reply's `url` is a 404 until #68] → stated in how-it-works and the spec; nothing links to it before #68.

## Migration Plan

- Before merging: check Render's environment (`SINGLE_MODELS` unset, or two or more distinct ids). After the deploy: `curl -N` the live site's start and events routes, and record the headers and the arrival of events in the verification file.
- Rollback: revert the PR. No stored data changes; `UsageRecord.client_attempts` has a default, so nothing written before or after breaks.
