# UI polish

**What it delivers:** the UI polish work (umbrella [#91](https://github.com/SZ-io/Verdikt/issues/91),
milestone "UI polish") makes the site easier and nicer to use, one small piece per pull request.
Each piece has its own section below.

## Branches, PRs and merges
| PR | Issue | Branch | Merge commit | Date |
|---|---|---|---|---|
| [#92](https://github.com/SZ-io/Verdikt/pull/92) (group-chat layout) | [#90](https://github.com/SZ-io/Verdikt/issues/90) | `group-chat-layout` | Merge: see PR #92 | See PR #92 |
| [#94](https://github.com/SZ-io/Verdikt/pull/94) (Characters page) | [#93](https://github.com/SZ-io/Verdikt/issues/93) | `characters-page` | Merge: see PR #94 | See PR #94 |
| [#96](https://github.com/SZ-io/Verdikt/pull/96) (layout fixes) | [#95](https://github.com/SZ-io/Verdikt/issues/95) | `95-layout-fixes` | Merge: see PR #96 | See PR #96 |
| [#98](https://github.com/SZ-io/Verdikt/pull/98) (look refresh) | [#97](https://github.com/SZ-io/Verdikt/issues/97) | `look-refresh-97` | Merge: see PR #98 | See PR #98 |
| [#100](https://github.com/SZ-io/Verdikt/pull/100) (snow and button motion) | [#99](https://github.com/SZ-io/Verdikt/issues/99) | `snow-99` | Merge: see PR #100 | See PR #100 |
| [#102](https://github.com/SZ-io/Verdikt/pull/102) (advocate arguments in labeled parts) | [#101](https://github.com/SZ-io/Verdikt/issues/101) | `labeled-arguments-101` | Merge: see PR #102 | See PR #102 |
| [#104](https://github.com/SZ-io/Verdikt/pull/104) (demo sentences and the site icon) | [#103](https://github.com/SZ-io/Verdikt/issues/103) | `side-aware-demo-favicon-103` | Merge: see PR #104 | See PR #104 |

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
    deferred by owner. Only long real model ids wrap (step 13). (Since #95: deferred to step 13,
    no longer with B148; see docs/bug-report.md.)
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
  polish PR. (Fixed in PR #96, #95.)
- B152 (a long real model id wraps on a phone): deferred by owner. (Since #95: to step 13, when
  real ids exist.)
- The README's top screenshot (`docs/verification/screenshots/hearing-finished-desktop.png`)
  still shows the layout before #90. It is not refreshed here, because this PR keeps
  screenshots out of the repo. Refresh it in a later PR, or in this one if the owner asks.

## Characters page (#93, PR #94)

**What it delivers:** a Characters page at `/characters` with the seven speakers in three groups
(Defense, Prosecution, Judges), each card a square picture on top, the name, the role line and a
short public description; a Characters card at the top of the home page with a row of seven
round portraits; and the seven pictures, which are also the avatars on the hearing page. The
prompts are byte for byte unchanged.

### Planning
- OpenSpec change `characters-page` (proposal, design D1-D6, `case` and `page` spec deltas,
  tasks), issue #93 under umbrella #91. Built in two halves with a stop and report between them.
  Half A: the descriptions, CLAUDE.md's one exception, the pictures and their tests. Half B: the
  shared speaker list, the page, the home card, CSS, tests, browser checks, docs, this record.
- The owner's decisions in the proposal: new description texts (not Background or Main focus),
  written into `case.py` as the one field not copied from the pack, never sent to a model; the
  card at the top of the home page, above the case header, in the quiet style; the pictures as
  512 px JPEGs with no metadata.
- The approved descriptions (task 1.1), as in `case.py` and design D2:

  | key | description |
  |---|---|
  | jon_snow | A commander shaped by the Night’s Watch and the wars in the North, with his own claim to the throne that he said many times he did not want to use. He loved Daenerys and had sworn loyalty to her, and after the fall of King’s Landing he stabbed her to death in the throne room. |
  | tyrion_lannister | An experienced political adviser who once believed Daenerys could rule justly and tried many times to hold back her use of force. After King’s Landing fell, he warned Jon that she was a danger to others. |
  | daenerys_targaryen | A claimant to the Iron Throne who freed enslaved peoples and fought the Army of the Dead at great cost. She commanded Drogon, the Unsullied and the Dothraki, and kept attacking King’s Landing after its bells rang to signal surrender. |
  | grey_worm | Commander of the Unsullied, freed from slavery by Daenerys and fiercely loyal to her. He carried out her last orders, and after the killing he arrested Jon and demanded justice. |
  | judge_a | This profile looks at the general rule Jon followed, whether every person involved was respected, and whether one person may kill on his own authority within a just, lawful public order. |
  | judge_b | This profile compares what was likely to happen to people if Jon killed her and if he did not, as things looked at that moment. It is wary of simple head-counting, which can be used to excuse tyranny. |
  | judge_c | This profile asks whether Jon or Daenerys kept a shared political life where many voices count, or replaced it with violence by one hand. It holds each person responsible for what they did and for what they made possible. |

- Screenshots and scripts stay outside the repo, in `~/verdikt-scratch/characters-page/`, as
  in #90.

### Checks at merge
- 1374 tests pass offline: 1309 on main, 1334 after Half A (both counted on a `git archive`
  copy of that commit, run against its own `src`); `ruff check` and `ruff format --check`
  clean; 135 Node tests pass (135 before: no script changed). CI at merge: see PR #94.
- `PROMPT_VERSION` is unchanged (`v6`): `git diff main -- src/verdikt/prompts` is empty, and
  `test_prompt_text_changes_need_a_new_version` passes unchanged, so every rendered prompt's
  SHA-256 is what it was. A new test renders every advocate, judge and repair message and finds
  no description in any of them.
- **The Past hearings card is unchanged** (task 5.2). Before any template edit the home page's
  HTML was saved (`home-before.html`, from the app with the Half B data commit's templates still
  as on main), and after the card went in again (`home-after.html`). The card's `<section>`,
  cut from the Past hearings title in both, compares identical. `test_the_start_button_is_the_only_solid_button_on_the_home_page`
  passes unchanged; `test_the_home_page_has_the_past_hearings_card_after_the_form` now cuts from
  the Past hearings card's own title, because the first entry card on the page is now the
  Characters card.
- **How the pictures were cleaned** (Half A, from the builder's Half A report, pasted by the
  owner): sips dropped the C2PA (APP11) block but wrote its own EXIF (APP1) and IPTC (APP13
  "Photoshop 3.0") blocks. A one-off stdlib script in `~/verdikt-scratch/characters-page/` (not
  committed) removed them by copying the image data byte for byte, with no re-encoding. After
  that only the JFIF header was left; a search for C2PA, Google, "prompt", Photoshop, EXIF, XMP
  and every speaker or thinker name found nothing; and the originals in `~/Downloads/avatars/`
  were unchanged (same checksums). The originals carried Google C2PA content credentials; the
  owner chose to strip them.
- **The pictures' metadata** (task 2.1, done in Half A and re-checked here): the scratch segment
  reader (`segments.py`) lists, for each of the seven committed files, only `E0` (JFIF), `C0`,
  `C4`, `DB` and `DD` before start-of-scan: no APP1 (EXIF/XMP), APP11 (JUMBF/C2PA), APP13
  (IPTC) or COM. `test_a_committed_picture_is_512_square_with_no_metadata` checks the same for
  each file in CI, with a bad-sample test. Sizes: jon_snow 67 KB, tyrion_lannister 59 KB,
  daenerys_targaryen 64 KB, grey_worm 65 KB, judge_a 51 KB, judge_b 58 KB, judge_c 54 KB
  (418 KB in all). The originals in `~/Downloads/avatars/` were only read.

### Browser checks (headless Chrome, 14 Dec 2026)
By a scratch script (`shoot.mjs`, the DevTools protocol) on a local demo server: 1280 px, and
375 px through the iframe method in [step 10](step-10-hearing-page.md) (a 375 px iframe in a
501 px window, then a `sips` center crop; `sips -g pixelWidth` says 375). Dark scheme. Each run
also measured `scrollWidth`, the grid, the pictures, the focus after one Tab, and every
element's box with the pictures loaded and with them blocked.

- **(a) The home page, 1280 and 375 px:** the Characters card is first, above "Case
  TRB-JS-001"; the row is the four advocates, the divider, the three judges, in order. At 375 px
  the row wraps a group at a time: the advocates on the first line, the three judges on the
  second, and the divider hidden (commit 499f062, below). `scrollWidth` 1280 = 1280 and 375 = 375. One Tab focuses "Meet the
  characters", with the brass focus ring (`:focus-visible`, solid). The start button is the only
  solid button. The first run showed two faults, fixed in this PR: B153 (the card nearly
  touching the case number) and B154 (the judges split across two lines at 375 px).
- **The divider on a phone** (owner's request after the screenshots): inside the existing `@media (max-width: 600px)` the divider is hidden, since there the two groups wrap onto separate lines; retaken `home-375.png` has no divider (0 px box) and `home-1280.png` still has it (x = 521), checked by `test_the_divider_is_hidden_on_a_phone_only` with bad samples.
- **(b) `/characters` at 1280 px:** the content is 960 px wide (`--measure-list`, 60rem, with
  the page padding), three columns of 299 px (about 18.7rem), the three judges in one row, each
  picture a 265 px square above the name. The text is easy to read and nothing looked tight, so
  no new width token was added. One Tab focuses "← Back to the case", with the focus ring.
- **(c) `/characters` at 375 px:** one column (every card at x = 16), each picture a 309 px
  square above its name; `scrollWidth` 375 = 375; the back link takes the first Tab with the
  ring.
- **No layout jumps:** on both pages and both widths, every element's box is the same with the
  pictures loaded and with them blocked (the portraits have a token size, the pictures
  `aspect-ratio: 1`).
- **(d) A demo hearing:** at the Half A stop, a 1280 px screenshot showed the pictures as the
  bubbles' and the judges' avatars (`half-a-hearing-1280.png`); `test_the_hearing_page_shows_every_committed_picture`
  checks the URLs. Not re-shot at 375 px in Half B; the owner's Safari check (below) covers the
  hearing at 375 px.
- Screenshots, in `~/verdikt-scratch/characters-page/`: `home-1280.png`, `home-1280-focus.png`,
  `home-375.png`, `home-375-focus.png`, `characters-1280.png`, `characters-1280-focus.png`,
  `characters-375.png`, `characters-375-focus.png`; the numbers in the `.json` file of the same
  name.

### What changed
- `case.py`: a `description` on every advocate and judge (Half A). `test_case.py` exempts that
  one field by name and checks the texts (Half A).
- `static/avatars/`: the seven `<key>.jpg` pictures; `page/avatars.py` takes `.jpg` after
  `.svg` and `.png` (Half A).
- `page/speakers.py` (new): `build_speakers`, today's `_speakers` moved out of `page/data.py`, so
  the hearing page, the home row and the Characters page share one list. `page/characters.py`
  (new): `build_characters_data`, the groups with each speaker's description. Both re-exported
  from `page/__init__.py`.
- `main.py`: `GET /characters`; the home page's context gets `speakers` and the seat values.
- `labels.py`: `characters_title`, `characters_card_title`, `characters_card_text`,
  `characters_card_button`. The fixtures are regenerated: the only diff is the four words.
- Templates: new `characters.html`, `partials/character_card.html`, `partials/portrait_row.html`;
  `entry_card.html` includes the row only when a card passes `portraits`; `index.html` puts the
  Characters card first.
- `tokens.css`: `--portrait-size`. `page.css`: `.side-defense` sets `--accent`; the top card's
  margins (B153); the portrait row and its groups (B154); the Characters page's width, grid,
  cards and square picture; one column in the 760 px query.
- Tests: `tests/test_characters_page.py` (new: one test per scenario, the same speakers on every
  page, the layout CSS with bad samples); `tests/test_start_form.py` (the card first, its words
  and link, the row's order, groups and divider, decorative, initials, no speakers in the start
  data, the row's CSS with bad samples); `tests/test_page_data.py` (the six fields, the shared
  list, the groups, a judge, initials, the words).
- Docs: how-it-works.md ("Meeting the speakers"), architecture.md §2 and §8, design/hearing-page.md
  (the avatar file types), CLAUDE.md's layout, the roadmap, the README, and B153 and B154 in
  docs/bug-report.md.

### Review
- **Independent review** (a separate fresh session): READY TO MERGE, no findings;
  docs/bug-report.md unchanged. Not filed:
  - The stale divider wording in B154 and in browser check (a): fixed in this round.
  - docs/status.md's NEXT line: updated on merge.
- **Owner's Safari check** (owner's report, no screenshot): local demo on the branch, 14 Dec
  2026 ~20:24 UTC+2, desktop and 375 px (Responsive Design Mode). The home page's Characters
  card with the seven portraits; "Meet the characters" opens the Characters page with three
  groups and pictures; the back link works; a demo hearing shows the pictures in the chat
  bubbles and on the judges' Rulings cards. All OK, including the hearing at 375 px (this covers
  task 6.1(d)).

## Layout fixes (#95, PR #96)

**What it delivers:** four small CSS layout fixes before the look refresh. The cards no longer
move when the mode and seed chips arrive (B148); the three judges' text starts at the same
height on the hearing page and on the Characters page; every bubble's head is the same height;
and on a phone the past hearings rows no longer use "·" separators. No script, word or prompt
changed, and the one template change is a wrapper around the name and role line of a Characters
card, so no OpenSpec change.

### Planning
- Issue #95 under umbrella #91 (its item 3 split into "Layout fixes (#95)" and "Look refresh").
  The owner's decisions: the bubble's role line keeps two lines always; the /hearings rows drop
  the dots for a gap, in the same order (mode, count, cost); B148's room is reserved from the
  start; B152 stays deferred, now to step 13 (a reserved line would leave an empty line in every
  phone bubble while demo ids are short).
- No spec line or test required the dots: only `docs/architecture.md` described them (updated
  here); the archived past-hearings change records the old design.
- **The judges on the hearing page (a change of plan).** The plan was a two-line minimum for
  the judges' names above 900 px. The first browser run showed it would change nothing: at
  1280 px all three names already took two lines beside the state label (about 198 px wide),
  and Judge C sat lower because its *role* line ("Judge profile based on Arendt") wrapped; at
  1000 px the names took 3, 3 and 4 lines. Two variants were measured in scratch and put to the
  owner, who chose "the label under the name only": above 900 px the label goes on its own line
  under the name, as on a phone. Accepted with it: from about 1100 px down Judge C's name wraps
  (its text 15 px lower), and at 901 px all three names and Judge C's role line wrap.
- Screenshots and scripts stay outside the repo, in `~/verdikt-scratch/layout-fixes/`.

### Checks at merge
- 1384 tests pass offline (1374 on main); `ruff check` and `ruff format --check` clean; 135
  Node tests pass (135 before: no script changed). CI at merge: see PR #96.
- Ten new tests: one check per fix, each with a bad-sample test. They read the CSS rules:
  `test_the_status_line_keeps_the_chips_room_from_the_start`,
  `test_a_bubbles_role_line_keeps_two_lines`,
  `test_a_judges_state_label_sits_under_the_name_where_the_judges_are_side_by_side`
  (`tests/test_hearing_page.py`),
  `test_the_judges_heads_keep_a_two_line_names_room_where_they_sit_side_by_side`
  (`tests/test_characters_page.py`) and
  `test_on_a_phone_a_rows_parts_are_parted_by_a_gap_not_by_dots`
  (`tests/test_past_hearings.py`). Each was checked once against a copy of `page.css` without
  its rule (seven removals: the judges' label, the judges' `.character-head` block, the role line, the wide and
  the phone status line, the dots put back, the count's `nowrap`): every one failed, and
  `page.css` was restored byte for byte.
- `PROMPT_VERSION` is unchanged (`v6`): no prompt file changed.

### Browser checks (headless Chrome, 14 Dec 2026)
By a scratch script (`check.mjs`, the DevTools protocol) on a local demo server with
`DEMO_PACE_S=0.03` and a scratch SQLite database: 1280 and 1000 px, and 375 px through the
iframe method in [step 10](step-10-hearing-page.md) (a 375 px iframe in a 501 px window, then a
`sips` center crop). Dark scheme. For a hearing, the script records the first advocate card's
top on every frame and just before and after the mode chip appears, then waits for the end.

| Check | Before (main's CSS) | After |
|---|---|---|
| B148, first card's shift when the chips arrive, 1280 px | 6.8 px (status line 25.6 → 32.4 px) | 0 px (32.4 → 32.4) |
| B148, the same, 375 px | 47.2 px (25.6 → 72.8 px) | 0 px (106.4 → 106.4) |
| First card's top, first frame to the end | moved 6.8 / 47.2 px | did not move (0 / 0) |
| Judges, hearing page, 1280 px: where the model line starts in each card | 90, 90, 113 px | 118, 118, 118 px |
| Judges, hearing page, 1000 px | 131, 131, 172 px | 118, 118, 133 px (Judge C's name wraps; accepted) |
| Judges, Characters page, 1280 and 1000 px: where the description starts | 356, 356, 378 px | 378, 378, 378 px |
| Bubble heads, 1280 px | 60.2 px each (every role line wraps) | 60.2 px each |
| /hearings, 375 px: the line the cost wraps onto | starts with "·" | starts with the cost, no dot |

- **Second round (owner's request):** the Characters page's judges first kept two lines for the name, which left an empty line between Judge A's and Judge B's names and their role lines at 1280 px; the room now belongs to a `.character-head` block (the name and the role line, a new wrapper in `partials/character_card.html`), so the role line sits 8 px under every name and the spare room falls below it: the three descriptions start at 378 px at 1280 and 1000 px (the advocates' still at 375); `characters-1280.png` and `after-characters-1000.png` retaken.

- The first try at B148 reserved one chip row under the status text on a phone, and the cards
  still moved 40.4 px: at 375 px the mode chip ("Mode: Multi-model") and the seed chip ("Seed …
  · prompts v6") do not fit side by side. The phone rule now keeps two chip rows.
- **The role line at 375 px:** three of the four bubbles' role lines take two lines; Grey Worm's
  ("Prosecution — speaks for Daenerys · The soldier who demands justice") takes three, so his
  head is 121.9 px against 103 px for the others. Also three lines at 1000 px (79.1 against
  60.2). The same on main. Reported, not fixed, as the owner asked: logged as B155.
- `scrollWidth` equals the window at every width checked (1280, 1000, 375).
- Screenshots, in `~/verdikt-scratch/layout-fixes/`: `hearing-1280.png` and `hearing-375.png`
  (a finished demo hearing), `characters-1280.png` (the judges' row), `hearings-375.png`
  (/hearings with saved demo hearings); the main-branch runs as `before-*.png`, the 1000 px runs
  as `after-hearing-1000.png` and `after-characters-1000.png`; the numbers in the `.json` file
  of the same name.

### What changed
- `tokens.css`: `--chip-row`, one row of the status line's chips.
- `page.css`: `.status-line` keeps one chip row, and on a phone the status text takes the first
  row and the line keeps two chip rows (B148); `.chat .role` keeps two lines; above 900 px a
  judge's state label wraps under the name (`.judges .card-head`); above 760 px a judge's head block
  on the Characters page (the name and the role line, `.character-head`, a new wrapper in
  `partials/character_card.html`) keeps the room of a two-line name and a one-line role line; on a phone the past
  hearings rows lose the "·" before the count and the cost, the gap between the parts grows
  to `--space-4`, and `.past-count` is `nowrap` like the mode and the cost.
- Tests: five checks with bad samples (above), and `rules_in`, a small reader of one @media
  condition's rules, in `tests/test_hearing_page.py`.
- Docs: architecture.md §8 (the phone rows, no layout jumps), how-it-works.md ("Nothing
  jumps"), the roadmap, and B148, B152 and the new B155 in docs/bug-report.md.

### Review
- **Independent review** (a separate fresh session): NOT READY only for B156 (docs: this record
  named the Characters test and rule from before round 2), fixed in this round; the owner
  skipped the re-check, the diff was checked. B148 confirmed by the reviewer frame by frame (the
  first card did not move at 1280, 375, 640, 667, 720 and 768 px) and moved to Fixed. Not filed:
  - Between about 601 and 615 px the status text and the chips do not fit one row, so the
    cards can jump about 40 px, up to twice during a hearing (look refresh).
  - B149, B153 and B154 have "Fixed:" lines but still sit under "Open" (older bookkeeping, left
    as is).
  - The advocates' descriptions on the Characters page do not line up between 761 and 800 px,
    because Grey Worm's role line wraps (with B155, look refresh).
- **Accepted by the owner:** Judge C sits about 15 px lower on the hearing page between about
  900 and 1100 px.
- **Owner's Safari check:** deferred to the live site after merge (a small PR); it will be
  recorded in the next PR's section.

## Look refresh (#97, PR #98)

**What it delivers:** three dark page themes in one slate-blue family (home, the Characters page
and a hearing's page, differing by light level), a soft glow at the top of each page, lifted
cards, the mode choice as two tiles, and two layout fixes: an advocate's role line in two fixed
lines (B155), and the status line no longer pushes the cards down between about 600 and 680 px.
A pure look change: no script, word, prompt or speaker data changed, so no OpenSpec change.

### Planning
- Issue #97 under umbrella #91, in two halves (A: themes, glow, lifted cards, per-theme contrast
  check; B: frost accent, B155, mode tiles, the status line, docs). The palette, glow and shadow
  values are the owner's, from mockups; the derived tokens (`text`, `bg-2`, `avatar-ink`) were
  chosen to fit and pass contrast.
- **B155 needed a decision.** Measured first in Chrome at 14 px: Tyrion's tagline (237 px) and
  Grey Worm's first part (229 px) did not fit a bubble's role box (227 px at 375 px, 228 at
  1000), and on the Characters page between 761 and 800 px the box is 198–211 px. The owner chose
  `--text-xs` (13 px) for every role line, plus two Characters columns between 761 and 880 px.
  The spec asks for three columns "on a wide screen", with one scenario, at 1280 px; no test or
  spec line pins three columns at 761–880 px, so no OpenSpec change. The role line keeps its
  whole text from the case data in the HTML: the " · " is in an `.sr-only` span, so screen
  readers and copying still get it.
- **Mode tiles:** the spec only stacks the radios at 375 px, so the tiles go side by side from
  601 px (the existing phone query is 600 px).
- Screenshots and scripts stay outside the repo, in `~/verdikt-scratch/look-refresh/`.

### Checks at merge
- 1416 tests pass offline (1384 on main); `ruff check` and `ruff format --check` clean; 135
  Node tests pass (no script changed). CI at merge: see PR #98.
- New checks, each with a bad-sample test (and, for the theme, glow, lift, tile and role-line
  checks, a test that a check finding nothing fails): per-theme contrast (each block read over
  `:root` as the browser resolves `var()`), text on the page's background also on its glow, the
  focus ring is each theme's brass, themes and templates match both ways, the glow scrolls with
  the page, every card and mode tile is lifted on a solid background, the mode tiles, the role
  line's parts on both pages and its CSS, and the status line up to 760 px.
- **Removal check:** each new rule was taken out of a copy of `page.css` once (the role parts'
  `display: block`, the role line's `--text-xs`, the Characters two columns, the chosen tile, the
  tile's focus ring, the radio's clip, the tiles' two columns, the tile's border width, the tile
  in the lifted rule, the status text's row up to 760 px, the glow's `no-repeat`; in the second
  round, the bubble's label under the name between 761 and 1040 px and the tile's wider focus
  offset; in the final round, B158's `html { min-height: 100%; }`): a test failed each time, and
  `page.css` was restored byte for byte. Taking out a theme block's
  `--focus-color` line, or `hearing.html`'s theme block, fails a test too.
- `PROMPT_VERSION` is unchanged (`v6`): no prompt file changed.
- Final round (B158): the glow check also reads `html { min-height: 100%; }`, with bad samples
  (no rule, `html, body` without it, 50%). The counts are unchanged (1416 pytest, 135 Node): the
  new samples are in the existing glow tests.

### Lowest contrast pair per theme
| Theme | Lowest pair |
|---|---|
| Home (`:root`) | muted on the glow, 5.60 |
| Characters (`.theme-winter`) | fail on the panel, 4.83 (not used on that page); text on the page: muted on the glow, 4.93 |
| Hearing (`.theme-storm`) | muted on the glow, 6.30 |

### Browser checks (headless Chrome, 14–15 Dec 2026)
By scratch scripts (the DevTools protocol, widths set by device-metrics emulation) on a local
demo server with no key and no database. Dark scheme.

- **The focus ring per theme** (Tab to the first link): gold `rgb(214, 176, 79)` on home and on a
  hearing's page, and frost `rgb(228, 236, 242)` on the Characters page. The glow's center is
  `--color-glow` in each theme, scrolling with the page.
- **B155, role line parts, swept every 20 px from 320 to 1400.** The Characters page: no part
  wraps at any width; the advocates' descriptions start at the same height at every width (761:
  641 px for both in a row; 780: 651; 800: 662). The hearing page, first round: all four bubble
  heads 100.3 px at 375 px and 57.5 px at 1000 px, but a part still wrapped beside the state
  label in the two narrow lanes, at every width from 761 to 988 px (every 1 px), so the heads
  differed there (for example 92.6 and 110.1 px at 780).
- **Second round (owner's request): the label under the name between 761 and 1040 px**, as a
  judge's above 900 px. Swept again every 20 px from 320 to 1400, and every 5 px from 755 to
  1045: no part wraps outside 320–360 px, and at each width the four heads are equal (100.3 px
  from 380 to 600 and from 765 to 1040, where the label has its own line; 57.5 px from 620 to
  760 and from 1045 up). At 320–360 px a bubble's role box is narrower than a part (about 221
  px), so the heads differ (117.8 and 135.4 px at 320): deferred by the owner (B155).
- **Nothing jumps in a bubble during a hearing** (a paced demo hearing at `DEMO_PACE_S=0.03`,
  every card's top read about every 50 ms until "Finished", 77–79 reads): every advocate's
  bubble moved 0 px at 780, 880 and 980 px. The judges' cards are another matter: at 980 px
  (side by side) 0 px, but at 780 and 880 px, where they are stacked, a judge's card grows when
  its full ruling arrives (501 to 692–744 px) and pushes the judges under it down (up to 629 px
  at 780; 242 and 434 px for Judges B and C at 880). The same numbers on main (0304f39, run
  from a scratch worktree), and at 375 px too: logged as B157, not caused by this PR.
- **The status line, with the longest real values** (each of the seven status texts, "Mode:
  Single-model", "Seed 4294967295 · prompts v6"): before, the first part below it moved 40.4 px
  when the chips arrived at every width from 605 to 675 px (with "Waiting for the hearing to
  start"). After: 0 px at every width from 320 to 1400 (every 10 px, and every 1 px from 595
  to 699, including 600, 610, 615 and 620).
- **The mode tiles:** two columns at 1280 and 610 px, one at 600 and 375 px; side by side both
  110.4 px tall. A click near a tile's bottom-right corner chooses it, and nothing moves (both
  tiles, the start button and the card under it: 0 px) at 1280, 610 and 375 px. Tab reaches the
  checked radio, its tile shows a solid gold outline, and the right arrow moves the choice to
  Single-model. Second round (owner's request): the ring is 4 px outside the tile
  (`--tile-focus-offset`, 2 px elsewhere), clearly apart from a chosen tile's brass border
  (`zoom-tile-focus.png`); it is not clipped (no ancestor hides overflow; its outer edge at 9
  and 366 px of a 375 px window, 297 and 641 px at 1280). The radio's computed `display` is `block` (clipped, not removed).
- **The bubble tails** (zoomed, both lanes) have no visible seam with the shadow.
- `scrollWidth` equals the window in every screenshot below.
- The README's top screenshot (`docs/verification/screenshots/hearing-finished-desktop.png`) was
  taken again once, by the method in [step 10](step-10-hearing-page.md) (headless Chrome, 1280 px
  wide, 3153 px tall: 20 px of background under the content): a finished demo hearing in the
  storm theme. It replaces the step 10 picture of the same name.
- Screenshots, in `~/verdikt-scratch/look-refresh/`: `home-1280.png`, `home-375.png`
  (Multi-model chosen), `home-1280-single.png`, `home-1280-tile-focus.png`, `hearing-375.png`,
  `hearing-1000.png`, `hearing-610.png` (a finished demo hearing), `characters-1280.png`,
  `characters-780.png`, `characters-375.png`; from Half A, `hearing-1280.png`,
  `focus-home-1280.png`, `focus-characters-1280.png` (taken with the ice accent, before frost),
  `focus-hearing-1280.png`; second round: `hearing-780.png`, `hearing-880.png`,
  `hearing-980.png` (finished paced demo hearings), `zoom-tile-focus.png` (the chosen tile with
  keyboard focus, 1280 px); crops: `zoom-tail-left.png`, `zoom-tail-right.png`,
  `zoom-tiles-multi-then-single.png`, `zoom-hearing-1000-heads.png`,
  `zoom-characters-780-top.png`, `zoom-hearing-375-top.png`, `zoom-characters-375-top.png`,
  `zoom-readme-top.png`.

### What changed
- `base.html`: `<body class="theme-{% block theme %}home{% endblock %}">`; `characters.html`
  names `winter`, `hearing.html` `storm`.
- `tokens.css`: `:root` is the home theme; `.theme-winter` and `.theme-storm` override colors
  (storm also `--shadow-card`) and restate `--focus-color`. New tokens: `--color-glow`,
  `--glow-size`, `--glow-at`, `--shadow-card`, `--color-tile-chosen`, `--tile-border`,
  `--tile-focus-offset`. The
  Characters page's brass is frost, `#e4ecf2` (ice, `#bcd6e8`, looked too close to the defense
  blue).
- `page.css`: the body's glow; one grouped rule for the radius and the shadow of every card and
  mode tile; the mode tiles; `.role` at `--text-xs` with `.role-part` blocks; the Characters grid
  two columns between 761 and 880 px; the status text's own row up to 760 px; a bubble's state
  label under the name between 761 and 1040 px; a tile's focus ring 4 px out; `html` at least the
  window's height, so the glow never stops in a line (B158).
- `partials/role_line.html` (new), used by `speaker_card.html` and `character_card.html`.
- Tests: the contrast reader in `tests/test_page_style.py` now reads each block (it used to read
  every declaration into one table, so a theme block silently overwrote `:root`); the checks
  above; the hearing page's and the Characters page's HTML readers read a role line's parts as
  one text.
- Docs: CLAUDE.md (Layout), architecture.md §8, how-it-works.md ("Three moods, one family"),
  the roadmap, B155 and the new B157 in docs/bug-report.md, this section. Final round: B158
  (`html { min-height: 100%; }`) and B157 deferred.

### Browser checks, final round (B158, headless Chrome, 15 Dec 2026)
Same method (device-metrics emulation, dark scheme). The root box was 395.7 px tall before and
900 px after on "Hearing not found" at 1280x900 (a local demo server), and 348.3 and 900 px on
the past hearings page with the database unavailable at 375x900 (a second local server with a
`DATABASE_URL` nothing answers). Below the content, the largest step between two rows of pixels
(summed RGB) was 17 at 1280 and 24–35 at 375, at the content's bottom, before; 3 (the
gradient's own banding) after: the glow fades out with no edge. The B158 fix is shown only by
these headless screenshots, in `~/verdikt-scratch/look-refresh/`: `glow-short-1280.png` and
`glow-short-375.png`. The owner checks it live on /hearings after merge.

### Review
- **Independent review** (a separate fresh session, in its own worktree, with headless Chrome at
  a real 375 px by device-metrics emulation): NOT READY only for B158 (Low: on a page shorter
  than the window the glow stopped in a hard line), fixed in this round; the owner skipped the
  re-check and checked the diff. B155 confirmed and moved to Fixed. Not filed:
  - The `tokens.css` comment for `--accent-width` sits under the wrong token.
  - The 503 banner's wording predates this PR.
- **Owner's Safari check:** done 15 Dec 2026 ~15:10 UTC+2, locally on the branch at eea5676
  (before the B158 fix). Owner's report, no screenshots: "looks fine" (home and the mode tiles,
  Characters, a demo hearing, and 375 px).
- **B157** (stacked judges push each other down, also on main): deferred by the owner; it stays
  open.

## Snow and button motion (#99, PR #100)

**What it delivers:** falling snow behind the content on every page (a light snowfall on home,
the past hearings page, the message pages and the Characters page; a blizzard with gusts on a
hearing's page, live and reopened, with one faint layer of wind in front of the cards), a snow
button at the top right of every page whose choice the browser remembers, calm button motion
(hover lift, press, color fade), and strips and halos that keep a hearing page's text readable
over the snow.

### Planning
- OpenSpec change `snow-and-button-motion` (proposal, design D1-D11, a `page` spec delta, tasks),
  issue #99 under umbrella #91. Built in two halves with a stop between them. Half A: button
  motion, the strips and the halo. Half B: the snow, the button, the scripts, the docs and this
  record.
- **The owner's review of Half A** found two things, fixed in their own commit before Half B:
  a hovered unchosen mode tile got the gold border (B160, now a neutral `--color-line-hover`),
  and the totals and the download link had two strips that overlapped into steps (B159, now
  one shared strip). Design D8 and D9 say how.
- **What the build changed** is listed in design.md ("What the build changed (Half B)"): the
  tiles' file names and the keyframes avoid the word "snow" in `page.css` (a CSS color name),
  the button is on the panel color, and the speaker-name check skips exactly the one label line
  `snow: str = "Snow"`.
- The seven tiles were made once by a throwaway script (`~/verdikt-scratch/snow/make_tiles.py`,
  seeded, D5's counts and sizes, shapes crossing an edge drawn again one tile over); only the
  SVG files are committed (0.8 to 8 KB each).

### Checks at merge
- 1467 tests pass offline (1416 on main); `ruff check` and `ruff format --check` clean; 147
  Node tests pass (135 on main); `openspec validate --all --strict` passes. CI at merge: see PR
  #100.
- New checks, each with a bad-sample test and a test that a check finding nothing fails: the
  motion (hover lift only where a pointer hovers, none while disabled or busy, no keyframes,
  durations from a token), gold means chosen, the strips (and the shared one), the halo, the
  tiles (one color, their tokens' size), the snow styles, each theme's snow, the markup on all
  five page kinds, the button's styles, the front wind's contrast and the reduced-motion rule's
  new parts. Node: the choice (pure) and the button on a fake page.
- `PROMPT_VERSION` is unchanged (`v6`): no prompt file changed. The page-data fixtures were made
  again by `tests/make_event_fixtures.py` (they hold every label, so the three snow words).

### The front wind's contrast (D6)
The snow color mixed in at `--snow-wind-opacity` (0.26) times the gust's peak (1), over both the
text and its background, for every storm text pair except the mode tiles (home only): the
lowest is `color-muted` on `color-panel-hover`, 3.75:1; `color-avatar-ink` on
`color-prosecution` is 3.87:1. At 0.5 the check fails (2.34:1 for muted on the panel).

### Browser checks (headless Chrome, 15 Dec 2026)
By scratch scripts (the DevTools protocol, widths set by device-metrics emulation) on a local
demo server with no key, `DEMO_PACE_S` 0.05 to 0.15. Dark scheme.

- **No empty strip or corner at any moment of the loop.** For every shown layer, its animation
  and its gust were paused at 15 moments (5 of the loop by 3 of the gust), and the window's four
  corners were mapped into the layer's own box: none fell outside, on all five page kinds at
  320x640, 375x667, 390x844, 768x1024, 1280x800 and 1920x1080. The check was tried on a broken
  copy too: a narrower far layer and an unlifted light layer were both reported.
- **No sideways scrolling:** `scrollWidth` equals the window in all 30 of those cases.
- **The layers' sizes (CSS px).** 1280x800: light-far 1280x1400, light-near 1280x1260; haze,
  near and wind 2164x1194, mid 2204x1258, far 2260x1348. 390x844: light-far 390x1444,
  light-near 390x1304; haze, near and wind 1284x1034, mid 1326x1053, far 1385x1081.
- **The button covers nothing.** Its box was compared with every line of text and every box with
  a background or a border in `<main>`: no overlap on any page at any of the sizes above. It is
  94x40 px, at 4 px from the top above 600 px and level with the back link on a phone (whose row
  then starts the next part 48 px below it instead of 34).
- **The button and the choice:** a new visitor gets snow on, the button shown and pressed, and
  the fade-in running; a click turns it off ("Snow off", the same 94 px wide); the choice holds
  after a reload and on `/characters`, and turning it on there holds on `/hearings`. Its
  accessible name is "Snow". It is the first Tab stop and shows the 3 px focus ring. With
  `localStorage` throwing on access: snow on, no error, and a click still turns it off. With
  JavaScript off: no snow and no button. With reduced motion: no snow, no button, no animation.
- **Nothing moves when the status text changes:** the cards moved 0 px at every width from 320
  to 1400 (every 10 px, and 375, 599-601, 759-761), the same script as Half A.
- **Half A's two fixes:** a hovered unchosen tile has border `rgb(67, 84, 104)`, the chosen one
  stays `rgb(214, 176, 79)`; before the end the totals and the download block are hidden and the
  shared strip does not exist; after the end it spans both lines (44.8 px, two lines), one
  rectangle.
- Screenshots, in `~/verdikt-scratch/snow/`: `b1-home-1280.png` (the single-model tile hovered),
  `b2-home-375.png`, `b3-characters-1280.png`, `b4-characters-375.png`, `b5-hearing-1280.png`
  and `b6-hearing-375.png` (while the arguments stream, at a gust's peak),
  `b7-hearing-done-1280.png`, `b8-hearing-snow-off-1280.png`, `b9-hearings-375.png` (a second
  local server with a scratch SQLite database, so the list shows). Phone shots by the 375 px
  iframe method. From Half A: `a1-home-1280.png` to `a4-hearing-done-1280.png`.

### What changed
- `base.html`: the snow partial twice (back before `<main>`, front after), the button partial
  before `<main>`, and a `scripts` block that loads `js/site/main.js` by default; `index.html`
  and `hearing.html` put their own module in that block.
- New: `partials/snow.html`, `partials/snow_toggle.html`, `static/snow/*.svg` (seven tiles),
  `static/js/snow/preference.js`, `static/js/snow/toggle.js`, `static/js/site/main.js`.
- `tokens.css`: the motion, hover, halo, strip and snow tokens; storm turns on the blizzard,
  the halo and the strip. `page.css`: button motion, the strips and the halo, the snow layers
  and keyframes, the button and its phone placement, and the reduced-motion rule's new parts.
  `labels.py`: the three snow words. `start/main.js` and `hearing/main.js` set up the button.
- Tests: `test_snow.py` (new), `test_page_style.py`, `test_hearing_page.py`,
  `test_characters_page.py` (only the site script), `test_static_files.py`, `test_prompts.py`
  (the one skipped label line); Node: `tests/js/snow/`, and `browserNames` moved to
  `tests/js/browser_names.js`.
- Docs: CLAUDE.md (Layout), architecture.md §8 and its checks table, how-it-works.md (button
  motion, "Easy to use", the Characters page, a new "Snow" section), the roadmap, README.md's
  UI polish line, B159 and B160, this section.

### Review
- **Independent review** (a separate fresh session, 15 Dec 2026): READY TO MERGE, no findings.
  B159 and B160 confirmed. Not filed:
  - The back-forward cache restore was not re-tested in a browser (the Node tests for
    `toggle.js` cover it).
  - The reviewer checked the layer sizes by calculation and did not step through the loop; the
    builder sampled 15 moments of each layer's loop.
- **Owner's Safari check** (owner's report, no screenshots): 15 Dec 2026, about 17:20 and 19:55
  UTC+2, on the owner's Mac, a local demo run of this branch: the snow, the blizzard and the
  pages look good. Phone size was checked only in simulated 375 px windows, not on a real
  phone. The snow button in Safari will be confirmed on the live site after the merge.

## Advocate arguments in labeled parts (#101, PR #102)

**What it delivers:** when an advocate finishes, their bubble switches at once from the streamed
text to the argument in five labeled parts (Position, Argument with three numbered points,
Strongest objection, Doubt, Closing), labels in the side's color with a hairline between parts,
in a closed box of the text box's height with a soft fade and "Show all" / "Show less". No card
moves. The text boxes are now whole lines tall plus one padding (7 lines for an advocate, 9 for a
judge).

### Planning
- A read-only survey first, then the OpenSpec change `labeled-arguments` (proposal, design
  D1-D8, a `hearing` and a `page` spec delta, tasks), issue #101 under umbrella #91. The owner
  chose option B (the parts travel in `argument_done`, the one path the page uses) and approved
  the plan with four corrections, folded into design.md and tasks.md before the build: the issue
  and branch before the plan's commit, no gap between a label and its text, an opened list as
  tall as itself only, and the storm-only contrast pairs.
- Built in one half: the event field and the engine; the page state and view; the template,
  render and styles; the browser check; the docs.

### Checks at merge
- 1483 tests pass offline (1467 on main); `ruff check` and `ruff format --check` clean; 158
  Node tests pass (147 on main). The event fixtures and `page-data.json` were made by
  `tests/make_event_fixtures.py` only. CI: test, docker and secrets green on PR #102.
- New tests: the event field (round trip, an older event without it, three kinds of broken
  answer refused on reading), the engine sending it (and none for an argument not given), a
  saved row with a broken answer refused as unreadable; the page word and the unchanged
  headings; in Node, the switch while the others still speak, the parts equal to the answer in
  every fixture, `hearing_finished` leaving the advocates alone, the fallback without an
  answer, failed and stopped advocates, labels kept after a stop or a failure, the repaired
  advocate's discarded attempt, the labels in the view, and the reopened hearing equal to live;
  in CSS, the whole-line box heights, the closed, faded and opened list, the gaps and lines,
  `--accent` as text only inside the lanes, every card's hidden list, and the two side colors as
  label text in storm (4.5:1 on the panel; 3:1 under the front wind's peak), each with bad
  samples.
- **Browser check** (headless Chrome, a paced demo server on port 8002 with a scratch SQLite
  file, snow on), at 1280 px and at 375 px in a simulated window (the 375 px iframe method;
  the iframe runs in its own process, so the script attached to it as its own target and the
  window was made as tall as the iframe):
  - **No card moves at the switch:** every card's position and size sampled every frame; at
    each of the four advocates' switches the largest change of any card was 0 px, at both
    widths.
  - **The top line while streaming:** the advocates' box is 194.39 px and the judges' 248.80 px
    (7 and 9 lines plus one padding, B163). Measured from the text's own line boxes: in a box
    that follows its newest line, nothing of the line above shows at the top edge and the top
    line is not cut (its letters start 0.19 px below the edge for an advocate, 1.19 px for a
    judge, from scroll rounding). The zoomed shots show no marks along the top edge. (The first
    build used two paddings, 198.39 and 252.80 px; there about 1 px of the line above's
    descenders showed, B163.)
  - **A finished plain-text box at its start:** a saved hearing copied without `answer` in its
    `argument_done` events (an older hearing's shape) reopened with the advocates' plain text;
    each box scrolled to its start showed 7 whole lines, the last ending 2.27 px above the
    bottom edge. A judge's box at its start: 9 whole lines, 2.3 px.
  - **Closed and opened:** a closed list is 194.39 px with `overflow: hidden` and the fade; a
    real mouse wheel over it left it at `scrollTop` 0, and it is not a tab stop. "Show all"
    opened a Defense and a Prosecution list to their own height (698 and 724 px at 1280; 1159
    and 1185 px at 375), with 0 px under the last part, the text area `display: none` and no
    fade, the button "Show less" with `aria-expanded` true; "Show less" brought back 194.39 px,
    the fade, "Show all" and `aria-expanded` false.
  - **Same labels everywhere:** a reload during the hearing showed the same labels as live; after
    a server restart, the finished hearing opened from `/hearings` (read from the store) did
    too. A second hearing, stopped by shutting the server down mid-hearing (with uvicorn's
    10 s graceful limit, as in the Docker image), reopened from `/hearings` as "Hearing stopped"
    with each finished advocate still labeled (at 375 px: three labeled, one Stopped).
  - The numbers above are from the final run, after the B163 fix; every screenshot below was
    taken again then.
- Screenshots in `~/verdikt-scratch/labeled-arguments/`, each at 1280 and 375 px:
  `a-streaming-*.png` (with `a-streaming-box-zoom-*.png` and `a-streaming-judge-zoom-*.png`),
  `b-one-done-*.png`, `c-all-done-*.png`, `d-show-all-*.png`, `e-stopped-*.png`,
  `f-judges-*.png`, and `g-plain-finished-*.png` (the finished plain-text boxes). The script and its results: `check.mjs`, `results-1280.json`,
  `results-375.json`.

### What changed
- `hearing/events.py` (`ArgumentDone.answer`), `hearing/engine.py` (sends it),
  `tests/data/event_fields.json` (six new paths), every event fixture and `page-data.json`.
- `labels.py` (`section_strongest_point_against`); `static/js/hearing/handlers.js`
  (`sectionsFrom`, the switch in `argument_done`), `view.js` (the page word), `render.js` ("Show
  all" on the content that shows); `partials/speaker_card.html` (the list on every card) and
  `partials/ruling_sections.html` (its comment).
- `tokens.css` (`--box-height`, `--box-height-judge` as whole lines, `--fade-height`);
  `page.css` (the `.chat .sections` rules).
- Docs: architecture.md §5 and §8 and its checks table, design/hearing-page.md,
  how-it-works.md (a new section), the roadmap, B161, B162, B163 (fixed here, to be confirmed by
  the review) and a note on B157, this
  section. The README's top screenshot (`docs/verification/screenshots/hearing-finished-desktop.png`)
  showed the advocates' plain text, so it was taken again: a finished demo hearing at 1280 px,
  3175 px tall (the window as tall as the page, so the snow covers all of it), snow on.

### Review
- **Independent review** (a separate fresh session, 15 Dec 2026, head b27a24c): READY TO MERGE,
  no findings. B163 confirmed (moved to Fixed in docs/bug-report.md by the reviewer). Not filed:
  - The stale numbers in design.md (the advocates' box "1.6 px shorter", the judges' "12.8 px
    taller", from before the B163 fix): fixed in this round. Against main (200 px and 240 px)
    the advocates' box is 5.6 px shorter and the judges' 8.8 px taller.
  - The judges' cards growing on a phone when their rulings arrive: B157, already deferred by
    the owner.
  - The hard line where the snow stops in the tall 1280 px screenshots comes only from the
    capture method (the window is shorter than the page); in a real window the snow covers
    everything.
- **Owner's Safari check** (owner's report, no screenshots): 15 Dec 2026, about 22:08 UTC+2, a
  local demo run of this branch. The labels appear when each advocate finishes and nothing
  jumps; the snow fills the window while scrolling; "Show all" and "Show less" work; a hearing
  reopened from `/hearings` shows the same labels; the 375 px window looks right. All of it
  looked good. Phone size was checked only in a simulated 375 px window, not on a real phone.

## Side-aware demo sentences and the site icon (#103, PR #104)

**What it delivers:** in demo mode each side argues its own case, no advocate sentence shows twice
in one hearing, and no ruling repeats itself. The site has an icon, brass scales on the dark home
background, linked from every page and served at the root addresses browsers ask for.

Merge: see PR #104.

### Planning
- The OpenSpec change `side-aware-demo-and-favicon` (proposal, design D1-D5, spec deltas for
  `llm`, `outputs` and `page`, tasks), issue #103 under umbrella #91. The owner approved the plan
  with every sentence and the icon's drawing in it, before the build.
- Built in two parts: the sentences and the demo voice, then the icon. The build stopped for the
  owner's look at the icon at 16 px. The owner approved it as shown, with the Apple icon's corners
  filled (not in the plan: iOS rounds them itself and paints see-through pixels black).

### How the icons were made
- `icon.svg` is the drawing in design.md, word for word.
- Headless Chrome drew it on a canvas at 32 and 180 px and printed each as a PNG (`toDataURL`). The
  180 px one is `apple-touch-icon.png`, drawn over a full square of the same background.
- `favicon.ico` is the 32 px PNG behind a 22-byte ICO header, written with Python's `struct`. No new
  dependency; the script stayed outside the repo.

### Checks at merge
- 1515 tests pass offline (1483 on main); `ruff check` and `ruff format --check` clean; 158 Node
  tests pass (158 on main). The seven event fixtures were made by `tests/make_event_fixtures.py`
  only; `page-data.json` and `start-data.json` did not change. No prompt text changed, so
  `PROMPT_VERSION` stays. CI: see PR #104.
- Plain speech and arguments without a voice have not moved: their fingerprint was recorded before
  the code changed.
- New tests: each side's and section's sentences (enough for both advocates, none written twice,
  within the limits, naming nobody from the case); 200 model names per voice and for the rulings,
  all read back clean with no repeats; the side taken from the voice even when the messages say
  the other side; the real client's request equal with and without a voice; four different voices
  in a hearing and none for the judges; a repair and a spare keeping the voice; no advocate
  sentence twice in 100 hearings (50 seeds, both modes); the icon links, the root addresses (200,
  then 304), the drawing's colors and the files' sizes.
- **Browser check** (headless Chrome, a demo server on port 8002 with a scratch SQLite file, snow
  on, 16 Dec 2026):
  - The home page, Characters, past hearings, a not-found page, a hearing's page, the JSON export
    and `/healthz` were opened and the server log read: no icon request got 404. Chrome fetched
    only `icon.svg` for the pages, and `/favicon.ico` for the bare JSON of `/healthz`.
  - On the finished hearing's page: 52 advocate sentences, all different, and 15 different
    sentences in each ruling.
- Screenshots: the README's picture (`docs/verification/screenshots/hearing-finished-desktop.png`)
  was taken again: a finished demo hearing with a split count, 1280 px wide and 3167 px tall, the
  window as tall as the page, snow on. In `~/verdikt-scratch/sides-favicon/`:
  `hearing-finished-1280.png`, `hearing-finished-375.png`, and with every argument opened
  `hearing-all-text-1280.png` and `hearing-all-text-375.png` (375 px is a simulated window).
  The icon preview: `final/icon-preview-16px.png`.

### What changed
- `llm/fake_text.py` (new: all the fake client's sentences), `llm/fake.py`, `llm/types.py`
  (`DemoVoice`), `llm/openrouter.py`, `hearing/engine.py`, `demos/fake.py`.
- `static/icons/` (new, three files), `templates/base.html` (three links), `main.py` (the root
  addresses).
- Docs: how-it-works.md, architecture.md, the roadmap, the CLAUDE.md layout, the README's status
  line and picture, this section.

### Review
- **Independent review** (a separate fresh session, 16 Dec 2026, head 7874f6b): READY TO MERGE, no
  findings, no re-check needed. Not filed: a typo in the README's UI polish line (a colon instead
  of a semicolon after "the look refresh, #97"), fixed in this final round.
- **Owner's Safari check** (16 Dec 2026, about 09:49 UTC+2, a local demo run of this branch, in a
  Private window). Owner's report: the scales show in the tab; no 404 for `favicon.ico` or
  `apple-touch-icon` in the server log; each side argues only its own case; no line is shared
  between advocates on one side; no ruling repeats a sentence. The owner's screenshots (not in the
  repo) show the four advocate cards fully opened in single-model mode, each with its own side's
  lines and no shared line. The tab icon and the server log are the owner's report only.
- **Live check:** recorded in PR #108, in
  [step-9-saving.md](step-9-saving.md#live-check-of-pr-104-103-on-the-live-site).

## PR #102 live check

PR #102 live check done 15 Dec ~22:39 UTC+2, owner's report, no screenshots: it looks good on the website. The labels, Show all / Show less and the judges' cards were not reported one by one.

## PR #100 live check

PR #100 live check (owner's report, no screenshots, 15 Dec 2026 ~20:25 UTC+2, live site): the
snow looks good, the snow button works, and the choice stays when moving between pages.

## PR #98 live check

PR #98 live check (owner's report, no screenshots, 15 Dec 2026 ~18:19 UTC+2, live site): it
looks right, and it has no snow yet, as expected. The owner did not report each page
separately.

## PR #96 live check

PR #96 live check: done 14 Dec 2026 ~22:50 UTC+2, owner's normal Safari on the live site: looks
good (a demo hearing: cards don't jump when the chips arrive, the three judges line up; phone
view OK).

## PR #94 live check

PR #94 live check (owner's report, no screenshots, 14 Dec 2026 ~22:09 UTC+2, owner's Safari,
live site): the Characters card with seven portraits at the top of the home page; "Meet the
characters" opens the page with three groups and pictures; the back link works; the pictures
show in a demo hearing's bubbles and on the judges' Rulings cards; the phone view (iPhone SE) is
OK.

## PR #92 live check

PR #92 live check (owner's report, 14 Dec 2026, live site, Safari): "← Back to the case" at the
top of a hearing, the avatars outside the bubbles with their tails, the right lane lower, and
the phone view (iPhone SE) are all OK. "typing" was not seen: in demo mode it only flashes, as
expected. No pictures yet, as expected (they come with this PR).

## PR #89 live check

PR #89 live check (2026-12-14 ~17:30 UTC+2, owner's normal Safari, live site). Owner's
screenshots: the home page shows the "Past hearings" card under the start form; /hearings shows
"Past hearings aren't available" with the back link on top and the outline back button at the
bottom; a finished demo hearing (a different hearing, count 1 justified, 2 not justified) shows
the "Past hearings" card under "Download this hearing (JSON)". Owner's report and downloaded
file: demo hearing 5b74490500014c3283b8961e12e35f00 (multi mode) finished 15:30:20Z; its JSON
has exactly the keys id, state, created_at, ended_at, events, result, with state "finished".
