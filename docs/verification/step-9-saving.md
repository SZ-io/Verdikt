# Step 9: Saving hearings

**What it delivered:** step 9 is four pull requests (#27): every hearing that ends is saved, so it
can be reopened without running it again. First, the B50 fix (#82): a checked answer
(`ParseResult`) refuses contradictory states before any hearing is saved, so a saved hearing can
never load one. Then saving every ended hearing (#83): when `DATABASE_URL` is set, each hearing
is saved once when it ends, in every end state. Then reopening and export (#84): a saved
hearing reopens from its own link after a restart, and an ended hearing downloads as JSON.
Then the past hearings page (#85): `/hearings` lists the saved hearings, newest first, 20 a page,
with a card to it on the home page and on an ended hearing's page.
After step 9, the live site was connected to a hosted database (#107, docs only).

## Planning
The plan comes from a read-only survey on 9 Dec, after step 10 (PR #81) merged. It split step 9
into four issues and recorded the owner's decisions in umbrella #27 (events, result and summary
columns in one table; saved once, when a hearing ends, in every end state; sync SQLModel with
`create_all`; SQLite locally and in CI, Postgres on Render; the app works as today without
`DATABASE_URL`).

| PR | Issue | Milestone | OpenSpec change |
|---|---|---|---|
| [#86](https://github.com/SZ-io/Verdikt/pull/86) | [#82](https://github.com/SZ-io/Verdikt/issues/82) B50: a ParseResult refuses contradictory states | Step 9: Saving hearings | None (bug fix B50: the code now matches its design) |
| [#87](https://github.com/SZ-io/Verdikt/pull/87) | [#83](https://github.com/SZ-io/Verdikt/issues/83) Save every ended hearing | Step 9: Saving hearings | `save-hearings` (new `storage` spec; `runner` delta) |
| [#88](https://github.com/SZ-io/Verdikt/pull/88) | [#84](https://github.com/SZ-io/Verdikt/issues/84) Reopen a saved hearing, and export it as JSON | Step 9: Saving hearings | `reopen-hearings` (`stream`, `page`, `storage` and `runner` deltas) |
| [#89](https://github.com/SZ-io/Verdikt/pull/89) | [#85](https://github.com/SZ-io/Verdikt/issues/85) Past hearings page | Step 9: Saving hearings | `past-hearings` (`storage` and `page` deltas) |

## Branches, PRs and merges
| PR | Branch | Merge commit | Date |
|---|---|---|---|
| #86 (B50 fix) | `fix/parse-result-states` | Merge: see PR #86 | See PR #86 |
| #87 (saving) | `feat/save-hearings` | Merge: see PR #87 | See PR #87 |
| #88 (reopen and export) | `feat/reopen-hearings` | Merge: see PR #88 | See PR #88 |
| #89 (past hearings page) | `feat/past-hearings` | Merge: see PR #89 | See PR #89 |
| #108 (hosted database, docs only) | `hosted-db-107` | Merge: see PR #108 | See PR #108 |

## Checks at merge
- B50 PR: 997 tests pass offline (988 on main before it), with `ruff check` and
  `ruff format --check`; 122 Node tests pass. CI at merge: see PR #86. `PROMPT_VERSION` is
  unchanged (no prompt text changed).
- What changed: one after-validator on `ParseResult` (`src/verdikt/answers/results.py`). A
  result is refused when it has errors and an answer, neither, an answer in the other known
  format, or an error code among the warnings (or the reverse). Each refusal says what is wrong
  in one plain sentence. `parse()` already built only valid results, so the parser, the engine
  and the committed event fixtures are unchanged.
- Tests (`tests/test_answers.py`): five valid states load (an answer, an answer with a warning,
  a ruling, errors, errors with no labels), and one test per refused state. With the validator
  removed, the four refusal tests fail (checked once, then restored). Every existing test passes
  unchanged, the storage round trips included.
- The same PR records PR #81's live check in
  [step-10-hearing-page.md](step-10-hearing-page.md) ("Live checks"), with its two screenshots.

## Review
- Independent review of PR #86: one finding, B132 (Low, docs only: PR #81's live-check entry
  said more than its two screenshots show). B50 and B131 confirmed fixed; all four refused
  states are also refused when loaded from JSON and inside a saved `hearing_finished` event.
  B132 fixed in PR #86 (the entry says which parts are the owner's report, issue #82, and each
  screenshot is captioned by what it shows).
- Re-check of PR #86 (Sonnet): B132 confirmed fixed; no new findings. Ready to merge.
- Safari check: not needed (no change to the pages in this PR).

## Open items carried forward
- B50: fixed in PR #86, confirmed by the review.
- B131 (how-it-works still listed the checked answers and the count on the website as not
  built): found in this PR's build, fixed in PR #86, confirmed by the review.
- B132 (the live-check entry said more than its screenshots show): fixed in PR #86, confirmed by
  the re-check.
- B126 (HEAD gets 405 on the pages and `/healthz`): open, fix at step 11.

## Saving every ended hearing (#83, PR #87)

### Planning
- Decisions from the survey in umbrella #27, refined in the OpenSpec change `save-hearings`
  (proposal, design D1-D10, the new `storage` spec and a `runner` delta), approved by the
  owner before the build. Built in two halves with a stop and report between them.
- The owner's additions at the stop: CI's junk `DATABASE_URL` is never a Postgres URL; loaded
  times are UTC-aware; a malformed `DATABASE_URL` gives storage `error`, never a crash; a hearing
  that ends late, after shutdown saved it as stopped, is saved exactly once; docs say "saved, but
  not reopened yet (#84)"; `simulated` comes from the hearing page's own source
  (`settings.demo_mode`); Render's shutdown delay (30 s by default, render.com, "How Render
  handles zero-downtime deploys") keeps `SAVE_WAIT_S = 5`.

### Checks at merge
- 1114 tests pass offline (997 on main before), also with `DATABASE_URL` set to CI's junk value;
  `ruff check` and `ruff format --check` clean; 122 Node tests pass. CI at merge: see PR
  #87. `PROMPT_VERSION` is unchanged (no prompt text changed).
- The Docker image was not built on the build machine (Docker was not running); CI's `docker`
  job builds it and checks `/healthz` on the PR.
- Checked with a mutation each: with `redact` disabled, the three password tests fail; with the
  runner's once-only guard removed, the late-finish test fails (both restored). The tests added
  for B136, B139 and B140 were each run without their fix first, and failed.
- By hand, with `uv run uvicorn verdikt.main:app` on the build machine: with no `DATABASE_URL`,
  `/healthz` gave `{"status":"ok","storage":"off"}`; with a SQLite file it gave `"on"`, and a demo
  hearing started with `POST /hearings` was in the file as `finished`, 485 events, ruling counts
  `{"JUSTIFIED": 2, "NOT JUSTIFIED": 1, "not given": 0}`, `simulated` 1, `events` 68 254 and
  `result` 27 425 characters; with a SQLite file in a missing folder it gave `"error"`, and the
  `STORAGE ERROR` line was in uvicorn's output.
- Row size: a demo hearing (seeds 1-3) is about 470-500 events, `events` 66-70 kB and `result`
  27-28 kB, so about 95 kB per row.

### What changed
- New `src/verdikt/storage/`:
  - `db.py`: the URL (`postgres://` and `postgresql://` to `postgresql+psycopg`; SQLite files as
    they are; any other scheme and in-memory SQLite refused), the engine with every wait capped
    at 5 s, `hidden_url` and `redact`;
  - `models.py`: the `hearings` table, 18 columns (design D2);
  - `store.py`: `HearingStore` (save, load, close), `row_from`, `SavedHearing`, `EventLog`, and
    `open_store` (off, on, error).
- `config.py`: `DATABASE_URL` (`SecretStr | None`). `.env.example`: a SQLite example.
- `runner.py`: `EndedHearing` and `HearingSaver`; `_end`, the one place a hearing ends, hands it
  to the saver once in a worker thread; `aclose()` then waits at most `SAVE_WAIT_S = 5` s for
  pending saves.
- `main.py`: the lifespan opens the store and closes it between the runner and the client;
  `/healthz` adds `"storage"`.
- Dependencies: `sqlmodel` 0.0.50 and `psycopg[binary]` 3.3.10 (SQLAlchemy 2.1.10).
- Tests: new `tests/test_storage.py`; storage tests in `tests/test_runner.py` and
  `tests/test_app.py`; the database rule in `tests/test_architecture.py`; the storage names in
  `tests/test_packages.py`; conftest's `CLEARED_SETTINGS` adds `DATABASE_URL`, and CI sets
  `DATABASE_URL: junk-database-url-for-ci`.
- Docs: ADR 0011 and a dated note in ADR 0010; architecture.md; a "Saving hearings" section in
  how-it-works.md; README; SECURITY.md; CLAUDE.md's layout; intent.md; the roadmap; the mockup's
  404 line; issue #83's wording.

### Review
- Independent review of PR #87: B133 and B134 confirmed fixed; three Low findings, B136 (a
  password with an unencoded "@" partly logged), B137 (a shutdown test released its held save
  only after the assert) and B138 (this file did not say a Safari check was not needed).
- First re-check: B136, B137 and B138 confirmed fixed; two new findings, B139 (Medium: a
  password in the URL's query logged in full) and B140 (Low: a working URL with an "@" in its
  path or query refused).
- Second re-check: B139 and B140 confirmed fixed; two new Low findings, B141 (a password with an
  unencoded "/" and "@" accepted, and its tail logged) and B142 (a URL with a query but no path
  can log part of a query password). Both deferred by owner: they need a hand-written
  `DATABASE_URL` with unencoded special characters in the password, and the owner only pastes
  Render's URL, which is percent-encoded.
- Result: B133, B134 and B136-B140 fixed in PR #87; B141 and B142 deferred by owner.
- Safari check: not needed (no change to the pages in this PR).

### Open items carried forward
- B133 (empty ruling counts saved as the JSON text `'null'`) and B134 (a time in another zone
  saved as a different moment): found by the new tests and fixed in this PR before release;
  confirmed fixed by the review of PR #87 (moved to "Fixed" in docs/bug-report.md).
- B135 (the not-found page says hearings are kept in memory only): open, fix at #84.
- B141 and B142 (hand-written URLs with unencoded special characters in the password): open,
  deferred by owner.
- B126 (HEAD gets 405 on the pages and `/healthz`): open, fix at step 11.

## Reopening and exporting a hearing (#84, PR #88)

### Planning
- The OpenSpec change `reopen-hearings` (proposal, design D1-D9, deltas for `stream`, `page`,
  `storage` and `runner`), approved by the owner before the build, with four decisions:
  storage "error" uses the in-memory not-found text; two statuses for a saved hearing that
  can't be reopened (500 unreadable, 503 unreachable); a two-line script change for the
  download link; the export keeps six fields (no `simulated`). Built in two halves with a stop
  and report between them.
- The owner's additions at the stop: message pages are checked for exception and library names
  and "Traceback" (not for the word "Error"); the brief 404 for a hearing dropped from memory
  while its save is still being written is a known limit in design.md, not fixed and not tested.

### Checks at merge
- 1184 tests pass offline (1114 on main before; 1171 when the PR opened, 13 added by the review
  fixes); `ruff check` and `ruff format --check` clean;
  126 Node tests pass (122 before). CI at merge: see PR #88. `PROMPT_VERSION` is
  unchanged (no prompt text changed).
- By hand, `uv run uvicorn verdikt.main:app` with a SQLite file on the build machine: a demo
  hearing ran to `hearing_finished`; after a restart, `/healthz` said `"storage":"on"`, the page
  answered 200, the event stream was byte-equal to the one before the restart, `Last-Event-ID`
  at the last index gave 204 and three back gave the last two events, and an unknown id gave 404
  with the storage-on text. Headless Chrome opened the reopened page, which replayed to
  "Finished" with every card done and the count shown.
- By hand, the download link with uvicorn and headless Chrome: the export answered 409 while the
  hearing ran; the link's element was `hidden` while the page was still loading and shown after
  "Finished"; the export then answered 200 with `Content-Disposition: attachment;
  filename="verdikt-hearing-<id>.json"` and exactly the six keys. `render.js` has no Node tests
  in this repo (only the pure modules do), so its toggle was checked this way only.
- Postgres in Docker, on the build machine, 10 Dec (task 7.2): one throwaway container,
  `verdikt-pg-check`, from `postgres:17` (PostgreSQL 17.12, image `sha256:97fb53376be3...`),
  published on 127.0.0.1:5433, with a random password generated in the shell and never written
  to a file. Commands, with placeholders:

  ```
  docker run -d --name verdikt-pg-check -e POSTGRES_PASSWORD=<throwaway> -p 127.0.0.1:5433:5432 postgres:17
  DATABASE_URL=postgresql://postgres:<throwaway>@127.0.0.1:5433/postgres uv run uvicorn verdikt.main:app --port 8767
  curl -X POST localhost:8767/hearings -H 'content-type: application/json' -d '{"mode":"multi"}'
  curl -N localhost:8767/hearings/<id>/events          # read to the end
  curl localhost:8767/hearings/<id>/export.json        # saved before the restart
  # stop uvicorn (SIGTERM), start it again with the same DATABASE_URL
  docker rm -fv verdikt-pg-check
  ```

  Results: `/healthz` gave `{"status":"ok","storage":"on"}` before and after the restart; the
  hearing ended with `hearing_finished`; the table held 1 row, state `finished`; after the
  restart the page answered 200, the stream (507 events) was byte-equal to the one before,
  `Last-Event-ID` at the last index gave 204, the export answered 200 with the six keys and was
  byte-equal to the export taken before the restart, and an unknown id's export gave 404 with
  the storage-on text. Neither uvicorn log held an error line, and no file written during the
  check held the password. The container and its anonymous volume were removed
  (`docker rm -fv`); nothing else was removed.
- Safari check: done by the owner on 2026-12-10, locally on `feat/reopen-hearings` with SQLite
  saving on. The screenshots are kept by the owner (not in the repo).
  - Screenshots, captioned by what each shows:
    - `step6.png`, desktop: the reopened hearing after a server restart. The status line says
      "Finished", with the chips "Mode: Multi-model" and "Seed 1172889014 · prompts v6"; the
      speaker filter with "Everyone" pressed; the four argument cards (Jon Snow, Daenerys
      Targaryen, Tyrion Lannister, Grey Worm), each "Done" with its fake model, its usage line
      marked "simulated" and its argument text. The address bar, the rulings and the download
      link are not in the picture.
    - `step7.png`, the same hearing at 375 px in Responsive Design Mode: the demo notice, the
      case header, "Finished" with the mode chip, the seed chip on the next line, the filter
      buttons wrapping onto two rows ("Judges" on the second), and the top of Jon Snow's card
      ("Done", "Model: fake/rep-model-1"). Nothing runs off the side.
    - `step8.png`, storage on: the "Hearing not found" page with "No hearing with that id.
      Check that the link is complete and correct." and the "Back to the case" button.
    - `step9.png`, storage off: the "Hearing not found" page with "No hearing with that id.
      Hearings are kept in memory only, so it may have been dropped or lost when the site
      restarted." and the "Back to the case" button.
  - The owner's report (no screenshot): the download link appeared after "Finished", and
    clicking it downloaded `verdikt-hearing-<id>.json` with the six fields and state
    `finished`, seed 1172889014 (the same seed `step6.png` shows).

### What changed
- New `src/verdikt/reopen.py`: `find_hearing` (memory first, then the store in a worker thread),
  `FoundHearing` (`running`, `follow`, `export`), `HearingNotFound` and `HearingExport`.
- `storage/store.py`: `HearingStore.find`, with `UnreadableHearing` and `StorageUnavailable`,
  each logged once with the id and the password hidden; `load` unchanged.
- `runner.py`: `_Run.ended_at`; `_snapshot` builds the `EndedHearing` both the saver and the new
  `snapshot(id)` give.
- `main.py`: `app.state.store`; the page route (async) and `open_stream` use `reopen.py` (404,
  500, 503); the not-found text follows the storage state (B135); `NOT_FOUND_MESSAGE` removed;
  the new `GET /hearings/{id}/export.json` (200 download, 409, 404, 500, 503).
- `labels.py`: `not_found_body_saved`, the two error titles and texts, `export_link`.
  `page/data.py`: `export_url`, `not_found_text`, `build_message_data`; `build_not_found_data`
  takes `saved`. `not_found.html` became `message.html`. `hearing.html`: the hidden link.
  `view.js`: `exportShown`; `render.js`: shows or hides the link; `page.css`: `.export`.
- Review fixes: `reopen.py` refuses an id that is not 32 lowercase hex characters as not found,
  before asking the runner or the store (B143); `HearingStore.load` refuses a saved state of
  `running`, so `find` reports it unreadable and the routes give 500 (B144); `page.css` gives
  the download link brass and an underline, also once visited, with the contrast pair
  brass-on-background declared in `tests/test_page_style.py` (B145).
- Tests: new `tests/test_reopen.py` and `tests/test_export.py`; reopen tests in
  `tests/test_stream.py` (one through two real app startups), `tests/test_hearing_page.py`,
  `tests/test_storage.py`, `tests/test_runner.py`, `tests/test_page_data.py`,
  `tests/test_architecture.py` and `tests/test_packages.py`; the fixture
  `reopened-finished-multi.json` (a hearing saved to SQLite and read back by a new runner;
  byte-identical to `finished-multi.json`) and its Node test; the link's Node tests in
  `view.test.js`.
- Docs: architecture.md; how-it-works.md ("Reopening a saved hearing", "Downloading a hearing"
  and the lines #83 left as "not reopened yet"); README; CLAUDE.md's layout; intent.md; the
  roadmap; the mockup and its notes (B135); dated notes in ADR 0010 and 0011; issue #84's
  wording.

### Review
- Independent review of PR #88: B135 confirmed fixed; three findings, B143 (an id with a NUL byte gave 503 on Postgres
  and an error line, instead of 404), B144 (a saved row edited to `running` was accepted) and
  B145 (the download link used the browser's default link colors). All three fixed in this PR,
  each with tests; the B143 tests were also run with the id check removed, and 7 of 8 failed.
- Re-check of PR #88: B143, B144 and B145 confirmed fixed and moved to "Fixed" in
  docs/bug-report.md; for each, the reviewer removed the fix and exactly the new tests failed.
  One nit, not a bug: `HearingStore.find`'s docstring still names only the validation and
  version cases as unreadable, not the running state (B144's note).
- Result: B135, B143, B144 and B145 fixed in PR #88, confirmed by the review and the re-check.

### Open items carried forward
- B135, B143, B144 and B145: fixed in this PR and confirmed (moved to "Fixed" in
  docs/bug-report.md).
- Known limit (design.md): a hearing dropped from memory while its save is still being written
  is briefly not found.
- B141 and B142: open, deferred by owner. B126: open, fix at step 11.

## Past hearings page (#85, PR #89)

### Planning
- A read-only survey on 13 Dec, then the OpenSpec change `past-hearings` (proposal, design
  D1-D10, deltas for `storage` and `page`) with the owner's eleven decisions: its own page at
  `GET /hearings` (no new script), a table that stacks into blocks on a phone, saved hearings
  only, newest first with the id as tie-break, 20 a page, `page` checked before the store, the
  list reading summary columns only, the count in the hearing page's exact words (tested in
  Python and Node), "simulated" from the row's own flag, a reusable entry card on the home page
  (never asking the store) and on an ended hearing's page, and a manual Postgres check. Built in
  two halves with a stop and report between them.
- The owner's changes at the stop: storage off and error share one message ("Past hearings
  aren't available", 200, the store never asked; `/healthz` still tells them apart), and "option
  3" for the way back: a quiet brass "← Back to the case" link above the title and an outline
  "← Back to the case" button left of "Newer" and "Older", on every state of the page (the
  404, 500 and 503 message pages keep their solid button). Both are in design.md (D5, D8) and
  the page spec.

### Checks at merge
- 1288 tests pass offline (1184 on main before); `ruff check` and `ruff format --check` clean;
  128 Node tests pass (126 before). CI at merge: see PR #89. `PROMPT_VERSION` is unchanged (no
  prompt text changed).
- The list's SQL: a test records every statement the store sends and checks that the list never
  names `hearings.events` or `hearings.result`; another overwrites both columns with text that
  isn't JSON, and the list still works. The route's tests spy on `summaries` and prove a bad
  `page`, storage off or error, and the home page never ask the store.
- Postgres in Docker, on the build machine, 14 Dec 2026 at about 13:56 UTC (task 6.1): one
  throwaway container, `verdikt-pg-check`, from the `postgres:17` image already on the machine
  (`sha256:97fb53376be3...`, the same image as #84's check), published on 127.0.0.1:5433, with a
  random password generated in the shell and never written to a file. A scratch script (outside
  the repo) opened the store with `open_store` and saved 27 hearings (25 a minute apart, every
  fifth one stopped, plus two with the same start time and the ids `000…0` and `fff…f`), then
  called `summaries` three times. Commands, with placeholders:

  ```
  docker run -d --name verdikt-pg-check -e POSTGRES_PASSWORD=<throwaway> -e POSTGRES_DB=verdikt -p 127.0.0.1:5433:5432 postgres:17
  DATABASE_URL=postgresql://postgres:<throwaway>@127.0.0.1:5433/verdikt uv run python <scratch>/pg_check.py
  DATABASE_URL=… uv run uvicorn verdikt.main:app --port 8781
  curl localhost:8781/hearings   (then ?page=2, ?page=3, ?page=abc)
  docker rm -fv verdikt-pg-check
  ```

  Results: storage `on`. `summaries(limit=21, offset=0)` gave 21 rows and `offset=20` gave 7,
  both in exactly the expected newest-first order; `offset=40` (past the end) gave 0 rows. The
  tie went to the larger id first (`fff…f` before `000…0`). Times came back in UTC; stopped rows
  had no count. All three SELECTs named only the summary columns (none read `events` or
  `result`): `SELECT hearings.id, hearings.created_at, hearings.ended_at, hearings.state,
  hearings.mode, hearings.simulated, hearings.total_cost_usd, hearings.cost_complete,
  hearings.ruling_counts FROM hearings WHERE hearings.storage_version = … AND hearings.state IN
  (…) ORDER BY hearings.created_at DESC, hearings.id DESC LIMIT … OFFSET …`. Through the app:
  `/healthz` gave `{"status":"ok","storage":"on"}`; `/hearings` gave 200 with 20 rows and "Older"
  only, `?page=2` 200 with 7 rows and "Newer" only, `?page=3` and `?page=abc` 200 with "No
  hearings on this page". Neither output held the password. The container and its anonymous
  volume were removed (`docker rm -fv`); the image and every other container were left alone.
- Screenshots by the builder, headless Chrome, dark theme (desktop 1280 px; phone 375 px through
  an iframe, cropped). Kept on the build machine in `~/verdikt-scratch/past-hearings/`, not in
  the repo. A SQLite file seeded with 23 hearings of every end state, both cost forms and
  "(partial)".
  - `list-desktop.png`: page 1, the quiet brass "← Back to the case" link above "Past hearings",
    the intro, the table (Started (UTC), Mode, State, Count of rulings (not the court's
    verdict), Cost, Open) with 20 rows, then the outline "← Back to the case" button left and
    "Older" right.
  - `list-phone.png`: the same at 375 px: each row a block (time and state, then mode · count ·
    cost, then Open), nothing off the side.
  - `list-bottom-phone.png`: the end of page 1 at 375 px: "← Back to the case" and "Older" on one
    row.
  - `list-middle-bottom-desktop.png` and `list-middle-bottom-phone.png`: page 2 of 46 seeded
    hearings: "Newer" and "Older" together; on the phone "← Back to the case" wraps under them.
  - `list-page2-desktop.png` / `-phone.png`: the last page of 23: three rows, "Newer" only.
  - `focus-back-link-desktop.png`: the top link after one Tab: underlined, with the brass focus
    ring.
  - `out-of-range-desktop.png` / `-phone.png`: `?page=9`: "No hearings on this page", with the
    way back and "Go to the first page".
  - `unavailable-desktop.png` / `-phone.png`: storage off: "Past hearings aren't available", its
    text and both ways back, no list.
  - `empty-desktop.png` / `-phone.png`: an empty database: "No saved hearings yet".
  - `unavailable-503-desktop.png` / `-phone.png` (taken in the first half; that page is unchanged
    since): the list can't be read: the 503 message page with its solid "Back to the case"
    button.
  - `home-bottom-desktop.png` and `home-bottom-phone.png`: the home page under the start form: the
    "Past hearings" card with its line and the outline "Browse past hearings" button; "Start the
    hearing" is still the only solid button.
  - `hearing-ended-bottom-desktop.png` and `hearing-ended-bottom-phone.png`: a finished demo
    hearing: the count, the totals, "Download this hearing (JSON)" and under it the "Past
    hearings" card ("See this hearing next to the others that ran on this site.").
- Safari check: done by the owner on 2026-12-14 at about 16:20 (UTC+2), locally on
  `feat/past-hearings`, first with saving on (a SQLite file in `~/verdikt-scratch/pr89-safari/`),
  then without `DATABASE_URL`. All of what follows is **the owner's report**; there is no
  screenshot. The owner saw:
  - the "Past hearings" card under the start form on the home page;
  - the card under the download link after a hearing ended;
  - the list newest first, with the brass "← Back to the case" link on top and the outline
    "← Back to the case" button at the bottom;
  - "Open" reopening a hearing;
  - the list stacking into blocks at 375 px in Responsive Design Mode;
  - "Past hearings aren't available" with no database.

### Live check of PR #88 (#84), on the live site
Done by the owner on 2026-12-13 at about 10:15 (UTC+2), in their Safari, on the live site.
Which part rests on what:
- **The owner's screenshot** shows the not-found text: `/hearings/00000000000000000000000000000000`
  gave "Hearing not found" with the text saying hearings are kept in memory only (the live site
  runs with storage off).
- **The owner's report** (no screenshot): demo hearing `0088b93a129948a68362393d70106b51` ran to
  "Finished", and the "Download this hearing (JSON)" link appeared.
- **The downloaded file** (kept by the owner, not in the repo) shows the export:
  `verdikt-hearing-0088b93a129948a68362393d70106b51.json` with exactly the keys `id`, `state`,
  `created_at`, `ended_at`, `events` and `result`; state `finished`; created
  2026-12-13T08:15:06Z, ended 08:15:20Z.

### Live check of PR #89 (#85), on the live site
Recorded in [ui-polish.md](ui-polish.md#pr-89-live-check) (written in the PR for #90).

### What changed
- `storage/store.py`: `HearingSummary` and `HearingStore.summaries(limit, offset)`: named summary
  columns only, newest first with the id as tie-break, rows of another `storage_version` or a
  state that isn't an ending skipped, `StorageUnavailable` on a database error (password hidden).
- New `page/past.py`: `parse_page`, `build_past_data`, the row text (`count_text`, `money` with
  an exact half rounded up as JavaScript does, `cost_text`, `started_text`) and the four kinds of
  page; it takes the summaries through a protocol and never imports `storage/`.
- `main.py`: `GET /hearings` (page checked first; off and error share one message; 503 with
  `Retry-After: 30` when the list can't be read).
- `labels.py`: the page's words, the four end states ("crashed" was missing), the card's words,
  the arrow. Templates: `hearings.html`, `partials/entry_card.html`; `index.html` and
  `hearing.html` include the card (on the hearing page inside the block shown after the end).
  `tokens.css`: `--measure-list`; `page.css`: the table, its phone layout, the way back, the card.
- Tests: new `tests/test_past_hearings.py`, `tests/data/count-wording.json` and
  `tests/js/hearing/wording.test.js`; additions to `test_storage.py`, `test_start_form.py`,
  `test_hearing_page.py`, `test_page_data.py`, `test_architecture.py`, `test_packages.py` and
  `test_stream.py` (its test request now carries a query string); the page-data fixtures.
- Docs: architecture.md (§1, §4, §6, §7, §8); how-it-works.md (the new "Finding a past hearing"
  section, and four "not built yet" lines removed); README; CLAUDE.md's layout; intent.md; the
  roadmap; a dated note in ADR 0011; issue #85's wording; B146 in docs/bug-report.md.

### Review
- Independent review of PR #89: READY TO MERGE, no findings. B146 confirmed fixed (moved to
  "Fixed" in docs/bug-report.md).
- Not filed by the reviewer, one line each:
  - On a phone, a row's cost or count can wrap onto a line starting with "·" (deferred to the
    look refresh).
  - "Go to the first page" sits above the back button on a phone (intended).
  - Light mode shows the dark design (by design).
  - Repeated `/hearings` requests are not limited (step 11's limits).
- Result: ready to merge; the owner's Safari check passed.

### Open items carried forward
- B146 (a stale test count in how-it-works, and a stale CSS comment): found and fixed in this
  PR, confirmed by the review.
- The phone rows' "·" wrap: not filed, deferred to the look refresh.
- B141 and B142: open, deferred by owner. B126: open, fix at step 11.

## Hosted database on the live site (#107, PR #108)

**What it delivers:** the live site saves its hearings to a hosted Postgres database, and the docs
say so. Docs only: no code change and no OpenSpec change.

Merge: see PR #108.

### What was set up
The owner's report, 16 Dec 2026:
- A Postgres project on Neon's free plan, in AWS Europe Central 1 (Frankfurt), the same region as
  the Render service.
- The owner pasted Neon's direct connection string (connection pooling off) into Render as
  `DATABASE_URL`. The string, the host name, the user name and the password are not in the repo.
- A read-only survey of the code found that no change was needed: `pool_pre_ping` is on, a URL
  with `sslmode=require&channel_binding=require` is accepted, `/healthz` and `/` don't query the
  database, and the 5 s connect timeout covers Neon's wake-up.

### Live checks
All on the live site, 16 Dec 2026, times in UTC+2. All of it is **the owner's report**; there are
no screenshots.

| Time | Check | Result |
|---|---|---|
| 10:48 | `/healthz` | `"storage": "on"` |
| 10:49 | A demo hearing, then `/hearings` | Hearing `138c0a0f5805485d83074341ecc6dcd8` is listed: multi-model, finished, 2 justified, 1 not justified, 0 not given, cost simulated |
| 10:56 | `/hearings` after about 6 idle minutes (Neon asleep) | The page loaded and listed the hearing |
| 10:57 | The hearing's page after "Restart service" in Render | The page still opened |

### Live check of PR #104 (#103), on the live site
The owner's report, no screenshots: done 16 Dec 2026, before 10:34 (UTC+2), in a Safari Private
window. The scales icon showed in the tab, and in one demo hearing each side argued its own case.

### What changed
- README, how-it-works.md and intent.md: the live site has a database. The verification index:
  step 9 is done, with PR #89 and this PR added.
- `.env.example` and [ADR 0011](../adr/0011-saving-hearings.md) ("Production database"): the
  direct host and why, what a keep-alive pinger may request, and what a failed start needs.
- Older records that say the live site had no database (the live checks of PR #88 and PR #89) stay
  as they are: they were true on their dates.

### Checks at merge
- 1515 pytest and 158 Node tests pass, the same as on main (docs only); `ruff check` and
  `ruff format --check` clean. `PROMPT_VERSION` is unchanged. CI at merge: see PR #108.
- Safari check: not needed (no change to the pages in this PR).

### Review
- Independent review: skipped by owner (docs-only; the owner checked the full diff).
