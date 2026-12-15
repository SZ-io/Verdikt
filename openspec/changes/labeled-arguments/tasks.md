# Tasks

**The check chain.** Before each commit, run this as a plain `&&` chain, with no pipe:

`uv run ruff check . && uv run ruff format --check . && uv run pytest -q && node --test tests/js/`

**One build half.** It ends when the PR is open with CI green. Not part of the build:
- the independent review, which runs in a separate fresh session;
- the owner's Safari check;
- the archive, which is the owner's command after both.

**Rules for every task:**
- Every color and length is a token in `tokens.css`, which holds only `:root` and `.theme-*` blocks.
- Words come only from `labels.py`.
- No `innerHTML`, no `.style` and no `style=`.
- No speaker keys in CSS.
- American spelling, and no "tribunal".
- Event fixtures are made only by `tests/make_event_fixtures.py`, never edited by hand.
- Nothing outside the repo is deleted.
- Nothing is pushed until task 7.2, and nothing is committed on `main`.

## 1. Issue, branch and the plan commit

- [x] 1.1 Create the sub-issue "Advocate arguments in labeled parts" under umbrella #91, in milestone "UI polish", and put its number (#101) in this file. Create the branch `labeled-arguments-101` from an up-to-date `main`; nothing is ever committed on `main`. Verify: `gh issue view 101` shows the milestone and the link to #91, and `git branch --show-current` names the branch.
- [x] 1.2 On that branch, commit the change folder alone (the owner approved the plan with four corrections, folded into the design and these tasks): "openspec: propose labeled-arguments (#101)". Verify: `openspec validate labeled-arguments --strict` says valid, and `git show --stat HEAD` lists only `openspec/changes/labeled-arguments/`.

## 2. The event carries the accepted argument

- [x] 2.1 `hearing/events.py`: add `answer: ARGUMENT_MODEL | None = None` to `ArgumentDone` (design D1), with a one-line comment. `hearing/engine.py`: send `answer=speaker.result.answer if given else None`. Verify: `uv run pytest -q tests/test_hearing.py` stays green.
- [x] 2.2 `tests/data/event_fields.json`: pin `argument_done`'s new paths, exactly as `current_event_fields()` walks them. Verify: `uv run pytest -q tests/test_event_fields.py` passes, and removing one of the new pins makes it fail (checked once by hand).
- [x] 2.3 Tests, in the existing files that own each topic:
  - **The field:**
    - an event with an answer survives a JSON round trip;
    - JSON written without `answer` reads back with `answer is None`;
    - an answer with 2 points, a missing section or an unknown key raises a `ValidationError` in `model_validate_json`.
  - **The engine:**
    - in a finished offline hearing, each advocate's `argument_done` answer equals that speaker's `result.answer` in the record;
    - an advocate that stays unreadable after its repair gets `given: false` and no answer.
  - **The store:** a saved row whose events hold a broken answer is refused as unreadable, like a broken `result`.

  Verify: `uv run pytest -q tests/test_hearing.py tests/test_event_fields.py tests/test_storage.py` passes.
- [x] 2.4 Regenerate the fixtures with `uv run python tests/make_event_fixtures.py`, never by hand. Verify:
  - `git diff --stat tests/data/events/` shows only the event fixtures (every `argument_done` with `given: true` gains `answer`);
  - `uv run pytest -q tests/test_event_fixtures.py` passes;
  - `node --test tests/js/` is still green before any JS change.
- [x] 2.5 `docs/architecture.md` §5: `argument_done` carries the accepted argument, checked again on load like `result`, with the risk of tightening a hard rule (design, Risks). Verify: the event table and the "Events only grow" paragraph mention the field, and no line there says `argument_done` carries only `given`.
- [x] 2.6 Commit: "events: argument_done carries the accepted argument (#101)", after the check chain. Verify: the chain is green.

## 3. The page state and view

- [x] 3.1 `labels.py`: `section_strongest_point_against: str = "Strongest objection"`, with a comment saying it is a page-only word and the prompts keep the pack's heading. Regenerate `page-data.json` with the generator. Verify:
  - `uv run pytest -q tests/test_page_data.py tests/test_event_fixtures.py` passes;
  - `test_headings_equal_the_output_formats` is unchanged and still passes.
- [x] 3.2 `static/js/hearing/handlers.js`:
  - add the pure helper `sectionsFrom(headings, answer)` (design D2);
  - `hearing_finished` uses it for the judges, with no change in behavior;
  - `argument_done` with `given` and an `answer` sets `card.sections` from `headings.argument` and keeps `card.text`.
  
  `static/js/hearing/view.js:cardView`: label each section with `words["section_" + key]` when that word exists (design D3). `state.js` is unchanged. Verify: `node --test tests/js/hearing/` passes, apart from the expected new failures that task 3.3 rewrites.
- [x] 3.3 Node tests (`tests/js/hearing/`):
  - `handlers.test.js`:
    - the first advocate's switch while the others still speak;
    - five parts in the format's order, three points;
    - each part's text equals the answer;
    - the text stays in the state;
    - `hearing_finished` leaves every advocate's view the same;
    - the advocate-failed, stopped and auth-failed fixtures (the fallback and labels that stay);
    - the finished fixture with `answer` stripped from every `argument_done` (plain text and "Show all", as today);
    - the repair fixture's discarded attempt stays plain.
  - `view.test.js`:
    - the label "Strongest objection" from the words;
    - the judges' labels unchanged;
    - `showText` false and `showMore` true for a labeled advocate.
  - `reopen.test.js`: the reopened fixture gives the same advocate views as the live one, with parts.
  - The page word is checked in `view.test.js` and `tests/test_page_data.py` (`wording.test.js` holds only the shared count and money wording, so the word does not belong there).
  
  Verify: `node --test tests/js/` passes, and the replay tests ("all at once equals one by one", repeats and resumes) still pass on the new fixtures.
- [x] 3.4 `docs/design/hearing-page.md`: the `argument_done` row of the event-to-page contract, the fallback, and the page word. Verify: the row names the answer, and no line there says the advocates keep their text at the end.
- [x] 3.5 Commit: "page: a finished advocate's argument in labeled parts (#101)", after the check chain. Verify: the chain is green.

## 4. Template, render and styles

- [x] 4.1 `templates/partials/speaker_card.html`: include `partials/ruling_sections.html` for every card, in its place, and update the partial's comment. `static/js/hearing/render.js`: "Show all" toggles `.is-open` on the sections list when it shows, and otherwise on the text box (design D7). Verify: `uv run pytest -q tests/test_hearing_page.py` passes. Each advocate's card has one hidden `<dl data-field="sections">` before its text area.
- [x] 4.2 `static/tokens.css`:
  - `--box-height: calc(7 * var(--text-md) * var(--leading) + 2 * var(--space-1))`;
  - `--box-height-judge: calc(9 * var(--text-md) * var(--leading) + 2 * var(--space-1))`;
  - `--fade-height: 2.75rem`.
  
  `static/page.css`: the `.chat .sections` rules of design D5, which are the closed box, the side-colored labels, no gap between a label and its text, the 12 px + line + 12 px between parts, the fade and `.is-open`. They sit after the shared `.sections` rules; the judges' rules are unchanged. Verify: `uv run pytest -q tests/test_page_style.py tests/test_hearing_page.py` passes. The "no layout jumps", typing and filter checks stay green.
- [x] 4.3 pytest, each check with a bad sample it must catch:
  - **Box heights:** `--box-height` and `--box-height-judge` are 7 and 9 lines of `--text-md` × `--leading` plus twice `--space-1`.
  - **The closed list:** `.chat .sections` has `height: var(--box-height)`, `overflow: hidden` and the 4 px 0 padding.
  - **The fade:** `.chat .sections::after` is `--fade-height` tall at the bottom, from `transparent` to `var(--color-panel)`, with no pointer events.
  - **Open:** `.chat .sections.is-open` has `height: auto` and no fade.
  - **Lines and gaps:** the advocates' list has no gap between a label and its text; only parts after the first have the line, with `--space-3` above and below it; the judges' `.sections` rules keep their `--space-3` gap and have no line and no `--accent`.
  - **Open height:** an opened labeled list takes its height from the list alone: the hidden text area takes no space (`display: none`), so nothing is added under the list.
  - **Contrast:** `test_page_style.py` reads `--accent` as the two side colors. `STORM_PAIRS` (`color-defense` and `color-prosecution` on `color-panel`) reach 4.5:1 in storm and 3:1 under the front wind's peak.
  - **The template:** every card has the sections list, and the judges' list is still inside the judge's card.
  
  Verify: `uv run pytest -q` passes, and making `--color-prosecution` darker than 4.5:1 on storm's panel fails the contrast test (checked once by hand).
- [x] 4.4 `docs/architecture.md` §8:
  - the advocates' labeled parts;
  - the shared sections list;
  - "Show all" on the shown content;
  - the whole-line boxes;
  - the new rows in the rule table.
  
  `docs/how-it-works.md`: a short plain-language section ("When an advocate finishes, their argument is shown in labeled parts…"). Verify: both mention the fallback for hearings saved before this change.
- [x] 4.5 Commit: "page: labeled box, Show all and whole-line text boxes (#101)", after the check chain. Verify: the chain is green.

## 5. Browser check and screenshots

- [x] 5.1 Run the server in demo mode with a pace on port 8002 (stop only that server at the end). Take screenshots with headless Chrome into `~/verdikt-scratch/labeled-arguments/`, at 1280 px and at 375 px (the iframe method of `docs/verification/step-10-hearing-page.md`):
  - `a-streaming-*.png`: while the text streams, the top line of an advocate's box and a judge's box is whole;
  - `b-one-done-*.png`: one advocate finished with labels while the others still speak;
  - `c-all-done-*.png`: every advocate finished, boxes closed;
  - `d-show-all-*.png`: one Defense and one Prosecution box opened with "Show all";
  - `e-stopped-*.png`: a stopped hearing with at least one finished advocate;
  - `f-judges-*.png`: the judges' cards after the hearing ends.
  
  Verify, by looking at each: labels readable in both side colors with the snow on, a soft fade, no line cut through, no empty space under an opened list.
- [x] 5.2 Measure in Chrome, at 1280 and at 375 px, every card's position and size just before and just after each advocate's switch. Also check that the closed box does not scroll with the wheel or the keyboard, and that "Show less" brings back the closed height and the fade. Verify: 0 px of change for every card; the numbers are written down for task 6.2.
- [x] 5.3 Check a reload during a hearing and a saved hearing reopened from `/hearings` (storage on a SQLite file inside `~/verdikt-scratch/labeled-arguments/`): both show the same labels as live. Verify: screenshots of both match the live shots.

## 6. Docs for the PR

- [x] 6.1 `docs/bug-report.md`: add B161 under "Open":
  - **Problem:** when a hearing fails during the judges (`auth` or `credit`), the judges who already ruled keep their raw text, because `hearing_failed` never builds their sections (`handlers.js`).
  - Found: survey for UI polish item 5. Fix at: step 13.
  
  Log any bug found during the build in the same way. Verify: the B-numbers run on with no gap.
- [x] 6.2 `docs/verification/ui-polish.md`: a new section "Advocate arguments in labeled parts (#101, PR #M)". It gives:
  - the screenshots' paths;
  - the 0 px measurements;
  - the test counts;
  - "Merge: see PR #M".
  
  Also a "PR #100 live check" section: 15 Dec 2026, ~20:25 UTC+2, the owner's report, no screenshots; the snow looks good, the snow button works, and the choice stays when moving between pages. Verify: both sections are there, and the PR #100 check is above the PR #98 one, in the file's order.
- [x] 6.3 `docs/roadmap.md`: item 5 is in review, with its PR. README: refresh the screenshot only if it shows an advocate's text, and say so in the PR either way. Verify: no line in the README, `docs/` or `CLAUDE.md` still says that advocates keep their plain text, or that `argument_done` carries only `given` (`grep -rn` for both).
- [x] 6.4 Commit: "docs: labeled arguments, B161, PR #100 live check (#101)", after the check chain. Verify: the chain is green.

## 7. Pull request

- [ ] 7.1 Run the full check chain once more, with no pipe, and note the pytest and Node test counts. Verify: all green.
- [ ] 7.2 Push the branch and open the PR "Advocate arguments in labeled parts (#101)". Its body says "Closes #101", links #91, lists the decisions, the screenshots and the counts, and ticks the per-PR definition of done that is met so far. Verify: CI's test, docker and secrets checks are green (`gh pr checks`).
- [ ] 7.3 Report to the owner (under 60 lines) and stop.

## Workflow follow-up

- The owner's Safari check (local demo): the switch, "Show all", the fade and the top line while streaming.
- The independent review in a fresh session, using the review prompt in `docs/status.md`. Its findings go into `docs/bug-report.md`.
- Archive with `openspec archive labeled-arguments`, as the last commit, after the review passes. Then the owner merges.
- After the merge: the owner's live check, to be recorded in the next PR's verification section.
