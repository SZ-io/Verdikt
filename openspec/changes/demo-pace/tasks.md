# Tasks

## 1. The fake client's pace

- [x] 1.1 In `src/verdikt/llm/fake.py`, add `pace_s=0.0` and `sleep=asyncio.sleep` (keyword-only) to `FakeClient`, refuse a negative or non-finite pace with `ValueError`, and hand out every text (the normal answer, `Reply`, `Fail.after_text`) through one helper that awaits `sleep(pace_s)` between pieces only when `pace_s > 0` (design D1, D2). Update the class and module docstrings. Verify with tests in `tests/test_llm_fake.py` for "Pauses between pieces" (N pieces give N - 1 calls of 0.1), "No pause at pace 0", "Scripted text is paced too", "A bad pace is refused" (-1, `inf`, `nan`) and "Same reply at any pace" (same pieces, usage equal apart from `latency_s`); `UNSCRIPTED_FINGERPRINT` unchanged
- [x] 1.2 Update the fake client paragraph of `docs/architecture.md` section 6 and the `llm/__init__.py` docstring to name the pace and the injected sleep. Verify both mention `pace_s` and that tests count sleep calls, never time

## 2. The DEMO_PACE_S setting

- [x] 2.1 In `src/verdikt/config.py`, add `demo_pace_s: float = Field(default=0.0, ge=0, le=1, allow_inf_nan=False)` with a comment (design D3). In `get_client`, pass it to `FakeClient` only (design D4). Verify with tests for "Default and range" and "Bad values refused" (`junk`, `-0.1`, `nan`, `inf`, `1.5`, each a validation error), and in `tests/test_app.py` for "Demo mode uses the pace" (the lifespan's client is a `FakeClient` with pace 0.1), "The real client is not paced" (key set: an `OpenRouterClient`, no network) and that the app does not start with `DEMO_PACE_S=-1`
- [x] 2.2 Add `DEMO_PACE_S` to `MODEL_SETTINGS` in `tests/conftest.py` (widen its comment) and to `TERMINAL_VALUES` in `tests/test_offline_settings.py`, asserting the pace stays 0; add `DEMO_PACE_S: junk` to the test job's `env:` in `.github/workflows/ci.yml` under the invalid values (design D6). Verify the suite passes with CI's nine values exported, and fails when `DEMO_PACE_S` is removed from the fixture (scratch edit, reverted)
- [x] 2.3 Change "all eight of those settings" and "three of them invalid" in `docs/architecture.md` section 6 to nine and four, and add `DEMO_PACE_S` wherever `docs/architecture.md` lists settings. Verify with `grep -n "eight\|three of them" docs/architecture.md` that no stale count is left

## 3. The image sets the pace

- [ ] 3.1 In the `Dockerfile` runtime stage, add `ENV DEMO_PACE_S=0.1` on its own line with a comment (live site paced with no Render setting; `-e DEMO_PACE_S=0` turns it off) (design D5). Add a test that reads that line from the `Dockerfile` and loads its value through `Settings`, for "The image's value is valid" (0.1). Verify the test passes and fails on a scratch edit to `1.5` (reverted)
- [ ] 3.2 Update the `RETRY_AFTER_S` comment in `src/verdikt/main.py` ("A demo hearing ends in milliseconds") to the paced figure. Verify `grep -rn millisec src/` finds nothing stale

## 4. Shutdown during a pause

- [ ] 4.1 Add a test in `tests/test_runner.py` for "Shutdown during a pause": a runner whose `FakeClient` has pace 0.1 and a sleep that waits on an `asyncio.Event` that is never set, started in multi mode and in single mode, a reader following; once the sleep has been entered, `aclose()` (with a long `shutdown_wait_s`, inside the hang guard). Verify the hearing is "stopped", the reader's last event is `hearing_stopped` with reason shutdown, every running attempt is recorded as cancelled, and no task is left running

## 5. Docs

- [ ] 5.1 `docs/how-it-works.md`: in "The fake client" and "Demo mode", say in plain words that the live site's simulated answers arrive a piece at a time with a short pause so the hearing can be watched (about 14 s), that tests and local runs have no pause, and that the setting cannot go above 1 s; in the runner's "Only a few at a time", that a demo hearing now holds its place for about 14 s. Verify the sections read without code knowledge
- [ ] 5.2 `README.md`: add `DEMO_PACE_S` where settings or demo mode are described (and the paced live site in the step 10 note). `docs/roadmap.md`: step 10's row and part list show #71 in progress with this change. Verify both name the setting and its default
- [ ] 5.3 `docs/verification/step-10-hearing-page.md`: step 10 is now six PRs (#66, #67, #71, #72, #68, #73); add #71's row to Planning and to "Branches, PRs and merges" ("Merge: see PR #N"); replace "To be recorded here in a follow-up" with the PR #70 live check of 3 Dec: `POST /hearings` on the live site gave 201 with `Location` and `{"id","url"}`; `curl -N` on its events streamed ids 0 to 494 and ended with `hearing_finished`; the count label was correct; `client_attempts` was present; the edge headers showed `content-type: text/event-stream` and `cache-control: no-cache`; `x-accel-buffering` was not shown (most likely consumed by Render's proxy); unbuffered delivery was still unproven, because demo hearings ended in milliseconds. Add a #71 section: the checks at merge (test count, ruff, `openspec validate demo-pace --strict`, tests per requirement), the timeout review from design.md, Render's empty environment and Docker Command (so the image's `ENV` and `CMD` apply), and that the live paced check is recorded in #72's PR. Verify every item of this task is in the file

## 6. Integration check before merge

- [ ] 6.1 Run the full check chain (`uv run ruff check . && uv run ruff format --check . && uv run pytest`, not piped) and `openspec validate demo-pace --strict`. Verify all pass, and record the test count in the verification file
- [ ] 6.2 Local paced run: start `DEMO_PACE_S=0.1 uv run uvicorn verdikt.main:app`, `POST /hearings` in each mode, and follow the events with `curl -N`, stamping each line with the time it arrived (for example through `perl -MTime::HiRes=time -ne 'printf "%.2f %s", time, $_'`). Verify the pieces arrive spread over about 12 to 15 s, ending with `hearing_finished`, and record the first and last stamps and the event count per mode in the verification file
- [ ] 6.3 Log any bug found in `docs/bug-report.md` (a short entry with its 'Fix at' step). Verify the file is updated or note "none found" in the verification file

## Workflow follow-up

- Independent fresh-session review of the PR; record it in the verification file.
- Archive the change as the last commit of the PR (`openspec archive demo-pace`), and check `openspec/specs/llm/spec.md` and `openspec/specs/runner/spec.md` hold the new requirements and scenario.
- After merge: the live paced check (`curl -N` on the live site, events arriving one by one) is recorded in #72's PR.
