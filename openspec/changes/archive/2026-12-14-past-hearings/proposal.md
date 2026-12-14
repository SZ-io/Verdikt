# Proposal

## Why

Since #83 and #84 every ended hearing is saved (when `DATABASE_URL` is set) and reopens from its own link, but a visitor can only find a saved hearing if they still have that link. Step 11's daily cap (#29) needs the site to "keep working and show past hearings plus a clear message" (CLAUDE.md, Cost and abuse protection), so a list of past hearings must exist before step 11. Issue #85, step 9 part 4 of 4 (umbrella #27, milestone #12).

## What Changes

- **A new page, `GET /hearings`: the past hearings.**
  - Server-rendered HTML, no new script. It lists saved hearings only (running hearings are never saved, so never listed), newest first by start time, the id breaking ties.
  - A table with one row per hearing: Started (UTC, date with year, 24-hour time), Mode, State, Count of rulings, Cost, and an "Open" link to `/hearings/<id>`. No seed.
  - On a phone (375 px) each row stacks into a block: time and state, then mode · count · cost, then Open. No sideways scrolling.
  - 20 rows a page, `?page=N`, with Newer and Older links.
  - `page` is checked before the store is asked. A value that isn't a whole number from 1 to the cap, or a page past the end, gets 200 with "No hearings on this page" and a link to page 1. Never a 500.
- **The row text.**
  - The count uses the same wording as the hearing page ("2 justified, 1 not justified, 0 not given"), built on the server; a shared test fixture fails if the Python and the JavaScript wording ever differ. A hearing with no count (failed, crashed, stopped) shows "no count".
  - The cost says "simulated" when the row's own `simulated` column is true (never from today's settings), else a dollar amount in the hearing page's format, marked partial when `cost_complete` is false.
  - Each end state has its word; "Crashed" is new.
- **Storage states.**
  - Storage off or in error (at startup): one shared 200 page, "Past hearings aren't available" / "The database isn't available at the moment, so past hearings can't be shown. You can still start a new hearing.", with a link back to the case. `/healthz` still tells off and error apart.
  - Storage on, nothing saved yet: 200, the empty state, "No saved hearings yet", with a link home.
  - Storage on, but the database fails during the list: 503 with `Retry-After: 30`, the same message page as reopening (#84).
- **The store gets a list query** that selects only the named summary columns, never `events` or `result`, in pages, in a worker thread. Rows with an unknown `storage_version` or a state that is not an end state are left out. Any database error is reported as `StorageUnavailable`.
- **An entry card, one reusable partial** (title, one line of text, a link button in the quiet outline style), built so a later Characters card can reuse it.
  - Home page: below the start form, always shown. "Past hearings" / "Open a hearing that already ran: read its arguments and rulings, or download it." / "Browse past hearings". The home page never asks the store.
  - Hearing page: the same card with "See this hearing next to the others that ran on this site.", shown only once a final event is applied: it sits in the same hidden block as the download link, which the page's script already shows on the final event.
  - "Start the hearing" stays the only solid brass button. On a phone, cards are full width and stack.
- **Unchanged:** `POST /hearings`, `/hearings/{id}`, its events and export routes, every JSON 404, the start form, the engine, the runner, the table and `STORAGE_VERSION`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `storage`: a new requirement: list saved hearings' summaries a page at a time, newest first, from the summary columns only, leaving out rows that can't be listed, with database errors reported as unavailable.
- `page`: new requirements: the past hearings page (rows, paging, the `page` check, storage states, phone layout), and the entry card on the home page and, after the end, on the hearing page.

## Impact

- **Code:**
  - Changed: `storage/store.py` (`HearingSummary`, `HearingStore.summaries`); `main.py` (the `GET /hearings` route); `labels.py` (the page's words, the four end-state words, the card's words); `page/` (new `past.py`: the `page` check, row text, the page data; re-exported); `templates/` (new `hearings.html`, new `partials/entry_card.html`; `index.html` and `hearing.html` include the card; `partials/empty_state.html` takes an optional link); `static/page.css` (table, phone stacking, card).
  - No change to the hearing page's scripts: the card sits inside the block they already show on the final event.
  - The engine, the runner, the events, the table and `STORAGE_VERSION` do not change. No prompt text changes, so `PROMPT_VERSION` stays.
- **Tests:** new `tests/test_past_hearings.py`; additions to `test_storage.py`, `test_page_data.py`, `test_hearing_page.py`, `test_start_form.py`, `test_page_style.py`, `test_packages.py`; a shared wording fixture with a Node test in `tests/js/hearing/`. SQLite files in `tmp_path` only; no test opens a Postgres connection.
- **APIs:** `GET /hearings` now answers 200 HTML (it was 405). No other route changes.
- **Manual check:** the list query against Postgres in Docker (order, limit and offset, a page past the end), as in #84.
- **Docs:** how-it-works, roadmap, README, architecture (§1, §7, §8), CLAUDE.md's Layout, and the step 9 verification file, which also records PR #88's live check.
