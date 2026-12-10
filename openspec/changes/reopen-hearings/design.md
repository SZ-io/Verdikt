# Design

## Context

- **What exists after #83:**
  - The runner keeps running hearings and the last 20 that ended in memory (`KEEP_FINISHED_HEARINGS`).
  - With `DATABASE_URL` set (storage "on"), each hearing is saved once when it ends, as one `hearings` row.
  - `HearingStore.load(id)` reads a row back through `model_validate_json`. It raises `ValidationError` for a broken row, `ValueError` for an unknown `storage_version`, and lets database errors through. Only tests call it.
- **The routes:**
  - `GET /hearings/{id}` (page) and `GET /hearings/{id}/events` (stream) ask only the runner. An id it does not hold gets 404: HTML on the page, JSON on the stream.
  - Both 404s use `LABELS.not_found_body`, which says hearings are kept in memory only (B135).
- **The page's scripts** rebuild the whole page from the event list. A replayed list and a live one give the same page (page spec, "Replay gives the same page as live"). So a saved hearing needs no new page: the same page, fed the saved events, draws it.
- **The rules this change must keep** (owner's step 9 decisions):
  - Without `DATABASE_URL`, the app behaves as today.
  - `runner.py` never imports `storage/`.
  - The 20-hearing memory is unchanged.
  - Nothing loaded from the store skips validation.
  - A storage error never crashes a request or the app.

## Goals / Non-Goals

**Goals:**
- After a restart, a saved hearing in any end state (finished, failed, crashed, stopped) reopens on its page and replays as if live.
- The stream of a saved hearing behaves exactly like the stream of an ended hearing in memory, including `Last-Event-ID`, 204 and 400.
- An honest not-found text for each storage state.
- A JSON export of an ended hearing, the same whether it comes from memory or from the store.
- Safe replies for a saved row that can't be read and for a database that can't be reached.

**Non-Goals:**
- A list of past hearings (#85).
- Putting a reopened hearing back into the runner's memory, or caching rows.
- Deleting or editing saved hearings.
- Exporting a running hearing, or any format other than JSON.
- Any change to the engine, the events, the table or `STORAGE_VERSION`.

## Decisions

### D1. A new module, `reopen.py`, joins memory and store; the runner stays unaware

`src/verdikt/reopen.py` is the one place that knows both the runner and the store.

- **`async find_hearing(runner, store, hearing_id) -> FoundHearing`**:
  1. asks the runner first;
  2. if the runner does not hold the id and `store` is not `None`, calls `store.find(id)` in a worker thread (`asyncio.to_thread`), the same way saves run;
  3. raises `HearingNotFound` when neither has it.

  `UnreadableHearing` and `StorageUnavailable` from the store pass through to the route.
- **`FoundHearing`** has:
  - `running: bool`;
  - `follow(start) -> AsyncIterator[RunnerEvent]`: the runner's reader for a hearing in memory, or a small async generator over the saved list for a saved one;
  - `export() -> HearingExport | None`: `None` while running.
- **`HearingExport`** is a frozen Pydantic model: `id, state, created_at, ended_at, events, result` (D5).

Why a module and not more code in `main.py`: `main.py` is already the routes plus the SSE plumbing. The lookup order and the export shape are rules of their own, tested without HTTP.

Why not in `storage/`: the export also comes from memory, and `storage/` should stay "save and read rows".

Why not in the runner: the runner must not import `storage/` (architecture test).

The import graph becomes `main → reopen → {runner, storage}`, with `storage → runner` as before. No cycle.

**Alternative rejected:** loading a saved hearing back into the runner (a "rehydrated" `_Run`). It would touch the 20-hearing memory and the runner's rules, against the owner's decisions.

### D2. `HearingStore.find(id)`: a load that never lets an error escape untyped

`load` stays as it is: tests use it, and it is the strict form. A new method wraps it:

```python
def find(self, hearing_id: str) -> SavedHearing | None:
    """None for an unknown id. UnreadableHearing for a row that fails validation or has an
    unknown storage_version. StorageUnavailable for any other error (the database can't be
    reached, the table is missing). Each error is logged once, with the id, redacted."""
```

- `UnreadableHearing` and `StorageUnavailable` are new exceptions in `storage/store.py`, re-exported by the package.
  - `ValidationError` and `ValueError` map to `UnreadableHearing`.
  - Any other `Exception` maps to `StorageUnavailable`.
- The log line goes through `redact`, as a failed save's does, so no password reaches the log, even in a driver's error text.
- Only `storage/` imports sqlalchemy, so the routes cannot catch `OperationalError` themselves. Typed errors from the store keep that rule.
- The page route also calls `find` (D3), so a broken row is reported on the page at once, not halfway through the stream.

### D3. The routes: the order of checks stays, the lookup gets a second place

- **Page (`GET /hearings/{id}`):**
  - becomes `async def`, because it awaits `find_hearing`;
  - found (running, ended in memory, or saved): 200 with today's page;
  - not found: 404 HTML not-found page (D4);
  - unreadable: 500 HTML error page;
  - unavailable: 503 HTML error page with `Retry-After: 30`.

  The error pages reuse `not_found.html`'s empty-state partial with another title and body. The template is renamed to `message.html`, since it is no longer only for "not found".
- **Events (`GET /hearings/{id}/events`), `open_stream`:**
  1. the `Last-Event-ID` check (400) runs first, before any lookup, as today, and the same with storage on;
  2. then `find_hearing`. A miss gives a JSON 404 with D4's text; unreadable gives a JSON 500; unavailable gives a JSON 503 with `Retry-After: 30`;
  3. then the 204 check, exactly as today: for a hearing that is not running, read the first event from `start`, and if there is none, 204. A saved hearing is never running, so it always takes this path.

  The rest (`_Stream`, `_event_stream`, keep-alive, `EventStreamResponse`) does not change. A saved hearing's reader is an async generator over a list, so it ends at once after its last event, and closing it early is harmless.
- **Export (`GET /hearings/{id}/export.json`):** D5.

The status codes are decided before any body is sent, on all three routes.

### D4. Two not-found texts, chosen by the storage state

| Storage state | Text (`labels.py`) |
| --- | --- |
| off | `not_found_body`, unchanged: "No hearing with that id. Hearings are kept in memory only, so it may have been dropped or lost when the site restarted." |
| error | the same `not_found_body`: in this run nothing is saved or read, so "kept in memory only" is true for what the visitor can reach |
| on | new `not_found_body_saved`: "No hearing with that id. Check that the link is complete and correct." |

- `build_not_found_data(storage)` takes the state and picks the body.
- `main.py`'s `NOT_FOUND_MESSAGE` constant goes. The events and export routes take the same text from the same function, so the HTML and the JSON 404 never differ.
- The storage-on text does not say "it may have been lost". With storage on, every hearing that ends is saved. The one case where an id is briefly not found is the race in Risks, and a reload fixes it.

Error texts (new, `labels.py`), used by the HTML pages and the JSON `detail`:

- `reopen_unreadable_title` "Hearing can't be shown" / `reopen_unreadable_body` "This hearing was saved, but its record could not be read, so it can't be shown."
- `reopen_unavailable_title` "Saved hearings unavailable" / `reopen_unavailable_body` "Saved hearings can't be reached right now. Try again in a few minutes."

The not-found title "Hearing not found" stays.

### D5. The export: six fields, a download, the same bytes from memory or store

`GET /hearings/{id}/export.json`:

| Case | Reply |
| --- | --- |
| ended, in memory or saved | 200 `application/json`, `Content-Disposition: attachment; filename="verdikt-hearing-<id>.json"` |
| running | 409 JSON `{"detail": "The hearing is still running. It can be exported once it has ended."}` |
| unknown | 404 JSON with D4's text |
| saved but unreadable / store unavailable | 500 / 503 (+ `Retry-After: 30`) JSON, D4's texts |

The body is `HearingExport.model_dump_json()`:

```json
{
  "id": "<32 hex>",
  "state": "finished | failed | crashed | stopped",
  "created_at": "2026-12-10T09:00:00.123456Z",
  "ended_at": "2026-12-10T09:00:14.654321Z",
  "events": [ { "type": "hearing_started", ... }, ... ],
  "result": { ...HearingResult... } | null
}
```

- **`events`:** each item is exactly the `data` the event stream sends for that event, in order.
- **`result`:** the engine's `HearingResult`, or `null` for crashed and stopped.
- **Times:** UTC, both sources.

Why these six and not the saved row:
- The row's other columns (totals, `ruling_counts`, mode, seed, prompt version, `event_count`) are copies of what `events` and `result` already hold, kept for #85's list.
- `storage_version` is a detail of the table.
- The same six can be built from memory, so the export does not depend on storage being on.
- Mode, seed and prompt version are in the first event, `hearing_started`.

The 409 message is an API message, like the 403 and 503 ones, so it lives in `main.py` with them. Only the words a page shows live in `labels.py`.

Same from memory or store: the export of a hearing read from the runner and the export of the same hearing read from a new app on the same SQLite file are byte-equal. A test checks this.

- The times survive the database: the store reads them back as aware UTC (`_utc`).
- The events and the result come back through the same models from the same JSON.

### D6. The runner records `ended_at` and gives out a snapshot

- `_Run` gains `ended_at: datetime | None`, set in `_end` when the hearing really ends.
- `_end`'s `EndedHearing` building moves into `_snapshot(run)`. The saver and the new `snapshot(id)` use the same function, so the export from memory and the saved row hold the same values.
- **`snapshot(id) -> EndedHearing | None`:**
  - raises `UnknownHearing` for an id the runner does not hold, like `status`;
  - returns `None` while running.

  It builds a new frozen `EndedHearing` each call.

The runner still imports nothing from `storage/`. Memory, limits and shutdown are unchanged.

### D7. The download link: in the template, hidden, shown by the script on the final event

- `hearing.html` gets, after the totals: `<p class="export" data-field="export" hidden><a href="{{ data.export_url }}" download>{{ data.words.export_link }}</a></p>`.
- `export_link` = "Download this hearing (JSON)".
- `build_page_data` adds `export_url` = `/hearings/<id>/export.json`.
- **The script:**
  - `view.js` adds `exportShown: state.ended`;
  - `render.js` sets the element's `hidden` from it;
  - `state.ended` is already true after any final event (`hearing_finished`, `hearing_failed`, `hearing_stopped`), and stays false on a lost connection;
  - no new state, and no change to the reducer or the handlers.

Why the script and not only the server: the server knows only the state at page load. A visitor watching a live hearing would never see the link appear without reloading. With the script, a live hearing, an ended one in memory and a reopened one all show the link exactly when their final event is applied.

Issue #84 says "no change to the page's scripts". This is the one small exception, approved by the owner.

A reopened hearing's page is ended at load. A server-rendered link would work there too. The hidden-then-shown link keeps one rule for every case and stays covered by the Node tests.

### D8. Tests: two apps on one SQLite file is "a restart"

- **A restart in tests:**
  1. Open `TestClient(app)` with `DATABASE_URL=sqlite:///<tmp_path>/v.db`;
  2. run a demo hearing to its end;
  3. leave the client (the lifespan closes; pending saves are waited for);
  4. open a second `TestClient(app)` on the same file.

  The second app's runner is empty, so every read goes to the store.
- **Stopped and crashed hearings:**
  - a stopped hearing is made by leaving the first client while a hearing's models are held;
  - a crashed one, by a client that raises a non-model error.
- **Unreadable rows** are made with plain SQL on the file: an invalid result JSON, and `storage_version` 2.
- **An unavailable store:**
  - a store whose table was dropped after startup;
  - a monkeypatched `find` path that raises an error whose text holds a fake password built from parts.
- **No real Postgres:**
  - no test opens a Postgres connection;
  - no test or doc holds a Postgres URL with a user and password (gitleaks);
  - the Postgres check is manual (task 7.2).

### D9. The manual Postgres check

Docker 29.9.2 is installed on the build machine. The owner allowed the builder to start Docker Desktop and run the check (task 7.2), with one named throwaway container that is removed afterwards, and nothing else.

1. `docker run -d --name verdikt-pg-check -e POSTGRES_PASSWORD=<throwaway> -p 127.0.0.1:5433:5432 postgres:17`.
2. Start the app with `DATABASE_URL=postgresql://postgres:<throwaway>@127.0.0.1:5433/postgres` (in the shell only, never in a file), and check that `/healthz` says `"storage": "on"`.
3. Start a demo hearing and let it finish.
4. Stop the app and start it again.
5. Open the page, read the stream to the end, and download the export; it must be byte-equal to the export taken before the restart.
6. Remove only that container, with `docker rm -fv verdikt-pg-check`.

The password and URL appear in no committed file. The verification file records the commands with placeholders, and the results.

## Risks / Trade-offs

- **[A hearing dropped from memory before its save has finished is briefly not found]** → It needs 20 more hearings to end while one save is still running. Saves take milliseconds, and at most 3 hearings run at once. A reload finds it. Accepted, and noted in the storage-on text's design (D4).
- **[Every request for a saved hearing loads and parses its whole row]** → About 95 kB per demo row (measured in #83), a few milliseconds. The page and the stream each load it once per request. No cache: simpler, and a page view is rare. Revisit only if the past hearings page (#85) shows a need.
- **[The page loads the events it doesn't use]** → Deliberate. The page validates the row (D2), so a broken row gets a clear 500 page, not a page that hangs on "Waiting".
- **[Anyone with the link can download the export]** → The same as the page and the stream today. Ids are 128-bit random, and the export holds no key, URL or anything the page does not already show.
- **[The script change (D7) goes against the issue's "no change to the scripts"]** → It is two lines and covered by Node tests. Approved by the owner; the issue is updated (task 6.1).

## Migration Plan

- No schema change and no `STORAGE_VERSION` bump. Rows saved by #83 reopen as they are.
- Deploy as usual. On Render, before step 11's database is attached, storage is off and the site behaves as today, plus the export and the link.

## Decisions by the owner (2026-12-10)

1. Storage "error" uses the in-memory not-found text (D4).
2. Two statuses: 500 for an unreadable row, 503 for an unreachable database (D2, D4).
3. The two-line script change for the download link is approved (D7).
4. The export keeps the six fields; no `simulated` field (D5).
