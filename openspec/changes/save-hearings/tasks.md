# Tasks

Before each commit, run this as a plain `&&` chain with no pipe: `uv run ruff check . && uv run ruff format --check . && uv run pytest -q && node --test tests/js/`.

The work is in two halves.
- **Half A:** settings, the table, the store's save and load, and their tests. The runner and the app do not change yet, except for the `EndedHearing` type.
- **Half B:** the runner's save hook, the shutdown wait, `/healthz`, ADR 0011, the docs, the verification and the review.

Between the halves is a STOP: report, then wait for the owner.

Tests use SQLite in `tmp_path` only. No test or doc holds a Postgres URL with a user and password (gitleaks). Postgres URLs appear only in URL-mapping tests, without credentials.

# Half A: settings, table, store and their tests

## 1. Dependencies and the setting

- [x] 1.1 Run `uv add sqlmodel "psycopg[binary]"`, and commit `pyproject.toml` and `uv.lock`. Verify:
  - `uv sync --locked` succeeds;
  - `uv run python -c "import sqlmodel, psycopg"` works;
  - `docker build -t verdikt .` succeeds locally (the binary wheel needs no apt packages).

  Done: sqlmodel 0.0.50, psycopg 3.3.10 (binary), SQLAlchemy 2.1.10. Docker was not running on the build machine, so the image build is left to CI's docker job on the PR (task 8.1).
- [x] 1.2 Add `database_url: SecretStr | None = None` to `Settings` (design D7), with a comment in the style of the others: optional, unset means storage off, `postgres://` is mapped, never logged. Add `DATABASE_URL=` with a comment to `.env.example`, giving a SQLite example only. Verify with tests in `tests/test_storage.py`:
  - the default is `None`;
  - an empty value is `None`;
  - a value is a `SecretStr`;
  - `repr(Settings())` with a URL does not hold it.
- [x] 1.3 In `tests/conftest.py`, rename `MODEL_SETTINGS` to `CLEARED_SETTINGS`, add `DATABASE_URL`, and update the comment. In `.github/workflows/ci.yml`, add `DATABASE_URL: junk-database-url-for-ci` to the test job's env, with a comment. Verify:
  - `DATABASE_URL=junk uv run pytest -q` passes, the same as without it;
  - a test checks that `DATABASE_URL` is in `CLEARED_SETTINGS`;
  - `grep -rn MODEL_SETTINGS tests` finds nothing.

## 2. The engine and the URL (`storage/db.py`)

- [x] 2.1 Create `src/verdikt/storage/db.py` with `engine_url`, `make_engine`, `hidden_url` and `redact` (design D6, D7). Verify with tests in `tests/test_storage.py`:
  - `postgres://h:5432/d?sslmode=require` and `postgresql://h/d` both give driver `postgresql+psycopg`, with host, port, database and query unchanged;
  - `postgresql+psycopg://h/d` and `sqlite:///<tmp>/x.db` are unchanged;
  - no engine connects (only `make_url` and `create_engine` on SQLite);
  - `hidden_url` hides a password built from parts in the test;
  - `redact` removes the raw URL, the password and its URL-quoted form (a password with `@` and `/` in it).
- [x] 2.2 `make_engine` on SQLite sets `check_same_thread=False` and `timeout=5`. On Postgres it sets `connect_timeout=5` and `statement_timeout`, checked by inspecting the engine's dialect arguments without connecting. Every engine sets `pool_pre_ping=True`, `pool_timeout=5` and `echo=False`. Verify: a test reads these options from the engines.

## 3. The table and the store (`storage/models.py`, `storage/store.py`)

- [x] 3.1 In `runner.py`, add only the types that are handed over (design D1): the frozen dataclass `EndedHearing` (id, state, created_at, ended_at, mode, seed, case_id, simulated, events as a tuple of `RunnerEvent`, result) and the Protocol `HearingSaver` with `save(ended) -> None`. The runner does not use them yet. Verify: every existing runner test passes unchanged, and `tests/test_architecture.py` passes.
- [x] 3.2 Create `storage/models.py`: `HearingRow` (table `hearings`) with exactly the columns, types and nullability of design D2, and `STORAGE_VERSION = 1`. Verify with a test that inspects `HearingRow.__table__`:
  - the column names, in order;
  - each type (`BIGINT` for `seed`, `TEXT` for `events` and `result`, `JSON` for `ruling_counts`, time-zone `DateTime`s);
  - each nullable flag;
  - the primary key;
  - no column named after a verdict (from `JUDGE_FORMAT`'s choices, compared case-insensitively, underscores for spaces).
- [x] 3.3 Create `storage/store.py`:
  - `EventLog`;
  - `row_from(ended)`, with the sources of design D2, including the `prompt_version` fallback when there is no `hearing_started`;
  - `HearingStore` with `save`, `load` and `close`;
  - `SavedHearing`;
  - the `storage_version` check on load.

  Build `EndedHearing`s from real offline hearings: `run_hearing` with the fake client gives finished, and an `auth` failure gives failed. For stopped and crashed, take a finished hearing's events up to its third event, add `HearingStopped`, and leave the result out. Verify with tests:
  - one row per save, with the right `state`;
  - the summary columns equal the result's (mode, seed, prompt version, case id, totals, cost-complete), and `simulated` is true for demo;
  - `ruling_counts` is in the case's order with `"not given"`, and null for failed, crashed and stopped;
  - totals are null for crashed and stopped;
  - `event_count` equals `len(events)`;
  - each item of the saved `events` JSON equals `json.loads(event.model_dump_json())` for the same event;
  - a missing `hearing_started` gives the current `PROMPT_VERSION`.
- [x] 3.4 Round trips in `tests/test_storage.py`: save and `load` each of finished, failed, crashed and stopped. Verify:
  - the loaded events equal the originals (`==` on the models);
  - the loaded result equals the original result, or is `None`;
  - `failure` is kept for failed;
  - the times are aware UTC, with `ended_at >= created_at`;
  - an unknown id gives `None`;
  - a row whose `result` JSON is edited so that a `ParseResult` holds both errors and an answer raises `ValidationError` on load (PR #86's rule);
  - a row with `storage_version` 2 raises a `ValueError` that names it;
  - `load` is reached only through `model_validate_json` (both parses are spied on once);
  - `load`'s docstring says it is for tests and #84.
- [x] 3.5 Failed saves and secrets, at store level. Verify with tests:
  - `save` on a store whose table was dropped logs one error with the hearing's id and does not raise;
  - a save that raises an error whose message holds the full raw URL with a fake password (built from parts) logs no line holding the password;
  - with a fake `OPENROUTER_API_KEY` in settings, a demo hearing's saved row, every column read back as text with plain SQL, does not hold the key.
- [x] 3.6 `open_store(settings)` and `StorageState` (design D8). Verify with tests:
  - no URL gives `(None, off)`, and no file appears in `tmp_path`;
  - a SQLite file in `tmp_path` gives `on` with an empty `hearings` table;
  - opening the same file again keeps a saved row;
  - a SQLite file in a missing folder gives `(None, error)`, with exactly one error line logged that holds the hidden URL;
  - a SQLite URL with a user and a fake password built from parts gives `error`, and no captured log line holds the password;
  - a monkeypatched `create_all` raising an error with the raw URL in its message logs the hidden URL and never the password.

  Also measure the size of one demo hearing's row (the length of `events` and `result`) and note it for the verification file (design, Risks).

  Done, with the owner's addition: a malformed or unsupported URL (garbage text, a bad scheme, mysql, http, psycopg2, in-memory SQLite) gives `error` with one loud `STORAGE ERROR` line and no password, never a crash. Measured (seeds 1-3, fake client): about 470-500 events, `events` 66-70 kB and `result` 27-28 kB, so about 95 kB per demo row.
- [x] 3.7 Create `storage/__init__.py`, re-exporting `StorageState`, `HearingStore`, `SavedHearing` and `open_store`. Add the rule "only `storage/` imports sqlmodel or sqlalchemy" to `tests/test_architecture.py`, with a bad example that must fail. Verify:
  - `tests/test_packages.py` covers the storage package's re-exports;
  - the new rule passes, and fails on its bad example;
  - `find_cycle` finds no cycle (`main → storage → runner`).

## STOP: report Half A

Stop here and report to the owner before starting Half B:
- what was built, file by file;
- the test count before and after, and the pre-commit chain's result;
- the measured row size of a demo hearing;
- anything in the design that turned out wrong, or any new bug, logged in docs/bug-report.md.

Wait for the owner's go-ahead.

# Half B: runner hook, shutdown wait, /healthz, docs

## 4. The runner's save hook

- [x] 4.1 In `runner.py`:
  - add `HearingRunner._end(run, state)` as the only caller of `run.end()` (design D4), with `_run` and `_stop` using it;
  - add `created_at`, `mode` and `seed` to `_Run`;
  - add `saver: HearingSaver | None = None` to `__init__`;
  - add `_saves` and `_save`, the latter with `asyncio.to_thread` and `except Exception`, logging the id and the exception type.

  Update the module docstring: hearings are saved when a saver is given; the 20-hearing memory is unchanged. Verify: every existing runner test passes unchanged.
- [x] 4.2 Runner tests with a recording saver, one per scenario of the runner delta's "handed to the store once":
  - four end states, each id saved exactly once with its state;
  - the hand-over does not delay the end: a saver blocked on a `threading.Event`, while the reader ends and the slot is freed before release;
  - a hearing that ignores its cancellation is saved once, as stopped;
  - no store: nothing changes;
  - 21 hearings: the first is unknown in memory, and all 21 are saved.

  Verify: these tests fail when the hook is removed from `_end` (checked once).
- [x] 4.3 The storage spec's failure scenarios, through the runner. Verify with tests:
  - a saver that raises: the error with the id is logged, and the state, events and result are still readable, with a reader getting every event;
  - the next save works;
  - a held save does not hold a reader or another hearing.
- [x] 4.4 End-to-end round trips with a real `HearingStore` on SQLite, for each of the four end states run through the runner (a stopped one from shutdown, a crashed one from a client that raises). Verify:
  - each loaded hearing's events and result equal `runner.follow` and `runner.result`;
  - mode and seed equal those in `hearing_started`.

## 5. The shutdown wait, the lifespan and /healthz

- [ ] 5.1 Add `SAVE_WAIT_S = 5.0`, `save_wait_s`, and the wait in `aclose()` (design D5), with the log line for each id still pending. Verify with tests:
  - two hearings stopped at shutdown are both saved before `aclose()` returns;
  - with a short save wait and a save held for ever, `aclose()` returns within the wait plus 2 s, and a line with that id is logged;
  - with nothing pending, `aclose()` returns at once (well under the save wait);
  - the runner delta's "Shutdown waits for saves, but not for ever".
- [ ] 5.2 In `main.py`:
  - the lifespan calls `open_store(settings)`, keeps `app.state.storage`, passes `saver=store`, and at shutdown closes the runner, then the store (`to_thread(store.close)`), then the client;
  - `/healthz` returns `{"status": "ok", "storage": ...}`;
  - update the module and lifespan docstrings.

  Verify: `uv run uvicorn verdikt.main:app` with no URL answers `/healthz` with `storage: off`, and with `DATABASE_URL=sqlite:///<tmp>/v.db` it answers `on`, and a demo hearing started with `POST /hearings` appears in the file after it ends.
- [ ] 5.3 Update `tests/test_app.py`:
  - `test_healthz_reports_ok` and `test_pages_still_work_with_the_lifespan` expect `{"status": "ok", "storage": "off"}`;
  - add the three-state `/healthz` test (off, on, and error with a missing folder);
  - add "the store is closed after the runner and before the client" (extend the recording test's log);
  - add "the app stops with two running hearings: both saved as stopped";
  - add "settings are read only at startup": importing `verdikt.main` with an invalid `DATABASE_URL` works.

  Verify: these pass, and the docker job's step in `ci.yml` is unchanged (`git diff` shows no change there).

## 6. Docs and records

- [ ] 6.1 Update issue #83's body with `gh issue edit 83`:
  - `storage/` holds `db.py`, `models.py` and `store.py`;
  - `seed` is `BIGINT`;
  - the column types are as in design D2;
  - the shutdown wait is up to 5 s after the hearings' 5 s, after uvicorn's 10 s (not "within" it);
  - `MODEL_SETTINGS` becomes `CLEARED_SETTINGS`.

  Verify: `gh issue view 83` shows the new wording.
- [ ] 6.2 Write `docs/adr/0011-saving-hearings.md` (context, decision, alternatives, consequences), in the style of 0010:
  - one table with events, result and summary;
  - saved once at the end, in every state;
  - sync SQLModel with `to_thread`;
  - `create_all` with no Alembic, and how to add a later column by hand (`ALTER TABLE`, a default, a `storage_version` bump, a load that accepts the older version);
  - JSON as text;
  - psycopg 3 and the URL mapping;
  - off, on and error;
  - the shutdown wait;
  - Postgres on Render because the free disk is wiped on each deploy.

  Add it to the index in `docs/adr/README.md`. In ADR 0010, add a dated note under the restart consequence pointing to 0011, without rewriting the record (the ADR README's rule). Verify: the links resolve, and the index has row 0011.
- [ ] 6.3 `docs/architecture.md`:
  - section 1: add `storage/` to the table and the diagram (`main --> storage --> runner`, no longer dashed), the new rule in the rules table, and the dependency notes;
  - section 4: the lifespan with the store, the shutdown wait and `/healthz`;
  - section 5: the saved row;
  - section 6: the storage tests and the SQLite-only rule;
  - section 7: step 9 is partly built.

  Verify: the mermaid diagram matches `package_imports` (a check by eye against the test's graph).
- [ ] 6.4 `docs/how-it-works.md`: a plain-language section "Saving hearings". It explains:
  - what is saved, and when;
  - the three storage states and what each means for a visitor;
  - what happens when the database is down;
  - that saved hearings can't be reopened on the site yet (#84);
  - "Not built yet".

  Fix the lines this change makes stale: `:274`, `:694`, `:768`, `:799`, `:853`, `:864`, `:927`, `:1106`. A restart still shows "not found" on the page until #84, so those lines say "saved, but not reopened yet", not "fixed". Verify: the section reads without code words, and `grep -n "step 9" docs/how-it-works.md` shows only accurate lines.
- [ ] 6.5 The other stale lines:
  - `README.md:141` (also: `DATABASE_URL` in the run-locally and settings parts; storage in the cost and safety section if it fits);
  - CLAUDE.md's Layout line `db.py, models.py   persistence (planned)` becomes `storage/` with its three files;
  - `docs/intent.md:78`;
  - `docs/roadmap.md`'s step 9 row (the PR link with #83);
  - `docs/design/hearing-page.md:134`;
  - the `runner.py` docstring (`:14-15`);
  - `hearing/records.py:137`.

  Then search all docs: `grep -rn "step 9\|planned\|db.py\|models.py\|in memory\|restart" README.md CLAUDE.md docs src --include=*.md --include=*.py`, and fix every line this PR makes stale (bug-report history and older verification files excepted). Verify: the search shows no stale line about saving.
- [ ] 6.6 Check Render's documented shutdown window before SIGKILL (Render docs). Write it in ADR 0011 next to the 20 s worst case. If it is under 25 s, lower `SAVE_WAIT_S` and say so. Verify: ADR 0011 names the window and its source.
- [ ] 6.7 `docs/bug-report.md`: log any bug found in this PR, each with a "Fix at" step. Verify: every new entry has a "Fix at" step, and none is ticked before the review confirms it.

## 7. Verification

- [ ] 7.1 Add a "Saving every ended hearing (#83, PR #<N>)" section to `docs/verification/step-9-saving.md`:
  - the planning (decisions from #27, this change);
  - the table row for the PR, and the branch row with "Merge: see PR #<N>";
  - the checks at merge: pytest and Node counts before and after, ruff, CI, `PROMPT_VERSION` unchanged;
  - what changed, file by file;
  - the measured row size;
  - the manual uvicorn check from 5.2;
  - the review.

  Update the opening paragraph ("So far…"), and the index row in `docs/verification/README.md` if it lists the PRs. Verify: every link resolves.

## 8. Review

- [ ] 8.1 Open the PR ("Closes #83") with CI green (test, docker, secrets). Verify: `gh pr checks` is all green, gitleaks included.
- [ ] 8.2 Independent fresh-session review with the review prompt in docs/status.md. Log its findings in docs/bug-report.md, fix them, then a re-check. Verify: the reviewer's verdict is READY TO MERGE, and the fixed bugs are ticked with the PR number.

## 9. Archive

- [ ] 9.1 Archive the OpenSpec change (`openspec archive save-hearings`) as the last commit: the new `storage` spec and the `runner` delta go into `openspec/specs/`. Verify: `openspec validate --specs --strict` passes, and `openspec/specs/storage/spec.md` has the Purpose from the delta.

## Workflow follow-up

- After merge: tick #83 in #27's checklist and in docs/status.md. No live check is needed beyond `/healthz` showing `"storage": "off"` on the live site.
