# Tasks

Before each commit, run this as a plain `&&` chain with no pipe: `uv run ruff check . && uv run ruff format --check . && uv run pytest -q && node --test tests/js/`.

The work is in two halves.
- **Half A:** the descriptions, CLAUDE.md, the pictures and their tests.
- **Half B:** the page, the home card, CSS, labels, tests, screenshots, docs, the verification section and the PR. Half B ends when the PR is open with CI green.

Between the halves is a STOP: report, then wait for the owner.

Not part of the build: the independent review runs in a separate fresh session, and the archive is the owner's command, after the review and the owner's Safari check.

Rules for every task:
- No `.style`, no `style=` and no inline script.
- Words come only from `labels.py`, and names and descriptions only from `case.py`.
- Every new length is a token, and every new text/background pair is declared.
- American spelling, no "tribunal", and no attribution lines.
- Nothing outside the repo is deleted. `~/Downloads/avatars/` is only read.
- Nothing is pushed until task 8.1.

# Half A: descriptions and pictures

## 1. Descriptions

- [x] 1.1 The owner approves the seven description texts in design D2, or edits them. Verify: the approved texts are recorded in the verification section (task 7.1).
- [x] 1.2 CLAUDE.md first: the "copied word for word from the pack" line names the one exception, `description` (visitor text, never sent to a model). Verify with `grep -n "description" CLAUDE.md`.
- [x] 1.3 `case.py`: `description: str` on `Representative` (after `role_line`) and on `JudgeProfile` (after `thinker`), with the seven approved texts. Update the docstrings. Verify: `uv run python -c "from verdikt.case import CASE"` imports.
- [x] 1.4 `test_case.py`:
  - `PUBLIC_FIELDS = {"description"}`, skipped by `canonical_texts`;
  - a test that the skipped fields are exactly the key fields and `description`;
  - every speaker has a non-empty description of at most two sentences;
  - no six-word run is shared with `must_admit`, `blind_spots` or `must_not`, with a bad-sample test that catches a copied phrase.

  Verify: the new tests pass, and `test_text_appears_word_for_word_in_the_pack` fails if the exemption is removed (checked once by hand).
- [x] 1.5 `test_prompts.py`: every advocate, judge and repair message (the existing `all_advocate_messages`, `all_judge_messages` and `sample_repairs`) contains no description. Verify:
  - the new test passes;
  - `test_prompt_text_changes_need_a_new_version` passes **unchanged**;
  - `git diff src/verdikt/prompts` is empty and `PROMPT_VERSION` stays.
- [x] 1.6 Update the case spec scenarios' tests if any test names "nine labeled parts" by a field count. Verify: `uv run pytest -q tests/test_case.py`.

## 2. Pictures

- [x] 2.1 Convert with `sips -s format jpeg -s formatOptions 80 -z 512 512` each `~/Downloads/avatars/*.jpeg` into `~/verdikt-scratch/characters-page/avatars/<key>.jpg`, using the mapping in design D3. Run the segment reader (design D3) and `strings | grep -i -E "c2pa|prompt|jumb|<name parts>"` on each output. If a forbidden segment is left, strip it with the scratch script (design D3) and check again. Verify: the reader lists only allowed segments for all seven; the commands and their results are noted for the verification file.
- [x] 2.2 Copy the seven into `src/verdikt/static/avatars/`. `page/avatars.py`: `AVATAR_SUFFIXES = (".svg", ".png", ".jpg")`, and the docstring now says the pictures are committed. Verify: `ls src/verdikt/static/avatars` shows exactly seven `<key>.jpg`.
- [x] 2.3 Tests in `test_page_data.py`:
  - delete `test_no_avatar_folder_is_committed`;
  - extend the SVG-before-PNG test with a `.jpg` (PNG before JPEG; JPEG used alone);
  - a test that the committed folder holds exactly one `<key>.jpg` per speaker, each a 512×512 JPEG whose segments before start-of-scan are only the allowed ones, with a bad-sample test (a JPEG with an APP1 or APP11 segment fails);
  - a test that the hearing page's data gives every speaker `/static/avatars/<key>.jpg`.

  `test_static_files.py`: add a `.jpg` case to `test_an_avatar_says_no_cache`. Verify: all pass.
- [x] 2.4 Regenerate the fixtures: `uv run python tests/make_event_fixtures.py`. Verify:
  - `git diff tests/data` shows only the seven avatar values in `page-data.json`;
  - `grep -rn "avatar" tests/js` is still empty (no Node test assumes `avatar: null`);
  - `node --test tests/js/` passes.
- [x] 2.5 The page-file checks with real files: `test_every_page_file_is_known_text_or_a_known_binary_type` and the name and id scan pass. Verify with the full chain.

## STOP: report Half A

Stop here and report to the owner before starting Half B:
- what was built, file by file;
- the test counts (pytest and Node) before and after, and the chain's result;
- the metadata check (commands and result), each picture's size in KB;
- confirmation that the prompt fingerprints are unchanged;
- a desktop screenshot of a demo hearing showing the pictures as avatars;
- any new bug, logged in docs/bug-report.md.

Wait for the owner's go-ahead.

# Half B: the page and the home card

## 3. The shared speaker list

- [x] 3.1 `page/speakers.py:build_speakers` (today's `_speakers`, moved), re-exported from `page/__init__.py`. `build_page_data` uses it. Verify:
  - the existing `test_page_data.py` tests pass unchanged;
  - fixtures regenerated with no diff;
  - a new test that each hearing-page speaker has exactly the six current fields;
  - `test_architecture.py` and `test_packages.py` pass (re-exports, layout).

## 4. The Characters page

- [x] 4.1 `labels.py`: `characters_title`, `characters_card_title`, `characters_card_text`, `characters_card_button` (design D5, D6). `page/characters.py:build_characters_data` (design D4). Regenerate the fixtures. Verify:
  - a `test_page_data.py` test of the groups (order, the seat words, two, two and three speakers, the descriptions from the case, a judge's role line);
  - `git diff tests/data` shows only the new words.
- [x] 4.2 `templates/characters.html` and `partials/character_card.html`, and the route `GET /characters` in `main.py`. Verify with a new `tests/test_characters_page.py`, one test per scenario of "A Characters page lists the seven speakers", "The Characters page links back to the case at the top" and "The Characters page follows the page rules":
  - 200, the groups and cards in order;
  - the judge's card;
  - `aria-hidden` picture and `alt=""`;
  - initials with an empty avatars folder;
  - the same back-link string as /hearings, before the `<h1>`;
  - no `<script>`;
  - a failing store is never called.

  The name and id scan covers the new templates automatically.
- [x] 4.3 CSS (design D6): the `page-characters` width, the three-column `.character-grid`, one column in the 760 px query, the square picture, tokens for every new length. Verify:
  - a CSS test with a bad sample: the grid has three columns outside any query and one inside the phone query, and the width uses a token;
  - `test_page_style.py` checks pass (no literal lengths or colors, the declared pairs; add pairs only if a new background appears).

## 5. The Characters card on the home page

- [x] 5.1 Before any edit, save the home page's HTML into `~/verdikt-scratch/characters-page/home-before.html`. Verify: the file exists.
- [x] 5.2 `entry_card.html`: the optional portrait row (design D5). `partials/portrait_row.html`. `index.html`: the Characters card first, with `speakers` from the shared list in `main.py`'s home context. Verify:
  - the Past hearings card's markup, cut from `home-before.html` and from the new page, compares identical; the result is recorded;
  - new tests in `test_start_form.py`, one per scenario of "The home page has a Characters card at the top" and "The Characters card shows a row of portraits": the card before the case header, its link and words, the row's order and its one divider, `aria-hidden`, `alt=""`, initials with an empty folder;
  - `test_the_start_button_is_the_only_solid_button_on_the_home_page` passes unchanged;
  - `test_the_home_page_has_the_past_hearings_card_after_the_form` is updated only to slice from the Past hearings card's title, and says why.
- [x] 5.3 CSS: `.portrait-row` (wraps), `.portrait` (round, token size), `.portrait-divider`, using the side-color tokens and `--color-avatar-ink`. Verify: a CSS test that the row wraps (`flex-wrap: wrap`) and uses tokens, with a bad sample; the style checks pass.

## 6. Browser checks and docs

- [x] 6.1 Headless Chrome, with screenshots and scripts in `~/verdikt-scratch/characters-page/` (the 375 px iframe method):
  - (a) the home page at 1280 and 375 px: the card on top, the row in order with its divider, the row wrapping at 375, no sideways scroll;
  - (b) `/characters` at 1280 px: the width limit, three columns, the judges in one row;
  - (c) `/characters` at 375 px: one column, picture on top, `scrollWidth` equals the window's width;
  - (d) a demo hearing at 1280 and 375 px: the pictures as the bubbles' and the judges' avatars.

  Verify: each result goes in the verification section.
- [x] 6.2 Docs:
  - `docs/how-it-works.md`: the Characters page and the pictures, in plain language;
  - `docs/architecture.md` §8: `page/speakers.py`, `page/characters.py`, the new templates and the route, plus rows for the new tests;
  - CLAUDE.md Layout: the new files;
  - `docs/roadmap.md`: the UI polish row with this PR (#93);
  - `README.md`: the UI polish line, and the pages list if it has one.

  Verify: `grep -rn "characters\|#93" README.md CLAUDE.md docs` shows the new lines, and every file they name exists.
- [x] 6.3 `docs/bug-report.md`: log any bug found in this PR, each with a "Fix at" step. Verify: every new entry has one.

## 7. Verification

- [x] 7.1 `docs/verification/ui-polish.md`: a PR row in the table ("Merge: see PR #<N>") and a new section "Characters page (#93, PR #<N>)". It holds:
  - the planning (this change, the owner's decisions, the approved descriptions);
  - the checks at merge: pytest and Node counts before and after, ruff, CI, `PROMPT_VERSION` unchanged with the fingerprints;
  - what changed, file by file;
  - the metadata check (2.1);
  - the Past hearings card comparison (5.2);
  - the browser checks (6.1), with their screenshots listed by name;
  - **PR #92's live check** (owner's report, 14 Dec 2026, live site, Safari): "← Back to the case" at the top of a hearing, avatars outside the bubbles with tails, the right lane lower, and the phone view (iPhone SE) all OK; "typing" not seen (demo mode, it only flashes; expected); no pictures yet (expected).

  Verify: every link resolves.

## 8. Open the PR

- [x] 8.1 Push the branch and open the PR ("Closes #93", referencing #91) with CI green (test, docker, secrets). Verify: `gh pr checks` is all green. The build stops here.

## Workflow follow-up

- [x] The independent fresh-session review runs in a separate session; its findings go to docs/bug-report.md. (READY TO MERGE, no findings.)
- [x] The owner checks the home page, `/characters` and a hearing locally in Safari (desktop and phone width).
- [x] Tick the second item of #91's checklist and docs/status.md.
- [x] The owner archives the change (`openspec archive characters-page`) as the last commit.
