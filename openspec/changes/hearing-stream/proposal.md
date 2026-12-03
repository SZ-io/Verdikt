# Proposal

## Why

The runner (PR #60) can run hearings in the background and let readers follow their events, but nothing outside the Python process can reach it: there is no web address to start a hearing or to watch one. The hearing page (#68) needs both, and its event-to-page contract (`docs/design/hearing-page.md`, PR #69) assumes the events arrive in the browser unchanged. Three small bugs are due at this step too: B87 (a one-entry `SINGLE_MODELS` passes startup), B91 (three fixed bugs still listed as open) and B12 (the latency a page would show includes the client's retry waits). Issue #67, step 10 part 2 of 3.

## What Changes

- New routes in `src/verdikt/main.py`:
  - `POST /hearings` with a JSON body `{"mode": "multi" | "single"}`. The mode is required; there is no fallback to `HEARING_MODE`. Any other field (such as `model` or `seed`) is refused, so a visitor chooses only the mode. The reply is `201` with `{"id": …, "url": "/hearings/<id>"}` and a `Location` header, and nothing else. The page at that URL comes in #68.
  - `GET /hearings/{id}/events`: the hearing's events as Server-Sent Events, sent by our own small streaming response (FastAPI 0.148's `fastapi.sse` logged a `BrokenResourceError` traceback whenever a client left mid-stream; design D6). Each event's `id` is its index, `event` its type and `data` the event model's JSON, unchanged, including the runner's `hearing_stopped`. A `Last-Event-ID: n` header resumes from index `n + 1`. A keep-alive comment (`: ping`) goes out after `KEEPALIVE_S` (15 s) without data, and the reply sets the headers that stop a proxy from buffering.
- Replies: `422` for a missing, unknown or extra field; `503` with `Retry-After: 30` when the running-hearings limit is reached or the app is shutting down (one named constant, to revisit at step 13); `403` when an OpenRouter key is set (demo mode only until step 11's limits); `404` for an unknown or forgotten id, decided before any stream begins; `400` for a `Last-Event-ID` that is not a whole number of 0 or more in at most 18 digits, checked before the id is looked up; `204` when the hearing has ended and the resume position is at or past its number of events, so a browser stops reconnecting.
- A client that disconnects has its reader closed; the hearing keeps running, and no task is left behind.
- Events only ever grow: a new requirement in the hearing spec, checked against a pinned list of every event type and field (`tests/data/event_fields.json`), and a rule in `docs/architecture.md` section 5.
- B12: `Usage` and `UsageRecord` gain `client_attempts: int = 1`. The real client measures `latency_s` from the start of the attempt that produced the reply (retry waits left out) and records which attempt that was. The engine's own `AttemptRecord.latency_s` still measures the whole call. The engine's code does not change.
- B87: settings refuse a `SINGLE_MODELS` with fewer than two distinct ids, so the app will not start with one.
- B91: B83 to B85 move to "Fixed" in `docs/bug-report.md`.
- `Dockerfile`: `--timeout-graceful-shutdown 10`, so a redeploy cannot stall on an open stream (open streams are cut off; the trade-off is documented).
- Not in this change: the hearing page and the start form (#68); saving hearings (step 9); per-visitor limits, a daily cap and a cost ceiling (step 11); real models and the true 15 s keep-alive check on the live site (step 13).

## Capabilities

### New Capabilities
- `stream`: starting and following a hearing over HTTP. Covers the start route and its replies, the demo-only guard, the Server-Sent Events format, resuming, not found, keep-alive, and a client leaving.

### Modified Capabilities
- `hearing`: two added requirements: "Events only grow" (additive changes only, pinned list) and "Usage records the client's attempts" (each usage holds `client_attempts`, how many times the client sent the request for that call). No existing requirement changes.
- `llm`: one added requirement: usage reports the latency of the attempt that answered, and the number of attempts.
- `lineup`: one modified requirement, "The single-model list needs at least two models": settings refuse fewer than two distinct ids, and the multi-mode scenario no longer uses a one-entry list.

`runner`, `answers`, `outputs`, `case` and `prompts` are unchanged.

## Impact

- Code: routes and their helpers in `main.py`; `llm/types.py` and `llm/openrouter.py` (B12, with an injectable clock); `hearing/records.py` (one field); `config.py` (B87); `lineup/types.py` (takes `MIN_SINGLE_MODELS` from `config.py`); `Dockerfile`. The runner and the engine's code do not change.
- Tests: new `tests/test_stream.py` with a small ASGI helper that reads a stream as it arrives and can disconnect; `tests/data/event_fields.json` and its test; additions to `tests/test_llm_openrouter.py`, `tests/test_lineup.py` (one multi-mode test moves off a one-entry list) and `tests/test_app.py`. All offline, with the fake client; every stream test ends within a hang guard.
- APIs: two new HTTP routes. No new dependencies.
- Deploy: before merging, check Render's environment: `SINGLE_MODELS` is unset or has at least two distinct ids, or the app will not start.
- Risk: the start route is public before step 11's limits. In demo mode a hearing costs nothing and takes milliseconds; `MAX_RUNNING_HEARINGS` caps the load and the last 20 hearings cap the memory; the 403 guard means no key can be spent. Open event streams are not capped until step 11.
- No prompt text changes, so `PROMPT_VERSION` stays.
