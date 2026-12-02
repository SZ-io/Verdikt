# Tasks

## 1. Settings

- [x] 1.1 In `src/verdikt/config.py`, add `HearingMode` (a `StrEnum`: `multi`, `single`), `hearing_mode` (default `multi`) and `single_models` (default `fake/single-model-1`, `fake/single-model-2`, refused when empty) (design D1); add both to `.env.example`, empty, with a comment giving the JSON-list form and one example real id; verify with tests in `tests/test_lineup.py` for "Multi by default" (the setting part), an invalid `HEARING_MODE` refused, "Empty list refused by settings" and the demo defaults being at least two `fake/` ids, and that `uv run pytest tests/test_lineup.py tests/test_offline_settings.py` passes

## 2. Multi mode recorded, unchanged

- [x] 2.1 Before changing `lineup.py`, check that the existing tests in `tests/test_lineup.py` and `tests/test_catalog.py` cover every scenario of "Multi-model mode gives every speaker a different model" (seven different models from their own pools with a spare each, same seed same lineup, a spare from the same pool recorded with old model, new model and reason); add any that is missing and verify they pass on the current code
- [x] 2.2 Add `mode` (default `multi`) to `Lineup`, set by `draw_lineup` (design D4); verify a multi-mode lineup records mode `multi` and its seed, and that every existing lineup and catalog test passes unchanged

## 3. Single-mode draw

- [x] 3.1 Add `draw_single_lineup(case, single_models, *, model=None, seed=None)` (design D2): repeated ids dropped, fewer than 2 raises `LineupError` saying how many it has and needs, the passed model or else the first entry for all seven speakers with their role tags, a passed model not in the list raises `LineupError` naming it, a seed made when none is given, spares under both pool keys (design D4); verify with tests for "No model given", "A model given", "A model not in the list", "One different model is not enough", "A seed in single mode" and "Distinct families on, single mode" (the draw part)
- [x] 3.2 Extend `lineup_from_settings` with `mode` and `model` (design D2, D3): the mode from the argument or else `settings.hearing_mode`; a model in multi mode raises `LineupError` saying a model can only be chosen in single mode; verify with tests for "Multi by default", "The setting chooses single", "A model in multi mode" and "The list is not needed in multi mode"

## 4. Single-mode switch

- [x] 4.1 Branch `Lineup.substitute` on the mode (design D5): in single mode, the first spare in list order that is not the speaker's current model and has not failed for that speaker, with no in-use or family check; other speakers untouched; the switch recorded; none left raises `LineupError` naming the speaker; verify with tests for "Next in the list, for one speaker only", "The chosen model is skipped", "Two speakers fail on the chosen model", "No model left" and the switch part of "Distinct families on, single mode", and that the multi-mode substitution tests still pass
- [x] 4.2 Add the `single_model_with_substitution` property (design D6); verify with tests for "Before and after a switch" and "Multi mode never says so"

## 5. Catalog

- [x] 5.1 In `lineup_from_settings`, filter only the lists of the mode in use through the catalog (design D7), with the checks in order: not in `SINGLE_MODELS`, not listed by the catalog, too few left; log dropped entries; verify with tests in `tests/test_catalog.py` for "The default entry has been retired", "A chosen model that has been retired", "Too few listed models" and "Catalog unavailable", plus a multi-mode draw that succeeds while every `SINGLE_MODELS` entry is unlisted

## 6. Demo

- [x] 6.1 Extend `src/verdikt/lineup_demo.py` to print a single-mode lineup (mode, seed, model per speaker, spares) and one single-mode switch, and whether it is "single-model with substitution"; update `tests/test_lineup_demo.py` to check that output; verify `uv run python -m verdikt.lineup_demo` runs offline and the test passes

## 7. Docs

- [x] 7.1 Update the lineup section of `docs/how-it-works.md` in plain language: the two modes and `HEARING_MODE`, `SINGLE_MODELS` and its order, the switch for one speaker only, "single-model with substitution", which rules apply only to multi mode, the catalog check of the list, and that the cap of 2 models per speaker comes with the engine; move single-model mode out of "Not built yet"; verify by reading the section
- [x] 7.2 Update CLAUDE.md (drop "planned, #34" in both places), ADR 0003 (a dated status note: single-model planned, then built in this PR; Decision section untouched), the README's part on how the models are chosen, and the context line in `openspec/config.yaml` (design D8); verify with `grep -rn "planned, #34" CLAUDE.md docs/adr README.md` returning only the original Decision line of ADR 0003, which stays as written
- [ ] 7.3 Update `docs/roadmap.md` (step 8 row: single-model mode in this PR) and log any bug found in `docs/bug-report.md`; add the "PR 2: Single-model mode" section to `docs/verification/step-8-hearing-engine.md` (issue #34, OpenSpec change `single-model-mode`, branch `feat/single-model-mode`, "Merge: see PR #<n>", test count, review pending) and the PR to its index row; verify both link the PR

## 8. Integration check

- [ ] 8.1 Run `uv run ruff check . && uv run ruff format --check . && uv run pytest` unpiped, and `openspec validate single-model-mode --strict`; all pass, offline, with no prompt text change (the prompt fingerprint test passes with `PROMPT_VERSION` unchanged)

## Workflow follow-up

- Independent fresh-session review of the PR; fix what it finds and record it in the verification file.
- Archive the change: the user runs /openspec-archive-change as the last commit, after the review passes.
