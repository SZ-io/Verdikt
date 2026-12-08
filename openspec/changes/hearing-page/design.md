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
- **The layout.** The app is split into packages by job (`answers/`, `llm/`, `lineup/`, `hearing/`, `prompts/`). Each package's `__init__.py` re-exports its public names, and callers import from the package. Every route is in `main.py`. `tests/test_architecture.py` builds the import graph per top-level part of `src/verdikt/` (`package_of`) and fails on a cycle, so a new `page/` package is covered without changes.
- **The page-file checks.** They already walk folders recursively: `style_files` uses `rglob` over `static/` and `templates/`, and `page_files` uses `rglob` over both. Neither has a test that proves a file in a subfolder is checked.
- **Local tools:** Node 26.13.1 is installed. CI has no Node yet. `node --test tests/js/` finds `*.test.js` files in subfolders, and ES module files import each other with relative paths with no `package.json` (both tried locally).
- **Constraints:** no framework and no build step; names and ids only from `case.py`; headings from `outputs.py`; words from `labels.py`; no inline styles; and the rule that rulings are never merged.

## Goals / Non-Goals

**Goals:**
- **Every page decision is in pure modules that Node can test** (`state.js`, `handlers.js`, `reducer.js`, `view.js`). That covers states, text, models, usage, rulings, count, banners, connection lost and announcements. Only `stream.js` and `render.js` touch the browser, and they decide nothing.
- **Replay equals live by construction,** so step 9 reopens saved hearings through the same reducer.
- **A real contract test between the runner and the reducer:** the fixtures come from real hearings, and a regeneration check catches drift.
- **A restyle stays a change of files:** tokens, partials and state classes.

**Non-Goals:**
- The start form and its banners (#76), the speaker filter (#73), saving and reopening hearings (step 9), limits (step 11).
- A DOM test harness in Node (jsdom or similar). `stream.js`, `render.js` and `main.js` are checked in a real browser instead.
- A Content-Security-Policy header. It goes into the step 11 issue (#29) as an item, by a task here; the template and JS checks cover inline code now.
- Restyling the home page beyond what the shared partials need.

## Decisions

### D1. Two routes for the page; API 404s untouched
- `GET /hearings/{hearing_id}` lives in `main.py` with the other routes and stays thin, like `index()`: it looks the id up with `runner.status(id)`, calls `verdikt.page.build_page_data(...)`, and renders `hearing.html`.
- An `UnknownHearing` is answered inside the route with `templates.TemplateResponse(..., status_code=404)` and `not_found.html`. It is not an app-wide 404 handler, so the events route's `HTTPException(404)` and Starlette's unmatched-path 404 stay JSON.
- The two paths cannot clash: `/hearings/{id}` and `/hearings/{id}/events` differ in segment count.
- **Alternative:** a global exception handler that picks HTML or JSON from the `Accept` header. Rejected: it changes existing replies and couples the API to the page.

### D2. The `page` package builds the page data
A new package, `src/verdikt/page/`, laid out like the others:

| File | Holds |
|---|---|
| `__init__.py` | Re-exports only: `build_page_data`, `build_not_found_data`, `find_avatar`, `initials_for` |
| `data.py` | `build_page_data(case, settings, hearing_id, avatars_dir=AVATARS_DIR) -> dict` and `build_not_found_data()` |
| `avatars.py` | `find_avatar(key, avatars_dir) -> str \| None` (SVG before PNG, the static URL) and `initials_for(...)` |

`labels.py` stays at the top level, shared with the home page and #76. The `page` package imports `case`, `outputs`, `answers` (for `COUNT_LABEL`), `labels` and `config`, and nothing imports `page` except `main`. The import-cycle check covers it by itself; a task adds an edge assertion (`{"case", "outputs", "answers", "labels"} <= graph["page"]` and `"page" in graph["main"]`) so the graph is known to include it.

`build_page_data` returns:
- `speakers`: a list of `{key, name, side, role_line, initials, avatar}` in roster order. Advocates are grouped by `CASE.seats()` order, then the judges.
  - A judge's `role_line` is `labels.judge_subtitle` plus the judge's `thinker`, for example "Judge profile based on" + the thinker from `case.py`.
  - `side` is the seat value, or `"judge"`.
- `headings`: `{argument: [labels...], ruling: [{key, label, is_list}...]}` from `ADVOCATE_FORMAT` and `JUDGE_FORMAT`.
- `count_label` from `COUNT_LABEL`.
- `words`: `dataclasses.asdict(LABELS)`.
- `demo` from `settings.demo_mode`.
- `events_url`.

The template gets the same dict (so the server-rendered cards and the JSON block can't disagree) and writes `{{ data | tojson }}` into `<script type="application/json" id="page-data">`. Jinja's `tojson` escapes `<`, `>`, `&` and `'`, so `</script>` inside a string cannot end the block.

**Initials** (`avatars.py`):
- Advocates: the first letters of the name's first and last words, uppercase.
- Judges: the label's letter, the word after the first word, taken from the part before the dash.

All of this comes from `case.py` data; nothing is hard-coded.

**Avatars:** `AVATARS_DIR` is `static/avatars/`. The lookup checks `<key>.svg`, then `<key>.png`, and returns the static URL or `None`. Tests pass a `tmp_path`. The folder is not created in this change, because an empty folder would hold a `.gitkeep`, which the "known file type" check refuses.

**Alternative:** one `page_data.py` module, as first proposed. Replaced by the package so the layout matches the rest of the app and avatars can grow (step 9's past-hearings page will reuse them) without touching the data builder.

### D3. The JS modules: pure state, one table
`src/verdikt/static/js/hearing/` holds ES modules that import each other with relative paths. `hearing.html` loads only `main.js`, with `type="module"`.

| File | Pure? | Holds |
|---|---|---|
| `state.js` | yes | `initialState(pageData)`: the starting state, every card "waiting" |
| `handlers.js` | yes | `HANDLERS`: the event-type-to-handler table (13 entries) and the helpers the handlers share |
| `reducer.js` | yes | `apply(state, index, event)`: the index rule, then dispatch through `HANDLERS`; `streamClosed(state)` |
| `view.js` | yes | `cardView(state, key)`, `pageView(state)` (status line, banner, count, totals, `connectionLost`) and `announcements(state)` |
| `stream.js` | browser | `openStream(url, types, {onEvent, onClosed})`: the `EventSource` wrapper. It closes on a final event and reports a stream closed for good |
| `render.js` | browser | DOM writes from the views, with `textContent`, `className`, `hidden` and `createElement` only |
| `main.js` | browser (wiring) | Reads `#page-data`, makes the state, and connects `stream.js` to `reducer.js`, `view.js` and `render.js` |

The pure modules never touch `window`, `document` or `EventSource`. A task adds a test that imports each pure module in Node (where no DOM exists) and greps them for `document`, `window` and `EventSource`.

**State shape** (`state.js`):
- The hearing: `lastIndex` (-1), `mode`, `seed`, `promptVersion`, `phase` (`waiting | arguments | rulings | finished | failed | stopped`), `ended`, `connectionLost`, `banner` (`null | {kind, message?}`), `count`, `totals`.
- `announced`: an append-only list of announcement strings.
- `speakers[key]`:
  - `state`, `attempt`, `text`, `discarded` (`[{attempt, text}]`)
  - `model` and `switchedFrom`
  - `note` (`null | "repair" | "switched" | "cancelled" | "failed"`)
  - `usage` (`{input, output, cost, latency, calls, incomplete}`)
  - `verdict`, `sections` (`null | [{label, text | items}]`)
  - `announcedKinds` (the announcement kinds already made for this card)

**Applying an event** (`reducer.js`): `if (index <= state.lastIndex) return state; state.lastIndex = index; HANDLERS[event.type]?.(state, event); return state;`. It mutates in place for speed; tests compare with `deepStrictEqual`. An unknown type only moves `lastIndex`. A gap is applied.

**The table** (`handlers.js`):

| Event | Handler |
|---|---|
| `hearing_started` | `mode`, `seed`, `promptVersion`; `model` per speaker from `models`; `phase = arguments` |
| `attempt_started` | Unless the card is terminal: `state = speaking`, `attempt = n`, `text = ""`. The model is not read here (it comes only from `hearing_started` and `substitution`; the engine runs every attempt on the model last announced for that speaker, checked over the fixtures by `test_every_attempt_uses_the_model_announced_for_its_speaker`). `purpose: "repair"` keeps `note = "repair"`. A judge's first start sets `phase = rulings` |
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

- **`streamClosed(state)`** (`reducer.js`): `if (!state.ended && !state.connectionLost) { state.connectionLost = true; announce once; }`. This is the reducer's own input, not an event, so it never touches `lastIndex`.
- **Announcements** are pushed only by the handlers above and by `streamClosed`, guarded by `announcedKinds` and `state.ended`, so repeats and replays add nothing. The words come from `words` (for example "{name}: argument done"), filled in with the name or label and the verdict. `view.js`'s `announcements(state)` returns the list.
- **The "simulated" label:** `view.js` adds it to cost when `pageData.demo` is true. This is the decided demo flag; in demo mode it agrees with `usage.simulated`.
- **`cardView(state, key)`** returns everything `render.js` writes, already decided:
  - `{stateClass, label, modelText, usageText, noteText, discarded[], verdictText, text, sections, caret, showMore}`.
  - All the strings are built from `words`.
- **`pageView(state)`** returns `{statusText, modeText, seedText, banner: {kind, title, body, actions[]} | null, connectionLost, count, totalsText}`.

**Alternative:** one `reducer.js` and one `page.js`, as first proposed. Split so each file has one job, and the browser-only code is two small files.

### D4. The browser files write; they do not decide
- **`stream.js`.** `openStream` makes `new EventSource(url)` with one listener per type in `HANDLERS` (named SSE events do not reach `onmessage`). Each listener parses `e.data` and calls `onEvent(Number(e.lastEventId), event)`. `main.js` passes an `isFinal` callback (it reads `state.ended`), and `stream.js` calls `source.close()` once it is true. On `error` with `source.readyState === EventSource.CLOSED`, it calls `onClosed()`. While the state is `CONNECTING`, the browser retries by itself and the reducer skips any repeats.
- **`render.js`.**
  - It writes each `cardView` into its card through `textContent`, `className` (state classes) and `hidden`, and touches only cards whose view changed since the last write.
  - Text that grew is appended as a text node for the new tail when the old text is its prefix, and replaced otherwise.
  - Sections and discarded attempts are built with `createElement` and `textContent`.
  - New announcements are written one by one into the single live region; it remembers only how many it has written.
  - Presentation only: a text box follows new text when it was scrolled to the bottom before the write, and stays put otherwise. "Show all" toggles a class. The reload button gets its listener here (no `onclick` in templates).
  - No `innerHTML`; the JS safety check enforces this.
- **`main.js`** connects the pieces: `onEvent` calls `apply`, then `render`; `onClosed` calls `streamClosed`, then `render`. It holds no rules of its own.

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
  - `<script type="module" src=".../js/hearing/main.js">`, the only script the page loads.
- **`partials/ruling_sections.html`** is the empty `<dl>` the JS fills; its headings come from the data.
- **`not_found.html`** extends `base.html` and uses `partials/empty_state.html`: heading, explanation, link home.
- **The connection-lost banner** carries a reload button (`render.js` attaches the listener; no `onclick`) and a home link.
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
- **Motion:** the caret blinks with a CSS animation. One rule at the end of `page.css`, `@media (prefers-reduced-motion: reduce) { *, *::before, *::after { animation: none !important; transition: none !important; scroll-behavior: auto !important; } }`. `render.js` scrolls with `scrollTop` (no smooth option), so the rule covers everything.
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
- **Subfolders:** `JS_FILES`, `style_files` and `page_files` already walk folders with `rglob`, so the new `static/js/hearing/*.js` files get the color, `.style`, name and speaker-id checks, plus the JS safety check. To prove it, the walkers take the folder as an argument (the default is the real one), and a test writes a bad sample into `tmp_path/js/hearing/bad.js` (an `innerHTML`, a color, a `.style`, a speaker id) and into `tmp_path/partials/sub/bad.html` (an `onclick`), then asserts each check reports it.

### D8. Fixtures and the contract test
- **The generator:** `tests/make_event_fixtures.py`, run as `uv run python tests/make_event_fixtures.py`.
  - It starts a `HearingRunner` with a scripted `FakeClient`, pace 0 and fixed seeds, reads each hearing's events with `follow`, and writes `tests/data/events/<name>.json`, one list of event dicts per file.
  - The settings come from a fixed `Settings(...)` built in the generator, not from the environment.
  - The interleaving of parallel speakers is fixed on one event loop at pace 0.
- **Latency: fixed in the output, not by patching a clock.** Latency is the only value in the events that depends on the wall clock: `latency_s` in each usage, at any depth. The generator runs the hearings with the real clock, then sets every `latency_s` key in the event dicts to a fixed `1.0` before writing (`fix_latencies`, a small recursive walk).
  - **Why not a clock patch:** patching `time.monotonic` globally would also drive asyncio's loop clock, so timeouts could fire wrongly. Patching only the `time` names inside `hearing/engine.py` and `llm/fake.py` would work, but its output shifts whenever a clock call is added anywhere. Fixing the field is simpler and doesn't depend on how the code measures time.
  - **It stays honest:** the regeneration test runs real hearings and applies the same `fix_latencies`. A test also checks that `fix_latencies` changes nothing but `latency_s` values (the before and after dicts are equal once every `latency_s` is removed from both), so it cannot hide any other drift. The fixed value still validates as `RunnerEvent`.
- **The fixtures:**
  - `finished-multi`: no script.
  - `finished-single-repair`: single mode; one advocate's first reply is unreadable (repair), and one judge fails a call and moves to the next model.
  - `ruling-not-given`: one judge unreadable on both models.
  - `advocate-failed`: one advocate has no argument, which gives `hearing_failed` with `advocate_without_argument`. One other advocate is held, so it is cancelled, and the judges are not run.
  - `auth-failed`: one judge's call is held, then fails with `auth` once the other two judges have ruled.
  - `stopped`: one judge is held; once the other two have ruled, `runner.aclose()` gives `hearing_stopped` with reason `shutdown`.
  - **One speaker cancelled at a time** (found while building): when two or more speakers are cancelled at the same moment, their `attempt_failed` (`cancelled`) events come out in no fixed order, so the regenerated file can differ from run to run. Each scenario keeps at most one speaker running when the hearing ends. That is normal engine behavior, not a bug: parallel speakers' events interleave. Checked: 30 regenerations in a row give identical files.
  - Together these cover all 13 types.
  - The generator also writes `tests/data/events/page-data.json` from `verdikt.page.build_page_data` for a fixed id, so the Node tests use the real cast, headings and words.
- **The pytest checks** (`tests/test_event_fixtures.py`):
  1. Regenerate into `tmp_path` and compare with the committed files byte for byte.
  2. Every event validates as `RunnerEvent` (a `TypeAdapter`).
  3. The union of types equals the 13 types in the runner's union.
  4. `fix_latencies` touches only `latency_s`.

  If an event changes, check 1 fails, and the fix is to rerun the generator and review the diff in the PR.
- **The Node tests** (`tests/js/hearing/*.test.js`, mirroring the modules: `state.test.js`, `handlers.test.js`, `reducer.test.js`, `view.test.js`, plus `pure.test.js` for the no-browser rule) read the same files with `fs` and `JSON.parse`.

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
- No `package.json`: Node 26 detects ES module syntax by itself. `tests/js/hearing/*.test.js` import `../../../src/verdikt/static/js/hearing/<module>.js`. `node --test tests/js/` finds test files in subfolders.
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

- **[`stream.js`, `render.js` and `main.js` have no automated test]** → They hold no decisions (D4). The browser checks cover each state on desktop and phone, keyboard focus and no layout jumps, and they are kept small. If one grows logic, that logic moves into a pure module.
- **[The regex checks can be fooled, for example `el["inner" + "HTML"]`]** → They guard against mistakes, not attackers; the review checks the JS too.
- **[Fixtures become a chore when events grow]** → Regeneration is one command, and the diff is the review record, which the "Events only grow" rule wants anyway.
- **[Fixed latencies hide real latency values in the fixtures]** → The fixtures test the page, not timing. A test proves `fix_latencies` changes nothing else, and the real latency path is covered by the existing engine and fake-client tests.
- **[A long hearing re-renders often]** → `render()` touches only cards whose view changed, compared with the last written view per card. Text is appended, not rewritten.
- **[The page cannot be reached from the home page until #76]** → The verification starts hearings with `curl -X POST /hearings` and opens the URL. The home page's words don't change here.
- **[An EventSource reconnect after a 404 or a dropped hearing]** → The browser closes the stream on a non-200 reply, which gives `CLOSED`, which shows "connection lost". That is correct: the page can't know why.

## Migration Plan

Nothing to migrate: two new routes, new static files, no stored data. Rollback is reverting the PR; the stream API is unchanged, so nothing else depends on the page.
