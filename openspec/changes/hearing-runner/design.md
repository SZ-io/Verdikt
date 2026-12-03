# Design

## Context

See proposal.md (Why). What the runner builds on, unchanged:

- `hearing.py`: `run_hearing(client, lineup, *, case, emit) -> HearingResult`. Model failures never escape: the result's status is `finished` or `failed`. `emit` is a plain function, called once per event and never awaited. The first event is `hearing_started`; the last is `hearing_finished` or `hearing_failed`, which carry the result. When its task is cancelled, the engine cancels the running speakers, records their attempts as cancelled, emits `attempt_failed` for each, closes their streams and re-raises `CancelledError`, with no result.
- `lineup.py`: `lineup_from_settings(case, settings, *, mode, model, seed, catalog)` is async, because it may read the catalog, and raises `LineupError`. `ModelCatalog.model_ids()` caches the list for `ttl_s`. A failed refresh keeps the last good list, and is tried again on the next call.
- `llm.py`: `get_client(settings)` gives `FakeClient()` in demo mode, `OpenRouterClient(key)` otherwise; both have `aclose()`. The unscripted fake client records nothing.
- `main.py`: a module-level `app` with `/` and `/healthz`, and no lifespan. `tests/test_app.py` uses `TestClient(app)` without `with`, so a lifespan would not run there.
- `Dockerfile`: `CMD uvicorn verdikt.main:app --host 0.0.0.0 --port $PORT`, one process.

## Goals / Non-Goals

**Goals:**
- A small, readable runner that step 10 can put behind routes and SSE without changing it.
- Every rule in the specs tested offline with the fake client. Timing checks have wide margins: "at once" means within 1 s, and a wait limit is checked with 2 s spare.

**Non-Goals:**
- No change to `hearing.py`. The runner wraps the engine; the engine's events and result stay as they are.
- No persistence, no routes, no per-visitor limits, no cost ceiling.
- No more than one process. The runner's state is in memory (D11).

## Decisions

### D1. `runner.py` and `HearingRunner`, created by the lifespan
```python
KEEP_FINISHED_HEARINGS = 20
SHUTDOWN_WAIT_S = 5.0

class RunState(StrEnum):  # running, finished, failed, crashed, stopped
class HearingStopped(_Frozen):  # the runner's own final event
    type: Literal["hearing_stopped"] = "hearing_stopped"
    reason: Literal["crashed", "shutdown"]
    message: str
RunnerEvent = HearingEvent | HearingStopped   # discriminated by "type"

class RunnerBusy(Exception)       # the limit is reached
class RunnerClosed(Exception)     # the app is shutting down
class UnknownHearing(LookupError) # no hearing with that id

class HearingRunner:
    def __init__(self, client, settings, catalog, *, case=CASE,
                 shutdown_wait_s=SHUTDOWN_WAIT_S): ...
    running: int                                  # property: hearings running now
    async def start(self, *, mode=None, model=None, seed=None) -> str
    def follow(self, hearing_id, *, start=0) -> AsyncIterator[RunnerEvent]
    def status(self, hearing_id) -> RunState
    def result(self, hearing_id) -> HearingResult | None
    async def aclose(self) -> None
```
Each hearing is a small `_Run` record: `id`, `state`, `events: list`, `result`, `task`, an `ended` flag and a `changed: asyncio.Event`. `HearingStopped` lives in `runner.py`, not `hearing.py`: the engine never stops on its own like this; only the runner does.

*Alternative:* module-level functions with a global registry. Rejected: that is the B11 problem again. One object, created by the lifespan, is easy to replace in tests.

### D2. The id
`uuid4().hex`: 32 lowercase hex characters. It can't be guessed, which matters once step 10 puts it in a URL. The seed can't be the id: two hearings may share a seed.

### D3. One shared log per hearing, a position per reader
`emit` is the run's `add(event)`: append to `events`, then swap in a new `changed` event and set the old one. It is synchronous and never awaits.

`follow(id, start=0)` looks up the id at once, so an unknown id raises at the call, not at the first read. It then returns an async generator that keeps its own position:
```
pos = start
loop:
    yield every event from pos to the end of the log
    if run.ended: return
    await run.changed.wait()      # captured before waiting; no await in between
```
Everything runs on one event loop, so nothing can happen between the length check and the wait. A reader that stops costs nothing: the log does not depend on it. A late reader gets the whole log. A reader's position is also its SSE event id in step 10 (`Last-Event-ID` can become `start`). The generator holds the `_Run` itself, so a hearing dropped from the registry (D6) can still be read to its end.

*Alternative:* a bounded queue per reader. Rejected: a late reader gets nothing from the past, a full queue must drop or block, and a queue left behind by a gone reader must be cleaned up.

### D4. The limit
`max_running_hearings: int = Field(default=3, ge=1)` in `config.py`, `MAX_RUNNING_HEARINGS=` in `.env.example`. The runner keeps a counter. The error says, for example, "2 hearings are already running, the most allowed at once (MAX_RUNNING_HEARINGS). Try again when one ends."

### D5. Taking and freeing a slot
```
start():
    if closing: raise RunnerClosed
    if running >= limit: raise RunnerBusy
    running += 1                         # taken before any await
    try:
        lineup = await lineup_from_settings(case, settings, mode=, model=, seed=, catalog=)
        if closing: raise RunnerClosed   # shutdown began while the lineup was drawn
    except BaseException:
        running -= 1; raise
    create the _Run, store it, create its task
    task.add_done_callback(_task_done)  # runs however the task ends
    return its id

task body (_run):
    try:      result = await run_hearing(client, lineup, case=case, emit=run.add)
              state = finished or failed (from result.status)
    except CancelledError:  end(run, stopped, "shutdown"); raise
    except Exception:       log.exception(...); end(run, crashed, "crashed")
    finally:  _release(run)

_task_done(task):                        # the task's done-callback
    if task.cancelled(): end(run, stopped, "shutdown")   # does nothing if already ended
    _release(run)

_release(run):                           # exactly once per hearing
    if run.released: return
    run.released = True; running -= 1; remember as ended (D6)
```
The check and the increment have no await between them, so starts made together can't pass the limit. A strong reference to each task is kept in the `_Run`, so the event loop can't garbage-collect it.

The slot is given back in one of two places, and both go through `_release`:
- **A normal ending:** `_run`'s `finally` gives it back. This happens at once, so a reader that sees the end can start another hearing straight away.
- **A cancelled task:** the task's done-callback, `_task_done`, gives it back. This covers a task cancelled before it ever runs, which never enters `_run` and so never reaches its `finally` (B81). In that case the callback also ends the hearing as "stopped", with its final event.

The `released` flag makes the release happen exactly once, so a hearing whose `finally` and callback both run is never freed twice.

### D6. Ended hearings kept: the last 20
A `deque` of ended ids. When a hearing ends, its id is added; while there are more than `KEEP_FINISHED_HEARINGS`, the oldest id is removed from the registry. Memory stays bounded: at most `MAX_RUNNING_HEARINGS + 20` hearings, each with its own log. A fake hearing has a few hundred events. The number is a constant rather than a setting, to keep the settings few. Step 9 will save each hearing in this same place, when it ends.

### D7. Crashes and shutdown
- `end(run, state, reason)` adds `HearingStopped(reason=..., message=...)` and marks the run ended. If the run has already ended, it does nothing, so a final event is never added twice.
- **Crash:** any exception other than `CancelledError` out of `run_hearing` is a bug. It is logged with its traceback. The event's message is plain ("The hearing stopped because of an internal error."), so no internal detail reaches a reader.
- **Shutdown (`aclose`):**
  1. Set `closing`, so `start` raises `RunnerClosed`.
  2. Cancel every running task.
  3. `asyncio.wait(tasks, timeout=shutdown_wait_s)`.
  4. `end(run, stopped, "shutdown")` for any run that has still not ended.

  A task cancelled while it runs ends itself in `_run`, and a task cancelled before it ever ran is ended by its done-callback (D5, B81). `end` does nothing for a hearing that has already ended. Every reader is woken by the final event and returns. Finished and failed hearings are not touched.
- The lifespan closes the client after `aclose`, so no stream is cut while the engine is still recording.

### D8. The catalog belongs to the caller; one refresh at a time
- `_default_catalog` is removed. In `lineup_from_settings`, `catalog` keeps its keyword, but with `check_catalog` on and `catalog=None` it raises `ValueError("The catalog check is on, but no catalog was passed.")`. That is a caller bug, not a lineup problem. With the check off, no catalog is needed, so the existing lineup tests are unchanged.
- `ModelCatalog` gets an `asyncio.Lock` and a fetch counter. A fresh list is returned without the lock. Otherwise the caller notes the counter, takes the lock, and returns at once if a fetch ran while it waited. If not, it fetches. That way callers asking together share one fetch, and they also share its failure. The current behavior is kept: a failed refresh keeps the last good list, and a later call tries again.

### D9. No routes
The runner is reached from Python only. Step 10 adds the routes, SSE and the page, and step 11 the per-visitor limits that a public "start" route needs.

### D10. B77: unique scripted rulings
A test helper builds a valid ruling for a judge from the ruling format's sections. Every free-text section and list item is a sentence carrying a word unique to that judge, for example "The Kestrel ruling rests on its first stated principle." The test checks that the text reads back with no errors. In both isolation tests, each judge's model is scripted with its own ruling; the repaired judge gets its broken reply first. The test then checks that no judge's calls contain any sentence of another judge's ruling. The existing whole-ruling and verdict-line checks stay.

To prove it, a scratch mutation that copies one section of another judge's ruling into a repair call must make the test fail; it is then reverted. The bug report notes that this replaces the entry's suggested fix: the fake client's rulings take one or two sentences from a pool of six, so two judges can share a section value by chance, and checking section values would give false alarms.

### D11. ADR 0010
`docs/adr/0010-in-memory-hearing-runner.md`:
- **Context:** step 10 needs a background hearing that can be followed; Render's free plan runs one instance.
- **Decision:** an in-memory runner in one process. The Dockerfile keeps a single uvicorn worker, with a comment pointing to the ADR.
- **Alternatives:**
  - several workers with a shared broker (Redis): rejected, because a new service costs money and adds parts;
  - a queue for starts over the limit: rejected, because a visitor would wait with no feedback.
- **Consequences:** simple and testable; a restart or redeploy loses running and kept hearings until step 9; one process limits scale; a sleeping free instance can stop a long hearing that no one is watching.

### Testing the lifespan
`with TestClient(app) as client:` runs the lifespan. Inside, `client.portal.call(...)` runs a coroutine on the app's own loop, for example to start a hearing and collect its events, and `app.state.runner` is the runner. Settings come from the environment, through `monkeypatch.setenv`/`delenv`. With a key set, the test checks the runner's client type, and that no request is made (the existing no-network guard). After the `with` block, it checks that starting raises `RunnerClosed` and that the client was closed. A small wrapper records `aclose` calls and their order.

## Risks / Trade-offs

- [A restart or redeploy loses every hearing in memory] → Accepted until step 9 saves them; recorded in ADR 0010 and docs/how-it-works.md.
- [Someone adds `--workers` and readers miss their hearing] → The Dockerfile comment and ADR 0010 say why there is one process.
- [Render's free instance sleeps after about 15 minutes with no incoming requests, and could stop a long real hearing that no one is watching] → Fake hearings take seconds; noted for step 13, where real hearings can take minutes.
- [Each log holds every text piece] → Bounded by D6. A real hearing's log is larger, but still small next to 512 MB; step 9 moves ended hearings to the database.
- [A task that ignores cancellation keeps running after shutdown] → It is marked stopped after the wait limit, and the process exit ends it. The engine respects cancellation today.
- [Timing tests are flaky on a slow CI] → Held models and events instead of sleeps; any time limit in a check has at least 1 s of margin.

## Migration Plan

No new required settings: `MAX_RUNNING_HEARINGS` defaults to 3. Deploy by merging, as usual. Render runs the same single process. Rollback is a revert of the PR; nothing is stored.
