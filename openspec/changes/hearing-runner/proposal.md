# Proposal

## Why

The hearing engine (PR #57) runs one hearing when someone calls it and waits for it. The app has no way to start a hearing in the background, find it again, let readers follow its events or limit how many run at once. It also has no startup or shutdown setup: the model catalog is a module-level global shared by every caller (B11), and nothing creates or closes the model client with the app (the lifespan half of B46). The live hearing page (step 10) needs all of this. Issue #53, step 8 PR 4 of 4.

## What Changes

- New `src/verdikt/runner.py` with `HearingRunner`, created once by the app's lifespan and kept on `app.state`:
  - `start(mode=, model=, seed=)` draws a fresh lineup and runs the engine as its own asyncio task. It returns an id, `uuid4().hex`. The hearing keeps running when no one is reading, and when a reader leaves.
  - Each hearing keeps one shared event log, and each reader keeps its own position in it. A reader gets every event from the start, or from a given starting index, then follows new ones until the hearing's last event. Nothing is dropped. The engine's `emit` only appends and wakes readers, and never awaits.
  - A new `MAX_RUNNING_HEARINGS` setting (default 3, at least 1). A start over the limit is refused at once with a clear error that names the limit; there is no queue. The slot is reserved before the lineup is drawn. A lineup error frees the slot and goes back to the caller. The slot is freed when the hearing's task ends for any reason.
  - The last 20 finished hearings stay in memory (a constant), with their result and events; the oldest is dropped first.
  - Following or reading an unknown id raises a clear error.
  - Shutdown: new starts are refused with a clear error; running hearings are cancelled; the runner waits about 5 s, marks them "stopped" and sends a runner-level final event, so every reader ends. An unexpected crash inside the engine is logged, marked "crashed" and gets the same final event.
- `src/verdikt/main.py`: a FastAPI lifespan loads settings, creates one model client (the real one with a key, otherwise the fake one), one `ModelCatalog` and the runner. On shutdown it closes the runner, then the client. No new routes.
- `src/verdikt/lineup.py`: the module-level `_default_catalog` is removed. The caller passes the catalog in; with the catalog check on and no catalog passed, `lineup_from_settings` raises. A lock in `ModelCatalog` makes hearings that start together share one refresh (B11).
- `src/verdikt/config.py`: the `max_running_hearings` setting; `.env.example` gets `MAX_RUNNING_HEARINGS=`.
- `tests/test_hearing.py`: both judge isolation tests give each judge a scripted ruling whose every section holds sentences unique to that judge, and check that none of them appears in another judge's calls. The whole-ruling check stays (B77). No prompt text changes, so `PROMPT_VERSION` stays as it is.
- `Dockerfile`: a comment next to the single uvicorn worker, pointing to ADR 0010.
- New ADR `docs/adr/0010-in-memory-hearing-runner.md`: an in-memory runner in a single process; hearings are lost on a restart until step 9 saves them.
- Docs: `docs/how-it-works.md` (a runner section), `docs/roadmap.md` (step 8 done), the "PR 4: Hearing runner" section of `docs/verification/step-8-hearing-engine.md`, `docs/bug-report.md` (B11, B46, B77), the ADR index, the CLAUDE.md layout (`runner.py`), and the README limits table.
- Not in this change: routes, Server-Sent Events and the page (step 10); saving hearings (step 9); a cost ceiling per hearing, per-visitor limits and a daily cap (step 11); real models (step 13); prompt text changes.

## Capabilities

### New Capabilities
- `runner`: running hearings inside the app. Covers starting a hearing in the background and its id, readers and the event log, the limit on hearings running at once, how long finished hearings stay in memory, crashes and shutdown, and the app's lifespan.

### Modified Capabilities
- `lineup`: one added requirement. The catalog is passed in by the caller (no module-level catalog), and hearings that start together share one refresh.
- `hearing`: one modified requirement ("Advocates, then judges, each speaker isolated"). The two judge isolation scenarios say that no part of another judge's ruling reaches a judge, not only the whole ruling.

`llm`, `answers`, `outputs`, `case` and `prompts` are unchanged.

## Impact

- Code: new `src/verdikt/runner.py`; changes to `main.py`, `lineup.py`, `config.py`; a comment in `Dockerfile`; `.env.example`.
- Tests: new `tests/test_runner.py`; additions to `tests/test_app.py` (lifespan, with `with TestClient(app)`), `tests/test_catalog.py` (shared refresh, no catalog passed), `tests/test_hearing.py` (B77), `tests/test_offline_settings.py` (the new setting's default). Fake client only; timing checks use wide margins.
- Not affected: `hearing.py`, `llm.py`, `prompts.py`, `answers.py`, `outputs.py`, `case.py`, the home page and `/healthz`.
- No new dependencies, routes, model calls or cost. The site still runs one uvicorn process; that is now a recorded requirement (ADR 0010).
