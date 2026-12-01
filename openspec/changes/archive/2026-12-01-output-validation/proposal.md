# Proposal

## Why

The prompts (v4) ask every advocate and judge to answer in the case pack's labeled sections, but nothing reads the answers back yet. The hearing engine (step 8) needs each answer as checked data: an argument with its five sections, a ruling with a verdict that is exactly one allowed value. It also needs the reasons an answer was rejected, so the model can be asked once to fix it. B10 asks that the checker follow the same single definition as the prompts and the fake client, and today the fake client itself would fail the pack's one-sentence Position rule.

## What Changes

- New `src/verdikt/answers.py`:
  - `parse(fmt, text)` reads an answer into a frozen Pydantic model built from the sections in `outputs.py` (`create_model`), so each format is still defined once (fixes B10).
  - It tolerates common formatting noise (bold labels, `#` headings, any label case, section numbers, list styles, blank lines, text before the first label).
  - It fails on the pack's hard rules: missing, duplicate, out-of-order or empty sections; a Position of more than one sentence; an Argument without exactly three points; fewer than two Reasons; a Closing over 120 words; a Verdict that is not exactly one allowed value. A verdict in any case, in bold or with a trailing period is accepted and stored in capitals.
  - Our own limits (per-section word guides, at most four Reasons) and formatting noise only produce warnings.
  - The result carries the checked answer or a list of problems (section, code, plain message), plus warnings, so the hearing can record them and show them to the model.
  - `count_verdicts(results)`: one number per allowed verdict plus "not given", labeled "Count of rulings (not the court's verdict)", with no winner, majority or verdict field.
- `src/verdikt/outputs.py`: `Section` gains `max_sentences`, `hard_max_words` and `max_count_is_ours`, so the definition says which limits are the pack's (errors) and which are ours (warnings).
- `src/verdikt/llm.py`: the fake client keeps a one-sentence Position and every pack limit, so its answers parse with no errors and no warnings.
- `src/verdikt/prompts.py`: `repair_messages(messages, bad_reply, problems, fmt)` builds the repair request: the original turn, the broken reply, the list of problems and the answer format again. `PROMPT_VERSION` becomes v5 and a sample repair prompt joins the fingerprints.
- `pyproject.toml`: `pydantic>=2` as an explicit dependency (it is imported directly; today it only arrives through pydantic-settings).
- `fake_demo.py` shows whether each simulated answer parsed, and the verdict count.
- Docs: `CLAUDE.md` (layout: `answers.py` replaces the planned `opinions.py`; the open majority-verdict decision is removed, since the pack says verdicts are never merged), `docs/how-it-works.md` (a section on reading answers back), `docs/roadmap.md`, `docs/bug-report.md` (B10).
- Not in this change: running the repair retry (call, parse, one repair, parse) and deciding whether a still-broken answer moves to a spare model. Both belong to the hearing engine, step 8 (#26). No storage (step 9) and no page (step 10).

## Capabilities

### New Capabilities
- `answers`: reading an advocate's or a judge's answer back into checked data: the models built from the one format definition, the tolerated noise, the pack's rules as errors and our limits as warnings, the problems a failed parse reports, and the verdict count.

### Modified Capabilities
- `outputs`: each section records which of its limits are the pack's (one sentence, a hard word limit, a hard count) and which are ours; the fake client's answers satisfy every limit and parse cleanly.
- `prompts`: a repair request for a broken answer, and the prompt version becomes v5.

## Impact

- Code: new `src/verdikt/answers.py`; `src/verdikt/outputs.py` (`Section` fields), `src/verdikt/llm.py` (fake client), `src/verdikt/prompts.py` (`repair_messages`, v5), `src/verdikt/fake_demo.py`.
- Not affected: `case.py`, `lineup.py`, `config.py`, `main.py`, the home page, the real OpenRouter client.
- Tests: new `tests/test_answers.py`; `tests/test_outputs.py`, `tests/test_llm_fake.py`, `tests/test_prompts.py` (repair prompt, v5 fingerprints), `tests/test_fake_demo.py`.
- Dependencies: `pydantic>=2` declared explicitly (already installed, so `uv.lock` changes only in its metadata).
- Docs: `CLAUDE.md`, `docs/how-it-works.md`, `docs/roadmap.md`, `docs/bug-report.md`.
- No model calls, no cost. No hearing has been stored, so nothing needs migrating.
