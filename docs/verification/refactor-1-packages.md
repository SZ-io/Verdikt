# Refactor 1: llm, lineup and hearing into packages by job

**What it delivers:** the three modules that mixed unrelated jobs become packages with one file
per job: `llm/` (types, fake, openrouter, catalog), `lineup/` (types, draw, from_settings) and
`hearing/` (records, events, engine). No behavior change: every existing import still works
through each package's `__init__.py`, and every definition moved word for word.

## Planning
- Issue: [#61](https://github.com/SZ-io/Verdikt/issues/61), milestone "Refactor: packages by job".
  Refactor 2 (prompts, answers, demos) is [#62](https://github.com/SZ-io/Verdikt/issues/62), in
  the same milestone.
- OpenSpec change: none (no behavior change).
- Decisions from the survey: `get_client` lives in `llm/__init__.py`; `ModelCatalog` moves from
  lineup to `llm/catalog.py`, next to the catalog fetch, and `verdikt.lineup` re-exports it; the
  HTTP status table (`_kind_for`) moves to `llm/types.py`, because model calls and the catalog
  fetch share it; `runner.py` stays on its own; test file names stay.

## Branch, PR and merge
- Branch `refactor/llm-lineup-hearing`, PR [#63](https://github.com/SZ-io/Verdikt/pull/63).
- Commits, in order: a pure `git mv` of each module to its largest piece; the llm split; the
  lineup split; the hearing split; the tests; the docs.
- Merge: see PR #63.

## Checks
- Tests: 667 before, 681 after. All 667 existing tests pass with the same assertions. The 14 new
  tests: 10 more cases of the existing name check, which now also scans source files in subfolders
  (otherwise the files in the new packages would have dropped out of it), and 4 tests in the
  new `tests/test_packages.py`.
- Test edits, the only ones: the `_FAKE_*` import line in `test_llm_fake.py` now imports from
  `verdikt.llm.fake`; the name check in `test_prompts.py` uses `rglob` with the same assertions;
  the no-shared-catalog check in `test_catalog.py` looks at `verdikt.llm.catalog` and every
  lineup file, with the same assertion; the new `test_packages.py` checks that every public name of
  the old modules still imports from its package, and that `verdikt.lineup.ModelCatalog is
  verdikt.llm.catalog.ModelCatalog`.
- Fingerprints: `test_prompt_text_changes_need_a_new_version` and
  `test_unscripted_fake_client_is_unchanged` pass. No fingerprint line changed in the tests.
- ruff check and ruff format --check pass.
- CI at merge: see PR #63.

## Proof that nothing changed in behavior
- **Demos:** the output of each run was saved on main and again on the branch, then compared.
  `lineup_demo`, `prompts_demo`, `hearing_demo` and `hearing_demo --failures` are byte-identical.
  `fake_demo` differs only in one measured latency (0.3 ms on main, 0.1 ms on the branch). That
  time varies from run to run on main too (0.0 to 0.3 ms). With the milliseconds masked, three
  branch runs are byte-identical to main.
- **Definitions:** a script compared every top-level definition (function, class, constant) of
  the old `llm.py`, `lineup.py` and `hearing.py` with the new package files: 91 identical, 0
  changed, 0 missing, 0 new. Besides imports and module docstrings, the only lines removed are the
  7 section headers (`# --- Fake client ---` and the like). The only lines added are the three
  `__all__` lists of re-exported names and one `log = logging.getLogger(__name__)` in
  `llm/catalog.py`, for `ModelCatalog`'s warning, which it logged through lineup's logger before.
- **Log names:** the loggers are named after their new files (for example `verdikt.llm.openrouter`
  instead of `verdikt.llm`). No test or setting depends on a logger name; the tests that read logs
  match the message text only.
- **Git history:** the first commit is three 100% renames (`llm.py` to `llm/openrouter.py`,
  `lineup.py` to `lineup/draw.py`, `hearing.py` to `hearing/engine.py`). `git log --follow`
  reaches each module's first commit: 21 commits for `llm/openrouter.py` (back to 5ac6a54, the
  first LLM client), 12 for `lineup/draw.py` (back to dc7b3a1, the first seeded lineup), 4 for
  `hearing/engine.py` (back to 9ca1004, the first hearing records). `git blame -C -C` credits
  1,848 of the 1,980 lines in the ten non-`__init__` files to earlier commits. The other 132 are
  new imports, module docstrings and blank lines. For example, `llm/openrouter.py` has 380 of
  387 lines from earlier commits, `llm/fake.py` 208 of 225, `hearing/engine.py` 449 of 479.
- **Packaging:** `uv build --wheel` lists `verdikt/llm/`, `verdikt/lineup/` and
  `verdikt/hearing/` with all their files, and no `llm.py`, `lineup.py` or `hearing.py`.
  Dockerfile, pyproject and CI needed no change.
- **Commits in between:** only the last code commit (the tests) runs green. After the pure
  renames, the packages have no `__init__.py` until their split commit, and `test_llm_fake.py`
  imports the private sentence lists from their old place until the test commit. Bisecting
  inside this PR should start from the test commit.

## Docs
- Updated: CLAUDE.md (layout), README (stack table), SECURITY.md, docs/how-it-works.md (three
  code links and a short "How the code is organized" section), docs/intent.md,
  openspec/config.yaml, the `runner.py` docstrings, docs/roadmap.md and this index.
- Left as written: the ADRs, the bug report's history, older verification files and archived
  OpenSpec changes.

## Review
- Independent fresh-session review: passed, ready to merge, no findings. The reviewer re-checked
  the definitions, the demos, the imports, the tests, the fingerprints, the git history, the
  packaging and the docs, and changed no files.

## Open items carried forward
- Refactor 2 ([#62](https://github.com/SZ-io/Verdikt/issues/62)): prompts, answers and demos,
  after this PR merges.
