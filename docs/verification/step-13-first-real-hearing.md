# Step 13: First real hearing

**What it delivered so far:** the OpenRouter key with its $10 limit, the first four hearings with
real models (on the owner's computer), and the fixes for what they showed: a numbered list written
on one line is read as separate items, and both turns have a thinking budget of 2000 tokens. The
step stays open until a real hearing runs with these fixes.

## Planning
Issue [#111](https://github.com/SZ-io/Verdikt/issues/111), a sub-issue of
[#31](https://github.com/SZ-io/Verdikt/issues/31), milestone "Step 13: First real hearing".
OpenSpec change `real-model-answers` (`answers` and `prompts` deltas). The plan came from the four
real hearings below.

## The key and the first real hearings (owner's report, 17 Dec 2026)
Everything in this section is the owner's report. The hearings' outcomes, models, token counts and
costs were also compared, read only, with the owner's local database of that day.

### The key
- OpenRouter, $10 of credit, no saved card.
- The key's limit is $10, with no reset. It expires in 180 days.
- The key is only in the owner's local `.env`. It is not on the live site.
- `GET /api/v1/key` answered `limit` 10, `limit_remaining` 10, `limit_reset` null, `usage` 0 and
  `is_free_tier` false.

### The hearings
All four ran locally, with prompts `v6`. All the tests of that day cost about $0.06 together.

- **7006c974, single-model, GPT-6 Luna: finished.** Every answer was good on the first try. $0.0062,
  31 s. Count of rulings (not the court's verdict): 2 justified, 1 not justified, 0 not given.
- **bf4f04be, multi-model: failed.** MiniMax M3.1 Flash refused the call (HTTP 400, reasoning is
  mandatory). Its spare, Gemini 3.1 Flash-Lite, wrote a Closing of 124 words, then one of 121 words
  in the repair; the limit is 120. $0.004.
- **2e2ed8ea, multi-model: finished, with one ruling of three.** Count of rulings (not the court's
  verdict): 0 justified, 1 not justified, 2 not given. $0.023.
  - Judge A: a ruling (NOT JUSTIFIED) from Grok 4.3, its first-choice model, on the first try.
  - Judge B: no ruling. Its first choice, DeepSeek V4.1 Flash, was cut off at 2431 output tokens.
    Its spare, MiniMax M3, was also cut off at 2431, and the limit of 2 models was reached.
  - Judge C: no ruling. Its first choice, MiMo V2.6 Pro, was cut off at 2431 output tokens, and no
    usable spare was left in the judge pool.
  - Advocates: all four arguments were given. Jon Snow's first choice, Gemini 3.1 Flash-Lite, put
    the list on one line, and its repair did the same; the spare, GPT-6 Luna, wrote the argument.
    Daenerys Targaryen's Claude Haiku 5.5 needed one repair.
- **e1a074d0, multi-model: failed.** Grey Worm's first choice, Nemotron 3 Super, was cut off at 1216
  output tokens. The spare, Nova Pro, put the list on one line, and its repair returned the same
  text. $0.006.

### What they showed
- **A list on one line** counted as one point, and the repair didn't help. Fixed in this PR: the
  reader splits it, and the prompts ask for one line per item (`PROMPT_VERSION` `v7`).
- **Thinking** used up the ceiling (1216 for an argument, 2431 for a ruling), or a budget of 0 was
  refused. Changed in this PR: 2000 tokens for both turns, so the ceilings are 3216 and 3431. B47
  stays open until a real hearing shows no cut-off.
- **A Closing over 120 words** is the case pack's own limit, so nothing changes there.

## Branch, PR and merge
Branch `real-model-answers-111`, PR [#112](https://github.com/SZ-io/Verdikt/pull/112).
Merge: see PR #112.

## Checks
- At the opening of the PR: 1686 pytest tests pass offline, with `ruff check` and
  `ruff format --check`, and 190 Node tests. CI at merge: see PR #112.
- No real API call was made in the build or the tests.
- The text of Nova Pro's answer in e1a074d0 is a test fixture
  (`tests/data/real-answers/nova-pro-inline-list.txt`). Only the answer's text was copied, and a
  search found no key-like string in it. Both of its attempts are the same, byte for byte.
- The sample hearings in `tests/data/events/` were made again, because the fake client picks its
  sentences from the prompt text. The order and the types of the events are unchanged.

## Review
- **Independent review:** not done yet.

## Open items carried forward
- B47: closes only when a real multi-model hearing shows no cut-off at `max_tokens`.
- MiMo V2.6 Pro took 74 s to write 2431 tokens. At that speed the new ceiling of 3431 takes about
  104 s, close to the 120 s limit per call. A call over the limit moves to a spare model.
- The checks that need a real key and are still open are listed in
  [#31](https://github.com/SZ-io/Verdikt/issues/31).
