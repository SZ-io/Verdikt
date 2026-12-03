# Refactor 2: prompts, answers and demos into packages by job

**What it delivers:** the second and last refactor. `prompts.py` becomes `prompts/` (turns,
shared, advocate, arguments, judge, repair), `answers.py` becomes `answers/` (text, results,
parser, count), and the four demo scripts move into `demos/`, run as
`python -m verdikt.demos.<name>`. No behavior change: every existing import of prompts and
answers still works through each package's `__init__.py`, and every definition moved word for
word, prompt text included.

## Planning
- Issue: [#62](https://github.com/SZ-io/Verdikt/issues/62), milestone "Refactor: packages by job".
  Refactor 1 was [#61](https://github.com/SZ-io/Verdikt/issues/61), PR
  [#63](https://github.com/SZ-io/Verdikt/pull/63).
- OpenSpec change: none (no behavior change).
- Decisions from the survey: `PROMPT_VERSION` stays in `prompts/__init__.py`, the file that keeps
  `prompts.py`'s history; the advocates' arguments block is its own file (`arguments.py`);
  `outputs.py` stays a single file; the demos get new commands everywhere, with no leftover
  files; two spec lines that named files are reworded directly (wording only, as in PR #54); test
  file names stay.

## Branch, PR and merge
- Branch `refactor/prompts-answers-demos`, PR [#64](https://github.com/SZ-io/Verdikt/pull/64).
- Commits, in order: pure `git mv` of every moved file; the answers split; the prompts split; the
  demos package; the tests; the docs; then, before review, `answers/parse.py` renamed to
  `answers/parser.py`.
- Merge: see PR #64.

## Checks
- Tests: 681 before, 694 after. All 681 existing tests pass with the same assertions. The 13 new
  tests: 11 more cases of the name check (it already scans subfolders), and 2 more cases in
  `tests/test_packages.py`.
- Test edits, the only ones: the four demo tests import their demo from `verdikt.demos`
  (`from verdikt.demos import fake as fake_demo` and so on); the failure message of the prompt
  version test names `src/verdikt/prompts/__init__.py` (same assertion); `test_packages.py`
  lists the 22 public names of the old `prompts.py` and the 17 of the old `answers.py`.
- Fingerprints: `test_prompt_text_changes_need_a_new_version` and
  `test_unscripted_fake_client_is_unchanged` pass. No recorded fingerprint changed; the only
  test line that mentions them is the failure message path above. `PROMPT_VERSION` is still "v6".
- ruff check and ruff format --check pass.
- CI at merge: see PR #64.

## Proof that nothing changed in behavior
- **Demos:** each run was saved on main with the old commands and on the branch with the new
  ones. `verdikt.demos.lineup`, `verdikt.demos.prompts`, `verdikt.demos.hearing` and
  `verdikt.demos.hearing --failures` are byte-identical to the old commands. `verdikt.demos.fake`
  differs only in one measured latency (0.3 ms on main, 0.1 ms on the branch), as in Refactor 1;
  with the milliseconds masked it is byte-identical.
- **Definitions:** a script compared every top-level definition (function, class, constant, the
  demos' `if __name__ == "__main__"` blocks) of the old files with the new ones: prompts 30,
  answers 32, demos 23 (fake 5, lineup 4, prompts 5, hearing 9). That is 85 identical, 0 changed,
  0 missing, 0 new. Besides imports and module docstrings, the only lines removed are 11 section
  headers (`# --- Judges ---` and the like). The only lines added are the `__all__` lists of
  prompts and answers. The demos' code did not change; only the commands in their docstrings did.
- **Prompt text:** moved exactly as it was, British spellings included (B71 fixes them in the
  next PR that changes prompt text).
- **Git history:** the first commit is six 100% renames (`prompts.py` to `prompts/__init__.py`,
  `answers.py` to `answers/parse.py`, renamed to `answers/parser.py` before review, and each
  demo into `demos/`). `git log --follow` reaches
  each file's first commit:
  - 20 commits for `prompts/__init__.py`, back to 8adf2ae; every `PROMPT_VERSION` from v1 to v6
    shows in its history.
  - 11 for `answers/parser.py` (through the rename from `answers/parse.py`), back to 9555d36.
  - 6 for `demos/fake.py`, 5 for `demos/lineup.py`, 5 for `demos/prompts.py` and 3 for
    `demos/hearing.py`, each back to the commit that added the demo.

  `git blame -C -C` credits 909 of the 983 lines in the ten non-`__init__` files of prompts and
  answers to earlier commits. For example, `answers/parser.py` has 277 of 284 lines from earlier
  commits and `prompts/turns.py` 61 of 62. The other lines are new imports, module docstrings and
  blank lines.
- **Packaging:** `uv build --wheel` lists `verdikt/prompts/`, `verdikt/answers/` and
  `verdikt/demos/` with all their files, and none of the six old single files. Dockerfile,
  pyproject and CI needed no change.
- **Commits in between:** at the rename commit the app does not import, because `answers/` has no
  `__init__.py` yet. From the answers split on, the app imports, but the four demo tests fail
  until the test commit, which is the first fully green one. Bisecting inside this PR should
  start from the test commit.
- **The file name `parser.py`:** the reading code was first moved to `answers/parse.py`. That
  file shared its name with the function `parse`, which the package re-exports, so
  `verdikt.answers.parse` was the function and the file was hidden behind it (a later
  `mock.patch("verdikt.answers.parse....")` would have broken). Before review the file was
  renamed to `answers/parser.py` with `git mv`, so its history follows. `from verdikt.answers
  import parse` works exactly as before.

## Docs
- Updated: CLAUDE.md (layout), README (demo commands, where `PROMPT_VERSION` lives),
  docs/how-it-works.md (the prompts and answers code links, every demo command, and the "How the
  code is organized" section), docs/intent.md, docs/roadmap.md (demo commands and the refactor
  row), the prompts and outputs specs (which named `prompts.py` and `answers.py`), comments in
  `outputs.py`, `llm/types.py` and `llm/fake.py`, and this index.
- Left as written: the ADRs, the bug report's history, older verification files and archived
  OpenSpec changes.

## Review
- Independent fresh-session review: ready to merge, with two minor docs findings and no change in
  behavior. B84: this file counted nine files for the blame result where there are ten (six in
  prompts, four in answers); the line counts were right. B85: the open bug B71 still pointed at
  `src/verdikt/prompts.py`; it now names `prompts/advocate.py`, `prompts/judge.py` and
  `prompts/arguments.py`. Both were fixed in this PR.
- Re-check: confirmed B84 and B85, with nothing new. Ready to merge.

## Open items carried forward
- None from this refactor. B71 (British spellings in the prompt text) still waits for the next
  PR that changes prompt text.
