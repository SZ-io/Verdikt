# Tasks

Before each commit, run this as a plain `&&` chain with no pipe: `uv run ruff check . && uv run ruff format --check . && uv run pytest -q && node --test tests/js/`.

The work is in two halves.
- **Half A:** reopen. `store.find`, the runner's `ended_at` and snapshot, `reopen.py`, and the page and events routes falling back to the store. Also the two not-found texts (B135) and the 500 and 503 error pages.
- **Half B:** export. The export route, the download link (template and script), the docs, the manual Postgres check and the verification. Half B ends when the PR is open with CI green.

Not part of the build: the independent review runs in a separate fresh session, and the archive is the owner's command, after the review and the owner's local Safari check.

Between the halves is a STOP: report, then wait for the owner.

Tests use SQLite files in `tmp_path` only. No test opens a Postgres connection. No test or doc holds a Postgres URL with a user and password (gitleaks). A fake password in a test is built from parts.

# Half A: reopen a saved hearing

## 1. The store and the runner

- [x] 1.1 In `storage/store.py`, add `UnreadableHearing` and `StorageUnavailable`, and `HearingStore.find(id)` (design D2). `load` stays as it is. Re-export both errors from `storage/__init__.py`. Verify with tests in `tests/test_storage.py`, one per scenario of the storage delta:
  - found equals load;
  - unknown gives `None` and logs nothing;
  - an edited result raises `UnreadableHearing`, with one error line naming the id;
  - `storage_version` 2 raises `UnreadableHearing`;
  - a dropped table raises `StorageUnavailable`, which is not a sqlalchemy exception, with one line naming the id;
  - an error holding the full URL with a fake password logs no line holding the password.

  `tests/test_packages.py` covers the new re-exports.
- [x] 1.2 In `runner.py`, add `_Run.ended_at`, set in `_end`. Move the `EndedHearing` building into `_snapshot(run)`, and add `snapshot(id)` (design D6). Update the module docstring: saved hearings are reopened by `reopen.py`, not by the runner. Verify:
  - every existing runner test passes unchanged;
  - new tests in `tests/test_runner.py`, one per scenario of the runner delta: `None` while running, the record after the end, equal to what a recording store got, stopped, unknown id;
  - `tests/test_architecture.py`'s "storage not in graph['runner']" still passes.

## 2. `reopen.py`

- [x] 2.1 Create `src/verdikt/reopen.py` with `HearingNotFound`, `FoundHearing`, `find_hearing` and `HearingExport` (design D1, D5). `find_hearing` calls `store.find` through `asyncio.to_thread`. Verify with tests in `tests/test_reopen.py`, with a real runner and a real store on a SQLite file:
  - a hearing in memory is found without the store being read (a spy on `find`);
  - a hearing only in the store is found, not running, and its `follow(0)` gives the saved events;
  - `follow(start)` past the end gives nothing;
  - unknown with a store, and with `store=None`, raises `HearingNotFound`;
  - `UnreadableHearing` and `StorageUnavailable` pass through;
  - `export()` is `None` while running, and equal from memory and from the store for the same hearing.
- [x] 2.2 `tests/test_architecture.py`: `reopen` imports `runner` and `storage`; `runner` still does not import `storage` or `reopen`; no cycle. Verify: the architecture tests pass, and the mermaid graph in `docs/architecture.md` is updated (task 6.2).

## 3. The routes and the words

- [x] 3.1 `labels.py`: add `not_found_body_saved`, `reopen_unreadable_title`, `reopen_unreadable_body`, `reopen_unavailable_title`, `reopen_unavailable_body` (design D4, exact wording there). `not_found_body` is unchanged. `page/data.py`: `build_not_found_data(storage)` picks the body, and `build_message_data(title, body)` serves the error pages. Rename `not_found.html` to `message.html`. Verify in `tests/test_page_data.py`:
  - on gives the saved text, and off and error give the in-memory text;
  - the saved text does not contain "memory";
  - `not_found_body` equals today's literal (a guard that it did not change).
- [x] 3.2 `main.py`:
  - keep `app.state.store`;
  - the page route becomes `async` and uses `find_hearing` (404, 500, 503 pages; design D3);
  - `open_stream` uses `find_hearing` after the 400 check;
  - remove `NOT_FOUND_MESSAGE`, and take the 404 text from the storage state;
  - update the module docstring.

  Verify with tests in `tests/test_stream.py` and `tests/test_hearing_page.py`, each restart made with two `TestClient(app)` on one SQLite file (design D8). One test per scenario of the stream and page deltas:
  - the saved stream is byte-equal to the first app's;
  - every end state reopens;
  - memory comes first;
  - resume, and both 204s, on a saved hearing;
  - a bad `Last-Event-ID` never reaches the store;
  - a dropped hearing that was saved gives 200;
  - the 404 text follows the storage state (off, error, on), on the page and the stream alike;
  - unreadable gives 500 and unavailable gives 503 (+ `Retry-After: 30`), as JSON on the stream and HTML on the page, with no traceback in the HTML;
  - the saved page equals the page before the restart.
- [x] 3.3 Every existing test that names `not_found_body` or `NOT_FOUND_MESSAGE` still passes, with the off text where storage is off. Regenerate the page-data fixtures (`uv run python tests/make_event_fixtures.py`), and check that the diff holds only the new words. Verify: `git diff tests/data` shows only the new label keys.
- [x] 3.4 Replay after a restart: a test builds the page state (with the same Node reducer the fixture tests use) from the restarted app's stream and from the first app's, and they are deeply equal. If running Node from pytest is not already done in this repo, write the restarted stream as a fixture instead (`tests/data/events/reopened-finished.json`) and compare it in a Node test. Verify: the page delta's "A saved hearing replays as live" passes.

## STOP: report Half A

Stop here and report to the owner before starting Half B:
- what was built, file by file;
- the test count before and after, and the pre-commit chain's result;
- the manual uvicorn check: run a demo hearing with `DATABASE_URL=sqlite:///<tmp>/v.db`, restart, reopen the page in a browser, and check that it replays and ends;
- anything in the design that turned out wrong, or any new bug, logged in docs/bug-report.md.

Wait for the owner's go-ahead.

# Half B: export, link, docs

## 4. The export route

- [x] 4.1 `main.py`: `GET /hearings/{id}/export.json` (design D5): 200 with the attachment header, 409 with its message, and 404, 500 or 503 as the events route gives them. Verify with tests in `tests/test_export.py`, one per scenario of the stream delta's export requirement:
  - in memory: the six keys exactly, and events equal to the SSE data;
  - byte-equal after a restart;
  - failed, crashed and stopped;
  - 409 for a held hearing, which is still running afterwards;
  - 404 with off and with on, with the matching text;
  - no fake key and no fake password in either body;
  - no `DATABASE_URL` gives 200.

## 5. The download link

- [x] 5.1 `labels.py`: `export_link` = "Download this hearing (JSON)". `page/data.py`: `export_url`. `hearing.html`: the hidden link (design D7). Verify:
  - `tests/test_page_data.py`: `export_url` is `/hearings/<id>/export.json`;
  - `tests/test_hearing_page.py`: one link with `download`, inside a `hidden` element;
  - the template checks still pass;
  - the regenerated fixtures differ only by `export_url` and `export_link`.
- [x] 5.2 `static/js/hearing/view.js`: `exportShown: state.ended`. `render.js`: set the element's `hidden` from it. Verify with Node tests in `tests/js/hearing/`:
  - shown after the finished, failed and stopped fixtures;
  - hidden before each fixture's final event;
  - hidden after a lost connection;
  - the renderer toggles `hidden` both ways on a fake page.

  Then open the page in a browser with uvicorn: the link appears when the demo hearing ends, and the downloaded file opens as JSON.

  Done, with one change: `render.js` has no Node tests in this repo (it is the module that writes to the page, and the pure-module rule keeps tests on `view.js`), so "the renderer toggles `hidden` both ways on a fake page" was not written as a Node test. Instead, headless Chrome against uvicorn showed the link's element `hidden` while the hearing was still loading and shown after "Finished"; the export answered 409 while running and 200 with the attachment header and the six keys after the end.

## 6. Docs and records

- [x] 6.1 Update issue #84's body with `gh issue edit 84`:
  - the two not-found texts (storage off or error: unchanged; on: the saved text);
  - the 500 and 503 errors;
  - `reopen.py`;
  - the export's attachment header;
  - the script change for the link (if the owner agrees to it).

  Verify: `gh issue view 84` shows the new wording.
- [x] 6.2 `docs/architecture.md`:
  - section 1: `reopen.py` in the table and the diagram (`main --> reopen --> runner`, `reopen --> storage`);
  - section 4: the page and events routes' lookup order, and the export route with its status codes;
  - section 5: the export's shape;
  - section 6: the restart tests;
  - section 7: step 9 progress.

  Verify: the mermaid diagram matches `package_imports`.
- [x] 6.3 `docs/how-it-works.md`: update "Saving hearings" in plain language:
  - a saved hearing can be reopened after a restart;
  - what a visitor sees for an unknown link, with and without saving;
  - the download, and what it holds;
  - what happens when the database is down;
  - "Not built yet": the past hearings page (#85).

  Fix the lines #83 left as "saved, but not reopened yet". Verify: `grep -n "not reopened\|reopen" docs/how-it-works.md` shows only accurate lines.
- [x] 6.4 The other stale lines:
  - `README.md` (what saving gives a visitor, and the export);
  - `CLAUDE.md`'s Layout: add `reopen.py`, and `message.html` if templates are listed;
  - `docs/roadmap.md`'s step 9 row (the PR link with #84);
  - `docs/design/hearing-page.md` and `docs/design/hearing-page.html` (the not-found text, B135's fix);
  - the docstrings in `runner.py` and `storage/store.py` (`load`'s "only the tests use this for now").

  Then search: `grep -rn "#84\|in memory only\|not reopened\|kept in memory" README.md CLAUDE.md docs src --include=*.md --include=*.py --include=*.html`, and fix every line this PR makes stale (bug-report history and older verification files excepted). Verify: the search shows no stale line.
- [x] 6.5 `docs/adr/0011-saving-hearings.md`: add a dated note pointing to this change for reading back, without rewriting the record (the ADR README's rule). Verify: the link resolves.
- [x] 6.6 `docs/bug-report.md`: leave B135 unticked (the review ticks it after confirming the fix). Log any bug found in this PR, each with a "Fix at" step. Verify: every new entry has a "Fix at" step.

## 7. Verification

- [x] 7.1 Add a "Reopening and exporting a hearing (#84, PR #<N>)" section to `docs/verification/step-9-saving.md`:
  - the planning (this change, the owner's decisions);
  - the table row for the PR, and the branch row with "Merge: see PR #<N>";
  - the checks at merge: pytest and Node counts before and after, ruff, CI, `PROMPT_VERSION` unchanged;
  - what changed, file by file;
  - the manual checks (Half A's uvicorn check, 5.2's browser check, 7.2);
  - the review.

  Update the opening paragraph. Verify: every link resolves.
- [x] 7.2 Manual Postgres-in-Docker check (design D9), run on the build machine (the owner allowed starting Docker Desktop). One named throwaway container (`verdikt-pg-check`). The password lives in the shell only: never in a repo file, the verification file or the PR text.
  1. start `postgres:17` as `verdikt-pg-check` on `127.0.0.1:5433` with a throwaway password and no named volume;
  2. start uvicorn with `DATABASE_URL` set in the shell only, and check that `/healthz` says `"storage": "on"`;
  3. `POST /hearings` with `{"mode": "multi"}`, and wait for the end;
  4. stop uvicorn and start it again (after the export of step 5 is saved);
  5. before the restart (step 4), save that hearing's `export.json`; after it, `GET` the page (200), the events (every event, then the end; `Last-Event-ID` = last index gives 204), and `export.json` (200, the six keys), and check the export is byte-equal to the one saved before the restart;
  6. check that no log line holds the password;
  7. remove only that container (and its anonymous volume, with `docker rm -v`); remove nothing else.

  Record the commands with placeholders, and the results, in the verification file. Verify: the section names the date, the Postgres image tag and each status code seen.

## 8. Open the PR

- [x] 8.1 Open the PR ("Closes #84") with CI green (test, docker, secrets). Verify: `gh pr checks` is all green, gitleaks included. The build stops here.

  Done: PR #88, CI green (test, docker, secrets).

## Review fixes (PR #88)

- [x] B143: `find_hearing` (`reopen.py`) refuses an id that is not 32 lowercase hex characters as not found, before asking the runner or the store; the `Last-Event-ID` 400 still comes first. Verify: junk ids (including `%00`) get 404 on the page, events and export routes, and a recording store is never called.
- [x] B144: `HearingStore.load` raises `ValueError` for a saved state of `running`, so `find` reports `UnreadableHearing` and the routes give 500. Verify: a store test and an export, page and events test.
- [x] B145: `.export a` and `.export a:visited` use `--color-brass` with an underline; the global focus ring is unchanged. Verify: a style test reads the rule, and brass on the page background is a declared contrast pair.

## After the build (not build tasks)

- [x] The independent fresh-session review runs in a separate session, with the review prompt in docs/status.md. Its findings go to docs/bug-report.md; B135 is ticked only after it confirms the fix. Done: the review confirmed B135 and found B143-B145; the re-check confirmed those three fixed.
- [x] The owner checks the page locally in Safari. Done 2026-12-10 (step 9's verification).
- [x] The owner archives the change (`openspec archive reopen-hearings`) as the last commit.

## Workflow follow-up

- [x] Tick #84 in #27's checklist and in docs/status.md (done before the archive, with the review and the Safari check passed).
- After merge (not yet possible): live check on the live site (storage off until step 11): an unknown hearing still shows the in-memory text, and a finished demo hearing shows the download link and downloads.
