# Proposal

## Why

Every part of a hearing exists on its own: the case, the prompts, the answer formats and the checker, the model client with its failure kinds, and the lineup in both modes. Nothing yet runs them together, so no hearing can take place (issue #26, step 8 PR 3). The engine is also where the case pack's sequence is enforced (separate arguments, then separate rulings, never merged) and where each failure kind from PR 1 (#52) gets its plan (B45).

## What Changes

- New `src/verdikt/hearing.py`: `run_hearing(client, lineup, *, case, emit) -> HearingResult`.
  - The caller draws the lineup and passes it and the model client in. The engine keeps no state between hearings and never reads settings or a key.
  - The four advocates run in parallel, each from its own messages only. Once all four have a valid argument, the three judges run in parallel, each reading every argument in its own order, set by the hearing's seed and the judge's key, and recorded.
  - One speaker's turn: call, then check the answer. An answer that can't be read gets one repair request on the same model, then it is checked again. If it still fails, or if the call itself fails, the speaker moves to a spare, which starts again from the original messages. At most 2 models per speaker (`MAX_MODELS_PER_SPEAKER`). No spare left counts the same as reaching the cap.
  - `auth` and `credit` failures stop the hearing; every other kind allows a spare.
  - An advocate with no valid argument fails the hearing; the judges never run. A judge with no valid ruling counts as "not given" and the hearing finishes. `auth` or `credit` during the judges fails the hearing: rulings already done stay in the record, and there is no count.
  - When the hearing stops, the speakers still running are cancelled at once, their streams are closed and their attempts are recorded as cancelled with usage unknown. Finished answers are kept.
  - Every model stream is read inside `contextlib.aclosing` (the engine's half of B46). A failed attempt's text is discarded and its cost counted, as unknown when the provider reported none.
  - Progress goes to `emit`, a plain synchronous function the engine calls and never waits on. Live text is sent before it is checked, tagged with the attempt number; readers discard it when that attempt fails.
  - The result and every event are Pydantic models: plan, mode, seed, prompt version, every attempt, the answers (checked and raw), switches, repairs, failures, tokens, cost and latency per attempt, per speaker and in total, and the count (finished hearings only). It is kept in memory; saving is step 9.
- `src/verdikt/prompts.py`: judges see each argument rebuilt from its checked sections, with the standard labels and layout. No section content is dropped or reworded. The raw text stays in the record. The prompt templates do not change, so `PROMPT_VERSION` stays v6 (design D3).
- New `src/verdikt/hearing_demo.py`: `python -m verdikt.hearing_demo` runs a full hearing offline with the fake client, for free, and with `--failures` shows a repair and a switch.
- New ADR `docs/adr/0009-how-a-hearing-handles-failure.md`, including the worst case: at most 4 calls of up to 120 s each per speaker.
- Docs: `docs/how-it-works.md` (the hearing section), `docs/roadmap.md`, the "PR 3: Hearing engine" section of `docs/verification/step-8-hearing-engine.md`, `docs/bug-report.md` (B45 engine part, B46 stream part), the ADR index, and the CLAUDE.md layout (`hearing.py` built, `hearing_demo.py`).
- Not in this change: the runner, background tasks, the limit on hearings running at once, the lifespan and B11 (PR 4, #53); subscribers, Server-Sent Events, routes and the page (step 10); saving hearings (step 9); an overall time limit or cost ceiling for a hearing (`budget.py`, later); rebuttals.

## Capabilities

### New Capabilities
- `hearing`: running one hearing from a drawn lineup. Covers the order and isolation of the speakers, each judge's argument order, the repair and spare loop with its cap, the plan for each failure kind, the stopping rules, failed and cancelled attempts, the hearing record, the progress events, and the offline demo.

### Modified Capabilities
- `prompts`: one added requirement. A judge reads each argument rebuilt from its checked sections, with every section's content unchanged.

`llm`, `lineup`, `answers`, `outputs` and `case` are unchanged. The engine uses them as they are.

## Impact

- Code: new `src/verdikt/hearing.py`, `src/verdikt/hearing_demo.py`; a small helper in `src/verdikt/prompts.py`.
- Tests: new `tests/test_hearing.py`, `tests/test_hearing_demo.py`; additions to `tests/test_prompts.py`. Every failure path uses the scripted `FakeClient`; the prompt fingerprints stay as recorded for v6.
- Not affected: `llm.py`, `lineup.py`, `answers.py`, `outputs.py`, `case.py`, `config.py`, `main.py`, the home page.
- No new dependencies, settings, model calls or cost.
