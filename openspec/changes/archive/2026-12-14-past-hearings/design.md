# Design

## Context

- **After #83 and #84:** with storage "on", every ended hearing is one row of `hearings` (`storage/models.py`). The summary columns (`id`, `created_at`, `ended_at`, `state`, `mode`, `simulated`, `total_cost_usd`, `cost_complete`, `ruling_counts`, …) sit next to the two heavy ones, `events` and `result`. `HearingStore` has `save`, `load`, `find` and `close`, and nothing that lists rows. There is no index on `created_at`.
- **Storage state** is decided once at startup: `app.state.storage` is `on`, `off` or `error`, and `app.state.store` is `None` unless it is `on` (`main.py` lifespan).
- **Routes under `/hearings`:** `POST /hearings` (start), `GET /hearings/{id}` (page), `GET /hearings/{id}/events`, `GET /hearings/{id}/export.json`. Today `GET /hearings` answers 405.
- **The hearing page's count** is written only by `view.js` (`countView`: `"<n> <verdict lower>"` per verdict, then `"<n> not given"`, joined with ", "). `VerdictCount.__str__` (`answers/count.py`) holds the same wording, hard-coded. Money is `view.js`'s `money()`: `$` and 2 decimals, or 4 when `0 < usd < 0.01`.
- **The download link** is `<p class="export" data-field="export" hidden>` in `hearing.html`. `render.js` shows that element when `pageView(state).exportShown` (`state.ended`) is true.
- **Lesson from #88 (B143):** check input before it reaches the store.

See proposal.md for why.

## Goals / Non-Goals

**Goals:**
- A list that never loads `events` or `result`, and never answers 500 for anything a visitor types.
- Row text that can't drift from the hearing page's wording.
- No new JavaScript, and no change to the hearing page's scripts.

**Non-Goals:**
- Running hearings, or the in-memory hearings when storage is off.
- Sorting or filtering by anything but start time; searching.
- A total count of saved hearings or of pages (no `COUNT(*)`).
- A top menu bar; any change to the start form.
- An index on `created_at` (see Risks).

## Decisions

### D1. The route: `GET /hearings`, no clash with the others

- A new `async` route in `main.py`, `GET /hearings`, next to `POST /hearings`. The method keeps the two apart; the path keeps it apart from `/hearings/{id}` (Starlette's `{id}` never matches an empty segment).
- `page` is read as a raw `str | None` query value, never `int`, so FastAPI can never answer it with a 422 JSON error. The route's own check (D2) decides.
- The route stays thin, like `hearing_page`: check the page, pick the case from the storage state, ask the store in a worker thread, build the page data (`page/past.py`), render `hearings.html`.
- Not changed: every JSON 404, the start reply, `HEAD` (still 405, B126, fixed at step 11). `/hearings/` (trailing slash) is redirected to `/hearings` by Starlette, as for any path; a test pins it so a later route can't capture it by mistake.

### D2. The page check comes first, and every bad value gets 200

`parse_page(raw) -> int | None` in `page/past.py`:
- `None` (no `page`) is page 1.
- Valid: the regular expression `[1-9][0-9]{0,3}` (digits only, no sign, no leading zero, at most 4 digits, so `int()` never sees a long string), then `<= MAX_PAGE`.
- `MAX_PAGE = 1000`: 20,000 hearings. Step 11's daily cap will keep the site far below that; it only keeps the offset small and the query cheap.
- Anything else returns `None`, and the route answers the "No hearings on this page" page **without asking the store**.

**Status for a bad `page`: 200.** Why:
- This is a page for people, not an API. The reply is the same useful page (a message and a link to page 1) whether the number is malformed, over the cap or past the end, and a visitor can't tell those apart and doesn't need to.
- Past the end is not an error: offset paging shifts as hearings are added, so an old "Older" link can point past the end. 200 for that and 400 for "abc" would split one message over two codes.
- No crawler or client depends on a 4xx here, and the page is never cached.
- Alternative considered: 400 for malformed and over the cap, 200 past the end. More precise for an API, but it costs a second code path and test set for no visitor-visible gain. 404 was also rejected: `/hearings` itself exists.

### D3. The store's list query: named columns, a page plus one

`HearingStore.summaries(*, limit: int, offset: int) -> list[HearingSummary]`:
- `select(HearingRow.id, HearingRow.created_at, HearingRow.ended_at, HearingRow.state, HearingRow.mode, HearingRow.simulated, HearingRow.total_cost_usd, HearingRow.cost_complete, HearingRow.ruling_counts)`: named columns, so the SQL never names `events` or `result`. Selecting the `HearingRow` entity would load them, so it is not used.
- `WHERE storage_version = STORAGE_VERSION AND state IN (finished, failed, crashed, stopped)`: rows that can't be listed are left out in SQL, so a page stays full. `ORDER BY created_at DESC, id DESC`, `LIMIT limit OFFSET offset`.
- The route asks for `PAGE_SIZE + 1` rows: a 21st row means "Older" shows; it is not drawn.
- `HearingSummary` is a frozen Pydantic model: `id`, `created_at` and `ended_at` (UTC, through the store's `_utc`), `state: RunState`, `mode: HearingMode`, `simulated`, `total_cost_usd`, `cost_complete`, and the count split in two: `counts: dict[str, int] | None` (verdicts only) and `not_given: int | None` (from `NOT_GIVEN_KEY`). So the page never needs to know the column's key.
- A row whose summary fails validation (for example a hand-edited mode) is skipped with one log line naming its id; the page still answers 200. That page may then show 19 rows; accepted.
- Errors: any exception from the database is logged once, redacted (`redact`), and raised as `StorageUnavailable`, as `find` does. The route turns it into the 503 page of #84 (`reopen_unavailable_*`, `Retry-After: 30`).
- Called through `asyncio.to_thread`, as saves and `find` are.

Why in `HearingStore` and not in `reopen.py`: it reads only the store. `reopen.py` joins memory and store, and this list deliberately does not use memory.

Alternative considered: `load_only()` / `defer()` on the entity. Rejected: easier to break silently than a column list, and the test in D9 would have to inspect ORM options instead of the SQL.

### D4. `page/past.py`: the page check, row text and page data; it does not import `storage`

- Holds `PAGE_SIZE = 20`, `MAX_PAGE`, `parse_page`, `count_text`, `cost_text`, `started_text` and `build_past_data`.
- It takes rows through a small `Protocol` (the fields of `HearingSummary`), so `page` does not import `storage`. A new architecture test asserts this.
- `build_past_data(...)` returns one dict for the template: `kind` (`list`, `empty`, `out_of_range`, `unavailable`), the rows (each already text: started, its ISO time, mode word, state word, count text, cost text, URL), `page`, `newer_url`, `older_url`, the column headings and the message (title, body, link).
- Page 1's URL is `/hearings` with no `page`; others are `/hearings?page=N`.
- The route picks `kind`: `unavailable` when the storage state is `off` or `error` (one shared message, owner's decision; the store is not asked), `out_of_range` when `parse_page` gives `None` or a page above 1 has no rows, `empty` when page 1 has no rows, else `list`.

### D5. The count's wording: one shared fixture, checked in both languages

- `count_text(counts, not_given, labels, verdicts)`: one part per verdict in `CASE.charge_sheet.allowed_verdicts` order (`"<n> <verdict lower>"`, 0 when the key is missing), then `"<not_given> <labels.count_not_given>"`, joined with ", ". `counts is None` gives `labels.past_no_count` ("no count").
- New fixture `tests/data/count-wording.json`: a few counts (`2/1/0`, `0/0/3`, `3/0/0`, `1/1/1`) with the expected text.
  - pytest: `count_text` and `str(VerdictCount)` give each expected text.
  - Node (`tests/js/hearing/`): `pageView` of a state holding that count gives each expected text.
  - If any of the three changes its wording, one test fails.
- The count column's heading is `COUNT_LABEL` ("Count of rulings (not the court's verdict)").

Why a fixture and not Node from pytest: the repo has never run Node from pytest; CI already runs both suites, and #84 used the same fixture approach for replay.

### D6. Cost, state and time

- Cost: `simulated` first (the row's own flag; the route never reads `settings.demo_mode` for rows) → `usage_simulated` ("simulated"). Else no total → `past_cost_none` ("none recorded"). Else `money(total)` as `view.js` writes it, and when `cost_complete` is false, `past_cost_partial` ("{cost} (partial)").
- The same fixture holds money cases (`0`, `0.0042`, `0.0123`, `1.5`). The Node side reads them from `pageView(...).totalsText` (which already uses `money()`), so `view.js` gets no new export.
- State: four new words, `run_state_finished` "Finished", `run_state_failed` "Failed", `run_state_crashed` "Crashed", `run_state_stopped` "Stopped"; a test checks every `RunState` except `running` has one. Not the hearing page's `status_failed` ("Hearing failed"), which reads badly in a column.
- Mode: the existing `mode_multi` and `mode_single`.
- Started: `YYYY-MM-DD HH:MM` in UTC (24-hour, with the year), in `<time datetime="<ISO UTC>">`; the heading is "Started (UTC)". Server-rendered, so no script converts it to local time.

### D7. The words (all in `labels.py`)

- `past_title` "Past hearings" (tab title and `h1`), `past_intro` "Hearings saved on this site, newest first."
- Headings: `past_started` "Started (UTC)", `past_mode` "Mode", `past_state` "State", `past_cost` "Cost"; the count heading is `COUNT_LABEL`; `past_open` "Open"; the Open link's accessible name `past_open_label` "Open the hearing that started {started}".
- Paging: `past_newer` "Newer", `past_older` "Older", `past_pages` "Pages" (the nav's name).
- Messages: storage off and storage error share one message (owner's decision, 2026-12-14): `past_unavailable_title` "Past hearings aren't available", `past_unavailable_body` "The database isn't available at the moment, so past hearings can't be shown. You can still start a new hearing.", with the link back to the case (`home`). `/healthz` still reports off and error apart. `past_empty_title` "No saved hearings yet", `past_empty_body` "Hearings appear here once they have ended."; `past_out_of_range_title` "No hearings on this page", `past_out_of_range_body` "The page number is not one this list has.", `past_first_page` "Go to the first page".
- Row text: `past_no_count` "no count", `past_cost_none` "none recorded", `past_cost_partial` "{cost} (partial)", and the four `run_state_*`.
- Card: `past_card_title` "Past hearings", `past_card_home` "Open a hearing that already ran: read its arguments and rulings, or download it.", `past_card_hearing` "See this hearing next to the others that ran on this site.", `past_card_button` "Browse past hearings".

The exact wording of the owner's texts is kept; the other texts are my proposals and can change at review.

### D8. Templates and styles

- `hearings.html` extends `base.html`: the way back, the `h1`, then either the intro and the table, or the message (its own heading and text), then the bottom row.
- **The way back (owner's "option 3", 2026-12-14),** in every state of the page: a quiet brass link "← Back to the case" above the heading (no underline at rest, underlined on hover and keyboard focus, the global focus ring), and an outline button "← Back to the case" on the left of the bottom row, the same style and size as Older, with Newer/Older (or "Go to the first page") on the right. The row uses `flex-wrap: wrap-reverse`, so when it is too narrow the paging links go on top and the way back wraps under them. The arrow is `labels.back_arrow` in an `aria-hidden` span. So the page has no solid button. Replaces the plan to draw the messages with `partials/empty_state.html` with an optional link: that partial stays unchanged, and the 404, 500 and 503 message pages keep their solid button.
- The table: `<table>` with `<caption class="sr-only">`, `thead`, one `tr` per row. Because a phone layout changes `display` on rows and cells, and Safari then drops their table roles, the elements carry explicit `role="table"`, `row`, `columnheader` and `cell`.
- Phone (`@media (max-width: 600px)`, the breakpoint `page.css` already uses): `thead` becomes visually hidden; each `tr` is a grid block: start time and state, then mode · count · cost, then Open. No fixed widths, so no sideways scroll; long count text wraps.
- Width (found while building): at the reading width (`--measure`, 44rem) a row's count and "(partial)" wrapped; at `--measure-wide` (77.5rem) the columns sat too far apart. A new token, `--measure-list: 60rem`, and a `page-list` class give the table its own width; a message page keeps the reading width.
- Phone order (found while building): a plain flex wrap let the mode ride up onto the first line. The cells carry an `order`, and an empty full-width `.past-row::before` ends the first line after the state. The "·" between mode, count and cost is CSS `content: "·" / ""` (empty alternative text, so screen readers skip it).
- Colors and sizes only from `tokens.css`. Row lines use `--color-line`; text `--color-ink` and `--color-muted`, both already in declared contrast pairs on the page and panel backgrounds. The focus ring is the global brass ring.

### D9. The entry card: one partial, quiet button

- `partials/entry_card.html` expects `card` with `title`, `text`, `url`, `button`. It draws a `section.entry-card` with an `h2`, a `p` and `<a class="button button-quiet">`. The calling template builds `card` from `labels` with `{% with %}`; no page data changes for it. A later Characters card passes its own four values.
- Home (`index.html`): included after the start form, always. The route never touches `app.state.store`.
- Hearing page: `<p class="export" data-field="export" hidden>` becomes `<div class="after-end" data-field="export" hidden>` holding the same `<p class="export">` link and the card. `render.js` already toggles that element by `data-field`, so the card shows exactly when the download link does, with **no script change**. The B145 rule `.export a` stays scoped to the `p`, so the card's button keeps the quiet style.
- `.entry-card`: `--color-panel` background, a `1px` `--color-line` border, `--radius`, `--space-*` padding; full width, so cards stack on a phone. The quiet button keeps `--tap-min` height.
- "Start the hearing" stays the only solid brass `.button`; a test checks the home page has exactly one `button` element without `button-quiet`.

Alternative considered for the hearing page: a new `pastShown` view field and a `render.js` line. Rejected: the wrapper does the same with no script change.

### D10. Tests

- Store: SQLite files in `tmp_path`, as before; no Postgres. "Summary columns only" records every statement through SQLAlchemy's `before_cursor_execute` event on the store's engine and checks that none selects `hearings.events` or `hearings.result`; a second test overwrites both columns with non-JSON text and the list still works.
- Route: `TestClient` with storage off, error (a folder that does not exist) and on; a store spy proves `parse_page` refuses before the store and that `/` never calls it.
- Many rows are written straight through `HearingStore.save` with built `EndedHearing` records (no need to run 21 hearings), with set `created_at` values.
- The page-data fixtures are regenerated (new words in `words`); the diff holds only the new keys.
- A phone screenshot (375 px, headless Chrome, as the memory notes describe) for the verification file.

### D11. The manual Postgres check

As in #84: one throwaway container, `verdikt-pg-check`, `postgres:17` on `127.0.0.1:5433`, no named volume, the password only in the shell. Save 21+ hearings (a small script through `HearingStore.save`, or demo hearings), then `GET /hearings`, `?page=2`, `?page=3` (past the end) and `?page=abc`, checking the order, 20 rows, the Older/Newer links and the messages, and that no log line holds the password. Remove only that container (`docker rm -fv verdikt-pg-check`).

## Risks / Trade-offs

- [Offset paging shifts as hearings are saved: a row can show on two pages, or an "Older" link can point past the end] → Accepted at this scale; the past-the-end page is a plain 200 with a link to page 1.
- [No index on `created_at`: every page sorts the whole table] → Fine for thousands of rows; an index can be added by hand later (ADR 0011's rule for later columns).
- [A hearing that just ended may not be listed for a moment, while its save is still running] → Accepted; the save takes milliseconds.
- [Times are UTC; a visitor in UTC+2 sees a different hour than on their clock] → The heading says UTC.
- [A row skipped for a bad summary makes a page one row short] → Logged with its id; rare (hand-edited rows only).
- [The wrapper renames nothing, but `data-field="export"` now holds more than the link] → A comment in `hearing.html` says so; the page spec's hidden-block scenario pins it.

## Migration Plan

No migration: no table, column or `STORAGE_VERSION` change. Deploy as usual; with storage off on Render (until it is connected before grading) the live page shows the "Past hearings aren't available" message. Rollback is reverting the PR.
