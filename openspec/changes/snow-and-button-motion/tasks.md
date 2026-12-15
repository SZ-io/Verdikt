# Tasks

Before each commit, run this as a plain `&&` chain with no pipe: `uv run ruff check . && uv run ruff format --check . && uv run pytest -q && node --test tests/js/`.

The work is in two halves.
- **Half A:** button motion, the strips (the status line and the small muted lines) and the halo, with their tests and docs.
- **Half B:** the snow layers, the snow button, the scripts and storage, their tests, the docs, screenshots and the PR. Half B ends when the PR is open with CI green.

Between the halves is a STOP: report, then wait for the owner.

Not part of the build: the independent review runs in a separate fresh session, and the archive is the owner's command, after the review and the owner's Safari check.

Rules for every task:
- No `.style`, no `style=` and no inline script.
- Every color, length and duration is a token in `tokens.css`, which holds only `:root` and `.theme-*` blocks.
- Words come only from `labels.py`.
- American spelling and no "tribunal".
- Nothing outside the repo is deleted.
- Nothing is pushed until task 9.2.

## 0. The plan

- [x] 0.1 The owner approves this plan (proposal, design, the `page` delta and these tasks). Then commit the change folder alone: "openspec: propose snow-and-button-motion (#99)". Verify: `openspec validate snow-and-button-motion --strict` says valid, and `git show --stat HEAD` lists only `openspec/changes/snow-and-button-motion/`.

# Half A: button motion and readability

## 1. Motion and hover tokens

- [x] 1.1 `tokens.css` `:root`:
  - `--motion-fast: 150ms`, `--lift: -1px`, `--press-scale: 0.98`;
  - `--color-panel-hover` and `--color-brass-hover` (a little lighter than panel and brass);
  - `--text-halo: none`, `--halo-blur: 2px`, `--halo-blur-wide: 6px`.

  Then `.theme-winter` and `.theme-storm` set their own two hover colors, and `.theme-storm` sets `--text-halo` (design D8, D9). Update the file's header comment: themes now override colors, the shadow, the halo and the snow tokens.

  Verify: `uv run pytest -q tests/test_page_style.py` stays green.
- [x] 1.2 `test_page_style.py`: add the hover pairs to `PAIRS`: `color-ink` on `color-panel-hover`, `color-muted` on `color-panel-hover` and `color-avatar-ink` on `color-brass-hover`, all `TEXT`. Verify: `test_declared_pairs_meet_wcag_aa` passes for home, winter and storm. Making a hover color equal to the ink fails it (checked once by hand).

## 2. Button motion (CSS)

- [x] 2.1 `page.css`, after the `.button` and `.filter-button` rules:
  - the transition list on `.button, .filter-button, .mode` (the snow button joins in task 7.1);
  - the hover lift and colors inside one `@media (hover: hover)` block, with `:not(:disabled):not(.is-busy)` on buttons, and the chosen tile's background unchanged;
  - `:active` press with the same exclusions;
  - `.start-button:disabled, .start-button.is-busy { transform: none }`.

  Verify: `uv run pytest -q tests/test_page_style.py tests/test_start_form.py` passes, including the lift check (`.mode` background still `var(--color-panel)`) and the tile checks (radio clipped, focus ring unchanged).
- [x] 2.2 The reduced-motion rule (`page.css`, still last and still the only one): add a block `.button, .filter-button, .mode { transform: none !important; }`. Verify: `test_one_reduced_motion_rule_turns_all_motion_off` passes.
- [x] 2.3 Tests:
  - **New `tests/test_snow.py`, motion part:**
    - every hover lift is inside `@media (hover: hover)`;
    - no `:hover` lift outside it;
    - lift and press selectors exclude `:disabled` and `.is-busy`;
    - the busy start button has `transform: none`;
    - no `@keyframes` is used by a button, chip or tile;
    - transition durations are `var(--motion-fast)`.

    Each check returns its problems and has a bad-sample test and a removed-check test, in `test_page_style.py`'s style.
  - **`reduced_motion_problems`:** it now also requires `transform: none` for `.button`, `.filter-button` and `.mode`. Add a bad sample without it. The snow and toggle parts come in task 6.3.

  Verify: the new tests pass, and each bad sample is reported.

## 3. The strips and the halo

- [x] 3.1 `page.css`:
  - one grouped rule gives the status line and the small muted lines (case number, about-the-judges note, wait note, totals, download link; design D8) `background: var(--color-panel)`, `box-shadow: 0 0 0 var(--space-2) var(--color-panel)` and `border-radius: var(--radius-sm)`, with no padding or margin change;
  - `text-shadow: var(--text-halo)` on the three halo parts in design D8 (back link, case title, the two section headings).

  Verify: `uv run pytest -q tests/test_hearing_page.py` passes, the B148 min-height test included, unchanged. At 320 px no strip is cut off and the page doesn't scroll sideways (measured in Chrome).
- [x] 3.2 Tests:
  - `test_hearing_page.py`: the status line and each small muted line have the panel background and a spread shadow in the panel color, and no `padding`. The status line's three min-heights are exactly today's (bad samples: padding added, one line missing).
  - `test_page_style.py`: each halo selector carries `text-shadow: var(--text-halo)`, `:root`'s `--text-halo` is `none`, and storm's names `var(--color-bg)` (bad samples: one selector missing, halo on at `:root`).

  Verify: the new tests pass and the bad samples fail.
- [x] 3.3 Check by eye (no snow yet): run the server and take the screenshots into `~/verdikt-scratch/snow/`: `a1-home-1280.png` (one mode tile hovered), `a2-hearing-1280.png` (while the text streams), `a3-hearing-375.png` (the same on a phone, iframe method) and `a4-hearing-done-1280.png` (finished, totals visible). Measure in Chrome that the status line moves the cards by 0 px from 320 to 1400 px. Verify: no layout change except the strips, and the start button doesn't lift while it says "Starting…".

## 4. Half A docs, then STOP

- [x] 4.1 `docs/how-it-works.md`:
  - "Three moods, one family": one short paragraph on the calm hover and press;
  - "Easy to use": the "less motion" line also says buttons stay still;
  - the hearing page section: the status strip and the halo.

  `docs/architecture.md` §8 "Look": the new tokens and the strip.

  Verify: `grep -n "hover\|halo\|strip" docs/how-it-works.md docs/architecture.md` shows the new lines.
- [x] 4.2 Commit Half A in two or three small commits (tokens and pairs, motion, strip and halo, docs), each after the check chain. Bugs found go into `docs/bug-report.md`. Verify: the chain is green before each commit, and `git log --oneline main..` lists them.
- [x] 4.3 **STOP.** Report Half A to the owner (under 40 lines): what changed, the test counts, the shots' paths, anything off-plan. Wait for the OK.

# Half B: snow, the snow button, scripts and the PR

## 5. The tiles

- [x] 5.1 A throwaway script in `~/verdikt-scratch/snow/` (not in the repo):
  - the counts and size ranges of design D5;
  - shapes crossing an edge are drawn again, shifted by one tile;
  - one `<radialGradient>` per file with `stop-color="#ecf3f9"`, and no other color;
  - it writes `src/verdikt/static/snow/{light-far,light-near,haze,far,mid,near,wind}.svg`.

  Only the seven SVG files are committed. Verify: seven files exist, each under about 12 KB, and opening one in a browser shows soft pale shapes.
- [x] 5.2 `tests/test_snow.py`, tile part:
  - every color `colors_in_html` finds in each snow SVG equals `--color-snow` in `tokens.css` (bad sample: a tile with another color);
  - each file's root `width`/`height` match its tile tokens.

  Verify: the tests pass and the bad sample is reported.

## 6. Snow layers and tokens

- [x] 6.1 `tokens.css`:
  - in `:root`: `--color-snow: #ecf3f9`, the tile sizes, the five angle tokens (design D4), `--snow-sway`, the gust low, time and name, `--snow-fade`, the span sizes for 13°, 16° and 20° (`vw` and `lvh`, design D4), each layer's opacity and time, `--snow-light: block`, `--snow-blizzard: none` and `--snow-button-h: 2.5rem`;
  - in `.theme-storm`: the blizzard on, the light off, the gust on.

  Verify: `uv run pytest -q tests/test_page_style.py` is green (the theme, contrast and glow checks unchanged).
- [x] 6.2 `templates/partials/snow.html`: one `aria-hidden` container, back or front by a `front` flag, holding the gust group and its layers. `base.html` includes it twice (back before `<main>`, front after).

  `page.css`:
  - `.snow` hidden without `.snow-on`;
  - the containers fixed, inset 0, overflow hidden, no pointer events, at z-index −1 and 1;
  - the movers with their tile as a plain `background-image` (no mask), their own angle and spans, and `will-change`;
  - three keyframes (fall, blow, gust) plus `snow-in`;
  - `display` from the tokens.

  Verify:
  - `uv run pytest -q` is green;
  - the back-link-first tests are unchanged and passing;
  - in Chrome with `document.documentElement.classList.add("snow-on")`, light snow shows on home and the blizzard on a hearing's page, and no sideways scrollbar appears at 320 or 1920 px.
- [x] 6.3 Tests:
  - `tests/test_snow.py`, CSS and markup part (design D11): five page kinds; containers outside `<main>`, `aria-hidden`, no text; `pointer-events: none`; the back container fixed at −1; display none without the class; keyframes only `transform`/`opacity`; no `filter`; the theme tokens switch the layers; and the front layer is off outside storm.
  - `test_page_style.py`:
    - the front-wind contrast check (design D6): ≥ 3.0 for storm `TEXT` pairs except the tile pairs, with a bad sample at 0.5;
    - `reduced_motion_problems` requires `.snow` and `.snow-toggle` to be `display: none`, with a bad sample for each.

  Verify: everything passes and every bad sample is reported.

## 7. The snow button and its scripts

- [x] 7.1 `labels.py`: `snow`, `snow_on` and `snow_off`. `templates/partials/snow_toggle.html`: the markup in design D7, `hidden`, included by `base.html` before `<main>`.

  `page.css`: `.snow-toggle` joins the motion list from task 2.1. It gets the pill look, `min-height: var(--snow-button-h)`, the state words in one grid cell shown by `aria-pressed`, and the placement:
  - above 600 px, in the top padding;
  - on a phone beside the back link (`.past-back` `min-height` and flex);
  - on a phone without a back link, 24 px more top padding.

  Verify: `uv run pytest -q` is green.
- [x] 7.2 Scripts:
  - `static/js/snow/preference.js` (pure) and `static/js/snow/toggle.js` (DOM), as in design D10;
  - `static/js/site/main.js`;
  - `base.html` gets `{% block scripts %}` defaulting to the site script; `index.html` and `hearing.html` move their module tag into that block;
  - `start/main.js` (inside its guard) and `hearing/main.js` call `setupSnowToggle(document, window)`.

  Verify:
  - `test_start_form.py:214` and `test_hearing_page.py:220` pass unchanged;
  - in Chrome, the button shows, turns the snow off and on, and the choice survives a reload and a visit to another page.
- [x] 7.3 Tests:
  - **Node:**
    - move `browserNames` into `tests/js/browser_names.js`, and `pure.test.js` imports it;
    - `tests/js/snow/preference.test.js`: purity; empty, on, off and garbage values; `getItem`/`setItem` that throw; null storage;
    - `tests/js/snow/toggle.test.js`: a fake page; the class and `aria-pressed`; `hidden` removed; a click flips and saves; a throwing `localStorage` getter keeps the snow on and the click working; `pageshow` re-applies.
  - **Python:**
    - `test_characters_page.py:159`: the only `<script>` is the site module, no inline handler;
    - `test_snow.py`, button part: once per page and before `<main>`; `type="button"`, `aria-pressed`, `hidden`; the name outside `aria-hidden` is `LABELS.snow`; both state words present; no checkbox anywhere; class not exactly `button`; no `data-field`;
    - `test_page_style.py`: `SNOW_JS` and `SITE_JS` in the "checks read the modules" test;
    - `test_static_files.py`: the site script, the toggle module and one snow SVG (`image/svg+xml`).

  Verify: `node --test tests/js/` and `uv run pytest -q` are green.

## 8. Screenshots and docs

- [x] 8.1 Screenshots into `~/verdikt-scratch/snow/`, made with headless Chrome:
  - home, `/hearings`, a message page, `/characters` and a finished hearing, each at 1280 and 375 px with snow on;
  - a hearing while its text streams (demo pace);
  - one page with snow off;
  - home and a hearing at 320 and 768 px, to check that the button covers nothing.

  Use the 375 px iframe method from memory for phones. Verify: the files exist, and the shots show the button clear of every text and the back link in place.

  Done as the owner's Half B list (`b1`-`b9`, see docs/verification/ui-polish.md). 320 and 768 px, the message page and the tall phone were checked by measurement on every page kind (the button against every text and box, the loop's corners, `scrollWidth`), not by screenshot.
- [x] 8.2 Docs:
  - `docs/architecture.md` §8: the snow partials and layers, the scripts and the `scripts` block, the "no script" lines (518-521, 558) now saying "only the site script", the checks table (710-721) with the new checks, and the mermaid line 71 with `static/js/snow/` and `site/`;
  - `docs/how-it-works.md`: a "Snow" section (light and blizzard, the button, remembered, without JavaScript, less motion) and the Characters and past-hearings lines;
  - CLAUDE.md Layout: `templates/` (`snow.html`, `snow_toggle.html`, the `scripts` block), `static/` (`snow/`, `js/snow/`, `js/site/`), `tests/js/snow/`;
  - `docs/roadmap.md` line 47: the fifth piece and its PR;
  - `README.md` line 122: #95, #97 and this item.

  Verify: `grep -n "no script" docs/architecture.md` shows no stale line, and `grep -n "snow" CLAUDE.md README.md docs/roadmap.md` shows the new lines.
- [x] 8.3 `docs/verification/ui-polish.md`:
  - a section for this PR (plan, checks, test counts, screenshots' paths, the D6 contrast numbers, "Merge: see PR #N");
  - the owner's live check of PR #98, with the text the owner sends;
  - a row in the table at the top.

  Bugs found go into `docs/bug-report.md`. Verify: the section links the PR, and the #98 check text is the owner's, word for word.

## 9. Pull request

- [x] 9.1 Commit Half B in small commits (tiles, layers, button and scripts, tests, docs), each after the check chain. Verify: the chain is green before each commit.

  The layers, the button and the scripts share `base.html`, `page.css` and `tokens.css`, so they went in one commit with their tests (each commit's chain runs on exactly what it holds); the tiles, the test helper and the docs are their own commits.
- [ ] 9.2 Push `snow-99` and open the PR "Snow and button motion (#99)", with a body that says "Closes #99" and links #91. Verify: CI test, docker and secrets are green, using `gh pr checks`.
- [ ] 9.3 Report to the owner (under 60 lines) and stop. The owner checks the snow in Safari before the review.

## Workflow follow-up

- An independent fresh-session review of the PR; fixes are logged in `docs/bug-report.md`.
- The owner's Safari check of the movement, the speed and readability, with tokens tuned if needed.
- Archive the change as the PR's last commit (`openspec archive snow-and-button-motion`), after the review passes.
- After merge: tick the snow item in `docs/status.md` and in #91's checklist.
