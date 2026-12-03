# Tasks

## 1. B87: two distinct single models, checked in settings

- [x] 1.1 In `src/verdikt/config.py`, add `MIN_SINGLE_MODELS = 2` with its comment and a `field_validator` on `single_models` that counts distinct ids, replacing `min_length=1` (design D10). In `src/verdikt/lineup/types.py`, import `MIN_SINGLE_MODELS` from `config.py` instead of defining it. Verify with tests in `tests/test_lineup.py` for "Empty list refused by settings", "One model refused by settings" (A, and A, A), "Two different models load" and `MIN_SINGLE_MODELS == 1 + MIN_SPARES`, and that `tests/test_architecture.py` still passes (config imports nothing from the app)
- [x] 1.2 Move `test_the_single_list_is_not_needed_in_multi_mode` off `["x/only"]` to two ids in neither pool, and check the lineup uses neither (the modified scenario "The list is not needed in multi mode"). Add "The app does not start with one model" to `tests/test_app.py` (`SINGLE_MODELS='["a/x", "a/x"]'`, entering `TestClient(app)` raises a validation error). Verify that the whole suite passes with the CI junk value cleared by `conftest.py`
- [x] 1.3 Log the work on B87 in `docs/bug-report.md` ("Fixed in PR #<n>, awaiting review", left unticked). Verify the entry names the validator and the test

## 2. B12: latency per attempt, and the number of attempts

- [x] 2.1 In `src/verdikt/llm/types.py`, add `client_attempts: int = 1` to `Usage` and update the `latency_s` comment (design D9). In `src/verdikt/llm/openrouter.py`, add the `clock=time.monotonic` parameter and measure each attempt from its own start, passing the attempt number to the usage (success and failure). Verify with tests in `tests/test_llm_openrouter.py` (fake clock, fake `sleep` that moves it, `httpx.MockTransport`) for "One attempt", "A retry wait is left out" (503 with `Retry-After: 5`, then a good reply: `client_attempts` 2, latency under 5 s) and "A failed call's usage after a retry", and in `tests/test_llm_fake.py` for "The fake client" (`client_attempts` 1); and that every existing llm test passes unchanged
- [x] 2.2 In `src/verdikt/hearing/records.py`, add `client_attempts: int = 1` to `UsageRecord` and copy it in `UsageRecord.of`. Verify with tests in `tests/test_hearing.py` for "Usage records the client's attempts" (fake client: every usage has `client_attempts` 1) and "Usage saved without client_attempts still reads back"; that "Round trip" still passes; and that `git diff main -- src/verdikt/hearing/engine.py src/verdikt/runner.py` is empty
- [x] 2.3 Log the work on B12 in `docs/bug-report.md` ("Fixed in PR #<n>, awaiting review", left unticked), and say in `docs/architecture.md` section 5 which latency is which (the usage's, for the client attempt that answered; the attempt record's, for the whole call), and that `usage.client_attempts` counts the client's own retries within one engine attempt. Verify both name the two fields

## 3. Events only grow

- [x] 3.1 Add `tests/data/event_fields.json` (13 types, each with its sorted field paths walked from `TypeAdapter(RunnerEvent).json_schema()`, including `usage.client_attempts` from task 2) and a test for "Nothing pinned is removed", "A new field has a default" and "The pinned list covers every type" (design D8). Verify that the test passes, and that it fails, with a message listing the path, when a scratch edit removes a field or adds one without a default (then revert and confirm `git diff src/` is empty)
- [x] 3.2 Write the add-only rule in `docs/architecture.md` section 5: what may change (new types, new fields with a default), what may not (renames, removals), why (older pages and the events saved in step 9), and the pinned-list test. Verify the section names `tests/data/event_fields.json`

## 4. Starting a hearing over HTTP

- [x] 4.1 Add a test fixture that puts a fresh runner and settings on `app.state` and restores them, and the small ASGI stream helper (design D7) in `tests/test_stream.py`. Verify with a self-test that the helper reads a finished hearing's stream and that leaving its context always sends a disconnect and ends within the hang guard
- [x] 4.2 In `src/verdikt/main.py`, add `RETRY_AFTER_S = 30` (marked "revisit at step 13"), `StartRequest`, `StartReply`, `require_demo_mode` and `POST /hearings` (design D1, D2). Verify with tests for every scenario of "A hearing is started over HTTP with a mode only", "A busy or closing app answers 503 with Retry-After" (`MAX_RUNNING_HEARINGS=1` with a held hearing; a runner after `aclose`) and "Starting a hearing needs demo mode" (a key set through the lifespan, as in `test_a_key_at_startup_gives_the_real_client`: 403, `runner.running == 0`, no network)

## 5. Following a hearing over Server-Sent Events

- [x] 5.1 Add `open_stream` (design D3) and `GET /hearings/{hearing_id}/events` with our own `EventStreamResponse` (design D6: a reader task plus a queue, our own SSE encoding and headers). Verify with tests for every scenario of "Events are sent as Server-Sent Events, unchanged" (data parsed back through `TypeAdapter(RunnerEvent)` equals the runner's events; a crash ends with `hearing_stopped`) and "An unknown or forgotten hearing is not found" (404 with a JSON content type, no `text/event-stream` header, no `data:` line; the first of 21 hearings)
- [x] 5.2 Add resuming (design D3). Verify with tests for every scenario of "A stream resumes after the last event the client got": resume with no repeats or gaps across a disconnect; 400 for `abc` and `-1`; 204 with no body for N - 1 and N + 5 on an ended hearing; 200 for N - 3; a held hearing read up to date stays open until the hold is released; and "A 204 reply closes the reader it opened" (the wrapped reader's `aclose` was called). Check the order in `open_stream`: a bad header gets 400 without any reader opened
- [x] 5.3 Verify keep-alive with tests for "A held hearing gets a keep-alive" (`monkeypatch.setattr("verdikt.main.KEEPALIVE_S", 0.05)`, our own constant) and "The interval is 15 s"
- [x] 5.4 Verify a client leaving (design D4) with a test for "Disconnect mid-hearing": the wrapped reader's `aclose` was called, the task count is polled back to its starting value inside the hang guard (no fixed sleeps), and after the hold is released the hearing finishes and a new request streams all of its events
- [x] 5.5 Verify "Many early disconnects log no error" (design D6): 20 clients leave a finished hearing's stream after one event; no ERROR record or traceback in `caplog`, every follower closed, and the task count polled back to its start inside the hang guard

## 6. Shutdown on redeploy and B91

- [x] 6.1 Add `--timeout-graceful-shutdown 10` to the Dockerfile's `CMD`, with a comment on the trade-off (design D11). Verify that the docker CI job builds and passes its `/healthz` check, and that the local `docker run` of the image starts and stops within the limit
- [x] 6.2 Move B83, B84 and B85, unchanged, to the end of "Fixed" in `docs/bug-report.md` (B91), and log B91's fix ("Fixed in PR #<n>, awaiting review", left unticked). Verify that "## Open" lists none of B83-B85

## 7. Docs

- [x] 7.1 Add a section to `docs/how-it-works.md` in plain language: starting a hearing from the web (mode only), following it live, picking up after a dropped connection, the "too busy", "not found" and "demo mode only" replies, the keep-alive, and that a redeploy cuts off a hearing being watched; update its "Not built yet" lines. Verify each statement against the specs
- [x] 7.2 Update `docs/architecture.md`: section 4 (graceful shutdown and open streams), section 7 (step 10: routes and stream built, the page still to come) and section 1's diagram (the routes no longer planned; the page still planned). Verify the three Mermaid diagrams still render on GitHub after the push
- [x] 7.3 Update `docs/roadmap.md` (step 10: add this PR; step 13: the true 15 s keep-alive check on the live site) and add this PR's section to `docs/verification/step-10-hearing-page.md` (issue #67, OpenSpec change `hearing-stream`, branch `feat/hearing-stream`, "Merge: see PR #<n>", test count, tests per requirement, `PROMPT_VERSION` unchanged, the live-site `curl -N` check, the keep-alive check moved to step 13, review pending). Verify both link the PR

## 8. Integration check

- [x] 8.1 Run `uv run ruff check . && uv run ruff format --check . && uv run pytest` unpiped, and `openspec validate hearing-stream --strict`. All pass offline; `git diff main -- src/verdikt/runner.py src/verdikt/hearing/engine.py src/verdikt/prompts/` is empty, and `PROMPT_VERSION` is unchanged
- [x] 8.2 Pre-merge: check Render's environment: `SINGLE_MODELS` is unset or has at least two distinct ids. Verify by recording the result in the PR's checkbox and the verification file

## Workflow follow-up

- Independent fresh-session review of the PR; fix what it finds and record it in the verification file and the bug report.
- Archive the change: the user runs /openspec-archive-change as the last commit, after the review passes.
- Post-merge (Render deploys from main): `curl -N` the live site. `POST /hearings` gives 201, and `GET /hearings/<id>/events` shows `text/event-stream`, `Cache-Control: no-cache` and `X-Accel-Buffering: no`, with the events arriving one by one. Record the result in the verification file in a follow-up.
