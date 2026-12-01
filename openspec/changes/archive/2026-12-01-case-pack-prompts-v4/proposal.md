# Proposal

## Why

The case pack sets the hearing's sequence and its output formats. Each advocate argues once, separately, from the charge sheet. Then each judge reads the charge sheet and all four arguments, separately, and rules in a fixed format. Prompts v3 still use the earlier flow (openings, exchange rounds, closings, JSON opinions). The format must also be defined in one place before step 7 builds the checker (B10). The hearing engine (step 8) will be built on this flow.

## What Changes

- **BREAKING** Prompt flow: two turns replace opening, reply and closing. Each advocate writes one **argument** with no transcript. Each judge writes one **ruling** after reading every advocate's argument. Exchange rounds, round numbers and `Speech` are removed.
- Advocates argue separately: their prompt carries no transcript, no other argument and no list of the other speakers.
- Judges receive the arguments in blocks written by the code, each with the speaker's name and side. Any order is accepted, and the prompt says the order carries no weight. A missing, duplicate or unknown speaker raises an error. The injection protection carries over. Judges never see advocate profiles. The block builder is a general helper that is not tied to judges, so a later rebuttal round could reuse it. No rebuttal is built.
- **BREAKING** Output formats: advocates and judges answer in **labeled sections**, not JSON.
  - Advocates: Position, Argument (three points), Strongest point against you, Doubt, Closing (120 words or fewer).
  - Judges: Verdict (exactly one of the case's allowed verdicts), Main principle, Reasons (at least two), Strongest objection, Doubt.
- New `src/verdikt/outputs.py`: the one definition of both formats. Each section has a key, a label, the pack's instruction word for word, a word limit and a count. The prompts, `LIMITS` and the fake client all use it. No parser or validation yet (step 7). B10 stays open, with a note that the single definition now exists.
- **BREAKING** `llm.py`: `json_output` is replaced by `output_format`. The real client ignores it and no longer sends `response_format`. The fake client answers in the given format.
- `PROMPT_VERSION` becomes v4.
- Docs: CLAUDE.md (verdicts JUSTIFIED / NOT JUSTIFIED, the pack's hearing flow, `outputs.py` in the layout), the prompts section of `docs/how-it-works.md`, the demos, `docs/bug-report.md` (B10 note, and B28 now fixed at #35).
- Not in this change: storing the pack's Sequence text (the flow lives in code and specs), B28's ordered fidelity tests (#35), any parser, validation or repair retry (step 7), the hearing engine and the seeded argument order (step 8).

## Capabilities

### New Capabilities
- `outputs`: the advocate and judge answer formats. It covers one definition per format, the pack's wording word for word, the limits that drive token ceilings, and the fake client answering in the format.

### Modified Capabilities
- `prompts`: the turns change (one argument per advocate, one ruling per judge), advocates are isolated, judges get the arguments block, both formats are stated in the prompts, and the version becomes v4.

## Impact

- Code: `src/verdikt/prompts.py` (turns, arguments block, formats, `LIMITS`), new `src/verdikt/outputs.py`, `src/verdikt/llm.py` (`output_format`, fake client), `prompts_demo.py`, `fake_demo.py`.
- Not affected: `case.py`, `lineup.py`, `config.py`, `main.py`, the home page.
- Tests: `test_prompts.py` (about 20 tests rewritten, v4 fingerprints), new `test_outputs.py`, `test_llm_fake.py`, `test_llm_openrouter.py` (the `response_format` test), `test_prompts_demo.py`, `test_fake_demo.py`.
- Docs: `CLAUDE.md`, `docs/how-it-works.md`, `docs/bug-report.md`.
- No model calls, no cost, no new dependencies. No hearing has been stored, so nothing needs migrating.
