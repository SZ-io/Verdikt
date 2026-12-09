# Tasks

Before each commit, run this as a plain `&&` chain with no pipe: `uv run ruff check . && uv run ruff format --check . && uv run pytest -q && node --test tests/js/`.

The work is in two halves. **Half A** builds the code and its tests. **Half B** covers the browser checks, the docs, the verification and the review. Between them is a STOP: report, then wait for the owner.

# Half A: code and tests

## 1. Issue wording and words

- [x] 1.1 Update #76's body with `gh issue edit 76`:
  - "`static/js/start.js`" becomes "`static/js/start/reply.js` (pure) and `static/js/start/main.js` (thin)";
  - add the 60 s timeout (a timeout shows the network banner);
  - add "Starting…" (announced, same size);
  - the button is hidden with a `visibility: hidden` class;
  - the page URL check is `^/hearings/[0-9a-f]{32}$` instead of "starts with `/hearings/`";
  - name the spec deltas (`page`, `case`).

  Verify: `gh issue view 76` shows the new wording, and no line still says `start.js`.
- [x] 1.2 Update `labels.py` (design D5):
  - remove `hearings_unavailable`;
  - add the "The start form (#76)" group: `start_heading`, `mode_multi_hint`, `mode_single_hint`, `start_button`, `starting`, `noscript_start`, `start_busy` (with `{seconds}`), `start_busy_one`, `start_busy_soon`, `start_demo_only`, `start_setup_failed`, `start_network`, `start_error`.

  Verify:
  - `grep -rn hearings_unavailable src tests` finds nothing;
  - a test in `tests/test_start_form.py` checks that only `start_busy` holds `{seconds}`, and that no start word contains a digit (B101);
  - the name and speaker-id checks in `tests/test_prompts.py` pass.
- [x] 1.3 Regenerate `tests/data/events/page-data.json` with `uv run python tests/make_event_fixtures.py`. Verify: `tests/test_event_fixtures.py` passes, and `git diff` on the fixture shows only the `words` changes.

## 2. Start data and templates

- [x] 2.1 Write `src/verdikt/page/start.py` with `build_start_data(settings, *, labels=LABELS)` (D3), and re-export it from `page/__init__.py`. Verify, with unit tests in `tests/test_start_form.py`:
  - the modes are `multi` then `single`, with labels and hints from the words;
  - `default_mode` follows `HEARING_MODE` for both values;
  - `start_url` is `/hearings`;
  - `words` equals `asdict(LABELS)`;
  - `from verdikt.page import build_start_data` works;
  - `tests/test_architecture.py` passes, with no cycle.
- [x] 2.2 Templates (D4):
  - `partials/noscript.html` takes `notice`, and `hearing.html` passes `data.words.noscript_notice`;
  - new `partials/start_form.html`: fieldset and legend, two radios with `checked` on the default, the button with two label spans and `js-reveal`, the `role="status"` region, the empty `role="alert"` region last;
  - `index.html` includes it after `charge_sheet`, plus the `#page-data` JSON (`tojson`) and the one module script `js/start/main.js`;
  - `index()` in `main.py` passes `data=build_start_data(request.app.state.settings)`.

  Verify:
  - `tests/test_hearing_page.py` passes unchanged (the hearing page's noscript notice is the same);
  - `test_no_inline_styles_in_templates` passes on the new partial.
- [x] 2.3 Write the home-page tests in `tests/test_start_form.py` and `tests/test_app.py`. Each spec scenario gets a test:
  - "The default mode is checked": both `HEARING_MODE` values, through `monkeypatch.setenv` and a fresh `TestClient(app)`;
  - "Mode only": the only `<input>`s are the two `mode` radios, and no configured model id from `Settings()` (pools and `SINGLE_MODELS`) is in the HTML;
  - "A native submission goes home": `action="/"` and `method="get"`;
  - "The data block matches the settings and the words": the parsed `#page-data` equals `build_start_data(...)`;
  - "The notice and the hidden button": the `<noscript>` holds `noscript_start`, and the button has `js-reveal`;
  - "Both labels are in the button": the idle and "Starting…" labels, and exactly one `role="status"`;
  - "One alert region, there from the start": exactly one `role="alert"`, and it is empty;
  - "The banner sits right under the button": the element right after the button is the alert region;
  - "The server's ids fit the pattern": a real 201's `url` fully matches `/hearings/[0-9a-f]{32}`;
  - the case spec's "The start form follows the charge sheet": the form comes after the question, and "Hearings are not available yet." is absent. `test_index_shows_the_question_and_status` is renamed to `test_index_shows_the_question_and_the_start_form`.

  Verify: these tests pass, and each fails when its part is removed from the template (try at least the radio `checked`, `js-reveal` and the alert region).

## 3. The pure module

- [x] 3.1 Write `static/js/start/reply.js` (D1), with every export from the D1 table, no browser globals, and words only from the `words` argument. Verify: `node --test tests/js/` runs it, and a test asserts the file does not mention `document`, `window`, `fetch` or `location`, the same way the hearing page's pure-module test does.
- [x] 3.2 Write `tests/js/start/reply.test.js`, with words from `tests/data/events/page-data.json`. There is one test or test table per scenario:
  - "A second submit is refused";
  - "The in-flight view";
  - "A good reply";
  - "A bad page URL" (all nine samples);
  - "A body that is not JSON" (`undefined`);
  - "Each status has its banner" (503, 403, 500, 422, 404, 502);
  - "A network failure", for both a rejection and a timeout;
  - "The server's message is never shown": a body with `detail: "SECRET"` never appears in the view;
  - "A usable wait" (`30`, `1`, `3600`, `030`, with the singular word for 1);
  - "An unusable wait" (missing, ``, `0`, `3601`, `30.0`, ` 30`, `-5`, `1e3`, `+30`, an HTTP date);
  - "Ready again" (enabled, idle label, empty status, focus requested), and the focus request is cleared after one read;
  - "A new try hides the old banner";
  - "The timeout length" (`START_TIMEOUT_MS === 60000`);
  - "A timeout is a network failure";
  - "Back after a start";
  - "A first load";
  - "A late reply after the reset is ignored";
  - "A late reply during a newer start is ignored" (the token).

  Verify: all pass, and changing `PAGE_URL` to "starts with `/hearings/`" or widening `retrySeconds` makes at least one test fail (try both, then revert).

## 4. Wiring and look

- [x] 4.1 Write `static/js/start/main.js` (D1, D2, D7, D8):
  - read `#page-data` and remove `js-reveal`;
  - on `submit`: `preventDefault`, `begin`, render, then `fetch` with `AbortSignal.timeout(START_TIMEOUT_MS)`, then `outcome` or `failed`, then render;
  - on `pageshow`: `pageShown`;
  - render writes `textContent` and toggles `disabled` and `is-busy`, then calls `focus()` and `banner.scrollIntoView({block: "nearest"})` when asked;
  - `location.assign` for `go`;
  - everything inside an exported `startForm({doc, win, request, assign, timeout})`, called with the real browser objects only when a `document` exists.

  Verify: the existing JS checks pass on it (no unsafe calls, no `.style`, no colors, no speaker ids), and `node --test tests/js/` and pytest pass.
- [x] 4.2 Write `tests/js/start/main.test.js` (design D9): a fake page, a fake request function and a fake timeout, with no real waiting. There is one test per scenario of "The page's script applies the start rules": one request for two submits, the page while in flight, the page after a banner, a new try clears the banner, the timeout, navigation only for a good page URL, Back and first load, and a late reply. There is also one test per scenario of "A failed start's banner is in view": it scrolls with `block: "nearest"` after the focus, and there is no scroll without a banner. Verify: all pass, and each test fails when its behavior is removed. Try each one by editing `main.js` or `reply.js` in turn, then revert, and list the results in the Half A report.
- [x] 4.3 Add `START_JS = ["static/js/start/reply.js", "static/js/start/main.js"]` to `tests/test_page_style.py`, and rename `test_the_js_checks_read_the_hearing_modules` to `test_the_js_checks_read_the_page_modules`, asserting both lists. Verify:
  - it passes;
  - it fails if a start module is moved out of `static/` (try it);
  - this covers "The checks read the start scripts".
- [x] 4.4 Styles in `page.css` (D6):
  - `.js-reveal`;
  - the inline-grid button with stacked labels and `.is-busy`;
  - `cursor: progress`;
  - stacked radio rows with hints;
  - `.start-banner:empty` and the filled banner.

  Add tokens only if a new value is needed. Add a pytest in `tests/test_start_form.py` for "The hiding class keeps the space": the `.js-reveal` rule has `visibility: hidden` and no `display: none`. Verify:
  - `tests/test_page_style.py` passes (no literal lengths or colors, the contrast pairs unchanged or declared);
  - the new test passes.
- [x] 4.5 Update the CLAUDE.md Layout: `page/start.py` (`build_start_data`: the home page's start data), `static/js/start/` (`reply.js` pure, `main.js` wiring) and `tests/js/start/`. Verify: the names appear in the Layout block.
- [x] 4.6 docs/bug-report.md: log any bug found while building Half A, with "Fix at". Verify: each entry has Found, Fix at, Problem and Fix lines.

## STOP: report Half A

Stop here and report to the owner before starting Half B:
- what was built, file by file;
- the test counts (pytest and Node), and the result of the pre-commit chain;
- the mutation checks tried in 2.3, 3.2, 4.2 and 4.3, and their results;
- the final banner wording from `labels.py`;
- any deviation from design.md, and any new bug entries.

Then wait for approval. Commits in Half A are made only if the owner asked for them.

# Half B: browser checks, docs, verification, review

## 5. UI checks in a real browser

- [x] 5.1 Write a scratch launcher in `~/verdikt-scratch/start-states/`, outside the repo. It runs the real app with a small middleware that answers `POST /hearings`, chosen by an environment variable, with:
  - 503 + `Retry-After: 30`;
  - 503 + `Retry-After: 0`;
  - 503 with no `Retry-After`;
  - 403, 500 and 422;
  - 201 with a bad `url`;
  - 201 with a body that is not JSON;
  - a reply held for 65 s (the timeout).

  Otherwise it passes the request to the real route. Network failure: stop the server after the page loads. No real model calls. Verify: each case can be reached with `curl -i -X POST`.
- [x] 5.2 Screenshots with the written method (headless Chrome; desktop at 1280 px; phone at 375 px through the iframe and `sips` crop; `~/verdikt-scratch/shoot.sh`), saved in `docs/verification/screenshots/`:
  - the home page before the script runs (JS off) and after;
  - "Starting…";
  - each banner: busy with seconds, busy "in a moment", demo only, set-up failed, network, generic error.

  Verify: each file is 1280 or 375 px wide (`sips -g pixelWidth`), and the 375 px shots show no horizontal scrolling (scroll width equals client width, read in the browser).
- [x] 5.3 No layout jumps, in Chrome: read the button's `getBoundingClientRect()` with JS off, after load, while it reads "Starting…" (held reply) and after a banner. Verify: the four boxes are equal, and the banner's top is below the button's bottom. Note this in the verification file.
- [x] 5.4 The banner is in view on a phone ("Visible on a phone"): at 375 px wide, in Chrome with the iframe method and in Safari's responsive mode, scroll so the button is at the bottom of the window, then trigger a 503. Verify: the banner's `getBoundingClientRect().bottom` is at most the window height, and a screenshot shows the whole banner.
- [x] 5.5 Keyboard, in Chrome:
  - Tab to the radios, arrow keys switch them, Enter on a radio starts;
  - double Enter sends one request (the server log shows one POST);
  - after a banner, focus is on the button with the brass ring.

  Verify: noted in the verification file, with a screenshot of the ring.
- [x] 5.6 The owner's Safari check on the deployed branch or locally:
  - start a hearing, then go Back: the button is enabled and reads its idle label, with no banner;
  - the busy banner, right under the button;
  - the phone width in responsive design mode;
  - a held request: "Starting…", then the network banner.

  Verify: the owner's result is noted in the verification file.

## 6. Docs

- [x] 6.1 Fix the stale lines found in the survey:
  - `README.md:12` and `:119` (the start form is built; only #73 is left in step 10; how to start a hearing from the home page);
  - `docs/architecture.md:392-394` (section 7: built), plus section 8 "Front end" (the start page's data, `static/js/start/`, the same rules as the hearing page);
  - `docs/intent.md:79` (start form built);
  - `docs/how-it-works.md:378`, `:800`, `:868`, `:940`, `:968`, `:988`, `:1000` and `:1078`. Also a plain-language section on the start form: choose the mode, press start, what each message means, and that the wait comes from the site;
  - `docs/roadmap.md:45` (the PR link with #76, and #73 to come);
  - the mockup `docs/design/hearing-page.html:395` ("about 60 seconds" becomes the wait from `Retry-After`, with an example of 30 seconds marked as an example) (B101).

  Verify: `grep -rn "not available yet\|about 60 seconds\|start form (#76)\|comes next (#76)" README.md docs CLAUDE.md` finds only the bug report's history, and a stale-words search (`planned`, `next`, `will`, test counts) finds nothing about this PR's work.
- [x] 6.2 docs/bug-report.md: tick B101 with "Fixed: PR #<N>" once the review confirms it, and log any bug found in Half B. Verify: B101 names the PR, and every new entry has Fix at.

## 7. Verification

- [x] 7.1 Add a "Start form (#76, PR #<N>)" section to `docs/verification/step-10-hearing-page.md`, and update the index row in `docs/verification/README.md`. The section holds:
  - **PR #77's live check**, from `~/verdikt-scratch/pr77-live-check/`, run at 2026-12-08T19:56:30Z:
    - the warm-up `GET /healthz` 200 took 17.5 s (the cold start);
    - `POST /hearings` `{"mode":"multi"}` gave 201 `application/json` with `{id, url}` and `location` equal to `url`;
    - `GET` of that URL gave 200 `text/html` ("Hearing · Verdikt", the demo notice, the noscript notice, `events_url`, `main.js`);
    - `GET /hearings/nope` gave 404 `text/html` ("Hearing not found", a link to `/`).

    Include the commands, as in `commands.sh`. Then the owner's Safari check on 2026-12-08: `/hearings/9d45aee86b684bcdac6ecb997e0f584e` showed the finished hearing, and `/hearings/nope` showed the "not found" page.
  - the test counts (pytest and Node) and the CI result;
  - the screenshots, and the layout, keyboard and Safari notes from section 5;
  - the steps-10 table rows: #76 as built, and `start-form` as the change;
  - "Merge: see PR #<N>".

  Verify: every screenshot link resolves (a `ls` of each path), and the PR #77 numbers match the raw files.

## 8. Review

- [x] 8.1 Open the PR ("Closes #76") with CI green (test with Node, docker, secrets). Verify: `gh pr checks` is all green.
- [x] 8.2 Independent fresh-session review with the review prompt in docs/status.md. Fix the findings in docs/bug-report.md, then a re-check. Verify: the reviewer's verdict is READY TO MERGE.

## Workflow follow-up

- Archive the OpenSpec change (`openspec archive start-form`) as the last commit. The `page` and `case` deltas go into `openspec/specs/`.
- After merge: tick #76 in #28's checklist and in docs/status.md. The live check of this PR (the start form on the live site: a start, then the hearing page) goes into #73's PR.
