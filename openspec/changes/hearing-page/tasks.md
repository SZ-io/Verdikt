# Tasks

Before each commit: `uv run ruff check . && uv run ruff format --check . && uv run pytest && node --test tests/js/`, run as a plain `&&` chain with no pipe.

## 1. Page words and page data

- [ ] 1.1 Add the page's words to `labels.py`: state labels, section titles, judge subtitle prefix, status-line, model, usage, "simulated" and "incomplete" texts, notes, banner titles and bodies (failed per reason, stopped, connection lost with no "restart"), reload and home, announcement templates, noscript, demo and not-found texts. Move `NOT_FOUND_MESSAGE`'s text there; `main.py` reads it from there. Verify: `tests/test_stream.py` still passes with the same 404 `detail`, and a test asserts the connection-lost words contain no "restart".
- [ ] 1.2 Write `src/verdikt/page_data.py`. Verify: tests in `tests/test_hearing_page.py`:
  - speakers in case order with key, name, side, role line and initials from `case.py`;
  - judge subtitles built from the thinker;
  - headings equal to `ADVOCATE_FORMAT` and `JUDGE_FORMAT` labels with `is_list`;
  - count label equal to `COUNT_LABEL`;
  - demo flag, and events URL `/hearings/<id>/events`.
- [ ] 1.3 Avatars in `page_data.py`: `<key>.svg`, then `<key>.png`, else `None` and initials. Verify: `tmp_path` tests for a missing file, an SVG, a PNG, and both files present (SVG wins). No `static/avatars/` folder is committed.
- [ ] 1.4 Update the CLAUDE.md Layout: `page_data.py`, `static/js/`, `tests/js/`, `tests/data/events/`. Verify: `test_architecture.py`'s layout checks (if any) pass, and the new names appear in the Layout block.

## 2. Templates and routes

- [ ] 2.1 Add the partials `speaker_card.html`, `ruling_sections.html`, `count.html`, `banner.html`, `status_line.html`, `empty_state.html`, `noscript.html`, and the pages `hearing.html` and `not_found.html` (D5). Every word comes from `labels`/`data`, every name from `case.py`, the JSON block uses `tojson`, there is one `aria-live="polite"` region, and `page.js` is loaded with `<script type="module" src>`. Verify: the existing template, name and style checks pass on the new files.
- [ ] 2.2 Add `GET /hearings/{hearing_id}` to `main.py`: 200 `hearing.html` for a known id, and a 404 `not_found.html` from inside the route for `UnknownHearing` (D1). Verify, in `tests/test_hearing_page.py`:
  - running and finished hearings give 200 `text/html` with seven cards in order, each labeled "Waiting";
  - the case id and title are shown;
  - no lineup or configured model id is in the HTML;
  - the `<noscript>` notice and the demo notice are present;
  - there is exactly one `aria-live`, and it is `polite`;
  - the JSON block parses and equals `build_page_data(...)`;
  - `tojson` escapes a `</script>` sample;
  - an unknown id and a dropped id (beyond `KEEP_FINISHED_HEARINGS`) give 404 `text/html` with the heading, the explanation and a link to `/`;
  - `/hearings/x/events` still gives a 404 `application/json` with the old `detail`, and `/no-such-page` gives a 404 `application/json`.
- [ ] 2.3 docs/architecture.md section 8: the templates and partials list, the data-in line (`page_data.py`, headings from `outputs.py`), and the routes. Section 1's diagram: the page route and the static JS. Verify: the diff reads correctly, and `test_architecture.py` passes.

## 3. Look

- [ ] 3.1 Add the tokens from D6 to `tokens.css` and the page's styles to `page.css`: cards, the seven state classes, the fixed-height text box and "Show all", the caret, verdict, sections, count band, banners, demo notice, status line, avatars and initials, and the mockup's breakpoints, using variables only. Verify: `tests/test_page_style.py` passes, with no colors, fonts or lengths outside the tokens.
- [ ] 3.2 Add every new text/background pair and the focus ring on the new backgrounds to `PAIRS`. Verify: `test_declared_pairs_meet_wcag_aa` and `test_every_text_color_in_the_pages_has_a_declared_text_pair` pass, and the ratios match D6.
- [ ] 3.3 Add the one global `prefers-reduced-motion` rule at the end of `page.css` (D6), with its check, a bad-sample test (rule missing, rule without the animation part, a second rule in another file) and a removal test that fails when the check is stubbed. Verify: those tests pass, and the stubbed check makes the removal test's inner assertion fail.

## 4. Checks on the page files

- [ ] 4.1 B109: the event-handler attribute and `javascript:` URL checks over every template (D7). Bad samples: `onclick="go()"`, `ONLOAD = 'x'`, `href="javascript:go()"`, `href=" JavaScript:go()"`. Good samples: `data-on="x"`, `class="online"`, `/hearings/1`. Add a removal test. Verify: the tests pass, the real templates pass, and the stubbed check fails the removal test.
- [ ] 4.2 The JS safety check (`innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `eval`, `new Function`) over every `static/**/*.js`, with comments removed. Bad samples per the spec, the good sample `textContent` / `createElement`, and a removal test. Verify: the tests pass, the real JS passes, and the stubbed check fails the removal test.
- [ ] 4.3 docs/architecture.md section 8's rules table: rows for B109, the JS safety check and the reduced-motion rule, each with its test. Verify: every row names a test that exists.
- [ ] 4.4 docs/bug-report.md: B109 gets "Fixed: PR #<N>" with the test names (the tick waits for the independent review). Verify: the entry names the tests from 4.1.

## 5. Event fixtures and the contract test

- [ ] 5.1 Write `tests/make_event_fixtures.py` (D8): a fixed `Settings`, a scripted `FakeClient`, pace 0, fixed seeds, `time.monotonic` patched with a counter clock in `hearing.engine` and `llm.fake`, and `follow` to read the events. It writes `tests/data/events/{finished-multi,finished-single-repair,ruling-not-given,advocate-failed,auth-failed,stopped}.json` and `tests/data/events/page-data.json` (from `build_page_data`, for a fixed id). Verify: running it twice gives identical files (`git diff --exit-code`).
- [ ] 5.2 Write `tests/test_event_fixtures.py`. Verify:
  - regenerating into `tmp_path` matches the committed files byte for byte;
  - every event validates as `RunnerEvent`;
  - the union of types across the files is exactly the 13 types of the runner's union;
  - each fixture's last event is a final event of the expected kind.
- [ ] 5.3 Note in docs/architecture.md section 6 (testing) that the fixtures are the runner-to-page contract and how to regenerate them. Verify: the command in the doc runs.

## 6. The reducer (`static/js/reducer.js`) and its Node tests

- [ ] 6.1 `initialState`, `apply` with the index rule, `HANDLERS` for all 13 types (D3), and `streamClosed`. Verify in `tests/js/reducer.test.js`:
  - `HANDLERS` has exactly the 13 type names (read from the fixtures' types);
  - an unknown type only moves `lastIndex`;
  - a repeated index is a no-op;
  - a gap is applied.
- [ ] 6.2 The speaker states. Node tests for:
  - Waiting → Speaking → Done;
  - `attempt_failed` `unreadable` and `call_failed` give Retrying, with the text moved to `discarded`;
  - text from an older attempt is ignored;
  - `cancelled` gives Stopped;
  - `ruling_done` null gives Not given;
  - with `advocate-failed`, `auth-failed` and `stopped`, the right speakers are Failed or Stopped, the banners are right, there is no count, and no card is Speaking or Retrying after a final event, for every fixture.
- [ ] 6.3 Rulings, count, models, seed and usage. Node tests:
  - after `finished-multi`, each judge's `sections` are the five headings in order, with reasons as items and the text empty, and each advocate's text equals its accepted attempt's text (joined `text` pieces);
  - the count rows and label come from the event;
  - models come from `hearing_started` and `substitution` (old → new);
  - usage sums failed and accepted attempts with the right call count;
  - `usage: null` is marked incomplete;
  - with demo true every cost and the total say "simulated", and with demo false they don't.
- [ ] 6.4 Replay equals live. Node tests: for every fixture, applying it in one go, one by one, with each event twice, and with seeded random resumes from earlier indexes gives `deepStrictEqual` states.
- [ ] 6.5 Connection lost and announcements. Node tests:
  - `streamClosed` before a final event sets `connectionLost`, and the banner view has the reload and home actions;
  - after a final event it does nothing;
  - `finished-multi` announces exactly four arguments, then three rulings, then the end;
  - `attempt_started` and `text` add none;
  - repeats add none;
  - the connection-lost announcement is made once.
- [ ] 6.6 `cardView` and `pageView`. Node tests:
  - each of the seven states gives a distinct label from the words and a state class;
  - the caret only while Speaking or Retrying;
  - "Show all" only when Done;
  - the status-line texts per phase.

## 7. The page script (`static/js/page.js`)

- [ ] 7.1 Write `page.js` per D4: read the data, call `initialState`, open the `EventSource` with one listener per `HANDLERS` type, call `apply` and then `render`, close on `ended`, and on `error` with `CLOSED` call `streamClosed`. `render` writes `cardView`/`pageView` through `textContent`, `className`, `hidden` and `createElement` only; text is appended as a tail; announcements are written one by one into the live region; the box follows new text unless scrolled up; the reload button gets its listener here. Verify: the JS safety, style, color and name checks pass; manually, a local paced hearing renders live (section 9).

## 8. Node in CI

- [ ] 8.1 Add `.node-version` (`26.13.1`) and, in `.github/workflows/ci.yml`'s test job, `actions/setup-node@v7` with `node-version-file: .node-version`, then `node --test tests/js/`. Verify: CI's test job runs the JS tests and is green on the PR. The `test_architecture.py`/CI checks, if any, still pass.
- [ ] 8.2 Update the saved pre-commit command (memory) and the README's "Run the tests" section with `node --test tests/js/` and the Node version. Verify: the README command runs locally.

## 9. UI checks in a real browser

- [ ] 9.1 Write a scratch launcher outside the repo (`~/verdikt-scratch/hearing-states/`) that runs the real app with a scripted `FakeClient` and `DEMO_PACE_S` to produce each state, and starts hearings with `curl -X POST`. Verify: each state below can be reached on demand.
- [ ] 9.2 Screenshots with the written method (headless Chrome, desktop 1280 px; phone 375 px through the iframe and `sips` crop). States: Waiting, Speaking, Retrying (with the discarded attempt), Done/finished with rulings and count, Failed (advocate), Not given, Stopped, and the failed, stopped and connection-lost banners and the 404 page. Save them in `docs/verification/screenshots/`. Verify: each file is 1280 or 375 px wide, as `sips` reports.
- [ ] 9.3 Keyboard focus in real Chrome: tab through the banner actions, the text boxes, "Show all" and the discarded-attempt details; the brass ring is visible on each, and a text box scrolls with the arrow keys. Verify: noted in the verification file with a screenshot of the ring.
- [ ] 9.4 No layout jumps during a paced hearing: the cards' positions stay fixed while text streams (the fixed-height boxes), checked in Chrome during a full paced hearing (about 13 s). Verify: noted in the verification file, with the card positions read at the start and the end of streaming.
- [ ] 9.5 Reduced motion: with `prefers-reduced-motion: reduce` emulated, the caret does not blink. Verify: noted in the verification file.

## 10. Docs, verification and review

- [ ] 10.1 docs/architecture.md:
  - section 8 gets the renderer (reducer and `page.js` split), the event-to-page contract (pointing to the design doc table) and replay equals live;
  - section 7 says the page is built and the start form is next (#76);
  - section 5's line "The hearing page, planned for #68" becomes present tense.

  Verify: no "planned" or "will" remains about what this PR built (`grep`).
- [ ] 10.2 docs/how-it-works.md: a plain-language section on the hearing page (what a visitor sees, live and on replay, the states, the count that is not a verdict). docs/roadmap.md: step 10's row gets this PR, and #76 and #73 as next. README: "What's built" and the JS tests. Verify: a stale-words search (`planned`, `next`, `will`, test counts) across README, docs and CLAUDE.md finds nothing stale.
- [ ] 10.3 docs/verification/step-10-hearing-page.md: a "Hearing page (#68, PR #<N>)" section with the PR #75 live check (from `~/verdikt-scratch/pr75-live-check/check.txt`: GET / 200 with both stylesheets and dark color-scheme; both CSS 200 `text/css` and byte-identical to main; `style.css` 404), the test counts (Python and Node), the screenshots, keyboard, layout and motion notes, and "Merge: see PR #<N>". Update the verification index row. Verify: every screenshot link resolves.
- [ ] 10.4 docs/bug-report.md: any bug found during the build is logged with "Fix at". B109 is marked fixed (4.4). Verify: the entries are present.
- [ ] 10.5 Independent fresh-session review, with the review prompt from status.md. Fix the findings, then a re-check. Verify: the reviewer's verdict is READY TO MERGE.

## Workflow follow-up

- Open the PR for #68 ("Closes #68"), with the CI green (test with Node, docker, secrets).
- Archive the OpenSpec change (`openspec archive hearing-page`) as the last commit; the `page` spec moves to `openspec/specs/page/`.
- After merge: tick #68 in #28's checklist and docs/status.md; the live check of this PR goes into #76's PR.
