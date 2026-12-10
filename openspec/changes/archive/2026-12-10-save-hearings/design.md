# Design

## Context

See proposal.md for why, and specs/storage and specs/runner for the rules. What exists today:

- **The runner (`src/verdikt/runner.py`)** holds every hearing in a `_Run`: id (`uuid4().hex`), `state`, `events` (a list of `RunnerEvent`, the engine's events plus the runner's own `HearingStopped`), `result` (`HearingResult | None`), and `ended`.
  - A hearing ends in one of four ways:
    - `_run` after the engine returns (finished or failed);
    - `_stop` from `_run`'s `except CancelledError` (stopped) or `except Exception` (crashed);
    - `_stop` from `_task_done`, for a task cancelled before its first step (B81);
    - `_stop` from `aclose()`, for a hearing that ignored its cancellation.
  - `_Run.end()` acts only the first time. After it, `add()` refuses new events, so the log is final once a hearing has ended.
- **Shutdown (`aclose`)** cancels the running hearings and waits at most `SHUTDOWN_WAIT_S = 5` s. Any hearing still not ended is then marked stopped.
- **The lifespan (`main.py`)** reads `Settings()` once and builds the client, the catalog and the runner. At shutdown it closes the runner, then the client.
  - `/healthz` returns `{"status": "ok"}`. No spec owns it, apart from the runner spec's "Pages still work" scenario.
  - `tests/test_app.py` checks the exact reply in two places (`test_healthz_reports_ok`, `test_pages_still_work_with_the_lifespan`). CI's docker job checks only for a 200 (`curl -f`).
- **The Dockerfile** runs `uvicorn ... --timeout-graceful-shutdown 10`. On SIGTERM, uvicorn first waits up to 10 s for open connections (live streams), then runs the lifespan's shutdown. So `aclose()` starts after that wait, not inside it.
- **Records:** every record and event is a frozen Pydantic model. The stream sends `event.model_dump_json()`.
  - PR #86 (B50) made `ParseResult` refuse contradictory states. Its review checked that this holds from `model_validate_json` and inside a saved `hearing_finished` event. The load path must therefore go through `model_validate_json`.
- **The seed** is `secrets.randbelow(2**32)`, at most 4 294 967 295. That is larger than Postgres `INTEGER` (2^31 − 1).
- **Tests:**
  - `tests/conftest.py` clears the model settings (`MODEL_SETTINGS`) and blocks every TCP connection and DNS lookup (`no_network`).
  - CI's test job sets junk values for those settings.
  - `tests/test_architecture.py` reads imports with `ast` and refuses import cycles and httpx outside `llm/`.

## Goals / Non-Goals

**Goals:**
- One place where a hearing ends in the runner, and the save hook sits there, so "saved exactly once" is true by construction.
- The store is plain sync code, testable without asyncio. Only the runner knows about threads.
- The load path is exactly `model_validate_json`, on the same bytes the stream sent.
- With `DATABASE_URL` unset, no storage code touches the disk, and every existing test passes unchanged, apart from the two exact `/healthz` replies.

**Non-Goals:**
- Reading saved hearings anywhere in the app: no route, no page, no fallback from memory to the database. That is #84 and #85.
- Retrying a failed save, queueing saves while the database is down, or reconnecting after an `error` start.
- Migrations. `create_all` only creates a missing table. It never alters one.
- Testing against Postgres. That check is manual and belongs to #84.

## Decisions

### D1. Layout: a `storage/` package, with `runner.py` unaware of it

```
src/verdikt/storage/
  __init__.py   re-exports: StorageState, HearingStore, SavedHearing, open_store
  db.py         engine_url (the postgres mapping), make_engine, hidden_url, redact
  models.py     HearingRow, the one table (SQLModel, table=True), STORAGE_VERSION = 1
  store.py      HearingStore (save, load, close), row_from (an ended hearing -> a row),
                SavedHearing (what load returns), EventLog, open_store (used by the lifespan)
```

- **Why a package, not the two single files CLAUDE.md lists:**
  - there are three jobs (the engine and its URL, the table, saving and loading), so it follows the rule "one folder per job, a few files inside", like `llm/` and `lineup/`;
  - the file names `db.py` and `models.py` stay, as issue #83 says;
  - CLAUDE.md's Layout line becomes `storage/` with its three files, and loses "(planned)".
- **Direction of imports:** `main → storage → runner → hearing`.
  - `runner.py` defines what it hands over, and never imports `storage`:
    - `EndedHearing`, a frozen dataclass;
    - `HearingSaver`, a Protocol with one sync method, `save(ended) -> None`.
  - `storage` imports `RunnerEvent` and `EndedHearing` from `runner`, and `HearingResult` from `hearing`.
  - This keeps the import graph free of cycles, and the runner's tests can use a tiny recording saver with no database.
- **A new architecture rule:** only `storage/` imports `sqlmodel` or `sqlalchemy`.
  - It is checked in `tests/test_architecture.py`, like the httpx rule.
  - It has a bad example that must fail.
  - It goes in architecture.md's rules table.

### D2. The table: `hearings`, one row per ended hearing

These names are fixed before merge. "Null" means the column may be empty.

| Column | SQL type (SQLAlchemy) | Null | Value |
|---|---|---|---|
| `id` | `VARCHAR(32)`, primary key | no | The runner's id, `uuid4().hex` |
| `created_at` | `TIMESTAMP WITH TIME ZONE` (`DateTime(timezone=True)`) | no | UTC, when `start()` created the hearing, after its lineup was drawn |
| `ended_at` | `TIMESTAMP WITH TIME ZONE` | no | UTC, when the hearing ended (D4) |
| `state` | `VARCHAR(16)` | no | `finished`, `failed`, `crashed` or `stopped` (`RunState`) |
| `mode` | `VARCHAR(16)` | no | `multi` or `single` |
| `seed` | `BIGINT` | no | The lineup's seed. `BIGINT`, because seeds go up to 2^32 − 1 |
| `prompt_version` | `VARCHAR` | no | See below |
| `case_id` | `VARCHAR` | no | The runner's case id, `charge_sheet.case_id`, the same value the engine writes in `result.case_id` |
| `simulated` | `BOOLEAN` | no | `settings.demo_mode`, the same test `get_client` uses to pick the fake client |
| `total_input_tokens` | `INTEGER` | yes | `result.total_input_tokens`; null without a result |
| `total_output_tokens` | `INTEGER` | yes | `result.total_output_tokens`; null without a result |
| `total_cost_usd` | `DOUBLE PRECISION` (`Float`) | yes | `result.total_cost_usd`; null without a result |
| `cost_complete` | `BOOLEAN` | yes | `result.cost_complete`; null without a result |
| `ruling_counts` | `JSON` | yes | `{"JUSTIFIED": 2, "NOT JUSTIFIED": 1, "not given": 0}`, in the case's order, from `result.count`. Null when there is no count (failed, crashed, stopped) |
| `event_count` | `INTEGER` | no | `len(events)` |
| `events` | `TEXT` | no | A JSON array of every event, each exactly as streamed (D3) |
| `result` | `TEXT` | yes | `HearingResult.model_dump_json()`; null for crashed and stopped hearings |
| `storage_version` | `INTEGER` | no | `1`. Raised when the meaning of a column changes (ADR 0011) |

- **Where mode, seed and prompt_version come from:**
  - mode and seed always come from the lineup the runner drew. The engine copies them from the same lineup into `hearing_started` and the result, so they are equal; a test checks it.
  - `prompt_version` comes from the `hearing_started` event, as issue #83 says.
  - A hearing cancelled before its first step (the B81 path) has no `hearing_started`. Then `prompt_version` is the current `PROMPT_VERSION`, the same constant the engine would have written.
- **Verdict names never appear as column names.** They are keys inside `ruling_counts` only, so a change to the case's verdict list never needs a new column. The key `"not given"` has the same wording as the count shown on the page.
- **No index besides the primary key.** #85 lists at most a few hundred rows. If an index is needed later, it is added by hand, as ADR 0011 describes.

### D3. `events` and `result` are JSON stored as text; `ruling_counts` is a JSON column

- **Saving:**
  - `events` is `EventLog(list(ended.events)).model_dump_json()`, where `EventLog` is `RootModel[list[RunnerEvent]]`;
  - `result` is `result.model_dump_json()`.
- **Loading:**
  - `EventLog.model_validate_json(row.events).root`;
  - `HearingResult.model_validate_json(row.result)`.

  So the load path is exactly `model_validate_json`, with every validator PR #86 added (storage spec: "A broken row is refused").
- **Why text and not a JSON column for these two:**
  - The bytes stored are the bytes produced by the same serializer the stream uses, so "exactly as streamed" can be tested item by item. #84's export can also hand the text back unchanged.
  - With a JSON column the driver parses the text into dicts, and loading becomes `model_validate(dict)` (Python mode), not JSON mode. That is not the path PR #86's review checked.
  - Postgres `JSONB` reorders keys and drops duplicates. Plain `JSON` on Postgres and on SQLite behave differently again. Text behaves the same everywhere.
  - Cost: no SQL queries inside events. None are needed, because the summary columns cover #85.
- **Why `ruling_counts` is a JSON column:** it is a small dict for #85's list page. It is not a record that needs validating, and its JSON type lets #85 read it without decoding.

### D4. One end point in the runner, one save per hearing

- **One method ends a hearing:** a new `HearingRunner._end(run, state)` is the only caller of `run.end(state)`. `_run` calls it for finished and failed, and `_stop` calls it for crashed and stopped. If the run had already ended, it does nothing.
- **What happens the first time it runs:**
  - it records `ended_at`;
  - with a saver, it builds an `EndedHearing` in the event loop, holding a tuple copy of the events (cheap; the models are frozen);
  - it starts `asyncio.create_task(self._save(ended))`, kept in `self._saves: dict[Task, str]` (task -> id) until done.
- **`_save`** awaits `asyncio.to_thread(saver.save, ended)` inside `try/except Exception`, and logs a failure with the id (D7).
  - Turning the events into JSON and writing to the database both happen in the thread, so a large hearing never blocks the event loop.
- **Why the hook sits at `_end` and not at `_release`:** a hearing that ignores its cancellation is marked stopped in `aclose()`, but it is not released until its task really finishes, which may be never. Its save must start when it ends.
- **`_run`** sets `run.result` before calling `_end`, so the snapshot holds the result.
- **The runner's shape stays the same:** `_Run` gains `created_at`, `mode` and `seed`. `HearingRunner.__init__` gains `saver: HearingSaver | None = None` and `save_wait_s: float = SAVE_WAIT_S`. Everything else stays as it is, including the memory of 20 hearings, the ids and the slots.

### D5. The shutdown wait: `SAVE_WAIT_S = 5` s, after the hearings' 5 s

`aclose()` does what it does today: cancel the hearings, wait up to `SHUTDOWN_WAIT_S`, and stop the ones still running. Each of those is handed to `_end`, which starts its save. Then:

```
if self._saves:
    done, pending = await asyncio.wait(self._saves, timeout=self._save_wait_s)
    for each pending task: log.warning("Hearing %s was not saved before shutdown", id)
```

- **Worst case for `aclose()`:** about 10 s (5 + 5).
- **Worst case for a whole stop:** uvicorn's 10 s for open streams, then `aclose()`, so about 20 s. That is under Render's shutdown window, documented as a 30 s default before SIGKILL; task 6.6 confirms it.
- **Correction to the issue:** issue #83 says "within the 10 s graceful shutdown". The lifespan's shutdown runs after uvicorn's 10 s, not inside it. The issue's wording is updated (task 6.1).
- **With no pending save,** `asyncio.wait` is skipped, so shutdown never waits for nothing.
- **A thread can't be cancelled.** A save thread still running after the wait keeps running. The engine's timeouts (D6) bound it to a few seconds, and Python's own exit waits for it. Render's SIGKILL is the last stop.

### D6. The engine, the URL and the driver

- **Driver:** `psycopg[binary]` (psycopg 3), dialect `postgresql+psycopg`.
  - It is the current Postgres driver for SQLAlchemy 2.x, and its binary wheel needs no system libpq, so the slim image needs no new apt packages.
  - psycopg2 is in maintenance mode. asyncpg would need async SQLAlchemy, and decision 5 says sync.
- **The URL mapping (`engine_url`):**
  - the URL is parsed with SQLAlchemy's `make_url`;
  - if its driver name is `postgres` or `postgresql`, it becomes `url.set(drivername="postgresql+psycopg")`;
  - anything else is used unchanged, including SQLite and an explicit `postgresql+psycopg`.

  `URL.set` keeps the user, the password (special characters included), the host, the port, the database and the query exactly as they were. SQLAlchemy 2 refuses `postgres://` outright, and Render hands out `postgresql://`, which would pick psycopg2, so both forms are mapped.
- **Engine options (`make_engine`):**
  - `echo=False`, so SQL and its parameters are never logged;
  - `pool_pre_ping=True`: Render's Postgres closes idle connections, and the free instance sleeps;
  - `pool_timeout=5`;
  - SQLite: `connect_args={"check_same_thread": False, "timeout": 5}`;
  - Postgres: `connect_args={"connect_timeout": 5, "options": "-c statement_timeout=5000"}`.

  Every way a save can block is bounded at about 5 s.
- **SQLite returns naive datetimes** (it stores no time zone), so `load` treats a naive value as UTC. Postgres `timestamptz` returns aware values.

### D7. Secrets in logs and rows

- **The setting:** `database_url: SecretStr | None = None` in `Settings`. The existing `env_ignore_empty=True` already turns an empty value into `None`. `repr(settings)` shows `SecretStr('**********')`.
- **`hidden_url(url)`** is `url.render_as_string(hide_password=True)`. It is the only form of the URL that may appear in a message.
- **`redact(text, raw)`** replaces each of these with `***`: the raw URL string, the parsed password, and its URL-quoted form.
  - Every storage log line that holds error text goes through it: the startup failure and a failed save.
  - Tracebacks are formatted with `traceback.format_exception` and then redacted, rather than written with `log.exception`, so the chained messages are redacted too.
- **What the tests use** (no Postgres URL with a password in the repo, so gitleaks stays quiet):
  - SQLite refuses a URL that has a user and password (`ArgumentError` at `create_engine`), so a real startup failure with a fake password is possible offline. The URL is built in the test from parts (`"sqlite://user:" + password + "@/x.db"`).
  - A monkeypatched `create_all`, and a failing save, raise an error whose message holds the full raw URL. This checks that `redact` really runs.
- **The row never holds settings:** `row_from` reads only the `EndedHearing`. The engine's `AttemptRecord.error` already never holds the key (llm spec). A test runs a demo hearing with a fake key in settings, saves it, and searches every column's text.

### D8. Storage state and the lifespan

- **`open_store(settings)`** is async, in `store.py`, and returns `(HearingStore | None, StorageState)`:
  - no URL: `(None, OFF)`, with nothing imported or touched on disk beyond the modules;
  - otherwise `make_engine`, then `await asyncio.to_thread(SQLModel.metadata.create_all, engine)`, giving `(HearingStore(engine), ON)`;
  - any `Exception`: log one redacted error line with the hidden URL, dispose of the engine if it was made, and return `(None, ERROR)`.
- **The lifespan**:
  - stores the state on `app.state.storage` and passes the store to `HearingRunner(..., saver=store)`;
  - at shutdown: `await runner.aclose()`, then `await asyncio.to_thread(store.close)` (`engine.dispose()`) when there is a store, then `await client.aclose()`.
- **`/healthz`** returns `{"status": "ok", "storage": app.state.storage}`.
- **The state is decided once, at startup.** A later failed save shows only in the log. `/healthz` reports how the app started, and the log says how each save went. Making `/healthz` change after failed saves would need a policy (how many failures, for how long) that no one asked for.
- **`StorageState`** is a `StrEnum`: `on`, `off`, `error`.

### D9. The store: insert once, load for tests and #84

- **`HearingStore.save(ended)`** builds the row with `row_from` and inserts it with `Session.add` and `commit`. It does no upsert. A second save of the same id would raise `IntegrityError`, which is logged as a failed save. The runner never saves twice, so that only happens if there is a bug.
  - `save` catches every `Exception` itself, logs it once with the hearing's id and the redacted text (D7), and returns. Only the store knows the URL, so only the store can redact it.
  - The runner's `_save` still has its own `except Exception`, for other savers (the test fakes) and for bugs. It logs the id and the exception's type, never its text.
- **`HearingStore.load(id) -> SavedHearing | None`:**
  - `SavedHearing` is a frozen Pydantic model with every column, with `events: list[RunnerEvent]` and `result: HearingResult | None`, both parsed as in D3;
  - an unknown `storage_version` raises a `ValueError` that names it;
  - nothing in the app calls `load` (#84 will). Its docstring says so.

### D10. Tests and CI

- **Unit tests** in `tests/test_storage.py`:
  - settings;
  - `engine_url` (both Postgres forms, SQLite, an explicit driver), checked through `make_url`, with no connection made;
  - `hidden_url` and `redact`;
  - `row_from` for each state, through a runner with the fake client and a SQLite file in `tmp_path`;
  - the column list and types (including `BIGINT` for `seed`), and that no column is named after a verdict;
  - save, load and the round trips;
  - a broken row is refused;
  - the secrets tests.
- **Runner tests** use a recording saver, and a saver blocked on a `threading.Event`, for the hook, the slow save and the shutdown wait.
- **Lifespan tests** use `monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path}/v.db")`, and a missing folder for `error`.
- **`tests/conftest.py`:** the tuple is renamed `CLEARED_SETTINGS`, since `DATABASE_URL` is not a model setting (two uses, both in conftest), and `DATABASE_URL` is added.
- **CI:** `DATABASE_URL: junk-database-url-for-ci`. If any test read it, startup would log an error and `/healthz` would say `error`, so the exact `/healthz` "off" test fails. A missed clear therefore shows up, and nothing else breaks.
- **SQLite needs no sockets,** so `no_network` stays as it is. No test makes a Postgres engine connect: psycopg's C library would bypass the Python socket block, so only URL parsing is tested for Postgres.

## Risks / Trade-offs

- [SQLite in tests, Postgres in production: SQL types, time zones and concurrency differ] → Only portable types are used (D2). Times are normalized to UTC on load. #84 runs a manual check against Postgres in Docker before Render's Postgres is connected.
- [A save thread outlives the shutdown wait] → The engine timeouts bound it (D6). Unsaved ids are logged. Render's SIGKILL is the last stop.
- [`create_all` never alters an existing table, so a later column is silently missing] → ADR 0011 gives the manual steps: `ALTER TABLE` by hand, a default for old rows, a `storage_version` bump, and a load that accepts the older version. Startup does not check the columns. That is left to the PR that adds a column.
- [The database is down for good: hearings are run but never saved] → `/healthz` says `error` at startup, and each failed save is logged with its id. The memory of 20 hearings still serves the pages as today.
- [Disk use: a hearing's events with every text piece are large] → A demo hearing is about a few hundred kB of JSON (to be measured in task 3.6 and written in the verification file). Render's free Postgres has 1 GB, so thousands of hearings fit. Pruning old rows is not in scope.
- [The issue says "within the 10 s graceful shutdown"] → Corrected in D5. The real bound is about 20 s for a whole stop, under Render's window.
- [`psycopg[binary]` adds about 10 MB to the image] → Accepted. The docker job checks the image still builds and starts.

## Migration Plan

1. Merge with `DATABASE_URL` unset on Render: storage is `off`, and the live site behaves as today. `/healthz` gains `"storage": "off"`. CI's docker check needs only the 200.
2. Locally, `DATABASE_URL=sqlite:///verdikt.db uv run uvicorn verdikt.main:app` saves hearings to a file. `*.db` is already in `.gitignore`.
3. Render's Postgres is connected in a later PR (umbrella #27, "After step 9"), after #84's manual Postgres check.
4. Rollback: unset `DATABASE_URL` (storage `off`), or revert the PR. Saved rows stay in the database and nothing reads them.

## Open Questions

- Render's exact shutdown window before SIGKILL. The design assumes the documented default of 30 s. If it is shorter, only `SAVE_WAIT_S` changes (task 6.6).
