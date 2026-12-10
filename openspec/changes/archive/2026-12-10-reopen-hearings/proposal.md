# Proposal

## Why

Since #83 every hearing that ends is saved when `DATABASE_URL` is set, but nothing reads the saved rows back: after a restart or a redeploy (Render redeploys on every merge) the hearing's page still says "Hearing not found", and its text still says hearings are kept in memory only (B135). CLAUDE.md requires that every finished hearing can be reopened without running it again. This change makes the page and the event stream fall back to the store, and adds a JSON export of an ended hearing. Issue #84, step 9 part 3 of 4 (umbrella #27, milestone #12).

## What Changes

- **The page and the event stream look in memory first, then in the store.**
  - `GET /hearings/{id}` and `GET /hearings/{id}/events` ask the runner first. If the runner does not hold the id and storage is on, they load the saved hearing.
  - A saved hearing reopens as an ended hearing. Its page is the same page, and its stream sends the saved events and ends.
  - The 400, 404 and 204 rules and `Last-Event-ID` work exactly as for an ended hearing still in memory.
  - A reopened hearing is not put back into the runner's memory. The 20-hearing memory is unchanged.
- **Two not-found texts, both in `labels.py` (fixes B135).**
  - Storage off or error: today's text, unchanged.
  - Storage on: a new text that says only that no hearing has that id.
  - The page's HTML 404 and the events route's JSON 404 use the same text.
- **A saved hearing that can't be read never crashes anything.**
  - A row that fails validation (`model_validate_json`) or has an unknown `storage_version`: 500, with a "saved, but can't be read" text.
  - A database error while loading (unreachable, table missing): 503 with `Retry-After: 30`, with a "can't be reached right now" text.
  - Each is logged once with the hearing's id, the password hidden, like a failed save.
  - The page gets these as HTML; the events and export routes as JSON.
- **A new route, `GET /hearings/{id}/export.json`.**
  - It returns an ended hearing as a JSON download: `{id, state, created_at, ended_at, events, result}`, the same for a hearing in memory or saved.
  - 409 while the hearing runs, and 404 for an unknown id. It holds no key and no database URL.
  - It is not the saved row: no summary columns and no `storage_version`.
- **A download link on the hearing page**, shown only once the hearing has ended. It is in the template, hidden; the page's script shows it on the final event. The words come from `labels.py`.
- **The runner records when a hearing ended** (`ended_at`) and gives out an ended hearing's `EndedHearing` by id, for the export. It still never imports `storage/`.
- **A new module, `src/verdikt/reopen.py`**, joins memory and store: it finds a hearing in one of them and builds the export. `main.py` uses it.
- **Without `DATABASE_URL` the app behaves exactly as today.** The one change is the new export route and the download link, which work from memory. The not-found text is unchanged when storage is off.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `stream`: the events route reopens a saved hearing (same 400, 404, 204 and resume rules); its 404 text depends on the storage state; a saved hearing that can't be read gets 500 or 503; the new export route (200, 409, 404).
- `page`: the page route reopens a saved hearing; the not-found page has two texts; an unreadable or unreachable saved hearing gets an HTML error page; the page data holds the export URL; the download link shows only after the end.
- `storage`: reading a saved hearing for a visitor never raises a database or validation error out of the store; it reports "unreadable" or "unavailable", logged with the id and the password hidden.
- `runner`: an ended hearing records its end time and can be read as an `EndedHearing` by id; `None` while it runs.

## Impact

- **Code:**
  - New: `src/verdikt/reopen.py`.
  - Changed:
    - `runner.py`: `_Run.ended_at`, `snapshot(id)`, `_end` uses the same snapshot it saves;
    - `storage/store.py`: `HearingStore.find(id)` and the two errors it raises; `load` stays as it is;
    - `main.py`: `app.state.store`, the page and events routes use `reopen.py`, the export route, the error pages;
    - `labels.py`: the storage-on not-found text, the two error texts, the download link;
    - `page/data.py`: `export_url`, and not-found data that takes the storage state;
    - `templates/hearing.html`: the hidden download link;
    - `static/js/hearing/view.js` and `render.js`: show the link once the hearing has ended.
  - The engine, the events, the saved table and `STORAGE_VERSION` do not change.
- **Tests:** new `tests/test_reopen.py` and `tests/test_export.py`; additions to `test_stream.py`, `test_hearing_page.py`, `test_page_data.py`, `test_runner.py`, `test_storage.py`, `test_architecture.py`, `test_packages.py`, and the Node tests for `view.js` and `render.js`. The page-data fixtures are regenerated. No test opens a real Postgres connection: SQLite file URLs in `tmp_path` only.
- **APIs:** one new route. Two new status codes on the page and events routes (500 and 503), only when storage is on and a saved hearing can't be read.
- **Manual check:** the whole flow against Postgres in Docker, on the build machine, recorded in the verification file (task 7.2).
- **Risks:** see design.md. The main one: a hearing dropped from memory before its save has finished is briefly not found.
- No prompt text changes, so `PROMPT_VERSION` stays the same.
