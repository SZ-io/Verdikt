# Tasks

Before each commit, run this as a plain `&&` chain with no pipe: `uv run ruff check . && uv run ruff format --check . && uv run pytest -q && node --test tests/js/`. Read its output whole; never pipe it.

One PR, no halves. No test reaches the network. No real API call in the whole change: the real hearings below were run by the owner on 17 Dec, before this change.

## 1. Issue and branch

- [x] 1.1 Create a sub-issue under #31, "Real model answers: inline lists and thinking budgets", in the step 13 milestone, linking this change. Keep #31's other notes in its checklist, and add this sub-issue to it. Verify: `gh issue view <N>` shows it, and `gh issue view 31` lists it next to the other notes, none removed.
- [x] 1.2 Create the branch `real-model-answers-<N>` from an up-to-date `main`. Verify: `git status` is clean except for this change's folder.
- [x] 1.3 Commit the change folder alone. Verify: `git show --stat` lists only files in `openspec/changes/real-model-answers/`.

## 2. Inline numbered lists (answers)

- [x] 2.1 `tests/data/real-answers/nova-pro-inline-list.txt`: the answer text of Grey Worm's Nova Pro attempt in hearing e1a074d0, read once from `~/verdikt-scratch/step13/real.db` with a read-only connection (`mode=ro`). Only the text, nothing else from the row (design D4). Verify: the file's text equals both Nova Pro attempts' text in the database; a scan for `sk-`, "key", "token", "secret" and runs of 24 or more letters and digits finds nothing; `.gitleaks.toml` is unchanged.
- [x] 2.2 `answers/parser.py`: split a line that starts with "1." or "1)" at the next numbers in order, before the indentation rule (design D1). Update `_items`'s docstring. Verify with tests in `tests/test_answers.py`: every scenario of "A numbered list written on one line is split into its items", including the fixture (a comment there names its source); "1)" and bold "**1.**" variants; and every existing B34 test passing unchanged.
- [x] 2.3 Docs for this group: the reading section of `docs/how-it-works.md` ("Reading the answers back"), in plain words with a one-line example, and `docs/architecture.md` if it describes the list rule. Verify: the section names the in-order rule and the gap case.

## 3. The answer format, B71 and v7 (prompts)

- [x] 3.1 `prompts/shared.py`: `format_instructions` says, for list sections only, that each numbered item goes on its own line (design D2). Verify with tests in `tests/test_prompts.py`: the scenario "Each numbered item on its own line" for every advocate and judge prompt and for a repair request in each format; no other section's line has the phrase.
- [x] 3.2 B71: "recognizably" (`prompts/advocate.py`), "favors" (`prompts/judge.py`), `_neutralize` (`prompts/arguments.py` and its caller), and the quote in `docs/how-it-works.md`. Verify: `grep -rnE "recognis|favour|neutralis" src tests docs/how-it-works.md` finds nothing.
- [x] 3.3 `PROMPT_VERSION = "v7"` and the v7 fingerprints in `tests/test_prompts.py`, with the earlier versions kept. Verify: the fingerprint test fails before the bump and passes after; `python -m verdikt.demos.prompts` shows the new phrase.
- [x] 3.4 Docs for this group: `docs/how-it-works.md` "Prompt versions" (a short v7 paragraph: the own-line phrase and B71's spellings) and every "currently `v6`" or "(`v6`)" line that means the current version. Verify: `grep -rn "v6" docs README.md src` shows only lines about history.

## 4. Thinking budgets (prompts/turns.py)

- [ ] 4.1 `prompts/turns.py`: `max_reasoning_tokens=2000` for both turns. Rewrite the comment on `TurnLimits.max_reasoning_tokens` from "Verify in step 13" to what is now known: some models think anyway, and some refuse 0 (design D3). Verify with tests: the scenarios "The budgets" and "The room for the answer is unchanged" (3216 / 3431; 1216 / 1431), and the existing `test_max_tokens_follows_the_word_limit` still passing.
- [ ] 4.2 The budget reaches the request: an engine test with the scripted fake client records each call's `max_tokens` and `max_reasoning_tokens` for one argument and one ruling. Verify: the scenario "The budget reaches the request"; `tests/test_llm_openrouter.py`'s body test still passes unchanged.
- [ ] 4.3 "The token ceiling is not a length rule": a test with the scripted fake client where a valid argument has a Doubt 30 words over its guide (accepted with `over_word_guide`, no repair), and one with a 121-word Closing (repair requested). Verify: both scenarios pass.
- [ ] 4.4 Docs for this group: `docs/how-it-works.md` lines about thinking ("none for advocates, a small one for judges", and the cost line near the top) and `docs/architecture.md`'s ceiling paragraph, with the new numbers and the sentence that only the Closing has a hard limit. `docs/bug-report.md`: a dated note under B47 (budget 2000 for both turns in this PR; B47 stays open until a real hearing shows no cut-off). Verify: `grep -rnE "1216|2431|max_reasoning_tokens=0|no thinking" docs` shows only accurate or historical lines.

## 5. The engine with both fixes

- [ ] 5.1 An offline full hearing through the scripted fake client where one advocate's first reply is the fixture text and one judge's first reply has its Reasons on one line. Verify: the hearing finishes, neither speaker gets a repair request, and the count shows all three rulings.

## 6. The owner's records

- [ ] 6.1 `docs/verification/step-11-limits.md`: PR #110's live check, as the owner's report. On 17 Dec, about 08:09 UTC+2, in Safari on the live site:
  - The real part is grey with "Real hearings aren't open right now" (screenshot).
  - An offline hearing works (owner's report).
  - `/hearings` lists that day's hearing and the one of 16 Dec 08:49 UTC, both "Offline" and "no cost" (screenshot).
  - Opening the old one was not reported.

  The two screenshots stay with the owner in ~/Downloads and are not copied into the repo. The owner gives their file names at build time; the file names each one by name and describes in words what it shows (the grey real part with its line; the `/hearings` list with the two rows). Everything else is marked as the owner's report. Verify: no image is added (`git diff --stat main` lists no .png), and the text says nothing the owner didn't report.
- [ ] 6.2 New `docs/verification/step-13-first-real-hearing.md`, in the README's format. The 17 Dec facts below are marked as the owner's report.
  - Setup:
    - OpenRouter, $10 credit, no saved card.
    - Key limit $10, no reset, expires in 180 days.
    - The key is only in the local `.env`.
    - `GET /api/v1/key` answered `limit` 10, `limit_remaining` 10, `limit_reset` null, `usage` 0, `is_free_tier` false.
  - Hearings (17 Dec, local, about $0.06 spent on all tests):
    - **7006c974, single-model, GPT-6 Luna:** finished, all first try, $0.0062, 31 s, count 2-1.
    - **bf4f04be, multi:** failed. MiniMax M3.1 Flash refused (400, reasoning mandatory). The spare Gemini 3.1 Flash-Lite wrote a Closing of 124 words, and 121 in the repair. $0.004.
    - **2e2ed8ea, multi:** finished, with one ruling of three; the count reads 0 justified, 1 not justified, 2 not given.
      - Judge A: a ruling (NOT JUSTIFIED) from Grok 4.3, its first-choice model, on the first try.
      - Judge B: no ruling. Its first choice, DeepSeek V4.1 Flash, was cut off at 2431 output tokens. Its spare, MiniMax M3, was also cut off at 2431, and the limit of 2 models was reached.
      - Judge C: no ruling. Its first choice, MiMo V2.6 Pro, was cut off at 2431 output tokens, and no usable spare was left in the judge pool.
      - Advocates: Jon Snow's first choice, Gemini 3.1 Flash-Lite, put the list on one line, and its repair did the same; the spare GPT-6 Luna wrote the argument. Daenerys Targaryen's Claude Haiku 5.5 needed one repair. All four arguments were given.
      - $0.023.
    - **e1a074d0, multi:** failed. Nemotron 3 Super was cut off at 1216. The spare Nova Pro put the list on one line, and the repair returned the same text. $0.006.

  Then this PR's planning, checks, review and "Merge: see PR #<M>", and a line in `docs/verification/README.md`'s list. Verify: links resolve; every number and every seat's outcome matches the list above, which was checked against `~/verdikt-scratch/step13/real.db` (read only).

## 7. Roadmap, status and stale lines

- [ ] 7.1 `docs/roadmap.md`: step 13's row names this PR (inline lists and thinking budgets) and stays "In progress" until the first real hearing with these fixes. `docs/status.md`: today's state (branch, PR, test counts, B47 open, B71 fixed after review). Verify: the roadmap table renders; status names the PR.
- [ ] 7.2 Search all docs for stale lines: `grep -rnE "v6|recognis|favour|neutralis|max_reasoning|thinking|1216|2431|one line|own line" README.md CLAUDE.md docs openspec/specs src`, and fix each line that is now wrong (history excepted). If CLAUDE.md changes, verify `wc -l CLAUDE.md` is under 200. Verify: the grep shows only accurate or historical lines.

## 8. Check, PR and review

- [ ] 8.1 Run the full check chain with no pipe. Verify: ruff, pytest and Node all green; the counts go in the PR description.
- [ ] 8.2 Push and open the PR ("Closes #<N>"), with the definition-of-done checklist. Verify: `gh pr checks` is all green (test, docker, secrets).
- [ ] 8.3 An independent fresh-session review. Its findings go to `docs/bug-report.md`, each with a "Fix at" step, and the ones for this PR are fixed. B71 is ticked only if the review confirms it. Verify: no open finding says "Fix at: this PR".

## Workflow follow-up

- Archive the change (`openspec archive real-model-answers`) as the last commit of the PR.
- The owner merges. Then tick the PR in `docs/status.md`.
- After the merge, the owner runs real multi-model hearings locally. B47 closes only if none is cut off at `max_tokens`. A model that refuses every time (for example qwen3.7-plus's 400) is a matter for the model lists, outside this change.
