# Tasks

## 1. Pack limits in the format (`outputs` spec)

- [x] 1.1 Add `pydantic>=2` to `pyproject.toml` dependencies and run `uv lock`; verify `uv sync --locked` succeeds and `git diff uv.lock` touches only the project's own metadata
- [x] 1.2 In `src/verdikt/outputs.py`, add `max_sentences`, `hard_max_words` and `max_count_is_ours` to `Section` with the `__post_init__` checks (design D1); set Position `max_sentences=1`, Closing `hard_max_words=120`, Reasons `max_count_is_ours=True`; update the module docstring
- [x] 1.3 Update `tests/test_outputs.py`: the "pack's limits are marked" and "impossible pack limits are refused" scenarios; verify `uv run pytest tests/test_outputs.py` passes and the advocate total is still 560

## 2. Fake client (`outputs` spec)

- [x] 2.1 In `src/verdikt/llm.py`, make `_fake_answer` respect `max_sentences` and place `[SIMULATED]` where it breaks no limit (design D10)
- [x] 2.2 Update `tests/test_llm_fake.py`: the fake advocate answer has a one-sentence Position; every pool sentence fits the smallest word guide it can be used in; verify `uv run pytest tests/test_llm_fake.py` passes

## 3. Reading answers back (`answers` spec)

- [x] 3.1 Create `src/verdikt/answers.py` with `Problem`, the problem codes, `ParseResult` and the section splitter (design D2, D8), and the list reader (design D3)
- [x] 3.2 Add the word count and the lenient sentence check (design D5, D6), and the verdict clean-up (design D7)
- [x] 3.3 Add `model_for(fmt)` with `create_model`, `ARGUMENT_MODEL`, `RULING_MODEL`, the mapping from Pydantic errors to problems, and `parse(fmt, text)` (design D4)
- [x] 3.4 Add `COUNT_LABEL`, `VerdictCount` and `count_verdicts(results)` (design D9)
- [x] 3.5 Add `tests/test_answers.py` for every `answers` scenario: valid argument and ruling, shape follows a changed format, immutable data, each noise rewrite reads the same, loose verdict, label word without a colon, each structure error, advocate and judge pack limits, warnings only for our limits, each tricky one-sentence case and a clear second sentence, 120 vs 121 words, problem details and stable codes, storage round trip, the count (plain, failed rulings, no merged verdict); verify `uv run pytest tests/test_answers.py` passes
- [x] 3.6 Add the round-trip test: the fake client's answers for 200 model names in both formats read back with data, no errors and no warnings, and the rulings include both verdicts; verify it passes

## 4. Repair request and v5 (`prompts` spec)

- [x] 4.1 In `src/verdikt/prompts.py`, add `repair_messages(messages, bad_reply, result, fmt)` (design D11) and set `PROMPT_VERSION = "v5"`
- [x] 4.2 Update `tests/test_prompts.py`: the five repair scenarios; extend `prompts_fingerprint` with the two sample repair requests and record the v5 fingerprints, keeping v1–v4 (design D12); verify `uv run pytest tests/test_prompts.py` passes

## 5. Demo and docs

- [ ] 5.1 Update `src/verdikt/fake_demo.py` to show, after each simulated answer, whether it read back cleanly, and the verdict count with its label; update `tests/test_fake_demo.py`; verify `uv run python -m verdikt.fake_demo` shows the count line labeled "Count of rulings (not the court's verdict)"
- [ ] 5.2 Update `CLAUDE.md`: the layout lists `answers.py` (parse answers against `outputs.py`, the verdict count) and drops `opinions.py`; the hard rule about merging keeps the count rule and drops the open majority-verdict decision; verify `grep -nE "opinions\.py|Open decision" CLAUDE.md` returns nothing
- [ ] 5.3 Update `docs/how-it-works.md` in plain language: a new section on reading answers back (what is checked, what is forgiven, errors vs warnings, the repair request, the count and why it is not a verdict, a "Try it yourself" with the demo), the fake client paragraph, the prompts' "Not built yet" and version (v5), and glossary entries; verify the section exists and `grep -n "v4" docs/how-it-works.md` shows only history
- [ ] 5.4 Update `docs/roadmap.md` step 7 row ("Output formats and validation", what it delivers); in `docs/bug-report.md`, set B10 to "Fixed in: PR #<n> (awaiting review)"; verify by reading both

## 6. Integration check

- [ ] 6.1 Run `uv run ruff check . && uv run ruff format --check . && uv run pytest` unpiped; all pass
- [ ] 6.2 Run `openspec validate output-validation --strict`; it passes

## Workflow follow-up

- Commit in small commits on `feat/output-validation`, push, and open a PR that closes #25 (label `step`, milestone "Step 7: Structured outputs"). Never commit to main directly.
- After the independent review passes: record it in `docs/bug-report.md` (B10 ticked), then run `openspec archive output-validation` on this branch as the last commit, and push.
- The owner merges. After merge: update the personal `docs/status.md`.
