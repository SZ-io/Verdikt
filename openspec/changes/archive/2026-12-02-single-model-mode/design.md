# Design

## Context

See proposal.md (Why). Current state:

- `config.py` has `judge_models`, `representative_models` (fake defaults), `require_distinct_families` and `check_catalog`. There is no mode setting and no single-model list.
- `lineup.py`: `draw_lineup(case, judge_pool, representative_pool, *, seed, require_distinct_families)` gives every speaker a different model and keeps at least one spare per pool (`MIN_SPARES`). `Lineup` holds `seed`, `require_distinct_families`, `assignments` (entity key, `Pool`, model), `spares: dict[Pool, tuple[str, ...]]` and `substitutions`. `Lineup.substitute` picks the next spare of the speaker's own pool that is not in the lineup, has not failed for anyone, and keeps families distinct when required.
- `lineup_from_settings(case, settings, *, seed, catalog)` filters both pools through the catalog when `check_catalog` is on (falling back to the pools as they are when the catalog cannot be read), then calls `draw_lineup`.
- No `lineup` spec exists yet; the lineup was built before OpenSpec was adopted. Nothing outside `lineup_demo.py` and the tests calls the lineup yet; the engine (PR 3) will.
- The fake client's text depends on the model id and the messages, so seven speakers on one model still get different simulated answers.

## Goals / Non-Goals

**Goals:**
- One `Lineup` type for both modes, so the engine (PR 3) reads `model_for` and calls `substitute` the same way whichever mode it runs in.
- Existing calls to `draw_lineup` and `lineup_from_settings` behave exactly as today.

**Non-Goals:**
- No limit on how many times a speaker switches: the cap of 2 models per speaker is the engine's (PR 3). The lineup only answers "which model next".
- No change to the multi-mode draw, its spares or its error messages.
- No choosing of the mode or model by a visitor: `lineup_from_settings` takes them as arguments so step 10 (#28) can pass a request's choice.

## Decisions

### D1. `HearingMode` is a `StrEnum` in `config.py`
```python
class HearingMode(StrEnum):
    MULTI = "multi"
    SINGLE = "single"
```
`hearing_mode: HearingMode = HearingMode.MULTI` and `single_models: list[str] = Field(default=[...], min_length=1)` with the defaults `fake/single-model-1` and `fake/single-model-2`. `StrEnum` so the mode is plain text in events and in the stored record (steps 9-10), as `FailureKind` is. Pydantic refuses any other value of `HEARING_MODE` and an empty list at startup.
*Why in config.py:* it is the type of a setting; `lineup.py` already imports from config.
*Alternative:* a plain `Literal["multi", "single"]`. Rejected: the engine and the record need a named type to compare against.

### D2. A separate draw function for single mode
`draw_single_lineup(case, single_models, *, model=None, seed=None) -> Lineup`. `draw_lineup` keeps its signature and sets `mode=MULTI`. `lineup_from_settings(case, settings, *, mode=None, model=None, seed=None, catalog=None)` picks the mode (argument, else `settings.hearing_mode`) and calls one or the other.
`draw_single_lineup` drops repeated ids (keeping order), raises `LineupError` with fewer than 2, picks the passed model or the first entry, raises `LineupError` when the passed model is not in the list, and makes a seed when none is given. It draws nothing at random.
*Why separate:* the two draws share nothing but the result type; one function with a `mode` flag and arguments that only matter in one mode would be harder to read and test.
*Alternative:* one `draw_lineup(..., mode=...)`. Rejected for that reason.

### D3. "A model in multi mode" is refused in `lineup_from_settings`
It is the only place that receives both a mode and a model. `draw_lineup` has no `model` parameter, so the mistake cannot reach it.

### D4. `Lineup` records the mode; single-mode spares sit under both pool keys
`Lineup` gains `mode: HearingMode = HearingMode.MULTI` (a default, so existing constructions stay valid). Assignments keep their `Pool` tag in both modes (decision 6). In single mode `spares` maps both `Pool.JUDGE` and `Pool.REPRESENTATIVE` to the same tuple: `SINGLE_MODELS` in list order without the chosen model.
*Why:* the record keeps one shape in both modes, `lineup_demo` and later the UI print spares the same way, and each speaker's spares are found from its own pool tag, as today.
*Alternative:* a separate `single_spares` field, or `spares` as a plain tuple in single mode. Rejected: two shapes for one field, and every reader has to check the mode first.

### D5. `substitute` branches on the mode
Multi mode: unchanged. Single mode: walk the speaker's spares in order and take the first that is not its current model and has not failed **for this speaker** (its own earlier substitutions); no in-use check and no family check. No usable entry raises `LineupError` naming the speaker. The substitution is recorded with the same `Substitution` type.
*Why failures per speaker:* decision 4, a switch concerns one speaker only. A model that failed for one advocate (often a passing error) stays available to another speaker; the engine's cap of 2 models per speaker bounds the cost.
*Alternative:* skip a model that failed for anyone, as multi mode does. Rejected: with a short list, one speaker's passing error would remove a model from everyone's fallback.

### D6. "Single-model with substitution" is a property
`Lineup.single_model_with_substitution -> bool`: `self.mode is SINGLE and bool(self.substitutions)`. Never a stored field or a third mode value, so it cannot drift from the record (decision 3). The words shown to a reader come later (steps 9-10).

### D7. The catalog filters only the list of the mode in use
In `lineup_from_settings`, the catalog is read only when `check_catalog` is on, and only the lists the chosen mode uses are filtered: the two pools in multi mode, `SINGLE_MODELS` in single mode. A multi-mode hearing therefore never fails because of a retired single-model entry, or the reverse. In single mode the checks run in this order, each with its own message: a passed model not in `SINGLE_MODELS` ("not in SINGLE_MODELS"); a passed model the catalog dropped ("the catalog does not list it"); then `draw_single_lineup` checks the size of the filtered list. Dropped entries are logged, as for the pools. When the catalog cannot be read, the list is used as it is.

### D8. Docs that still describe one mode
CLAUDE.md drops "(planned, #34)". ADR 0003 gets a dated status note under its Status line (single-model: planned, then built in this PR); the Decision section stays as written. `openspec/config.yaml`'s context line "Each of the seven speakers uses a different model" becomes a line about the two modes, so later proposals do not start from the old rule.

## Risks / Trade-offs

- [The lineup hands out a third model to a speaker if asked, since the cap lives in the engine] → The spec and how-it-works say the lineup answers "which model next" only; PR 3's engine owns and tests the cap of 2.
- [A model that failed for one speaker may be tried by another] → Intended (D5); every switch is recorded, so a model failing often shows up in the record.
- [Real single-model ids are not in code, so the live site runs single mode on fake ids until the owner sets `SINGLE_MODELS`] → Same as the pools today; `.env.example` shows the expected form, and real ids go in before the first real run (step 13).
- [A retired default model makes the live site pick the second entry silently] → It is logged, and the record shows the model actually used; an explicitly chosen retired model is an error, never a silent fallback.

## Migration Plan

Settings are additive with defaults that keep today's behavior (`HEARING_MODE` defaults to `multi`), so the deployed site is unchanged after merge. Rollback is a revert of the PR.
