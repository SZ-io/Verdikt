# Tasks

Before each commit: `uv run ruff check . && uv run ruff format --check . && uv run pytest && node --test tests/js/`, run as a plain `&&` chain with no pipe.

## 1. Page words and the `page` package

- [x] 1.1 Add the page's words to `labels.py` (it stays at the top level, shared with the home page and #76): state labels, section titles, judge subtitle prefix, status-line, model, usage, "simulated" and "incomplete" texts, notes, banner titles and bodies (failed per reason, stopped, connection lost with no "restart"), reload and home, announcement templates, noscript, demo and not-found texts. Move `NOT_FOUND_MESSAGE`'s text there; `main.py` reads it from there. Verify: `tests/test_stream.py` still passes with the same 404 `detail`, and a test asserts the connection-lost words contain no "restart".
- [x] 1.2 Create the package `src/verdikt/page/`:
  - `__init__.py` holds re-exports only;
  - `data.py` holds `build_page_data` and `build_not_found_data` (D2).

  Verify, in `tests/test_page_data.py`:
  - speakers in case order with key, name, side, role line and initials from `case.py`;
  - judge subtitles built from the thinker;
  - headings equal to the `ADVOCATE_FORMAT` and `JUDGE_FORMAT` labels with `is_list`;
  - count label equal to `COUNT_LABEL`;
  - the demo flag, and events URL `/hearings/<id>/events`;
  - the public names import from `verdikt.page`.
- [x] 1.3 `src/verdikt/page/avatars.py`: `find_avatar` (`<key>.svg`, then `<key>.png`, else `None`) and `initials_for`. Verify, in `tests/test_page_data.py`:
  - `tmp_path` tests for a missing file, an SVG, a PNG, and both files present (SVG wins);
  - two letters for each advocate and one for each judge, computed from `case.py`;
  - no `static/avatars/` folder is committed.
- [x] 1.4 In `tests/test_architecture.py`, assert the `page` package's edges in the real import graph: `{"case", "outputs", "answers", "labels"} <= graph["page"]` and `"page" in graph["main"]`. Verify: the cycle check passes with the package present, and the new assertion fails if `page/` is deleted.
- [x] 1.5 Update the CLAUDE.md Layout with the `page/` package (`__init__.py`, `data.py`, `avatars.py`), `static/js/hearing/` (its seven modules, one line each), `tests/js/hearing/` and `tests/data/events/`. Verify: the new names appear in the Layout block, and the `test_architecture.py` checks pass.

## 2. Templates and the route

- [x] 2.1 Add the partials `speaker_card.html`, `ruling_sections.html`, `count.html`, `banner.html`, `status_line.html`, `empty_state.html`, `noscript.html`, and the pages `hearing.html` and `not_found.html` (D5):
  - every word comes from `labels`/`data`, and every name from `case.py`;
  - the JSON block uses `tojson`;
  - there is one `aria-live="polite"` region;
  - the only script is `<script type="module" src=".../js/hearing/main.js">`.

  Verify: the existing template, name and style checks pass on the new files.
- [x] 2.2 Add `GET /hearings/{hearing_id}` to `main.py`, thin like `index()`: look the id up, call `verdikt.page.build_page_data`, render `hearing.html`; for `UnknownHearing`, render a 404 `not_found.html` from inside the route (D1). Verify, in `tests/test_hearing_page.py`:
  - running and finished hearings give 200 `text/html` with seven cards in order, each labeled "Waiting";
  - the case id and title are shown;
  - no lineup or configured model id is in the HTML;
  - the `<noscript>` notice and the demo notice are present;
  - there is exactly one `aria-live`, and it is `polite`;
  - the JSON block parses and equals `build_page_data(...)`;
  - `tojson` escapes a `</script>` sample;
  - an unknown id and a dropped id (beyond `KEEP_FINISHED_HEARINGS`) give 404 `text/html` with the heading, the explanation and a link to `/`;
  - `/hearings/x/events` still gives 404 `application/json` with the old `detail`, and `/no-such-page` gives 404 `application/json`.
- [x] 2.3 docs/architecture.md:
  - section 8 gets the templates and partials list, the data-in line (the `page` package, headings from `outputs.py`), and the route;
  - section 1 adds the `page` package to the package table and diagram, plus the static JS.

  Verify: the diff reads correctly, and `test_architecture.py` passes.

## 3. Look

- [x] 3.1 Add the tokens from D6 to `tokens.css` and the page's styles to `page.css`, using variables only: cards, the seven state classes, the fixed-height text box and "Show all", the caret, verdict, sections, count band, banners, demo notice, status line, avatars and initials, and the mockup's breakpoints. Verify: `tests/test_page_style.py` passes, with no colors, fonts or lengths outside the tokens.
- [x] 3.2 Add every new text/background pair and the focus ring on the new backgrounds to `PAIRS`. Verify: `test_declared_pairs_meet_wcag_aa` and `test_every_text_color_in_the_pages_has_a_declared_text_pair` pass, and the ratios match D6.
- [x] 3.3 Add the one global `prefers-reduced-motion` rule at the end of `page.css` (D6), with:
  - its check;
  - a bad-sample test (the rule missing, the rule without its animation part, a second rule in another file);
  - a removal test that fails when the check is stubbed.

  Verify: those tests pass, and the stubbed check makes the removal test's inner assertion fail.

## 4. Checks on the page files

- [x] 4.1 Let the page-file walkers in `tests/test_page_style.py` (`style_files`) and `tests/test_prompts.py` (`page_files`, `PAGE_TEXT_FILES`) take the folder as an argument, defaulting to the real one. Add a subfolder test (D7):
  - `tmp_path/js/hearing/bad.js` holds an `innerHTML`, a color, a `.style` and a speaker id;
  - `tmp_path/partials/sub/bad.html` holds an `onclick`;
  - each check reports its sample.

  Verify: the tests pass, and the real `static/js/hearing/*.js` files appear in `JS_FILES` and `PAGE_TEXT_FILES` (asserted).
- [x] 4.2 B109: the event-handler attribute and `javascript:` URL checks over every template (D7).
  - Bad samples: `onclick="go()"`, `ONLOAD = 'x'`, `href="javascript:go()"`, `href=" JavaScript:go()"`.
  - Good samples: `data-on="x"`, `class="online"`, `/hearings/1`.
  - A removal test.

  Verify: the tests pass, the real templates pass, and the stubbed check fails the removal test.
- [x] 4.3 The JS safety check (`innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `eval`, `new Function`) over every `static/**/*.js`, with comments removed.
  - Bad samples as in the spec.
  - The good sample: `textContent` / `createElement`.
  - A removal test.

  Verify: the tests pass, the real JS passes, and the stubbed check fails the removal test.
- [x] 4.4 docs/architecture.md section 8's rules table: rows for B109, the JS safety check, the reduced-motion rule and the subfolder coverage, each naming its test. Verify: every row names a test that exists.
- [x] 4.5 docs/bug-report.md: B109 gets "Fixed: PR #<N>" with the test names (the tick waits for the independent review). Verify: the entry names the tests from 4.2.

## 5. Event fixtures and the contract test

- [x] 5.1 Write `tests/make_event_fixtures.py` (D8). It uses a fixed `Settings`, a scripted `FakeClient`, pace 0, fixed seeds and the real clock, and reads the events with `follow`. `fix_latencies` sets every `latency_s` key, at any depth, to `1.0` before writing. No clock is patched. It writes:
  - `tests/data/events/{finished-multi,finished-single-repair,ruling-not-given,advocate-failed,auth-failed,stopped}.json`;
  - `tests/data/events/page-data.json` (from `verdikt.page.build_page_data`, for a fixed id).

  Verify: running it twice gives identical files (`git diff --exit-code`).
- [x] 5.2 Write `tests/test_event_fixtures.py`. Verify:
  - regenerating into `tmp_path` matches the committed files byte for byte;
  - every event validates as `RunnerEvent`;
  - the union of types across the files is exactly the 13 types of the runner's union;
  - each fixture's last event is a final event of the expected kind;
  - `fix_latencies` changes nothing but `latency_s` values (the before and after dicts are equal once every `latency_s` is removed from both).
- [x] 5.3 docs/architecture.md section 6 (testing): the fixtures are the runner-to-page contract; how to regenerate them; why latency is fixed in the output and no clock is patched. Verify: the command in the doc runs.

## 6. The pure JS modules (`static/js/hearing/`) and their Node tests (`tests/js/hearing/`)

- [x] 6.1 `state.js` (`initialState`), `reducer.js` (`apply` with the index rule, `streamClosed`) and `handlers.js` (`HANDLERS` for all 13 types, D3). Verify:
  - `state.test.js`: every card starts "waiting", in the page data's order;
  - `handlers.test.js`: `HANDLERS` has exactly the 13 type names (read from the fixtures' types);
  - `reducer.test.js`: an unknown type only moves `lastIndex`, a repeated index is a no-op, and a gap is applied.
- [x] 6.2 The speaker states (`handlers.js`). `handlers.test.js` covers:
  - Waiting → Speaking → Done;
  - `attempt_failed` `unreadable` and `call_failed` give Retrying, with the text moved to `discarded`;
  - text from an older attempt is ignored;
  - `cancelled` gives Stopped;
  - `argument_done` with `given: false` gives Failed;
  - `ruling_done` null gives Not given;
  - with `advocate-failed`, `auth-failed` and `stopped`, the right speakers are Failed or Stopped, the banners are right, there is no count, and no card is Speaking or Retrying after a final event, for every fixture.
- [x] 6.3 Rulings, count, models, seed and usage (`handlers.js`, `view.js`). The `handlers.test.js` and `view.test.js` tests cover:
  - after `finished-multi`, each judge's `sections` are the five headings in order, with reasons as items and the text empty, and each advocate's text equals its accepted attempt's joined `text` pieces;
  - a verdict shows before the end;
  - with `ruling-not-given`, that judge stays Not given with no sections;
  - the count rows and label come from the event;
  - models come from `hearing_started` and `substitution` (old → new);
  - usage sums failed and accepted attempts with the right call count;
  - `usage: null` is marked incomplete;
  - the totals equal the result's;
  - with demo true, every cost and the total say "simulated"; with demo false, they don't.
- [x] 6.4 Replay equals live. `reducer.test.js`: for every fixture, applying it in one go, one by one, with each event twice, and with seeded random resumes from earlier indexes gives `deepStrictEqual` states.
- [x] 6.5 Connection lost and announcements (`reducer.js`, `view.js`). The `reducer.test.js` and `view.test.js` tests cover:
  - `streamClosed` before a final event makes `pageView(...).connectionLost` true, and the banner view has the reload and home actions;
  - after a final event it does nothing;
  - `finished-multi` announces exactly four arguments, then three rulings, then the end;
  - `attempt_started` and `text` add none;
  - repeats add none;
  - the connection-lost announcement is made once.
- [x] 6.6 `cardView` and `pageView` (`view.js`). `view.test.js` covers:
  - each of the seven states gives a distinct label from the words and a state class;
  - the caret shows only while Speaking or Retrying;
  - "Show all" shows only when Done;
  - the status-line texts per phase.
- [x] 6.7 The pure modules touch no browser API. `pure.test.js` imports `state.js`, `handlers.js`, `reducer.js` and `view.js` in Node (no DOM exists there) and reads their source: no `document`, `window`, `EventSource` or `localStorage`. Verify: the test passes, and fails on a sample module that uses `document`.

## 7. The browser modules (`static/js/hearing/`)

- [x] 7.1 `stream.js` (D4): `openStream(url, types, {onEvent, onClosed, isFinal})` with one listener per type. It closes the stream once `isFinal()` is true, and calls `onClosed` on `error` with `CLOSED`. Verify: the JS safety, style, color and name checks pass; manually, a local paced hearing streams, and stopping the server mid-hearing shows "connection lost" (section 9).
- [x] 7.2 `render.js` (D4): it writes `cardView`/`pageView` through `textContent`, `className`, `hidden` and `createElement` only; it touches only cards that changed; it appends text as a tail; it writes announcements one by one into the live region; the box follows new text unless scrolled up; it attaches the reload listener. Verify: the checks pass; manually, every state renders (section 9).
- [x] 7.3 `main.js`: it reads `#page-data`, makes the state, and wires `stream.js` → `reducer.js` → `view.js` → `render.js`; it holds no rules. `hearing.html` loads only this file, as `type="module"`. Verify: a test in `tests/test_hearing_page.py` asserts that the page has exactly one `<script src>`, it is `js/hearing/main.js`, and it is `type="module"`.

## 8. Node in CI

- [ ] 8.1 Add `.node-version` (`26.13.1`) and, in `.github/workflows/ci.yml`'s test job, `actions/setup-node@v7` with `node-version-file: .node-version`, then `node --test tests/js/`. Verify: CI's test job runs the JS tests (in `tests/js/hearing/`) and is green on the PR.
- [x] 8.2 Update the saved pre-commit command (memory) and the README's "Run the tests" section with `node --test tests/js/` and the Node version. Verify: the README command runs locally.

## 9. UI checks in a real browser

- [x] 9.1 Write a scratch launcher outside the repo (`~/verdikt-scratch/hearing-states/`) that runs the real app with a scripted `FakeClient` and `DEMO_PACE_S` to produce each state, and starts hearings with `curl -X POST`. Verify: each state below can be reached on demand.
- [x] 9.2 Screenshots with the written method (headless Chrome; desktop at 1280 px; phone at 375 px through the iframe and `sips` crop), saved in `docs/verification/screenshots/`. States: Waiting, Speaking, Retrying (with the discarded attempt), Done/finished with rulings and count, Failed (advocate), Not given, Stopped, the failed, stopped and connection-lost banners, and the 404 page. Verify: each file is 1280 or 375 px wide, as `sips` reports.
- [x] 9.3 Keyboard focus in real Chrome: tab through the banner actions, the text boxes, "Show all" and the discarded-attempt details. Verify: the brass ring is visible on each, a text box scrolls with the arrow keys, and this is noted in the verification file with a screenshot of the ring.
- [x] 9.4 No layout jumps during a paced hearing: the cards' positions stay fixed while text streams (the fixed-height boxes), checked in Chrome through a full paced hearing (about 13 s). Verify: noted in the verification file, with the card positions read at the start and the end of streaming.
- [x] 9.5 Reduced motion: with `prefers-reduced-motion: reduce` emulated, the caret does not blink. Verify: noted in the verification file.

## 10. Docs, verification, follow-ups and review

- [x] 10.1 docs/architecture.md:
  - section 8 gets the renderer (the pure modules and the browser modules), the event-to-page contract (pointing to the design doc table) and replay equals live;
  - section 7 says the page is built and the start form is next (#76);
  - section 5's line "The hearing page, planned for #68" becomes present tense.

  Verify: no "planned" or "will" remains about what this PR built (`grep`).
- [x] 10.2 docs/how-it-works.md, docs/roadmap.md and the README:
  - how-it-works gets a plain-language section on the hearing page: what a visitor sees, live and on replay, the states, and the count that is not a verdict;
  - the roadmap's step 10 row gets this PR, with #76 and #73 as next;
  - the README updates "What's built" and the JS tests.

  Verify: a stale-words search (`planned`, `next`, `will`, test counts) across README, docs and CLAUDE.md finds nothing stale.
- [x] 10.3 docs/verification/step-10-hearing-page.md gets a "Hearing page (#68, PR #<N>)" section, and the verification index row is updated. The section holds:
  - the PR #75 live check, from `~/verdikt-scratch/pr75-live-check/check.txt`: GET / 200 with both stylesheets and the dark color-scheme; both CSS files 200 `text/css` and byte-identical to main; `style.css` 404;
  - the test counts (Python and Node);
  - the screenshots, and the keyboard, layout and motion notes;
  - "Merge: see PR #<N>".

  Verify: every screenshot link resolves.
- [x] 10.4 Add "Content-Security-Policy header" to the step 11 issue's body (#29, "Step 11: Limits"): a CSP that allows only same-origin scripts and styles, now that the page's JS is in static files only. Verify: `gh issue view 29` shows the item.
- [x] 10.5 docs/bug-report.md: log any bug found during the build with "Fix at"; B109 is marked fixed (4.5). Verify: the entries are present.
- [ ] 10.6 Independent fresh-session review, with the review prompt from status.md. Fix the findings, then a re-check. Verify: the reviewer's verdict is READY TO MERGE.

## Workflow follow-up

- Open the PR for #68 ("Closes #68"), with the CI green (test with Node, docker, secrets).
- Archive the OpenSpec change (`openspec archive hearing-page`) as the last commit; the `page` spec moves to `openspec/specs/page/`.
- After merge: tick #68 in #28's checklist and in docs/status.md; the live check of this PR goes into #76's PR.
