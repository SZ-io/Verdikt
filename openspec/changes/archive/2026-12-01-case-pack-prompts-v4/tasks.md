# Tasks

## 1. Answer formats (`outputs` spec)

- [x] 1.1 Create `src/verdikt/outputs.py` with `Section`, `OutputFormat`, `ADVOCATE_FORMAT` and `JUDGE_FORMAT` per design D1 (pack wording, limits, counts, verdict choices from `CASE.charge_sheet.allowed_verdicts`); verify `uv run python -c "from verdikt.outputs import ADVOCATE_FORMAT, JUDGE_FORMAT; print(ADVOCATE_FORMAT.max_words, JUDGE_FORMAT.max_words)"` prints `560 662`
- [x] 1.2 Add `tests/test_outputs.py`: section labels and order for both formats, Argument count 3, Reasons 2–4, Closing limit 120, verdict choices equal the allowed verdicts, `"{label}: {instruction}"` verbatim in `docs/case-pack.md`, `max_words` totals and that changing a section limit changes the total; verify `uv run pytest tests/test_outputs.py` passes and the name check in `tests/test_prompts.py` still passes for `outputs.py`

## 2. Model client (`outputs` spec: fake client)

- [x] 2.1 In `src/verdikt/llm.py`, replace `json_output` with `output_format: OutputFormat | None` in `LLMClient.stream`, `FakeClient.stream` and `OpenRouterClient.stream`; remove `response_format` from `_request_body` (design D7)
- [x] 2.2 Make the fake client answer in the given format (labels on their own lines in order, numbered items within the counts, a seeded allowed verdict, generic sentences within the word limits, simulated marker, no model id), and keep the plain speech when no format is given (design D7)
- [x] 2.3 Update `tests/test_llm_fake.py` (the JSON test becomes advocate- and judge-format tests per the spec scenarios; the disagreement and take-no-side tests stay; drop or adapt the quoting tests) and `tests/test_llm_openrouter.py` (no `response_format` even with a format given); verify `uv run pytest tests/test_llm_fake.py tests/test_llm_openrouter.py` passes

## 3. Prompts v4 (`prompts` spec)

- [x] 3.1 In `src/verdikt/prompts.py`, replace `Turn`, `TASKS`, `_turn_label`, `Speech` and the transcript block with `Turn.ARGUMENT` / `Turn.RULING`, `Argument`, the general `arguments_block` and `ARGUMENTS_WARNING` (design D5); derive `LIMITS` from `outputs.py` and drop `min_words` / `length_text` from `TurnLimits` (design D3)
- [x] 3.2 Add `format_instructions` (design D2) and build `advocate_messages(rep, case)` per design D4 (no transcript, no "The other speakers are", the new HOW TO SPEAK lines, the advocate format)
- [x] 3.3 Rebuild `judge_messages(judge, arguments, case)` per design D5 and D6 (roster check raising `ValueError`, the order note, the judge format, no JSON)
- [x] 3.4 Set `PROMPT_VERSION = "v4"`
- [x] 3.5 Update `tests/test_prompts.py` per the `prompts` spec scenarios: argument and ruling turns build, no earlier turns, advocate isolation (no blocks, no other-speakers line, builder parameters), judge blocks (own block with name and side, order note, two orders differ only in block order, missing/duplicate/unknown speaker errors, injection and forged tags stay inside, no advocate profiles), both formats in the prompts, no JSON, limits derived from `outputs.py`, fake arguments fed into judge prompts show no model id, smaller rosters, v4 fingerprints (design D8); verify `uv run pytest tests/test_prompts.py` passes

## 4. Demos and docs

- [x] 4.1 Update `prompts_demo.py` and `fake_demo.py` per design D8, and their tests; verify `uv run python -m verdikt.prompts_demo`, `uv run python -m verdikt.prompts_demo jon_snow` and `uv run python -m verdikt.fake_demo` run, and `uv run pytest tests/test_prompts_demo.py tests/test_fake_demo.py` passes
- [x] 4.2 Update `CLAUDE.md`: verdicts are JUSTIFIED / NOT JUSTIFIED in the pack's ruling format (hard rules), the hearing flow is the pack's (remove "planned" and "until #23"), the memory rule (advocates get no transcript; judges get the arguments), and `outputs.py` in the layout; verify `grep -nE "not_justified|until #23|exchange replies" CLAUDE.md` returns nothing
- [x] 4.3 Update `docs/how-it-works.md` in plain language: the LLM client section (the fake client answers in sections, no JSON mode), the prompts section (two turns, separate advocates, the arguments block and its protection, both formats, the limits table, v4, demos, "not built yet"), and the glossary (JSON entry only if still used, add "answer format"); verify `grep -niE "json|exchange round|opening statement" docs/how-it-works.md` shows only lines about reading OpenRouter's replies
- [x] 4.4 In `docs/bug-report.md`, add to B10 "Single definition created in #23 (`src/verdikt/outputs.py`); the checker follows in step 7" (stays open), and set B28's "Fix at" to issue #35; verify by reading both entries

## 5. Integration check

- [x] 5.1 Run `uv run ruff check . && uv run ruff format --check . && uv run pytest` unpiped; all pass
- [x] 5.2 Run `openspec validate case-pack-prompts-v4 --strict`; it passes

## Workflow follow-up

- Commit in small commits on `feat/case-pack-prompts-v4`, push, and open a PR that closes #23 (label `step`, milestone "Case pack"). Never commit to main directly.
- After the independent review passes: record the review in `docs/bug-report.md`, then run `openspec archive case-pack-prompts-v4` on this branch as the last commit, and push.
- The owner merges. After merge: update the personal `docs/status.md`.
