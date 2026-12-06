# Proposal

## Why

A started hearing has nowhere to go. `POST /hearings` replies with `url: /hearings/<id>`, but that address has no page (it gives FastAPI's JSON 404), and the only way to see a hearing is to read the raw event stream. Step 10 is about watching a hearing live: the four arguments appearing, then the three rulings and the plain count. The stream (PR #70), the demo pace (PR #74) and the page foundations (PR #75) are in place, so the page itself can now be built on them. Issue #68, step 10 part 5 of 7. The start form that leads here is split off to #76 (`start-form`), built after this.

## What Changes

- **A hearing page at `GET /hearings/{id}`**, server-rendered from the base layout and partials: the case header, one card per speaker in `case.py` order (advocates by side, then the three judges), a plain status line, the count band, and hidden banners. Every card starts as "Waiting". The page holds no model id; models arrive only in events.
- **An HTML not-found page** for an unknown or dropped id at that address. The JSON 404s of the API routes (`/hearings/{id}/events`, unknown routes) do not change.
- **A page package** (`src/verdikt/page/`: `data.py` builds the page data, `avatars.py` finds avatar files and makes initials, `__init__.py` re-exports them), laid out like the app's other packages. The page data holds: the cast (keys, names, sides, role lines, initials or avatar file) from `case.py`, the section headings from `outputs.py`, the count label from `COUNT_LABEL`, the page words from `labels.py`, the demo flag from the settings, and the events URL. It goes into the template and, through `tojson`, into one `<script type="application/json">` block for the JS.
- **Avatars:** `static/avatars/<key>.svg` or `.png` when present, otherwise initials computed on the server. No avatar files are committed in this change.
- **The renderer**, plain ES modules in `static/js/hearing/` with no framework and no build step:
  - Pure, with no browser access: `state.js` (the starting state), `handlers.js` (the event-type-to-handler table), `reducer.js` (applies each event by index), `view.js` (card and page views, announcements, connection lost). Together they decide every card state, the models, usage and cost lines, the parsed rulings, the count, the banners, "connection lost" and the announcements.
  - Browser only, and deciding nothing: `stream.js` (the `EventSource`) and `render.js` (writes the views as text and state classes).
  - `main.js` wires them together and is the only script the page loads.
  - Replaying a stored list of events gives the same page as watching it live, so step 9 can reopen saved hearings through the same code.
- **Shown from the events:** each speaker's model (and a switch to a spare), the mode, the seed and prompt version, and each call's tokens, cost and latency plus the hearing's total. In demo mode the cost is labeled "simulated".
- **Accessibility:** one `aria-live="polite"` region that announces each finished argument or ruling and the end of the hearing, never streamed text. Headings in order, keyboard focus on every scrolling text box. One global `prefers-reduced-motion` rule in `page.css`.
- **Checks on the page files (tests):**
  - B109: templates may not hold `on*=` event-handler attributes or `javascript:` URLs.
  - A new JS safety check: no `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `eval` or `new Function` in `static/` JS, so model text only ever enters the page as text.
  - Every check, new or extended, has a bad-sample test and a test that fails when the check is removed. Every check walks subfolders of `static/` and `templates/`, proven with a bad sample in a subfolder.
- **Event fixtures and a contract test:** a committed generator runs real hearings offline (scripted fake client, pace 0, fixed seed; latencies set to a fixed value in the output) and writes their event lists to `tests/data/events/`. A pytest regenerates them and compares with the committed files, checks that each event parses as a runner event, and checks that the files cover all 13 event types. The JS tests replay the same files.
- **JS tests with `node --test`**, no npm packages and no `package.json`. CI's existing test job pins Node 26.13.1 through `.node-version` and `actions/setup-node@v7`, then runs `node --test tests/js/` (tests in `tests/js/hearing/`, one per pure module).
- **Docs:** `docs/architecture.md` sections 1, 5, 6, 7 and 8, the CLAUDE.md Layout (the `page/` package, `static/js/hearing/`, `tests/js/hearing/`), `docs/how-it-works.md`, `docs/roadmap.md`, the README (including how to run the JS tests), the step 10 verification file (including the PR #75 live check), and `docs/bug-report.md` (B109 fixed).
- **A task for step 11:** add "Content-Security-Policy header" to the step 11 issue (#29).
- **Not in this change:**
  - The start form and its banners, B101, the home page's `<noscript>` notice and hidden start button, and the case spec's home-page requirement: all #76.
  - The speaker filter: #73.
  - Saving hearings and the past-hearings page: step 9.

## Capabilities

### New Capabilities
- `page`: the hearing page and its rules: the page and not-found routes, the page data from the server, avatars and initials, the renderer's behavior (events to card states, replay equal to live, models, usage and cost, rulings and count, connection lost, announcements), and the checks that keep the page files free of inline code, unsafe DOM writes and stray motion.

### Modified Capabilities
None. The `stream` spec is the HTTP and SSE contract the page reads, and it does not change; the API's JSON 404s are kept by a `page` scenario. The `case` spec's home-page requirement changes in #76, not here. `hearing`, `runner`, `outputs`, `answers`, `lineup`, `llm` and `prompts` are unchanged.

## Impact

- **Code:**
  - New: the `src/verdikt/page/` package (`__init__.py`, `data.py`, `avatars.py`), `templates/hearing.html`, `templates/not_found.html`, new partials, and `static/js/hearing/` (`state.js`, `handlers.js`, `reducer.js`, `view.js`, `stream.js`, `render.js`, `main.js`).
  - Changed: `main.py` (the thin page route and its HTML 404; every route stays in `main.py`), `labels.py` (the page's words), `tokens.css` and `page.css` (new tokens and the page's styles).
  - The engine, the runner and the stream routes do not change.
- **Tests:**
  - New: `tests/test_hearing_page.py`, `tests/test_page_data.py`, `tests/js/hearing/` (`state`, `handlers`, `reducer`, `view` and `pure` tests), `tests/make_event_fixtures.py` (the generator), `tests/test_event_fixtures.py`, `tests/data/events/*.json`.
  - Extended: `tests/test_page_style.py` (B109, the JS safety check, the reduced-motion rule, the new contrast pairs, subfolder samples) and `tests/test_architecture.py` (the `page` package's edges in the import graph).
  - `tests/test_prompts.py`'s name and speaker-id checks now also cover the new JS and templates.
- **CI:** a `.node-version` file, plus two steps in the existing test job (set up Node, run the JS tests). The secrets and docker jobs are unchanged.
- **APIs:** two new HTML routes (`GET /hearings/{id}` for the page, with an HTML 404). No change to `POST /hearings` or the events route.
- **Dependencies:** none new in Python. Node is used only for tests, never at run time and never in the Docker image.
- **Risks:**
  - The page is the first JS in the repo, and it writes model text into the DOM. The JS safety check and the `textContent`-only rule cover this.
  - Fixtures could drift from the engine; the regenerate-and-compare test catches that.
  - The page is unreachable from the home page until #76. It can be reached by POSTing to `/hearings` and opening the returned URL, which is what the verification does.
- No prompt text changes, so `PROMPT_VERSION` stays.
