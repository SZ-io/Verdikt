# Tasks

Before each commit, run this as a plain `&&` chain with no pipe: `uv run ruff check . && uv run ruff format --check . && uv run pytest -q && node --test tests/js/`.

The work is in two halves.
- **Half A:** the query, the route, the page and their tests.
- **Half B:** the entry card, the docs, the verification, the manual Postgres check and the PR. Half B ends when the PR is open with CI green.

Between the halves is a STOP: report, then wait for the owner.

Not part of the build: the independent review runs in a separate fresh session, and the archive is the owner's command, after the review and the owner's local Safari check.

Tests use SQLite files in `tmp_path` only. No test opens a Postgres connection. No test or doc holds a Postgres URL with a user and password (gitleaks). A fake password in a test is built from parts.

# Half A: the list page

## 1. The store's list query

- [x] 1.1 In `storage/store.py`, add `HearingSummary` and `HearingStore.summaries(limit=, offset=)` (design D3): named columns only, the storage-version and end-state filter in SQL, `created_at DESC, id DESC`, a summary that fails validation skipped with one log line, any database error logged redacted and raised as `StorageUnavailable`. Re-export `HearingSummary` from `storage/__init__.py`. Verify with tests in `tests/test_storage.py`, one per scenario of the storage delta:
  - newest first; equal start times ordered by id, stable on repeat reads;
  - 25 rows, limit 21 offset 20, gives the 5 oldest;
  - an offset past the end gives `[]`;
  - recorded SQL (`before_cursor_execute`) never selects `hearings.events` or `hearings.result`;
  - a row with non-JSON `events` and `result` still lists;
  - storage version 2 and state `running` are left out;
  - a finished demo hearing's counts, `not_given`, cost, `cost_complete` and `simulated`; a stopped one has no count and no cost;
  - a dropped table raises `StorageUnavailable` (not a sqlalchemy exception), one log line;
  - an error holding the URL with a fake password logs no line holding the password.

  `tests/test_packages.py` covers the new re-export.

## 2. Words and row text

- [x] 2.1 `labels.py`: every word in design D7, with the owner's texts exactly. Verify in `tests/test_page_data.py`: every `RunState` except `running` has a `run_state_*` word; the owner's texts (the shared "aren't available" title and body, card title, home line, hearing line, button) equal their literals.
- [ ] 2.2 `page/past.py` (re-exported from `page/__init__.py`): `PAGE_SIZE`, `MAX_PAGE`, `parse_page`, `count_text`, `cost_text`, `started_text`, `build_past_data`, rows taken through a `Protocol` (design D2, D4, D5, D6). Verify in `tests/test_past_hearings.py`:
  - `parse_page`: `None` → 1; `1`, `20`, `MAX_PAGE` valid; `0`, `-1`, `abc`, `1.5`, `01`, `""`, `" 1"`, a 5000-digit string and `MAX_PAGE + 1` → `None`;
  - `cost_text`: simulated wins over a total; none recorded; partial; the money format;
  - `started_text`: `2026-12-13 08:15` and the ISO datetime for 08:15:06Z;
  - `build_past_data`: each `kind`, the Newer and Older URLs (page 1 has no `?page=`), no seed and no model id anywhere in the dict.
- [ ] 2.3 The shared wording fixture `tests/data/count-wording.json` (design D5): counts and money cases with their expected text. Verify:
  - pytest: `count_text` and `str(VerdictCount)` give each expected count text, and `cost_text` each expected money text;
  - Node (`tests/js/hearing/wording.test.js`): `pageView` gives each count text and, through `totalsText`, each money text;
  - changing one word in either language makes one test fail (tried once by hand, then reverted).
- [ ] 2.4 `tests/test_architecture.py`: `storage` is not in `graph["page"]`. Verify: the architecture tests pass.

## 3. The route and the page

- [ ] 3.1 `main.py`: `GET /hearings` (design D1): `page` read as raw text; `parse_page` first; off and error answered with the one shared message, without the store; `summaries(limit=PAGE_SIZE + 1, offset=...)` in `asyncio.to_thread`; `StorageUnavailable` → the 503 message page with `Retry-After: 30`. Update the module docstring. Verify with tests in `tests/test_past_hearings.py`, one per scenario of the page delta's list, paging, page-check, storage-state and 503 requirements:
  - three saved demo hearings listed newest first, each linking to its page;
  - a held running hearing is not listed;
  - 21 saved: page 1 has 20 rows, Older and no Newer; page 2 has 1 row, Newer and no Older; 20 saved: no links;
  - every bad `page` value gives 200 and the message, and a store spy is never called; `page=2` with 3 saved gives the message;
  - off and error give 200 with the same shared title and text, a link home and no table (and `/healthz` still says off or error); empty gives 200 with its text;
  - a dropped table gives 503 HTML with `Retry-After: 30`, no traceback;
  - a demo hearing listed by an app with a fake key set still says "simulated";
  - no seed, model id or database URL in the HTML;
  - `POST /hearings` still 201; the events and export 404s and an unknown path stay JSON; `/hearings/` redirects to `/hearings`.
- [ ] 3.2 `templates/hearings.html` and `partials/empty_state.html`'s optional link; the table styles and the phone stacking in `static/page.css` (design D8). Verify:
  - the template and style checks in `tests/test_page_style.py` pass for the new files; every new text color has a declared pair;
  - the HTML has the explicit table roles, the caption, the count label as a heading, and `time` elements;
  - `message.html` pages (not found, 500, 503) are unchanged (their existing tests pass);
  - by hand with uvicorn and a SQLite `DATABASE_URL`: the page at desktop width and 375 px wide (headless Chrome), no sideways scroll, each row one block, focus ring on the links.

## STOP: report Half A

Stop here and report to the owner before starting Half B:
- what was built, file by file;
- the test count before and after, and the pre-commit chain's result;
- the 375 px screenshot and a desktop one;
- anything in the design that turned out wrong, or any new bug, logged in docs/bug-report.md.

Wait for the owner's go-ahead.

# Half B: entry card, docs, verification

## 4. The entry card

- [ ] 4.1 `partials/entry_card.html` and the `.entry-card` styles (design D9). Home: `index.html` includes it after the start form. Verify in `tests/test_start_form.py`:
  - the card's title, line and a link to `/hearings` with the button text, after the form;
  - exactly one solid `.button` on the home page (the start button); the card's link has `button-quiet`;
  - with a store whose `summaries` raises, `/` is 200 and the store is never called.
- [ ] 4.2 Hearing page: the `data-field="export"` element becomes the `after-end` wrapper holding the download link and the card (design D9); no script change. Regenerate the page-data fixtures (`uv run python tests/make_event_fixtures.py`). Verify:
  - `tests/test_hearing_page.py`: the card's link to `/hearings` and the download link are both inside the one hidden element;
  - the existing download-link tests (Python and Node) pass unchanged;
  - `git diff tests/data` shows only the new label keys;
  - by hand with uvicorn: the card appears with the download link when a demo hearing ends, at desktop width and 375 px.

## 5. Docs and records

- [ ] 5.1 Update issue #85's body with `gh issue edit 85` where the design settled a detail: 200 for a bad page, `MAX_PAGE`, the one shared off/error message, the card on both pages, the shared wording fixture. Verify: `gh issue view 85` shows it.
- [ ] 5.2 `docs/architecture.md`: §1 (`page/past.py`; `page` does not import `storage`), §4 (`GET /hearings` and its codes), §6 (the list tests, the wording fixture), §7 (step 9 done), §8 (the route, `hearings.html`, `entry_card.html`, the wrapper on the hearing page). Verify: the mermaid diagram still matches `package_imports`.
- [ ] 5.3 `docs/how-it-works.md`: the past hearings page in plain language (what it lists, paging, what a visitor sees when the database isn't available, the card), replacing the placeholders at about lines 694, 800, 1112 and 1256. Verify: `grep -n "#85\|past hearings" docs/how-it-works.md` shows only accurate lines.
- [ ] 5.4 The other stale lines: `README.md` (line ~120's step 9 row, and what a visitor can do), `CLAUDE.md`'s Layout (`page/past.py`, `hearings.html`, `entry_card.html`), `docs/roadmap.md` (step 9 row: the PR link with #85, status done), `docs/adr/0011-saving-hearings.md` (a dated note pointing to this change, without rewriting the record). Then `grep -rn "#85\|past hearings page" README.md CLAUDE.md docs src --include=*.md --include=*.py --include=*.html`, and fix every line this PR makes stale (bug-report history and older verification sections excepted). Verify: the search shows no stale line.
- [ ] 5.5 `docs/bug-report.md`: log any bug found in this PR, each with a "Fix at" step. Verify: every new entry has one.

## 6. Verification and the manual Postgres check

- [ ] 6.1 Manual Postgres-in-Docker check (design D11). One named throwaway container (`verdikt-pg-check`), the password in the shell only, never in a repo file, the verification file or the PR text:
  1. start `postgres:17` as `verdikt-pg-check` on `127.0.0.1:5433` with no named volume;
  2. start uvicorn with `DATABASE_URL` set in the shell only; `/healthz` says `"storage": "on"`;
  3. save at least 21 hearings;
  4. `GET /hearings` (20 rows, newest first, Older), `?page=2` (the rest, Newer), `?page=3` (past the end: 200 and the message), `?page=abc` (200 and the message);
  5. no log line holds the password;
  6. remove only that container (`docker rm -fv verdikt-pg-check`); remove nothing else.

  Verify: the verification file names the date, the image tag and each status code seen.
- [ ] 6.2 Add a "Past hearings page (#85, PR #<N>)" section to `docs/verification/step-9-saving.md`: the planning (this change, the owner's decisions), the PR and branch rows with "Merge: see PR #<N>", the checks at merge (pytest and Node counts before and after, ruff, CI, `PROMPT_VERSION` unchanged), what changed file by file, the manual checks (3.2, 4.2, 6.1, with the screenshots in `docs/verification/screenshots/`), and **PR #88's live check** from docs/status.md (2026-12-13, about 10:15 UTC+2, the owner's Safari on the live site: the unknown id's "kept in memory only" text; demo hearing `0088b93a129948a68362393d70106b51`, its download link, and the file `verdikt-hearing-<id>.json` with exactly `id, state, created_at, ended_at, events, result`, state "finished", 08:15:06Z to 08:15:20Z). Update the file's opening paragraph and its "Open items carried forward". Verify: every link resolves.

## 7. Open the PR

- [ ] 7.1 Open the PR ("Closes #85") with CI green (test, docker, secrets). Verify: `gh pr checks` is all green, gitleaks included. The build stops here.

## Workflow follow-up

- The independent fresh-session review runs in a separate session; its findings go to docs/bug-report.md.
- The owner checks the pages locally in Safari (list, empty, "aren't available", a phone width, the card on both pages).
- Tick #85 in #27's checklist and in docs/status.md; step 9 then closes (milestone #12, umbrella #27).
- The owner archives the change (`openspec archive past-hearings`) as the last commit.
- After merge: live check on the live site (storage off until it is connected): `/hearings` shows the "Past hearings aren't available" message, and the card shows on the home page and after a demo hearing ends.
