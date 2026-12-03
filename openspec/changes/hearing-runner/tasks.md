# Tasks

## 1. The catalog belongs to the caller (lineup, B11)

- [x] 1.1 In `src/verdikt/lineup.py`, remove `_default_catalog`; with `check_catalog` on and no catalog passed, `lineup_from_settings` (both modes) raises `ValueError` saying a catalog is needed (design D8). Verify with tests in `tests/test_catalog.py` for "Catalog check on, no catalog passed" (in both modes, and nothing fetched) and "Catalog check off, no catalog passed", and that every existing lineup and catalog test still passes unchanged
- [x] 1.2 Add the lock and the fetch counter to `ModelCatalog.model_ids()` (design D8). Verify with tests for "One refresh for callers asking together" (five callers, the fetch held on an event until all five wait) and "A failed refresh shared by callers asking together", and that `test_catalog_is_fetched_once_and_reused_until_it_expires` and `test_failed_refresh_keeps_the_last_good_list` still pass

## 2. The setting

- [ ] 2.1 Add `max_running_hearings: int = Field(default=3, ge=1)` to `src/verdikt/config.py`, with a comment, and `MAX_RUNNING_HEARINGS=` with a comment to `.env.example` (design D4). Verify with a test in `tests/test_offline_settings.py` for "Default and minimum" (3 by default; 0 refused with a validation error)

## 3. The runner

- [ ] 3.1 Create `src/verdikt/runner.py` with `RunState`, `HearingStopped`, `RunnerEvent`, `RunnerBusy`, `RunnerClosed`, `UnknownHearing`, `KEEP_FINISHED_HEARINGS = 20`, `SHUTDOWN_WAIT_S = 5.0` and `HearingRunner.start` with its task body (design D1, D2, D5). Verify with tests in a new `tests/test_runner.py` for every scenario of "A hearing starts in the background and has an id", and that a `HearingStopped` and every engine event parse back through the `RunnerEvent` union by `type`
- [ ] 3.2 Add the shared log and `follow(id, start=0)` (design D3), plus `status` and `result`. Verify with tests for every scenario of "Readers get every event from the start, then new ones"
- [ ] 3.3 Add the limit (design D4, D5). Verify with tests for "Refused at the limit" (the error names the limit; held models), "Starts made together" (`MAX_RUNNING_HEARINGS=2`, `check_catalog` on, a held fetch, five starts gathered: two succeed, three raise `RunnerBusy`), "A finished hearing frees its slot", "A failed hearing frees its slot" (a scripted `auth` failure) and "A lineup error frees its slot"
- [ ] 3.4 Add the ended-hearings deque (design D6). Verify with tests for every scenario of "Finished hearings stay in memory, up to a fixed number" (21 hearings in a row for "The oldest is dropped")
- [ ] 3.5 Add `end`, the crash path and `aclose` (design D7). Verify with tests for every scenario of "A crash or a shutdown ends every hearing with a final event": the crash test uses a test client whose stream raises `RuntimeError` and checks the log with `caplog`; "Shutdown does not wait for ever" uses `shutdown_wait_s=0.2` and a test client that swallows one cancellation, checks that `aclose` returns within 2.2 s, then cancels the stray task in cleanup

## 4. The app's lifespan (B46)

- [ ] 4.1 In `src/verdikt/main.py`, add the lifespan (design D1, D7): `Settings()`, `get_client`, one `ModelCatalog`, the `HearingRunner` on `app.state`; on shutdown `runner.aclose()`, then `client.aclose()`. Verify with tests in `tests/test_app.py`, using `with TestClient(app)` and `client.portal.call(...)` (design: Testing the lifespan), for every scenario of "The app sets up and closes shared resources with its lifespan", and that the existing home-page and health-check tests still pass
- [ ] 4.2 Add a comment next to the `CMD` in `Dockerfile`: one uvicorn process, because hearings live in its memory; see `docs/adr/0010-in-memory-hearing-runner.md`. Verify that the docker CI job still builds and passes its `/healthz` check

## 5. Judge isolation catches a partial leak (B77)

- [ ] 5.1 In `tests/test_hearing.py`, add a helper that builds a valid ruling of sentences unique to one judge (design D10), and use it in `test_judges_never_see_a_ruling` and `test_a_repaired_judge_sees_only_its_own_earlier_reply`, keeping the whole-ruling and verdict-line checks. Verify that both tests pass; that the helper's rulings read back with no errors; and, with a scratch mutation in `hearing.py` that adds one section of another judge's ruling to a repair call, that the repaired-judge test fails (then revert the mutation and confirm `git diff src/` is empty)

## 6. Docs

- [ ] 6.1 Write `docs/adr/0010-in-memory-hearing-runner.md` in the ADR format (design D11), and add it to the index in `docs/adr/README.md`. Verify that the index row links the file and that the Dockerfile comment names the same path
- [ ] 6.2 Add a "Running hearings in the app (the runner)" section to `docs/how-it-works.md` in plain language: background hearings and ids, readers that join late, the limit and its setting, the last 20 ended hearings kept, shutdown and crashes, and that a restart loses hearings until step 9. Update the CLAUDE.md layout (`runner.py`; `main.py` with its lifespan) and add a row to the README's "Cost and safety limits" table for `MAX_RUNNING_HEARINGS` (Built). Verify by reading each change against the specs
- [ ] 6.3 Update `docs/roadmap.md` (step 8 done, with PR #<n> for the runner, #53), `docs/bug-report.md` (B11, B46 and B77: "Fixed in PR #<n>, awaiting review", left unticked; B77 notes that the unique scripted rulings replace the suggested fix, and why; any new bug found), and add the "PR 4: Hearing runner" section to `docs/verification/step-8-hearing-engine.md` (issue #53, OpenSpec change `hearing-runner`, branch `feat/hearing-runner`, "Merge: see PR #<n>", test counts, tests per requirement, `PROMPT_VERSION` unchanged, review pending). Verify that both link the PR

## 7. Integration check

- [ ] 7.1 Run `uv run ruff check . && uv run ruff format --check . && uv run pytest` unpiped, and `openspec validate hearing-runner --strict`. All pass offline; `git diff main -- src/verdikt/prompts.py src/verdikt/hearing.py` is empty

## Workflow follow-up

- Independent fresh-session review of the PR; fix what it finds and record it in the verification file and the bug report.
- Archive the change: the user runs /openspec-archive-change as the last commit, after the review passes.
