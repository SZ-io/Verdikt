# UI polish

**What it delivers:** the UI polish work (umbrella [#91](https://github.com/SZ-io/Verdikt/issues/91),
milestone "UI polish") makes the site easier and nicer to use, one small piece per pull request.
Each piece has its own section below.

## Branches, PRs and merges
| PR | Issue | Branch | Merge commit | Date |
|---|---|---|---|---|
| [#92](https://github.com/SZ-io/Verdikt/pull/92) (group-chat layout) | [#90](https://github.com/SZ-io/Verdikt/issues/90) | `group-chat-layout` | Merge: see PR #92 | See PR #92 |

## Hearing page: group-chat layout (#90, PR #92)

**What it delivers:** the hearing page reads like a group chat. A quiet "← Back to the case" link
at the top; the advocates' cards are bubbles in their seat's lane (Defense left, Prosecution
right, the right lane lower on a wide screen, each bubble leaning to its side at every width);
"typing" with three dots while a speaker has started but written nothing yet; and a tidier
bubble inside. After the owner saw the screenshots, each advocate's avatar moved outside its
bubble, with a larger tail pointing at it. No event, state rule or order changed.

### Planning
- OpenSpec change `group-chat-layout` (proposal, design D1-D7, a `page` spec delta, tasks),
  issue #90 under umbrella #91. The owner's decisions in the proposal: fixed order (no card ever
  moves, no finish order), the judges stay in the Rulings section below, the lean kept on a
  phone, "typing" on every card, the back link first.
- Built in two halves with a stop and report between them. Half A: the back link and "typing".
  Half B: the lanes, the card polish, the browser checks, the docs and this record.
- The owner's two decisions at the stop:
  1. The word is "typing" with no ellipsis, followed by the animated dots; under reduced motion
     all three dots show, still and fully visible. The spec delta, design.md (D6), the label,
     the fixtures and the tests say so, and a new CSS test reads the dots' own rule.
  2. Fix the tests' CSS reader first, on its own commit: `css_rules_in_media` misread the rule
     after a `@keyframes` block (B147), with a test of the helper itself.
- Screenshots and scripts stay outside the repo, in `~/verdikt-scratch/group-chat-layout/`
  (the owner's rule for this PR), so task 4.2's `docs/verification/screenshots/` was not used.

### Checks at merge
- 1309 tests pass offline (1288 on main before); `ruff check` and `ruff format --check` clean;
  135 Node tests pass (128 before). Main's counts come from running both suites on a copy of
  main (`git archive`, the PR #89 merge `0c93f55`). CI at merge: see PR #92. `PROMPT_VERSION`
  is unchanged (no prompt text changed).
- **/hearings unchanged.** Before any edit (task 1.1), the HTML of three states was saved with
  a scratch script (`capture.py`, a seeded SQLite file in the scratch folder): the list page,
  `?page=99` ("No hearings on this page") and the no-database page ("Past hearings aren't
  available"). After Half A (`after-*.html`) and again at the end of Half B (`final-*.html`),
  `cmp` found all three byte-identical to the `before-*.html` files (2818, 994 and 925 bytes).
  `tests/test_past_hearings.py` passes unchanged.

### Browser checks (headless Chrome, 14 Dec 2026)
Run locally on this branch (`DEMO_PACE_S=0.1`, a scratch SQLite file) and on main's code (the
same command with `PYTHONPATH` pointing at a copy of main's `src/`). A scratch Node script
(`check.mjs`) drives headless Chrome over the DevTools protocol. It records every card's box on
every frame, and the boxes just before and after each change of a card's "typing" word. It then
reads the lanes, clicks each filter, and reads the dots' styles with and without emulated
reduced motion. At 375 px the page is in a 375 px iframe in a 501 px window (`wrap.html`,
served from 127.0.0.1, as in [step 10](step-10-hearing-page.md)), and the shot is a 375 px
`sips` center crop; inside the iframe `innerWidth` read 375.

- **(a) Lanes at 1280 px.** (First run, before the avatar moved outside; the re-run is in the
  next section.) Jon Snow and Tyrion Lannister: in the left lane, 12 px free on the
  left (`--tail-size`) and 32 px on the right (`--bubble-lean`), tail on the left. Daenerys
  Targaryen and Grey Worm: mirrored, tail on the right. The right lane's first card starts
  48 px (`--lane-offset`) lower than the left's. The three judges are in one row below, 392 px
  wide each, with no tail. The text box holds about 67 characters a line at a line height of
  27.2 px (1.6).
- **(b) No jump.** In a paced demo hearing at 1280 and at 375 px, all seven cards showed
  "typing" and then their first text. At each of those 7 changes, no card's position, height or
  width changed (0 px). No advocate card moved between the first render and the end. One
  earlier shift was measured: when the mode and seed chips arrive, every card moves down once
  (6.8 px at 1280, 47 px at 375 px), before any text. Main's code shows the same shift, so it
  predates this PR; it is logged as B148 (open).
- **(c) The filter keeps places at 1280 px.** Under Defense and under Prosecution, the shown
  cards' positions and sizes equal those under Everyone (0 px, the right lane's offset
  included). Under Judges the rulings move up under the filter, as before #90.
- **(d) 375 px under each filter.** (First run; re-run below.) Everyone, Defense, Prosecution, Judges and Everyone again:
  `scrollWidth` 375 equals the window's 375 every time. One column, Defense first. Each
  advocate keeps its lean (12 px and 32 px, mirrored for Prosecution) and its tail side. The
  text holds about 35 characters a line.
- **(e) Motion.** With a "typing" word forced visible (a harness edit, scratch only), its dots run
  the `typing-dots` animation (`document.getAnimations()` holds 1). Under emulated
  `prefers-reduced-motion: reduce`, the animation name is `none`, no animation runs, and the
  dots' style paints all three in the muted text color (none transparent).
- **(f) Reopened after a restart.** After the branch's server restarted, the hearing from check
  (a) was opened from its link (from the saved row) and replayed. All seven cards' boxes at
  1280 px equaled the live page's at the end (`final-wide.json`, `final-reopened-wide.json`).
- **(g) The judges before and after.** The same saved hearing, opened with main's code and with
  this branch, at 1280 and 375 px: each judge's card has the same position, width and height.
  The first comparison found each judge's card 12 px taller than on main (B149, from Half A's
  text-box wrapper); fixed in this PR, then re-measured equal. The advocates' bubbles are
  narrower (the lean and tail margins) and, with the polish, slightly different in height.

Screenshots in `~/verdikt-scratch/group-chat-layout/` (not committed), the ones that matter:
- `final-wide.png`: a finished paced hearing at 1280 px (lanes, tails, offset, judges below).
- `final-phone.png`: the same layout at 375 px (375 px wide).
- `final-motion-wide-typing-reduced-motion.png`: "typing" with its three still dots under
  reduced motion (forced visible on Jon Snow's card, so its state label reads "Done").
- `main-same-wide.png`, `main-same-phone.png`: the same saved hearing with main's code, for (g);
  `reopened-wide.png`, `reopened-phone.png`: this branch's side of that comparison.

The numbers are in `final-wide.json`, `final-phone.json`, `final-motion.json`,
`reopened-*.json` and `main-same-*.json` next to them.

### The avatar outside the bubble, and a clearer tail (owner's request after the screenshots)
The bubbles still read as two columns of cards. Two changes, CSS and tokens only (design D3,
"Revised after the owner saw the screenshots"):
- Each advocate's round avatar sits outside its bubble, on its lane's side (Defense left,
  Prosecution right), its top level with the bubble's top edge. It is placed by CSS
  (`.chat .avatar { position: absolute }` in the bubble's `--bubble-gutter`), so the template,
  `card-<key>`, `writeCard`'s `className`, the filter's containers and the hook-order tests are
  unchanged. A picture in `static/avatars/` would still fill the circle (`object-fit: cover`).
  The judges' avatars stay inside their cards.
- The tail is the same turned square with the bubble's fill and hairline, larger
  (`--tail-size` 0.875rem, was 0.75rem), level with the avatar's middle and pointing at it.
- On a phone the avatar is `--avatar-size-phone` (36 px).
- New: `--avatar-size-phone`; changed: `--tail-size`. New tests: the avatar's side per seat and
  outside its bubble, no avatar moved outside `.chat`, the gutter holding avatar and tail, and
  the phone rules, each with bad samples (`tests/test_hearing_page.py`).

Re-run of the browser checks (headless Chrome, `check.mjs` with avatar measurements added, the
same paced demo and iframe method as above, 14 Dec 2026):
- **1280 px.** Jon Snow and Tyrion Lannister: avatar (44 px) outside the bubble on the left,
  top level with the bubble's top (0 px), 66 px free on the left (`--bubble-gutter`) and 32 px
  on the right; tail on the left, its middle level with the avatar's (0 px). Daenerys Targaryen
  and Grey Worm: mirrored. Every avatar is inside its lane. The right lane starts 48 px lower.
  The judges: no tail, avatar inside the card, three side by side, 392 px wide. The text box
  holds about 60 characters a line (464 px; about 67 before the avatar moved outside; the
  independent review also measured about 60).
- **No jump at 1280 and 375 px.** All seven cards went from "typing" to their first text (7
  changes each run); at each one no card's position, height or width changed (0 px). No
  advocate card moved or changed size between the first render and the end (0 px), apart from
  B148's one shift before any event (6.8 px at 1280, 47 px at 375, unchanged).
- **A bug found and fixed (B150).** The first phone run measured each advocate card 20.8 px
  taller at the end: the bubble's inside is now 227 px (273 px before), so the demo usage line
  ("… · simulated") wrapped onto a second line when a speaker finished. On a phone the usage
  line in a bubble now keeps two lines; the re-run measured 0 px.
- **The filter at 1280 px.** Under Defense and under Prosecution the shown cards' positions and
  sizes equal those under Everyone (0 px). Under Judges the rulings move up, as before.
- **375 px under each filter.** Everyone, Defense, Prosecution, Judges and Everyone again:
  `scrollWidth` 375 equals the window's 375 every time. One column, Defense first; each
  avatar (36 px) outside its bubble on its side and inside the column, 58 px free on the tail's
  side and 32 px on the other. The text holds about 29 characters a line (35 before).
- Two new screenshots, in `~/verdikt-scratch/group-chat-layout/` like the rest:
  `tail-wide.png` (1280 px) and `tail-phone.png` (375 px wide); the numbers are in
  `tail-wide.json` and `tail-phone.json`.

### The bubble polish
All of it is scoped to `.chat`, so the judges' cards don't change:
- The name and the side/role line form one block (a small gap), and the role line wraps with a
  snug line height (`--leading-snug`, 1.35).
- The model and usage lines sit together (the usage line pulled up by `--space-2`).
- The text starts on the same edge as the head and the model line (no extra inline padding in
  the box, the same for "typing"), so a line holds more words. The line height stays 1.6.
- On a phone a bubble's inline padding is `--space-3` instead of `--space-4`.
- The corner by the tail is tighter (`--radius-sm`).
- On a phone the head's rules that made room for the avatar (the state label's left margin, the
  name's width) are reset in `.chat`, since the avatar is outside the bubble.
- No new background, so no new contrast pair: the tail uses the bubble's own panel color and
  the line color.

### What changed
- Templates: new `partials/back_link.html` (included by `hearings.html` and, as the first line,
  `hearing.html`); `hearing.html`'s `.sides` gets the class `chat`; `speaker_card.html` holds the
  text box and the hidden `aria-hidden` "typing" span in a `.text-area` wrapper.
- `labels.py`: `typing`. The page-data fixtures are regenerated with it.
- `view.js`: the card view's `typing` flag, and the caret only once the box has text (B151).
  `render.js`: shows or hides the span with `hidden` only.
- `tokens.css`: `--typing-dot`, `--tail-size`, `--bubble-lean`, `--lane-offset`,
  `--leading-snug`, `--avatar-size-phone`. `page.css`: the `.text-area` grid and the dots' keyframes, the wrapper hidden
  with the box (B149), the lanes, tails and lean, each advocate's avatar outside its bubble,
  the right lane's offset on the pinned rule, the phone's two-line usage line (B150), and the
  bubble polish.
- Tests: `tests/test_hearing_page.py` (the back link in every state, the typing markup and CSS,
  the dots with the animation off, the lanes' template and CSS, each CSS check with bad samples,
  and the fixed CSS reader with its own test); `tests/js/hearing/view.test.js` (typing, and typing and the caret never together, B151);
  `tests/test_page_data.py` (the word).
- Docs: how-it-works.md (the hearing page section), architecture.md §8, design/hearing-page.md
  (the layout as built, the `attempt_started` row), the roadmap, CLAUDE.md's layout, and B147,
  B148, B149, B150, B151 and B152 in docs/bug-report.md.

### Review
- **Independent review** (a separate fresh session): NOT READY only because of B151.
  - **B151** (the blinking caret drawn through the "t" of "typing": the view set both `caret`
    and `typing` while a live box was empty): fixed here. `cardView` sets
    `caret: live && card.text !== ""`; the "with the caret" view test now expects no caret,
    and a new Node test (empty live card: typing on, caret off; first text: typing off, caret
    on) fails without the fix. The owner skipped the re-check; the diff was checked instead.
  - **B152** (on a phone a bubble grows at the start when a long real model id wraps):
    deferred by owner. Only long real model ids wrap (step 13); fix together with B148 in the
    look refresh PR.
  - **B150**: confirmed fixed by the review (0 px from the first render to the end at 375 px).
  - Not filed:
    - About 29 characters a line at 375 px: accepted by the owner.
    - The role line's wrapping and line height: left for the look refresh.
- **Owner's Safari check** (2026-12-14 ~18:50 UTC+2, local demo on this branch): the owner's
  two screenshots show the desktop chat area (avatars outside their bubbles, tails pointing at
  them, the right lane lower) and the 375 px phone view (one column, readable, "Show all"
  shortens long arguments). The owner reports the phone text is a bit long and accepts it.

### Open items carried forward
- B148 (the cards move down once when the mode and seed chips arrive): open, fix at a later UI
  polish PR.
- B152 (a long real model id wraps on a phone): deferred by owner, with B148 in the look
  refresh PR.
- The README's top screenshot (`docs/verification/screenshots/hearing-finished-desktop.png`)
  still shows the layout before #90. It is not refreshed here, because this PR keeps
  screenshots out of the repo. Refresh it in a later PR, or in this one if the owner asks.

## PR #89 live check

PR #89 live check (2026-12-14 ~17:30 UTC+2, owner's normal Safari, live site). Owner's
screenshots: the home page shows the "Past hearings" card under the start form; /hearings shows
"Past hearings aren't available" with the back link on top and the outline back button at the
bottom; a finished demo hearing (a different hearing, count 1 justified, 2 not justified) shows
the "Past hearings" card under "Download this hearing (JSON)". Owner's report and downloaded
file: demo hearing 5b74490500014c3283b8961e12e35f00 (multi mode) finished 15:30:20Z; its JSON
has exactly the keys id, state, created_at, ended_at, events, result, with state "finished".
