# Proposal

## Why

Every hearing lives only in the runner's memory, so a restart or a redeploy loses all of them, and Render redeploys on every merge (ADR 0010). CLAUDE.md requires that every finished hearing is persisted and can be reopened without running it again. This change saves every hearing once, when it ends, so #84 (reopen and export) and #85 (past hearings page) have something to read. Issue #83, step 9 part 2 of 4 (umbrella #27). Nothing on the pages changes yet, and there are no new routes.

## What Changes

- **A new setting, `DATABASE_URL`** (`SecretStr | None`, never logged). Unset or empty means storage is off and the app behaves exactly as today: no table, no file, no saving. A `postgres://` or `postgresql://` URL is rewritten to `postgresql+psycopg://` (psycopg 3). Tests and docs use SQLite URLs only.
- **A new package, `src/verdikt/storage/`**, laid out like the others:
  - `db.py`: the URL mapping, the engine (with connection timeouts), `create_all`, and a password-free form of the URL for messages;
  - `models.py`: the one table, `hearings` (SQLModel, `table=True`), with the columns fixed in design.md;
  - `store.py`: `HearingStore` with `save(ended)` and `load(id)`, and the building of a row from an ended hearing.
  - `load` exists only for the tests and for #84; nothing in the app calls it yet.
- **One table, created with `create_all` at startup.** No Alembic. ADR 0011 says why, and how a later column is added by hand.
- **The runner saves each hearing once, when it ends**, in all four end states: finished, failed, crashed and stopped.
  - The save runs in a worker thread (`asyncio.to_thread`), so it never blocks a stream or a hearing.
  - The runner takes an optional saver. With none, it behaves exactly as today.
  - The 20-hearing memory, the ids (`uuid4().hex`) and every existing runner rule are unchanged.
- **Shutdown waits for pending saves**, at most `SAVE_WAIT_S = 5` s after the hearings' own wait of up to 5 s, so the stopped hearings are saved before the app exits and shutdown can never hang.
- **Failures never stop the app:**
  - a database that can't be reached at startup gives a loud log line (with no password) and storage `error`; the app then runs without saving;
  - a save that fails at the end of a hearing is logged, and the hearing stays in memory, readable as before.
- **`/healthz`** stays 200 and adds `"storage": "on" | "off" | "error"`.
- **Secrets:** the saved row never holds the API key, and no log line holds the database password. Both are tested with fake values.
- **Dependencies:** `sqlmodel` and `psycopg[binary]`.
- **Docs:**
  - new ADR 0011 (storage), and a dated note in ADR 0010 about the restart line;
  - architecture.md, how-it-works.md, the roadmap's step 9 row, README, `.env.example` and CLAUDE.md's Layout (`storage/` replaces "db.py, models.py persistence (planned)");
  - the step 9 verification file;
  - every doc line this change makes stale.
- **Not in this change:** reopening a saved hearing or exporting it (#84), the past hearings page (#85), connecting the Render Postgres (after step 9), and checking against a real Postgres in Docker (#84).

## Capabilities

### New Capabilities
- `storage`: saving ended hearings to a database: the setting and its three states (off, on, error), the one table and its columns, saving once in every end state, what a failed save does, the shutdown wait, secrets never stored or logged, and the round trip back to the same events and result.

### Modified Capabilities
- `runner`: a hearing that ends is handed to the store once, without waiting; shutdown waits a bounded time for pending saves. The lifespan requirement also sets up the store and closes it after the runner, and `/healthz` (owned today by that requirement's "Pages still work" scenario) reports the storage state.

The `hearing` and `stream` specs do not change: the engine, its events and the routes stay as they are.

## Impact

- **Code:**
  - New: `src/verdikt/storage/__init__.py`, `db.py`, `models.py`, `store.py`.
  - Changed:
    - `config.py`: `database_url`;
    - `runner.py`: the ended-hearing snapshot, the optional saver, the save hook and the shutdown wait;
    - `main.py`: the lifespan opens the store, passes it to the runner, and disposes of it after the runner closes; `/healthz` adds the storage state.
  - The engine, the events, the routes and the pages do not change.
- **Tests:**
  - New: `tests/test_storage.py` (settings, URL mapping, table, save, load, round trips, secrets, failures) and runner and lifespan tests for the hook and the wait.
  - Changed:
    - `tests/conftest.py`: `DATABASE_URL` is cleared;
    - `tests/test_app.py`: the two exact `/healthz` replies;
    - `tests/test_architecture.py`: only `storage/` imports sqlmodel or sqlalchemy;
    - `tests/test_packages.py`: the storage package's re-exports.
- **CI:** a junk `DATABASE_URL` in the test job's env. The docker job is unchanged; it sets no URL, so storage is off and `/healthz` still answers 200.
- **APIs:** `/healthz` gains one field. No new routes.
- **Dependencies:** `sqlmodel`, `psycopg[binary]`; `uv.lock` updated.
- **Risks:**
  - The seed goes up to 2^32 − 1, which does not fit Postgres `INTEGER`, so the column is `BIGINT`.
  - SQLite in tests is not Postgres. The manual Postgres check is #84's.
  - A save thread that is still running at the end of the shutdown wait can't be cancelled. The engine's connection timeouts keep it short.
- No prompt text changes, so `PROMPT_VERSION` stays the same.
