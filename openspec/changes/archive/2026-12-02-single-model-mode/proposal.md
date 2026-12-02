# Proposal

## Why

The lecturer requires two modes of hearing: multi-model (each of the seven speakers gets a different model, built in step 3) and single-model (all seven speakers use one model). Only multi-model exists today, so a hearing cannot run with one model for everyone (issue #34). The lineup must offer both before the hearing engine (PR 3, #26) is written on top of it.

## What Changes

- `src/verdikt/config.py`:
  - `HEARING_MODE`: `multi` or `single`, default `multi` (step 13 may change the default).
  - `SINGLE_MODELS`: a short list of model ids chosen by the owner, in order. The first entry is the default model and the list order is the fallback order. Settings refuse an empty list. The defaults are made-up demo ids (`fake/single-model-1`, `fake/single-model-2`), so both modes run offline for free.
- `src/verdikt/lineup.py`:
  - The lineup records its mode next to its seed. The seed is drawn and recorded in both modes (in single mode the engine uses it only for the judges' argument order, PR 3).
  - Single mode: every speaker (all four advocates and all three judges) gets the chosen model, and keeps its judge or representative role tag. The chosen model is the one passed in, or the first entry of `SINGLE_MODELS` when none is passed. It must be an entry of `SINGLE_MODELS`, never a free-text id. The list needs at least 2 different entries when the lineup is drawn, so a spare always exists.
  - Single-mode spares are `SINGLE_MODELS` in list order, skipping the chosen model. A failed speaker alone moves to the next spare; the other speakers stay on the chosen model. Every switch is recorded, as in multi mode.
  - One model per family and "model already in use" apply only in multi mode.
  - "Single-model with substitution" is derived from the record (mode single and at least one substitution), not stored as a third mode.
  - Passing a model in multi mode raises a clear `LineupError`.
  - The catalog check (when on) also filters `SINGLE_MODELS`, before the pick: an explicitly chosen model that is not listed raises a clear `LineupError`, and fewer than 2 listed entries raises an error.
- `src/verdikt/lineup_demo.py`: also shows a single-mode lineup and a single-mode switch.
- `.env.example`: the two new settings, empty, with an example real id only in a comment.
- Docs: `docs/how-it-works.md` (the lineup section), `docs/roadmap.md`, CLAUDE.md (drop "planned, #34"), a dated status note in ADR 0003 (single-model: planned to built), the single-model section of `docs/verification/step-8-hearing-engine.md`, README (how the models are chosen), and the outdated "each speaker uses a different model" line in `openspec/config.yaml`.
- Not in this change: the hearing engine and `hearing.py`, the cap of 2 models per speaker, the repair loop, the judges' argument order (all PR 3, #26); any route, request field or page to choose the mode (step 10, #28); saving hearings (step 9); choosing the default mode (step 13); real model ids in the deployed settings. No prompt text changes, so `PROMPT_VERSION` stays.

## Capabilities

### New Capabilities
- `lineup`: which model speaks for which speaker in one hearing: the two modes and the mode setting, today's multi-model rules, the single-model draw and its list, switching a failed speaker to a spare in single mode, and the catalog check of the single-model list.

### Modified Capabilities
None. `llm` (failure kinds and the stop rule), `prompts`, `outputs`, `answers` and `case` are unchanged: the stop rule and the repair are the same in both modes, and the prompts never name a model.

## Impact

- Code: `src/verdikt/config.py`, `src/verdikt/lineup.py`, `src/verdikt/lineup_demo.py`, `.env.example`.
- Tests: `tests/test_lineup.py`, `tests/test_catalog.py`, `tests/test_lineup_demo.py`.
- Callers: `draw_lineup` and `lineup_from_settings` keep working with their current arguments and give a multi-mode lineup exactly as today, so existing tests and the demo need no change to keep passing.
- Not affected: `llm.py`, `prompts.py`, `outputs.py`, `answers.py`, `case.py`, `main.py`, the home page.
- No new dependencies. No model calls, no cost.
