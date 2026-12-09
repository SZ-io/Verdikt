# Tasks

Before each commit, run this as a plain `&&` chain with no pipe: `uv run ruff check . && uv run ruff format --check . && uv run pytest -q && node --test tests/js/`.

The work is in two halves. **Half 1** builds the words, the hooks, the pure module, its tests and the minimal wiring, so each filter can be seen. **Half 2** covers the look (decision 8), the scroll-follow fix, the docs, the verification and the review. Between them is a STOP: report, then wait for the owner. Commits are made only when the owner asks.

# Half 1: words, hooks, pure module, tests

## 1. Issue, words and page data

- [x] 1.1 With the owner's OK, update #73's body with `gh issue edit 73`:
  - each side keeps its place, and Judges moves the Rulings row up;
  - the count, status line, banners and totals are never hidden;
  - the scroll-follow fix;
  - `js-reveal` without JavaScript;
  - wrapping buttons, 44 px tall, the pressed button filled brass;
  - the new `filter.js`.

  Verify: `gh issue view 73` shows the new wording.
- [x] 1.2 `labels.py`: add a "The speaker filter (#73)" group with `filter_label`, `filter_everyone`, `filter_defense`, `filter_prosecution` and `filter_judges` (design D1). Verify:
  - a new test in `tests/test_page_data.py` checks that every seat in `CASE.seats` has a `filter_<seat>` field, and fails when one is removed (try it);
  - the name and speaker-id checks in `tests/test_prompts.py` pass.
- [x] 1.3 `page/data.py`: add `"filters": ["everyone", *seats, "judges"]` to `build_page_data` (D1). Verify: a test in `tests/test_page_data.py` checks the list against `CASE.seats`, with `everyone` first and `judges` last.
- [x] 1.4 Regenerate `tests/data/events/page-data.json` with `uv run python tests/make_event_fixtures.py`. Verify:
  - `tests/test_event_fixtures.py` passes;
  - `git diff --stat tests/data/events/` lists only `page-data.json`;
  - its diff shows only the new words and `filters`.

## 2. Template hooks

- [x] 2.1 `templates/hearing.html` (D3, D7):
  - between the banners and the Arguments section, a `<div class="filter js-reveal" role="group" aria-label="{{ data.words.filter_label }}">` with one `<button type="button" class="filter-button" data-filter="{{ key }}" aria-pressed="...">` per entry in `data.filters`, text `data.words["filter_" ~ key]`, and only `everyone` pressed;
  - `data-seat="{{ seat }}"` on each `.side` column;
  - `data-part="arguments"` and `data-part="rulings"` on the two sections.

  Verify: `test_no_inline_styles_in_templates` and the name checks pass.
- [x] 2.2 pytest in `tests/test_hearing_page.py`, one per HTML scenario:
  - "Four buttons in order, Everyone pressed": one `role="group"` with the label word, four `type="button"` buttons with the words in `filters` order, and only `everyone` with `aria-pressed="true"`;
  - "Hidden, keeping its space": the group has `js-reveal`, and no section or column is hidden in the HTML;
  - a `data-seat` for each seat in `CASE.seats`, in order, and both `data-part` hooks;
  - the filter sits after the last banner and before the Arguments section.

  Verify: these pass, and each fails when its part is removed from the template (try at least `js-reveal`, one `data-seat` and the pressed flag).

## 3. The pure module

- [x] 3.1 Write `static/js/hearing/filter.js` (D2): `DEFAULT_FILTER`, `filterView(pageData, choice)` and `placeOnShow({following, finishedWhileHidden})` (first `{live, following, finishedWhileHidden}`; `live` dropped by the B129 fix). No browser objects, no seat names. Verify:
  - add `filter.js` to `PURE` in `tests/js/hearing/pure.test.js` and to `HEARING_MODULES` in `tests/test_page_style.py`;
  - both pass;
  - the JS checks (no unsafe calls, no `.style`, no speaker ids) pass on it.
- [x] 3.2 Write `tests/js/hearing/filter.test.js`, using `tests/data/events/page-data.json` and the event fixtures:
  - each of the four choices: the pressed flags (exactly one) and what is hidden ("Defense", "Prosecution", "Judges", "Everyone");
  - "An unknown choice means Everyone" (`"nope"`, `undefined`, `""`);
  - "Never hidden": `filterView` has no key for the status line, banners, count or totals;
  - "The filter leaves the state alone": a fixture applied in full, then all four views worked out, gives a state deeply equal to a copy taken before;
  - "Hidden cards keep updating": the finished fixture applied half, then `filterView` with Judges, then the rest, gives card views equal to the plain full apply;
  - "A hidden speaker's finish is announced" and "A click is not announced": the announcements are the same with and without the filter calls;
  - `placeOnShow`: live and following gives `"end"`, live and not following gives `"keep"`, finished while hidden gives `"start"`, and done before hiding gives `"keep"`.

  Verify: all pass, and each fails when its rule is broken in `filter.js` (try: no fallback for an unknown choice, Judges hiding the rulings, `placeOnShow` always `"keep"`; then revert). List the results in the Half 1 report.

## 4. Minimal wiring (so each filter can be seen)

- [x] 4.1 `render.js`: `setupPage` finds the buttons, the `data-seat` columns and the `data-part` sections; `renderFilter(page, view)` sets `aria-pressed` and toggles `is-filtered-out` on columns and sections only (D3). `main.js`: `let choice = DEFAULT_FILTER`, remove `js-reveal`, one delegated `click` on the group, and `renderFilter` at load (D6). `page.css`: `.is-filtered-out { display: none; }` only; the rest of the look is Half 2. Verify:
  - the JS checks pass on both files;
  - `grep -n "card.element.classList\|is-filtered-out" src/verdikt/static/js/hearing/render.js` shows the class used only on columns and sections.
- [x] 4.2 Screenshots with the written method (`docs/verification/step-10-hearing-page.md`: headless Chrome at 1280 px; phone at 375 px through the iframe and the `sips` crop) of a finished demo hearing, under each of the four filters at both widths (eight files), saved in `~/verdikt-scratch/speaker-filter/shots/` for the Half 1 report (they show the unstyled buttons; the final ones, taken after Half 2's look, go into `docs/verification/screenshots/` with task 8.1). A filter is chosen in the shot by a scratch page outside the repo that clicks the button in the iframe. Verify: `sips -g pixelWidth` gives 1280 or 375, and each shot shows the parts the spec says.
- [x] 4.3 docs/bug-report.md: log any bug found in Half 1, with "Fix at". Verify: each entry has Found, Fix at, Problem and Fix lines.

## STOP: report Half 1

Report to the owner before starting Half 2:
- what was built, file by file;
- the test counts (pytest and Node) and the result of the pre-commit chain;
- the mutation checks from 1.2, 2.2 and 3.2, and their results;
- the eight screenshots;
- any deviation from design.md, and any new bug entries.

Then wait for approval.

# Half 2: look, scroll-follow, docs, verification, review

## 5. The look (decision 8)

- [x] 5.1 `tokens.css`: `--tap-min: 2.75rem`. `page.css` (D4, D7):
  - `.filter` (wrapping flex row);
  - `.filter-button`, with `min-height: var(--tap-min)` and a pill radius;
  - `[aria-pressed="true"]` filled brass with `color-avatar-ink`;
  - `.sides > .side:nth-child(2) { grid-column: 2; }` only inside `@media (min-width: 761px)`, so a phone never gets a second column.

  Verify:
  - `tests/test_page_style.py` passes (no literal lengths or colors, pairs declared);
  - new pytests: the pressed rule sets `background` to `--color-brass` and `color` to `--color-avatar-ink` (a declared pair); `.is-filtered-out` is `display: none`; the `nth-child(2)` pin is inside the `min-width: 761px` media query and nowhere else (it fails on a sample with the pin moved out of the query). Each fails on a bad sample.
- [x] 5.2 Layout in headless Chrome, on a finished demo hearing, by reading `getBoundingClientRect()`:
  - at 1280 px, every Defense card's box under Defense equals its box under Everyone, and the same for Prosecution, and nothing shows in the other column ("Defense stays on the left", "Prosecution stays on the right");
  - under Judges, the Rulings section's top is right under the filter, with three cards in one row of the same widths as under Everyone ("Judges move up, side by side");
  - at 375 px (iframe), one column under each filter, no empty gap, `scrollWidth == clientWidth`, all four buttons visible and each at least 44 px tall ("One column on a phone", "Phone width").

  Verify: the numbers are noted in the verification file.

## 6. Scroll-follow

- [x] 6.1 `render.js` (D5):
  - keep `following`, `savedScroll` and `finishedWhileHidden` per card;
  - skip reading and setting the scroll while a box has no layout;
  - save the scroll on hide;
  - on show, act on `placeOnShow`.

  Verify:
  - the Node tests from 3.2 pass;
  - in headless Chrome with a paced demo hearing (`DEMO_PACE_S=0.1`), hide a speaking advocate under Judges for a few seconds, then choose Everyone: the box is at its end (`scrollHeight - scrollTop - clientHeight <= 4`) and keeps following;
  - a speaker that finished while hidden shows `scrollTop == 0`;
  - a box scrolled up before hiding keeps its `scrollTop`.

  Note the three results in the verification file.
- [x] 6.2 Keyboard in Chrome: Tab reaches each button, Enter and Space choose it, the focus stays on the button with the brass ring, and a screenshot shows the ring. With JavaScript off, the filter is invisible and its space is kept (the Arguments section's top is the same with and without JS). Verify: noted in the verification file.

## 7. Docs

- [x] 7.1 Update:
  - `docs/how-it-works.md`: the "speaker filter (#73)" lines at about 989, 1084 and 1138, plus a plain-language paragraph on the filter;
  - `docs/roadmap.md` row 10: done, with the PR link;
  - `README.md:119`: step 10 done;
  - `docs/architecture.md` §7 (built) and §8 (a "Speaker filter" bullet: `filter.js`, classes on columns and sections only, scroll-follow; plus a rule-table row if a new check is added);
  - `docs/design/hearing-page.md`: the two changes from the mockup (wrapping, filled pressed button) and decision 8;
  - `docs/status.md`.

  Verify: `grep -rn "speaker filter (#73)\|to come\|next)" README.md docs/*.md` finds nothing stale about this work.
- [x] 7.2 docs/bug-report.md: log any bug found in Half 2, with "Fix at". Verify: each new entry has Fix at.

## 8. Verification

- [x] 8.1 In `docs/verification/step-10-hearing-page.md`:
  - the Planning row for #73 (PR link, `speaker-filter`) and the Branches row (`feat/speaker-filter`, "Merge: see PR #N");
  - the summary paragraph: step 10 finished;
  - a "Speaker filter (#73, PR #N)" section: the tests per requirement, the counts (pytest and Node), the mutation checks, the screenshots, and the layout, scroll-follow and keyboard notes;
  - a "Live checks" section:
    - **PR #78's live check, 9 Dec, about 18:30:** `curl -X POST /hearings` on the live site returned an id, and the page showed the finished hearing. In normal Safari, Start then Back reset the form, and Start worked again.
    - **The cache incident (B125) and its fix in PR #80:** a pointer to the "Stale static files" section.
    - **PR #80's live check:** every static file came back 304; `page.css` had `Cache-Control: no-cache` and `cf-cache-status: DYNAMIC`.
    - **After this PR's own deploy:** normal Safari shows the new look without a Private window or emptying caches. A placeholder, filled in after the deploy and recorded in the next PR.
  - "Open items carried forward" updated (PR #78's and PR #80's live checks done; this PR's live check open);
  - the index row in `docs/verification/README.md`.

  Verify: every screenshot link resolves (an `ls` of each path).

## 9. Review

- [x] 9.1 Open the PR ("Closes #73") with CI green (test with Node, docker, secrets). Verify: `gh pr checks` is all green.
- [x] 9.2 Fresh-session review: an independent review in a new session, with the review prompt in docs/status.md. Log the findings in docs/bug-report.md, fix them, and have a re-check confirm each fix. Verify: the reviewer's verdict is READY TO MERGE, and each confirmed bug is ticked with "Fixed: PR #N".

## Workflow follow-up

- Archive the OpenSpec change (`openspec archive speaker-filter`) as the last commit, so the `page` delta goes into `openspec/specs/page/spec.md`.
- After merge: tick #73 in #28 and in docs/status.md, and close milestone "Step 10: Hearing page".
