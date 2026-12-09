# Design

## Context

See proposal.md for why, and specs/page and specs/case for the rules. What exists today:

- **`POST /hearings`** (`src/verdikt/main.py:138-150`, stream spec) has these replies:

  | Status | Body | Headers |
  |---|---|---|
  | 201 | `{"id", "url": "/hearings/<uuid4 hex>"}` | `Location` |
  | 503 | JSON `detail` | `Retry-After: 30`, for both busy and shutting down |
  | 403 | JSON `detail` | demo mode only; a key is set |
  | 500 | JSON `detail` | the lineup or settings are wrong |
  | 422 | | FastAPI's own reply: a bad, missing or extra field, invalid JSON, or a body that is not JSON (`text/plain`, a form) |

  So a native form post can never start a hearing. None of this changes.
- **The hearing page (PR #77)** set the pattern that this change copies:
  - a server-built JSON `#page-data` block (`page/data.py`);
  - pure ES modules tested with `node --test` and a thin `main.js`;
  - `textContent` only;
  - `labels.py` for words, `tokens.css` and `page.css` for the look.
- **The home page today** is `templates/index.html`: `case_header`, `charge_sheet`, then `<p class="status">{{ labels.hearings_unavailable }}</p>`. `index()` passes `case` and `labels` only.
- **`partials/noscript.html`** reads `data.words.noscript_notice`. Its text is about watching the live hearing, so the home page needs its own notice.
- **The checks:**
  - `tests/test_page_style.py` scans every `static/**/*.js` and `templates/**/*.html`: unsafe JS, inline styles and colors, inline code, lengths outside the tokens.
  - `tests/test_prompts.py` scans the same files for names and speaker ids.
  - `HEARING_JS` asserts the hearing modules are read; nothing yet asserts that about start modules.
- **The fixture `tests/data/events/page-data.json`** holds `asdict(LABELS)`, so any label change means regenerating it with `tests/make_event_fixtures.py`. The regenerate-and-compare test enforces this.

## Goals / Non-Goals

**Goals:**
- Every decision is in `reply.js`, which is pure, so Node can test it: the in-flight flag, the reading of the reply, the URL and `Retry-After` checks, the banner choice, the reset after Back, and what the button, status region and banner show. `main.js` only wires DOM events and `fetch` to it.
- Nothing on the page moves when the button appears, when its label changes, or when a banner appears.
- A keyboard and screen reader user can start, hear "Starting…", hear the banner, and try again without hunting for the button.

**Non-Goals:**
- A DOM test harness in Node (jsdom). As at #68, `main.js` is checked in a real browser.
- Retrying automatically after a 503, or counting the wait down. The banner names the wait; the visitor clicks again.
- A demo notice on the home page. The hearing page already shows it.
- Changing `POST /hearings`, `RETRY_AFTER_S` or the stream spec.

## Decisions

### D1. Two modules: `reply.js` decides, `main.js` wires
`static/js/start/reply.js` is pure: no `document`, `window`, `fetch` or `location`. It exports:

| Name | What it does |
|---|---|
| `START_TIMEOUT_MS = 60000` | The request timeout (spec: 60 s) |
| `PAGE_URL = /^\/hearings\/[0-9a-f]{32}$/` | The only page URLs a 201 may lead to |
| `retrySeconds(header)` | A whole number from 1 to 3600 from `^[0-9]+$`, else `null` |
| `pageUrl(body)` | `body.url` if it matches `PAGE_URL`, else `null` (also for a non-object body) |
| `outcome(status, retryAfter, body)` | `{go: url}` or `{banner: kind, seconds?}`. `body` is the parsed JSON, or `undefined` when parsing failed |
| `startState()` | Idle: no request (`current: null`), no banner, no old banner, no focus or scroll request |
| `begin(state)` | A new request number (a token) and in flight, or `null` when already in flight (the second submit). A banner on show becomes the hidden old banner (B122) |
| `finish(state, token, outcome)` | Only for the current token. A good reply returns its page URL and stays in flight, so the button stays disabled until the browser leaves the page. A banner ends the request and sets the banner (replacing any old banner), the focus request and the scroll request |
| `failed(state, token)` | A rejected `fetch` (network or timeout): the same as `finish` with the network banner |
| `pageShown(state, persisted)` | Resets everything when `persisted`; does nothing otherwise |
| `view(state, words)` | `{disabled, busy, label, status, banner: text \| null, oldBanner: text \| null, focus, scroll}`, all text from `words` |
| `takeRequests(state)` | Clears the focus and scroll requests once `main.js` has acted on them |

The banner kinds are `busy`, `demo_only`, `setup_failed`, `network` and `error`. Their words are in D5.

`static/js/start/main.js` exports `startForm({doc, win, request, assign, timeout})`. `doc` is the document, `win` the window (for `pageshow`), `request` is `fetch`, `assign` is `location.assign`, and `timeout(ms)` is `AbortSignal.timeout`. Its last line calls `startForm` with the real ones only when a `document` exists, so Node can import it and `tests/js/start/main.test.js` can pass a stand-in page, request function and timeout, without real waiting. `startForm` does the following:
1. Reads `#page-data`.
2. Removes the hiding class from the button.
3. On the form's `submit`: always `preventDefault()`, then `begin(state)`, and only if that returns true, renders and calls `fetch`.
4. On `pageshow`: calls `pageShown`.
5. On load, before removing the hiding class: writes the idle view, so a disabled button that Firefox restored on a reload cannot stick (B119).
6. After each step: writes `view()` into the page (the banner and the old banner's copy as text). When the view asks, it calls `button.focus()`, then `banner.scrollIntoView({block: "nearest"})`, then `takeRequests`.

`location.assign(url)` keeps the home page in history, so Back returns to it.

- **Why `submit` and not `click`:** the form's `submit` event fires for the button and for Enter on a radio, once each, so one listener covers both and the in-flight flag guards it.
- **Why the flag and not only `disabled`:** a second Enter can arrive before the first render. The flag is set before anything else.
- **Why a request token:** after Back, the visitor can start again while the first request is still out. Its late reply must not decide the second start, so `finish` and `failed` act only for the current token, and `pageShown` drops it.
- **Alternative:** one `start.js`, as #76 first said. Rejected: the reply logic could not be tested in Node without a DOM. #76's wording is updated.

### D2. The request
`fetch(data.start_url, {method: "POST", headers: {"Content-Type": "application/json", "Accept": "application/json"}, body: JSON.stringify({mode}), signal: AbortSignal.timeout(START_TIMEOUT_MS), cache: "no-store"})`:
- `mode` is the checked radio's value.
- `Retry-After` is read with `response.headers.get("Retry-After")`. The request is same-origin, so the header is readable.
- The body is parsed with `response.json()` only on 201. A parse error gives `undefined`, which `outcome` turns into the generic error.
- A rejected `fetch` (a `TypeError` for the network, a `TimeoutError` for the timeout) calls `failed`.
- 60 s, not 15: a click on a sleeping Render site wakes it, which took 17.5 s in PR #77's live check. `AbortSignal.timeout` is in Safari 16+, Chrome 103+ and Firefox 100+.
- The Fetch standard trims spaces around header values, so ` 30` never reaches `retrySeconds` from a real reply. The strict rule stays, so the function is safe on its own.

### D3. The page data: `page/start.py`
`build_start_data(settings, *, labels=LABELS) -> dict` gives:
- `modes`: `[{value: "multi", label: labels.mode_multi, hint: labels.mode_multi_hint}, {value: "single", ...}]`, in `HearingMode` order;
- `default_mode`: `settings.hearing_mode.value`;
- `start_url`: `"/hearings"`;
- `words`: `asdict(labels)`, the same as the hearing page, so there is one rule.

It goes in a new module, not `data.py`, because `data.py` is the hearing page's data, and one file per page keeps each small. `page/__init__.py` re-exports it. `index()` passes `data=build_start_data(settings)`, and the template both draws from it and dumps it with `tojson`, as `hearing.html` does.

### D4. Templates
- `templates/index.html`: `case_header`, `charge_sheet`, then `partials/start_form.html`, then the `<script type="application/json" id="page-data">` and `<script type="module" src=".../js/start/main.js">`. The `hearings_unavailable` line goes.
- `partials/start_form.html` holds:
  - the noscript include;
  - a `<section aria-labelledby>` with a heading;
  - `<form class="start-form" action="/" method="get" autocomplete="off">` (B119);
  - a `<fieldset>` and `<legend>` (`labels.mode_label`), with one `<label>` per mode wrapping the radio, its label and its hint. `checked` goes on `data.default_mode`;
  - the button `<button type="submit" class="button start-button js-reveal" autocomplete="off">` (Firefox otherwise restores its disabled flag on a reload, B119), with two spans: `data-field="idle"` and `data-field="busy"` (only one is visible at a time, D6);
  - directly after the button, the `role="alert"` region `<div class="start-banner">`, holding two empty `<p class="banner">`: the banner (`data-field="banner"`) and the old banner's copy (`data-field="old-banner"`, `class="start-banner-old"`, `aria-hidden="true"`), on one line so the region holds no text;
  - then `<p class="sr-only" role="status" aria-live="polite" data-field="status"></p>`, last (it takes no space).
- `partials/noscript.html` takes its text as a variable, `notice`. `hearing.html` sets it to `data.words.noscript_notice` and `start_form.html` to `labels.noscript_start`. The hearing page's output stays byte-for-byte the same; its test still passes.

### D5. Words (`labels.py`)
`hearings_unavailable` is removed. New fields, in a "The start form (#76)" group:

| Field | Text (approved by the owner after Half A) |
|---|---|
| `start_heading` | "Start a hearing" |
| `mode_multi_hint` | "Each of the seven speakers starts on a different model." |
| `mode_single_hint` | "All seven speakers start on the same model." |
| `start_button` | "Start the hearing" |
| `starting` | "Starting…" |
| `noscript_start` | "Starting a hearing needs JavaScript. Turn it on and reload the page." |
| `start_busy` | "The site can't start a new hearing right now. Try again in {seconds} seconds." |
| `start_busy_one` | "The site can't start a new hearing right now. Try again in 1 second." |
| `start_busy_soon` | "The site can't start a new hearing right now. Try again in a moment." |
| `start_demo_only` | "Starting hearings is turned off on this site for now." |
| `start_setup_failed` | "The hearing could not be set up. Try again later." |
| `start_network` | "The site could not be reached. Check your connection and try again." |
| `start_error` | "The hearing could not be started. Try again." |

`mode_label`, `mode_multi` and `mode_single` already exist and are reused. A singular word for 1 second is simpler than plural logic in the JS.

### D6. Look (all in `page.css`, variables only; tokens only if a new value is needed)
- **Hiding class:** `.js-reveal { visibility: hidden; }`. Unlike `[hidden]`, it keeps the button's box, so revealing it moves nothing. With JS off, the button cannot be focused and is not in the accessibility tree. The radios stay visible, so the noscript notice explains why nothing can be started.
- **No size change for "Starting…":** the button is `display: inline-grid`, and both spans sit in the same cell (`grid-area: 1 / 1`). The button is as wide as the longer label in every state. The span not in use has `visibility: hidden`, which also takes it out of the accessible name. `main.js` toggles one class on the button (`is-busy`), which swaps which span is visible.
- **Disabled look:** no new color. The brass button keeps its colors with `cursor: progress`, and the label itself says "Starting…". So no new text/background pair is needed and the contrast checks stay as they are. If a dimmed look is wanted, it needs a declared pair in `tokens.css` and `PAIRS`.
- **Radios:** always stacked, one label per row with the hint below it in `--color-muted`, at every width. That is the 375 px rule without a breakpoint. The labels are large tap targets (`padding: var(--space-3)`), with `accent-color: var(--color-brass)`. The focus ring is the global `:focus-visible` brass.
- **Banner:** the `role="alert"` region has no box of its own (`display: grid`, no margin, padding or border) and is never `display: none`, so it is in the accessibility tree from the start (B120). Its two `.banner` paragraphs share its one cell (`grid-area: 1 / 1`), and an empty one has margin, padding and border 0, so the empty region takes no space. Filled, the banner uses the existing `.banner` look (note colors) with `margin-top`, so `main.js` only writes text and never toggles a class. It sits directly under the button, and nothing visible follows it in `<main>`: when it appears, only the page's end moves down, and nothing above it moves (spec: no layout jumps).
- **A new try keeps the space (B122):** emptying the banner on a new submit would shorten the page by about 100 px; near the page's end the browser then pulls the scroll back and the button moves just after it was tapped (77 px at 375 x 740 in the review). So `begin` moves the banner into the old banner's copy, which has `visibility: hidden`: it keeps the old banner's height in the same cell while the live banner is empty. The live banner is still emptied and refilled, so the next banner is announced as new text even when its words repeat. The copy is `aria-hidden` and invisible, so it is never read. The next banner replaces it; Back clears it.
- **Max width:** the form uses the home page's `--measure` column. Nothing is wider than the column, so there is no horizontal scrolling at 375 px.

### D7. Focus and announcements
- **Focus:** a disabled button loses focus (Safari moves it to `body`). After a banner, the view asks for focus, and `main.js` calls `button.focus()` once, then clears the request. The banner is announced by `role="alert"`. Focus does not go to the banner, because the button is where the visitor acts next.
- **Scroll:** focusing the button already brings the button into view. On a phone with the button at the bottom of the screen, the banner under it may still be below the window, so after the focus `main.js` calls `banner.scrollIntoView({block: "nearest"})`. It moves the page only as far as needed, and not at all when the banner is already visible. There is no smooth scrolling, so the reduced-motion rule is not involved.
- **"Starting…":** the label change of a disabled, unfocused button is not reliably read, so the polite status region says it. When the banner comes, the status is cleared, so a screen reader does not hear "Starting…" after the error.
- **The alert region** is in the HTML from the start, empty and in the accessibility tree (never `display: none`, B120). Writing into a region that already exists is announced. A region added later, or one shown in the same change, often is not.
- **The hearing page's rule** (exactly one `aria-live="polite"`) is about the hearing page and does not change. The home page has one `role="status"` (polite) and one `role="alert"`.

### D8. After Back
Safari and Chrome keep the home page in the back-forward cache: after `location.assign`, Back shows it exactly as left (in flight, disabled, "Starting…"). `pageshow` with `event.persisted` calls `pageShown(state, true)`, which resets the state, and `main.js` renders. A `fetch` that was still pending when the page was frozen does not resume. Its late result, if any, arrives on a state that is no longer in flight. `finish` ignores an outcome when nothing is in flight, so a stale reply cannot show a banner. This is tested.

### D9. Tests
- **Node,** `tests/js/start/reply.test.js`: every scenario in the page spec that does not need a browser, using a words object built from `tests/data/events/page-data.json`'s `words`, so the test uses the real labels.
- **Node,** `tests/js/start/main.test.js`: `startForm` with a small fake page (elements with `textContent`, `disabled`, `classList`, `focus`, `scrollIntoView`, listeners), a fake request function that returns promises the test settles, and a fake timeout that returns a signal the test fires. It covers the scenarios of "The page's script applies the start rules" and "A failed start's banner is in view". Each test is checked to fail when its behavior is removed from `main.js` (or `reply.js`).
- **pytest,** `tests/test_start_form.py`:
  - the home page's form (radios, default for both `HEARING_MODE` values, action and method, no model ids);
  - the data block against `build_start_data`;
  - the noscript notice;
  - the hiding class on the button and its CSS rule;
  - both labels;
  - one `role="status"` and one `role="alert"` with no text, holding the banner and the `aria-hidden` old banner;
  - `autocomplete="off"` on the form and the button (B119);
  - the CSS the form depends on, each with bad samples and, for the label swap and the old banner, a test that fails when each rule is removed: the empty alert region (no `display: none`, no box, B120), the label swap (B121) and the old banner's kept space (B122);
  - the URL pattern of a real 201;
  - `build_start_data` unit tests.
- **`tests/test_app.py`:** `test_index_shows_the_question_and_status` becomes `test_index_shows_the_question_and_the_start_form`, asserting the question, the form, and that "Hearings are not available yet." is absent.
- **`tests/test_page_style.py`:** `START_JS` beside `HEARING_JS`, and `test_the_js_checks_read_the_page_modules` asserts both.
- **Browser** (verification): phone at 375 px, no layout jumps (button box measured before reveal, after reveal, while busy, after the banner, and on a new try with the page scrolled to its end at 375 x 740), every banner, keyboard focus, and Back in Safari. The status and alert regions are covered by the automated tests.

## Risks / Trade-offs

- [The page URL pattern couples the JS to `uuid4().hex`] → A pytest asserts that a real 201's `url` fits the pattern. If the id format changes, that test fails beside the Node test.
- [A 60 s wait with no feedback beyond "Starting…" on a cold site] → The label and the status region say something is happening. A cold start (~17 s) is well under the timeout.
- [B119 is a Firefox behavior, and Firefox is not installed on the build machine] → The fix is covered by a template test (`autocomplete="off"`) and a Node test (the first load writes the idle view over a restored state); it was not run in Firefox.
- [The `visibility: hidden` button leaves an empty gap with JS off] → The noscript notice sits there and explains it.
- [A singular `start_busy_one` and a plural `start_busy` duplicate most of a sentence] → They are accepted for simpler JS. Both are in `labels.py` beside each other.
- [`words` holds every label (larger JSON on the home page)] → About 5 KB, the same rule as the hearing page. Not worth a second rule.
- [The Safari check (Back, the banner, phone width) is manual] → They are recorded in the verification file, and Safari is checked by the owner, as at PR #77.

## Migration Plan

No data, no API change. Deploy is the normal auto-deploy on merge. Rollback is reverting the PR: the home page goes back to "Hearings are not available yet.", and `POST /hearings` keeps working for manual use.
