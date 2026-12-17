# 0011. Saving every ended hearing to a database

- **Status:** Accepted
- **Date:** 2026-12-10 (issue [#83](https://github.com/SZ-io/Verdikt/issues/83), OpenSpec change
  `save-hearings`; decisions from the step 9 survey, umbrella
  [#27](https://github.com/SZ-io/Verdikt/issues/27))

## Context

The runner keeps hearings only in memory ([0010](0010-in-memory-hearing-runner.md)), so a restart
or a redeploy loses every one. Render redeploys on every merge, and its free plan's disk is
wiped on each deploy, so a SQLite file there would not survive either. CLAUDE.md requires that
every finished hearing is saved and can be reopened without running it again. Reopening (#84)
and the past hearings page (#85) come later. This decision is about saving. It also has to keep
the app working when no database is set, and when the database fails.

## Decision

- **Optional, by one setting.** `DATABASE_URL` (a `SecretStr`, never logged). Unset or empty:
  storage is *off*, and the app works exactly as before. The URL can't be used at startup
  (unreachable, malformed, an unsupported scheme): one loud `STORAGE ERROR` log line with the
  password hidden, storage is *error*, and the app runs without saving. `/healthz` stays 200
  and reports `"storage": "on" | "off" | "error"`, decided once at startup.
- **Postgres in production, SQLite locally and in tests.** A `postgres://` or `postgresql://`
  URL is used with psycopg 3 (`postgresql+psycopg`, the `psycopg[binary]` wheel, so the slim
  image needs no system packages). A SQLite file URL is used as it is. Any other scheme, and
  in-memory SQLite, is refused by name. Tests use SQLite files only. psycopg connects through
  its own C library, which the tests' network block can't stop, so no test opens a Postgres
  connection.
- **One table, `hearings`, one row per hearing.** Summary columns (id, times, state, mode,
  seed, prompt version, case id, simulated, token and cost totals, `ruling_counts`, event count,
  `storage_version`), plus the events and the result. The columns are listed in the change's
  design (D2). Verdict names are keys inside `ruling_counts`, never column names. The seed is
  `BIGINT`, because seeds go up to 2^32 − 1.
- **Events and result as JSON text.** Each is written by Pydantic and read back with
  `model_validate_json`, the same path the live stream and PR #86's checks use, so a saved
  record that breaks a rule is refused when loaded. The text is the same on SQLite and
  Postgres (JSONB would reorder keys), and the events are byte for byte what the stream sent.
- **Saved once, when a hearing ends, in every end state** (finished, failed, crashed,
  stopped). The runner hands the ended hearing to the store from one place, so it is saved
  exactly once, even when a hearing that ignored its cancellation finishes after shutdown
  already saved it as stopped. A save never makes a hearing or a reader wait: sync SQLModel,
  run in a worker thread with `asyncio.to_thread`. A failed save is logged with the hearing's id
  and the hearing stays in memory as before.
- **A bounded shutdown.** After cancelling running hearings (up to 5 s), the runner waits at
  most `SAVE_WAIT_S = 5` s for pending saves, then logs the id of any save still running.
  uvicorn first waits up to 10 s for open streams, so a whole stop takes about 20 s at worst.
  Render waits a shutdown delay after SIGTERM, 30 s by default (up to 300 s with
  `maxShutdownDelaySeconds`), then sends SIGKILL (render.com, "How Render handles zero-downtime
  deploys"). The database calls themselves are capped at about 5 s each (connect, pool wait,
  statement, locked file), so a save thread still running when the wait ends finishes soon
  after.
- **`create_all` at startup, no Alembic.** It creates the table when it is missing and never
  changes one that exists.
- **No other change.** The memory of 20 hearings and the `uuid4().hex` ids are unchanged, and
  nothing in the app reads saved hearings yet (#84).

### Adding a column later

`create_all` will not add it. By hand, in the PR that needs it:

1. Add the field to `HearingRow` with a default, so old rows are still valid.
2. Run `ALTER TABLE hearings ADD COLUMN <name> <type> [DEFAULT ...]` on each database by hand
   (Neon's SQL editor for the live site; a local SQLite file can simply be deleted).
3. If the meaning of a column changes, raise `STORAGE_VERSION`, and make `load` accept the
   older version (or refuse it by name, as it does now for any unknown version).
4. Say so in the PR and in the verification file.

### Production database

*Note, 2026-12-16 (issue [#107](https://github.com/SZ-io/Verdikt/issues/107)):* the live site is
connected to Postgres on Neon's free plan, in Frankfurt (AWS Europe Central 1), the same region
as the Render service. No code changed.

- **Use the direct host, not the pooled one** (`-pooler` in its name). The app sends
  `statement_timeout` as a startup option, which PgBouncer's transaction pooler is reported to
  reject (not tried here). psycopg 3 also prepares statements.
- **What a keep-alive pinger may request.** `/healthz` and `/` don't query the database, so a
  pinger may request them without keeping Neon awake. Never ping `/hearings`: it queries the
  database, and would use up most of the free plan's 100 compute-hours a month. A pinger must
  send GET: HEAD on `/` and `/healthz` returns 405 (B126, deferred by the owner).
- **After a failed start, restart.** If the database can't be opened at startup, storage stays
  "error" until the next restart, as the [storage spec](../../openspec/specs/storage/spec.md)
  says. `/healthz` shows it.

## Alternatives considered

- **Alembic migrations:** rejected for now. One table that rarely changes, in a course project.
  Migrations add tooling and a startup step to test. The manual steps above are enough for
  a column or two.
- **A row per event, or a table per record type:** rejected. Nothing queries inside the events,
  and one row reads back in one step, equal to what the runner held.
- **JSON (or JSONB) columns for events and result:** rejected. Loading would go through Python
  dicts instead of `model_validate_json`, and Postgres would change the text.
- **Async SQLAlchemy (asyncpg):** rejected. CLAUDE.md names sync SQLModel, and one worker
  thread per save at the end of a hearing is cheap.
- **Saving as a hearing runs:** rejected. It means more writes and partial rows, and nothing
  reads a running hearing from the database.
- **A SQLite file on Render's disk:** rejected. The free plan's disk is wiped on each deploy.

## Consequences

- Good: a hearing outlives a restart once `DATABASE_URL` is set, and #84 and #85 can read it.
- Good: with no URL, or a broken one, the site works as before. `/healthz` and the log say
  which case it is.
- Good: every rule is tested offline on SQLite, including the round trip of all four end states.
- Bad: tests never touch Postgres. #84 runs a manual check against Postgres in Docker before
  Render's database is connected.
- Bad: a save that fails is not retried. Its hearing stays in memory only, so it is lost at the
  next restart. The log names its id.
- Bad: on the live site, a restart still shows "Hearing not found" for an old link until #84
  reopens saved hearings. Saved, but not reopened yet.
  *Note, 2026-12-10 (PR for #84):* saved hearings are now read back. The page, the event stream
  and a new JSON export look in memory first and then in the store (`reopen.py`), through
  `HearingStore.find`, which reports a damaged row or a database that can't be read without
  crashing (500 and 503). The not-found text now follows the storage state (B135). Checked once
  by hand against Postgres 17 in Docker. See the `reopen-hearings` change in
  `openspec/changes/` (archived after merge).
  *Note, 2026-12-14 (PR #89 for #85):* the saved hearings are now listed too, at `/hearings`,
  newest first, 20 a page. The list reads only the summary columns this decision added
  (`HearingStore.summaries`, never `events` or `result`), and skips rows of another
  `storage_version` or a state that isn't an ending. So the summary columns paid off as planned:
  the list never parses a hearing's events. Checked once by hand against Postgres 17 in Docker.
  See the `past-hearings` change in `openspec/changes/` (archived after merge).
- Bad: `/healthz` shows how the app started, not how the last save went.
- Bad: the app configures no logging, so only warnings and errors from storage (the startup
  error, a failed save, a save cut off at shutdown) reach the host's log, through Python's
  default handler. The "storage is on" and "storage is off" lines are not shown.
