# Design

## Context

See proposal.md for why. What exists today:

- **The stream (PR #70).** `POST /hearings` (mode only) replies with `{id, url}`. `GET /hearings/{id}/events` sends each runner event as SSE: `id` is its index, `event` its type, `data` its JSON unchanged. It resumes from `Last-Event-ID` and replies 204 when there is nothing left. The runner holds hearings in memory (`follow`, `status`, `result`, `UnknownHearing`).
- **The events.** The engine's 12 types (`hearing/events.py`) plus the runner's `hearing_stopped` make 13. They only grow (hearing spec, "Events only grow"; `tests/data/event_fields.json`).
- **The page foundations (PR #75).**
  - Templates: `base.html` and the partials `case_header.html` and `charge_sheet.html`.
  - Static files: `tokens.css` (every color, font, size, space and radius) and `page.css` (variables only).
  - `labels.py` holds words only.
  - `tests/test_page_style.py`: no inline styles, no colors, fonts or lengths outside the tokens, no CSS or JS inside templates, and the WCAG pairs.
  - `tests/test_prompts.py`: no names or speaker ids in `templates/` and `static/`.
- **The mockup.** `docs/design/hearing-page.html` and `.md` define the look, the seven card states and the event-to-page contract. The mockup's fonts are replaced by the system stacks decided at #72.
- **The fake client** can be scripted per model (`Answer`, `Reply`, `Fail`, `Hold`), and `runner.start` takes a `seed`. Latency comes from `time.monotonic()` in `hearing/engine.py` and `llm/fake.py`.
- **Local tools:** Node 26.13.1 is installed. CI has no Node yet.
- **Constraints:** no framework and no build step; names and ids only from `case.py`; headings from `outputs.py`; words from `labels.py`; no inline styles; and the rule that rulings are never merged.

## Goals / Non-Goals

**Goals:**
- **Every page decision is in one pure module that Node can test.** That covers states, text, models, usage, rulings, count, banners, connection lost and announcements. The browser-only part is a thin writer.
- **Replay equals live by construction,** so step 9 reopens saved hearings through the same reducer.
- **A real contract test between the runner and the reducer:** the fixtures come from real hearings, and a regeneration check catches drift.
- **A restyle stays a change of files:** tokens, partials and state classes.

**Non-Goals:**
- The start form and its banners (#76), the speaker filter (#73), saving and reopening hearings (step 9), limits (step 11).
- A DOM test harness in Node (jsdom or similar). `page.js` is checked in a real browser instead.
- A Content-Security-Policy header. It is worth adding with step 11's hardening; the template and JS checks cover inline code now.
- Restyling the home page beyond what the shared partials need.

## Decisions

### D1. Two routes for the page; API 404s untouched
- `GET /hearings/{hearing_id}` returns `HTMLResponse`. It looks the id up with `runner.status(id)`.
- An `UnknownHearing` is answered inside the route with `templates.TemplateResponse(..., status_code=404)` and `not_found.html`. It is not an app-wide 404 handler, so the events route's `HTTPException(404)` and Starlette's unmatched-path 404 stay JSON.
- The two paths cannot clash: `/hearings/{id}` and `/hearings/{id}/events` differ in segment count.
- **Alternative:** a global exception handler that picks HTML or JSON from the `Accept` header. Rejected: it changes existing replies and couples the API to the page.

### D2. `page_data.py` builds one plain dict
`build_page_data(case, settings, hearing_id, avatars_dir) -> dict` (and `build_not_found_data`) returns:
- `speakers`: a list of `{key, name, side, role_line, initials, avatar}` in roster order. Advocates are grouped by `CASE.seats()` order, then the judges.
  - A judge's `role_line` is `labels.judge_subtitle` plus the judge's `thinker`, for example "Judge profile based on" + the thinker from `case.py`.
  - `side` is the seat value, or `"judge"`.
- `headings`: `{argument: [labels...], ruling: [{key, label, is_list}...]}` from `ADVOCATE_FORMAT` and `JUDGE_FORMAT`.
- `count_label` from `COUNT_LABEL`.
- `words`: `dataclasses.asdict(LABELS)`.
- `demo` from `settings.demo_mode`.
- `events_url`.

The template gets the same dict (so the server-rendered cards and the JSON block can't disagree) and writes `{{ data | tojson }}` into `<script type="application/json" id="page-data">`. Jinja's `tojson` escapes `<`, `>`, `&` and `'`, so `</script>` inside a string cannot end the block.

**Initials:**
- Advocates: the first letters of the name's first and last words, uppercase.
- Judges: the label's letter, the word after the first word, taken from the part before the dash.

All of this comes from `case.py` data; nothing is hard-coded.

**Avatars:** `avatars_dir` defaults to `static/avatars/`. The lookup checks `<key>.svg`, then `<key>.png`, and returns the static URL or `None`. Tests pass a `tmp_path`. The folder is not created in this change, because an empty folder would hold a `.gitkeep`, which the "known file type" check refuses.

**Alternative:** words in a second JSON block, or inline `data-*` attributes. Rejected: one block keeps a single source.

### D3. The reducer: pure state, one table
`static/js/reducer.js` is an ES module with no DOM access. It exports:
- `initialState(pageData)`
- `apply(state, index, event)`, which returns the state and mutates it in place for speed; tests compare with `deepStrictEqual`
- `streamClosed(state)`
- `cardView(state, key)`
- `pageView(state)`
- `HANDLERS`, exported so the test can compare its keys with the 13 types

**State shape:**
- The hearing: `lastIndex` (-1), `mode`, `seed`, `promptVersion`, `phase` (`waiting | arguments | rulings | finished | failed | stopped`), `ended`, `connectionLost`, `banner` (`null | {kind, message?}`), `count`, `totals`.
- `announcements`: an append-only list of strings.
- `speakers[key]`:
  - `state`, `attempt`, `text`, `discarded` (`[{attempt, text}]`)
  - `model` and `switchedFrom`
  - `note` (`null | "repair" | "switched" | "cancelled" | "failed"`)
  - `usage` (`{input, output, cost, latency, calls, incomplete}`)
  - `verdict`, `sections` (`null | [{label, text | items}]`)
  - `announced` (a set of the announcement kinds already made)

**Applying an event:** `if (index <= state.lastIndex) return state; state.lastIndex = index; HANDLERS[event.type]?.(state, event); return state;`. An unknown type only moves `lastIndex`. A gap is applied.

| Event | Handler |
|---|---|
| `hearing_started` | `mode`, `seed`, `promptVersion`; `model` per speaker from `models`; `phase = arguments` |
| `attempt_started` | Unless the card is terminal: `state = speaking`, `attempt = n`, `text = ""`, `model = event.model`. `purpose: "repair"` keeps `note = "repair"`. A judge's first start sets `phase = rulings` |
| `text` | `if (event.attempt === card.attempt && card.state is speaking) card.text += event.text` |
| `attempt_finished` | Add `usage` (calls + 1); `usage: null` sets `usage.incomplete = true` and calls + 1 |
| `attempt_failed` | Push `{attempt, text}` to `discarded` and empty `text`. Add usage if present. `cancelled` gives `state = stopped`, `note = "cancelled"`; otherwise `state = retrying` |
| `repair_requested` | `note = "repair"` |
| `substitution` | `switchedFrom = old_model`, `model = new_model`, `note = "switched"` |
| `argument_done` | `given` gives `done`; otherwise `failed`. Announce once |
| `ruling_done` | `verdict` gives `done` and `card.verdict`; `null` gives `not_given`. Announce once |
| `count` | `state.count = {label, rows: [[verdict, n]...], notGiven}` from `event.count` (the order of `counts`) |
| `hearing_finished` | For each judge with a given ruling: `sections` from `result.speakers[i].result.answer` and the ruling headings (`is_list` gives `items`), then `text = ""`. `totals` from the result. `phase = finished`, `ended = true`. Announce the end |
| `hearing_failed` | `banner = {kind: "failed", reason}`. The failure's speaker gives `failed`. `result.speakers` with status `cancelled` or `not_run` give `stopped`. Any card still `speaking`, `retrying` or `waiting` gives `stopped`. `totals`; `phase = failed`; `ended = true`. Announce |
| `hearing_stopped` | `banner = {kind: "stopped", message}`. Every card not `done`, `failed` or `not_given` gives `stopped`. `phase = stopped`; `ended = true`. Announce |

- **`streamClosed(state)`:** `if (!state.ended && !state.connectionLost) { state.connectionLost = true; announce once; }`. This is the reducer's own input, not an event, so it never touches `lastIndex`.
- **Announcements** are pushed only by the handlers above, guarded by `card.announced` and `state.ended`, so repeats and replays add nothing. The words come from `words` (for example "{name}: argument done"), filled in with the name or label and the verdict.
- **The "simulated" label:** `cardView` and `pageView` add it to cost when `pageData.demo` is true. This is the decided demo flag; in demo mode it agrees with `usage.simulated`.
- **`cardView(state, key)`** returns everything `page.js` writes, already decided:
  - `{stateClass, label, modelText, usageText, noteText, discarded[], verdictText, text, sections, caret, showMore}`.
  - All the strings are built from `words`.
- **`pageView(state)`** returns `{statusText, modeText, seedText, banner: {kind, title, body, actions[]} | null, count, totalsText, announcements}`.

**Alternative:** a classic script with a global object. Rejected: ES modules let Node import the file with no shim, and `<script type="module" src>` is allowed by the template check.

### D4. `page.js` writes; it does not decide
`page.js` does five things:
1. Reads `#page-data` and calls `initialState`.
2. Opens `new EventSource(data.events_url)`. One listener per type in `HANDLERS` (named SSE events do not reach `onmessage`) parses `e.data`, calls `apply(state, Number(e.lastEventId), event)`, then `render()`.
3. After `apply`, if `state.ended`, it calls `source.close()`. On `error`, if `source.readyState === EventSource.CLOSED`, it calls `streamClosed(state)` and `render()`. While the state is `CONNECTING`, the browser retries by itself and the reducer skips any repeats.
4. `render()` writes each `cardView` into its card through `textContent`, `className` (state classes) and `hidden`. A text box that grew is updated by appending a text node for the new tail when the old text is its prefix, and replaced otherwise. Announcements are written to the single live region one by one; `page.js` remembers only how many it has written.
5. Presentation only: the text box follows new text when it was scrolled to the bottom before the write, and stays put otherwise. "Show all" toggles a class. These are DOM concerns with no effect on the state.

`render()` uses no `innerHTML` (the JS check enforces this). Sections and discarded attempts are built with `createElement` and `textContent`.

### D5. Templates and partials
- **`hearing.html`** extends `base.html`. It holds:
  - the demo notice;
  - `partials/case_header.html` (reused);
  - `partials/status_line.html` (the mode, seed and status texts, plain and not sticky);
  - `partials/banner.html`, rendered once per kind (failed, stopped, connection lost), hidden;
  - an "Arguments" section with one column per side, each with `partials/speaker_card.html` per advocate;
  - a "Rulings" section with three judge cards;
  - `partials/count.html` (hidden until `count`) and the totals;
  - `partials/noscript.html`, and the one live region;
  - `<script type="module" src=".../js/page.js">`.
- **`partials/ruling_sections.html`** is the empty `<dl>` the JS fills; its headings come from the data.
- **`not_found.html`** extends `base.html` and uses `partials/empty_state.html`: heading, explanation, link home.
- **The connection-lost banner** carries a reload button (`page.js` attaches the listener; no `onclick`) and a home link.
- **Headings and focus order:**
  - Headings: h1 is the case title (in `case_header`), h2 is Arguments, Rulings and the count, h3 is each speaker's name.
  - Focus order follows the document: the banner's actions, then each card's text box (`tabindex="0"`, `aria-label` from words plus the name, so long text can be scrolled from the keyboard), then "Show all", then the details of discarded attempts.
  - The focus ring is the existing brass token.

### D6. Look: tokens, text box, motion
- **New tokens** in `tokens.css`. Contrast was computed with the WCAG formula; every pair is added to `PAIRS`.
  - Colors: `--color-panel-2 #271f19`, `--color-bg-2 #1a1511`, `--color-defense #8db4d6` (7.98:1 on panel), `--color-prosecution #d9798a` (5.84), `--color-ok #9cc59a` (9.00), `--color-warn #e9b44c` (9.19), `--color-fail #ff8a75` (7.57), `--color-text #eadfcd` for spoken text (13.2).
  - Banner and note pairs: `--color-note-bg #2a2211` with `--color-note-ink #f3dca4` (11.7); `--color-fail-bg #2c1512` with `--color-fail-ink #ffd2c8` (12.5); `--color-demo-bg #2a2108` with `--color-demo-ink #f6dea0` (12.0).
  - `--color-avatar-ink #120e0b`: on defense 8.8, prosecution 6.5, brass 9.3.
  - Brass as verdict text: 8.43 on panel. Focus ring on the note and fail backgrounds: 7.6 and 8.3.
  - Sizes: `--text-md` (spoken text), `--box-height` and `--box-height-judge`, `--avatar-size`, `--caret-width`.
- **Text box:** fixed height (`--box-height`), `overflow-y: auto`, so streaming text never moves the layout. When the speaker is done, "Show all" removes the height limit. The judge's box is taller, as in the mockup.
- **State classes:** `.s-waiting`, `.s-speaking`, `.s-retrying`, `.s-done`, `.s-failed`, `.s-not-given`, `.s-stopped` on the card. CSS decides the look, and every state also shows its text label.
- **Motion:** the caret blinks with a CSS animation. One rule at the end of `page.css`, `@media (prefers-reduced-motion: reduce) { *, *::before, *::after { animation: none !important; transition: none !important; scroll-behavior: auto !important; } }`. `page.js` scrolls with `scrollTop` (no smooth option), so the rule covers everything.
- **Mobile:** the mockup's breakpoints. The two advocate columns become one at the narrow width, and the three judges stack at the middle width.

### D7. Checks
These are added to `tests/test_page_style.py`; the regexes are given in the tests.
- **B109:**
  - `EVENT_HANDLER = re.compile(r"<[^>]*\son[a-z]+\s*=", re.I)` over each tag.
  - `JS_URL = re.compile(r"""\b(?:href|src|action|formaction)\s*=\s*["']?\s*javascript:""", re.I)`.
  - Bad samples: as in the spec. Good samples: `data-on=`, `class="online"`.
- **The JS safety check:** `UNSAFE_JS = re.compile(r"\.(?:innerHTML|outerHTML)\b|\binsertAdjacentHTML\b|\bdocument\.write(?:ln)?\b|\beval\s*\(|\bnew\s+Function\b")` over each `.js` file with comments removed.
- **The reduced-motion check:**
  - The count of `prefers-reduced-motion` rules per CSS file: exactly 1 in `page.css` and 0 elsewhere.
  - The rule's body sets `animation` and `transition` to `none` and `scroll-behavior` to `auto`.
- **Proving each check works:** each check is a function, called by a real-files test and a bad-samples test. The removal test monkeypatches the function to `lambda *_: []` and asserts that the bad-samples assertion fails, inside `pytest.raises(AssertionError)`. The tests in #75 do the same.
- **JS files:** `JS_FILES` already exists and picks up the new `.js` files, so the existing color and `.style` checks and the name and id checks cover them.

### D8. Fixtures and the contract test
- **The generator:** `tests/make_event_fixtures.py`, run as `uv run python tests/make_event_fixtures.py`.
  - It starts a `HearingRunner` with a scripted `FakeClient`, pace 0 and fixed seeds, reads each hearing's events with `follow`, and writes `tests/data/events/<name>.json`, one list of event dicts per file.
  - Determinism: `time.monotonic` is patched in `hearing.engine` and `llm.fake` with a counter clock (each call +0.25 s), so latencies are real event output and fixed. The interleaving of parallel speakers is fixed on one event loop at pace 0.
  - The settings come from a fixed `Settings(...)` built in the generator, not from the environment.
- **The fixtures:**
  - `finished-multi`: no script.
  - `finished-single-repair`: single mode; one advocate's first reply is unreadable (repair), and one judge fails a call and moves to the next model.
  - `ruling-not-given`: one judge unreadable on both models.
  - `advocate-failed`: one advocate has no argument, which gives `hearing_failed` with `advocate_without_argument`, the others cancelled and the judges not run.
  - `auth-failed`: one call fails with `auth`.
  - `stopped`: a `Hold` step, then `runner.aclose()`, which gives `hearing_stopped` with reason `shutdown`.
  - Together these cover all 13 types.
- **The pytest checks** (`tests/test_event_fixtures.py`):
  1. Regenerate into `tmp_path` and compare with the committed files byte for byte.
  2. Every event validates as `RunnerEvent` (a `TypeAdapter`).
  3. The union of types equals the 13 types in the runner's union.

  If an event changes, check 1 fails, and the fix is to rerun the generator and review the diff in the PR.
- **The node tests** (`tests/js/reducer.test.js`) read the same files with `fs` and `JSON.parse`, plus a page-data fixture written by the generator from `build_page_data`, so the JS tests use the real cast, headings and words.

### D9. Node and CI
- `.node-version` holds `26.13.1`.
- The test job gains these steps after the Python tests:
  ```yaml
  - uses: actions/setup-node@v7
    with:
      node-version-file: .node-version
  - name: JS tests
    run: node --test tests/js/
  ```
  `actions/setup-node@v7` runs on Node 24, so it gives no Node 20 warning. `actions/checkout@v4` stays for its own chore.
- No `package.json`: Node 26 detects ES module syntax by itself. `tests/js/*.test.js` import `../../src/verdikt/static/js/reducer.js`.
- Node is never in the Docker image.
- The local check before a commit gains `&& node --test tests/js/`.

### D10. Words
New fields in `labels.py`:
- the seven state labels;
- the section titles (Arguments, Rulings);
- the judge subtitle prefix;
- the status-line texts;
- the model, usage, "simulated" and "incomplete" texts;
- the repair, switch, cancelled and discarded-attempt notes;
- the banner titles and bodies (hearing failed per reason, hearing stopped, connection lost, without the word "restart");
- the reload and home texts;
- the announcement templates;
- the noscript and demo notices;
- the not-found heading and body.

The not-found body reuses the meaning of `NOT_FOUND_MESSAGE` in `main.py`; that constant moves into `labels.py`, and `main.py` reads it from there. Banner texts never come from a server `detail`. The exception is `hearing_stopped.message`, which is the runner's own event text and is shown as the event gives it.

## Risks / Trade-offs

- **[`page.js` has no automated test]** → It holds no decisions (D4). The browser checks cover each state on desktop and phone, keyboard focus and no layout jumps, and its size is kept small. If it grows logic, that logic moves into the reducer.
- **[The regex checks can be fooled, for example `el["inner" + "HTML"]`]** → They guard against mistakes, not attackers; the review checks the JS too.
- **[Fixtures become a chore when events grow]** → Regeneration is one command, and the diff is the review record, which the "Events only grow" rule wants anyway.
- **[A patched clock in the generator]** → Only the generator patches it, in its own process. The app and the other tests never see it.
- **[A long hearing re-renders often]** → `render()` touches only cards whose view changed, compared with the last written view per card. Text is appended, not rewritten.
- **[The page cannot be reached from the home page until #76]** → The verification starts hearings with `curl -X POST /hearings` and opens the URL. The home page's words don't change here.
- **[An EventSource reconnect after a 404 or a dropped hearing]** → The browser closes the stream on a non-200 reply, which gives `CLOSED`, which shows "connection lost". That is correct: the page can't know why.

## Migration Plan

Nothing to migrate: two new routes, new static files, no stored data. Rollback is reverting the PR; the stream API is unchanged, so nothing else depends on the page.
