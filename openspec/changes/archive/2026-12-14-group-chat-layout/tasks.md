# Tasks

Before each commit, run this as a plain `&&` chain with no pipe: `uv run ruff check . && uv run ruff format --check . && uv run pytest -q && node --test tests/js/`.

The work is in two halves.
- **Half A:** the back link, "typing" and their tests.
- **Half B:** the lanes, the card polish, the browser checks, the docs, the verification and the PR. Half B ends when the PR is open with CI green.

Between the halves is a STOP: report, then wait for the owner.

Not part of the build: the independent review runs in a separate fresh session, and the archive is the owner's command, after the review and the owner's Safari check.

Rules for every task:
- No `.style`, no `style=` and no innerHTML-style APIs.
- No element is ever moved from JS.
- Words come only from `labels.py`, and names only from `case.py`.
- Every new length is a token, and every new text/background pair is declared.
- American spelling, no "tribunal", and no attribution lines.

# Half A: back link and "typing"

## 1. The back link (first change)

- [x] 1.1 Before any edit, save the current /hearings HTML of three states (a list page, "No hearings on this page", the no-database page) into `~/verdikt-scratch/group-chat-layout/` (design D1). No snapshot is committed. Verify: three `before` files exist.
- [x] 1.2 Add `templates/partials/back_link.html` with exactly the current line from `hearings.html:15`, and a comment saying why the class stays `past-back`. `hearings.html` includes it. Verify:
  - the same three states saved again after the change (`after` files) compare identical to the 1.1 files (`cmp`); the result is recorded for the verification file;
  - `tests/test_past_hearings.py` (402-404, 556) passes **unchanged**.
- [x] 1.3 `hearing.html` includes the partial as the first line of `content`. Verify with new tests in `tests/test_hearing_page.py`, one per scenario of "The hearing page links back to the case at the top":
  - a running hearing (held), and saved hearings after a restart in every end state (extend the loop of `test_a_saved_hearings_page_after_a_restart_in_every_end_state`): the link to `/` comes before the `<h1>`, with its arrow in an `aria-hidden` span;
  - the same link markup as on /hearings (the same string);
  - the link has no `data-*` hook;
  - `test_the_filter_sits_after_the_banners_and_before_the_arguments` (:397-404) still passes unchanged, since the link has no hook.

## 2. "typing"

- [x] 2.1 `labels.py`: `typing: str = "typing"`. Regenerate the fixtures (`uv run python tests/make_event_fixtures.py`). Verify:
  - `git diff tests/data` shows only the new key in `page-data.json` and `start-data.json`;
  - `tests/test_page_data.py` asserts the word.
- [x] 2.2 `view.js` `cardView`: add `typing` (design D6). Verify with new tests in `tests/js/hearing/view.test.js`, one per scenario:
  - shown after `attempt_started`, with no text yet;
  - hidden after the first `text`, while `caret` stays true;
  - shown again when retrying after a failed attempt with text;
  - false for waiting, done, failed, not_given and stopped, and after `streamClosed`;
  - in `reopen.test.js` or `reducer.test.js`: over every fixture, all at once equals one by one, and every card's `typing` is false once ended.

  Also update every test that lists the view's keys exactly (check `view.test.js` and `filter.test.js:90` for key lists).
- [x] 2.3 `speaker_card.html`: the `.text-area` wrapper (no `data-field`) holding the box and `<span class="typing" data-field="typing" aria-hidden="true" hidden>`. `render.js` `setupCard` and `writeCard` show or hide it with `hidden` only. Verify:
  - a new template test in `test_hearing_page.py`: every card has exactly one hidden `data-field="typing"` element with the page word, `aria-hidden="true"`, outside the live region;
  - there is still exactly one `aria-live` element (`test_one_polite_live_region`);
  - `tests/js/hearing/pure.test.js` and the unsafe-JS check pass.
- [x] 2.4 CSS: the `.text-area` grid (one cell for both children) and `.typing` with its dots by `@keyframes`, sizes from `--typing-dot`. Verify:
  - a new CSS test in `test_hearing_page.py`, with a bad-sample test: `.typing` and `.text-box` share one grid area inside `.text-area`; `.text-box` keeps a fixed `height`; the dots use `animation` with a `@keyframes` rule;
  - `test_one_reduced_motion_rule_turns_all_motion_off` passes unchanged (still one rule).

## STOP: report Half A

Stop here and report to the owner before starting Half B:
- what was built, file by file;
- the test counts (pytest and Node) before and after, and the pre-commit chain's result;
- the 1.2 before/after comparison result;
- a desktop screenshot with cards showing "typing";
- any new bug, logged in docs/bug-report.md.

Wait for the owner's go-ahead.

# Half B: lanes, polish, docs, verification

## 3. The bubble lanes

- [x] 3.1 `tokens.css`: `--lane-offset`, `--bubble-lean`, `--tail-size` (and `--measure-bubble` if used). `hearing.html`: add the chat class to `.sides`. Verify:
  - a new template test: `.sides` has the chat class and still holds exactly the two `data-seat` lanes;
  - the count, the totals and `data-field="export"` are outside it (spec "Outside the chat");
  - `test_every_seat_has_its_column_and_both_parts_their_hook` (:388) passes unchanged.
- [x] 3.2 `page.css`: the tails (`::before`), the side flip on `.side-prosecution`, and the lean at every width (design D3). The lane offset goes on `.sides > .side:nth-child(2)` inside `@media (min-width: 761px)` only (design D4). Verify with new CSS tests in `test_hearing_page.py`, each with a bad-sample test:
  - the first seat's bubbles have the tail on the left and the second seat's on the right;
  - the offset uses `var(--lane-offset)` and appears only inside the wide query;
  - the lean uses `var(--bubble-lean)` outside any query (so the phone keeps it);
  - the judges' cards (`.judges .card`) match no tail rule;
  - `--bubble-lean` ≥ `--tail-size` (read from `tokens.css`).

  `test_the_right_column_is_pinned_only_on_a_wide_screen` and `test_the_filters_hiding_rule_outweighs_each_parts_display` (:439-506) still pass; update them only if their rule text must change, and say why.

## 4. Card polish

- [x] 4.1 Head, spacing and text-box readability (design D5), tokens only. If a bubble gets its own background, add its pairs to `PAIRS` in `tests/test_page_style.py` (every text color used on it at 4.5:1, the focus ring at 3:1). Verify:
  - `test_declared_pairs_meet_wcag_aa` and `test_every_text_color_in_the_pages_has_a_declared_text_pair` pass;
  - the no-literal-lengths and no-colors checks pass;
  - `test_the_filters_look` passes unchanged.
- [x] 4.2 Browser checks with headless Chrome (the iframe method at 375 px), with screenshots saved under `docs/verification/screenshots/` (changed by the owner at the stop: screenshots and scripts stay in `~/verdikt-scratch/group-chat-layout/`, listed by name in the verification file):
  - (a) 1280 px: Defense left with tails left, Prosecution right with tails right, the right lane lower by the offset, the judges side by side below with no tails;
  - (b) a paced demo hearing at 1280 and 375 px: each card's height and every card's position are the same before and after it goes from "typing" to its first text; no card moves between start and end;
  - (c) Defense, Prosecution, Everyone at 1280 px: the shown cards keep their positions and sizes;
  - (d) 375 px under each of the four filters: one column, the lean kept, `scrollWidth` equals the window's width;
  - (e) reduced motion emulated: no animation runs;
  - (f) a reopened saved hearing replays into the same layout;
  - (g) the judges' cards before and after, at both widths.

  Verify: each result goes in the verification file.

## 5. Docs and records

- [x] 5.1 `docs/architecture.md` §8: the back-link partial on both pages, the chat lanes (CSS on the seat columns; the filter and pin unchanged), the typing span and its view flag, the new tokens. Add rows to the rules table for the new CSS tests. Verify: every file it names exists.
- [x] 5.2 `docs/how-it-works.md`: the hearing page section in plain language (the bubbles, which side, "typing", the way back). `docs/design/hearing-page.md`: the layout lines this change makes stale. Verify: `grep -n "column\|card" docs/how-it-works.md` shows no stale line about the layout.
- [x] 5.3 `docs/roadmap.md`: a UI polish row (#91, this PR for #90). `README.md`: refresh the screenshot if it shows the hearing page, and fix any stale line. (The README's screenshot does show the hearing page, but is not refreshed: this PR keeps screenshots out of the repo. Carried forward in the verification file.) `CLAUDE.md` Layout: `partials/back_link.html`. Verify with `grep -rn "back_link\|#90\|#91" README.md CLAUDE.md docs`.
- [x] 5.4 `docs/bug-report.md`: log any bug found in this PR, each with a "Fix at" step. Verify: every new entry has one.

## 6. Verification

- [x] 6.1 Create `docs/verification/ui-polish.md` with a "Hearing page: group-chat layout (#90, PR #<N>)" section. It holds:
  - the planning (this change, the owner's decisions);
  - the PR and branch rows with "Merge: see PR #<N>";
  - the checks at merge: pytest and Node counts before and after, ruff, CI, `PROMPT_VERSION` unchanged;
  - what changed, file by file;
  - the 1.2 before/after comparison of /hearings and the 4.2 browser checks with their screenshots;
  - **PR #89's live check**, in the text the owner gives at build time.

  Add one line to `docs/verification/step-9-saving.md` pointing to that live check. Verify: every link resolves.

## 7. Open the PR

- [x] 7.1 Open the PR ("Closes #90", referencing #91) with CI green (test, docker, secrets). Verify: `gh pr checks` is all green, gitleaks included. The build stops here. (PR #92: test, docker and secrets passed.)

## 8. The avatar outside the bubble (owner's request after the screenshots)

- [x] 8.1 A clearly visible tail on every advocate bubble (fill and hairline, `--tail-size` larger), pointing at the avatar; the avatar outside the bubble on its lane side, top-aligned with the tail, by CSS only (design D3, "Revised"); a smaller avatar on a phone (`--avatar-size-phone`). Verify: the lane CSS tests read the avatar's side per seat and no moved avatar outside `.chat`, with bad samples; `openspec validate group-chat-layout --strict`.
- [x] 8.2 Redo the browser checks: no jump when "typing" turns into text (1280 and 375 px), no sideways scroll at 375 px under each filter, every shown card keeps its place under the filters; two new screenshots (wide and 375 px). A bug found here is logged and fixed (B150). Verify: the results in `docs/verification/ui-polish.md`.

- [x] 8.3 Fix B151 from the review: the caret shows only once the box has text, so it and "typing" never show together (`view.js`). Verify: the "with the caret" view test expects no caret; a new Node test fails without the fix; the fixture test checks both flags on every event.

## Tests expected to change or be re-checked (survey section H)

- `tests/test_hearing_page.py`:
  - :321-404 (the hook order: should pass unchanged, since the link has no hook);
  - :407-450 (the hiding rule: unchanged);
  - :480-506 (the pin: unchanged unless the offset forces its rule text);
  - :531 (the filter's look: unchanged);
  - the saved-hearing loop (extended for the back link).
- `tests/test_past_hearings.py:402-404, 556`: must stay unchanged and green.
- `tests/test_page_style.py`: `PAIRS` (only if a new background), and the motion and length checks (unchanged).
- `tests/test_page_data.py`: the new word.
- `tests/js/hearing/view.test.js`: `typing`, and any key list.
- `tests/js/hearing/filter.test.js:16-61, 120-133`: unchanged; :90 only if it lists the card view's keys.
- `tests/js/hearing/state.test.js:11`: unchanged (fixed order).
- `tests/js/hearing/reopen.test.js` / `reducer.test.js`: replay of `typing`.
- `tests/data/events/page-data.json`, `start-data.json`: regenerated with the new word only.

## New tests (summary)

- The back link on the hearing page in every state. /hearings unchanged: no committed snapshot; a before/after comparison during the build (1.1, 1.2), recorded in the verification file.
- "typing": a JS view test (shown, hidden, retry, other states, replay) and a template test (markup, hidden, `aria-hidden`, the page word).
- The lane and tail CSS rules, the offset only in the wide query, the lean at every width, no tail on the judges, lean ≥ tail: each read by a test with a bad sample.
- `.text-area` shares one cell, and the box height stays fixed (CSS test), plus the browser check that typing turning into text moves nothing.
- 375 px: no sideways scroll under each filter (browser check, recorded).

## Workflow follow-up

- [x] The independent fresh-session review runs in a separate session; its findings go to docs/bug-report.md. (Done: NOT READY only because of B151, fixed in 8.3; B152 deferred by owner.)
- [x] The owner checks the hearing page in Safari (desktop and phone width, each filter, a reopened hearing, reduced motion). (Done: the owner's check and what it covered are recorded in `docs/verification/ui-polish.md`.)
- [x] Tick the first item of #91's checklist and docs/status.md.
- [x] The owner archives the change (`openspec archive group-chat-layout`) as the last commit.
