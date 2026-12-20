# Proposal

## Why

The first real hearings (17 Dec, local, about $0.06 in all) showed that single-model mode works, but two of three multi-model hearings failed and the third lost two of its three judges. Two causes came back again and again: a numbered list written on one line counts as one item, and models that think silently are cut off at `max_tokens` or refuse a thinking budget of 0. Both block step 13 (umbrella issue #31).

## What Changes

- **Inline numbered lists are read as separate items.**
  - Some models write the whole list on the label line: `Argument: 1. … 2. … 3. …`. Today that reads as 1 item, so the answer fails with `wrong_count`. The repair request only repeats the count, and the model sends the same text back (Nova Pro in hearing e1a074d0, Gemini 3.1 Flash-Lite in 2e2ed8ea).
  - The reader will split a line that starts with "1." or "1)" at the inline markers "2.", "3." and so on, each after a space. It splits only when the numbers run in order with no gap. It works the same for the judges' Reasons.
  - The answer format the models read will say that each numbered item goes on its own line. The repair request repeats the format, so it says so too.
- **Thinking gets a real budget.**
  - Today the argument turn has a thinking budget of 0 and the ruling turn 1000.
  - Some models think anyway and are cut off. Nemotron 3 Super was cut off at 1216 output tokens; DeepSeek V4.1 Flash, MiniMax M3 and MiMo V2.6 Pro at 2431.
  - Others refuse 0 outright with HTTP 400 ("Reasoning is mandatory"), for example MiniMax M3.1 Flash.
  - Both turns will get a budget of 2000. The room for the visible answer stays as it is. The ceilings become about 3216 tokens for an argument and 3431 for a ruling.
  - This is B47's fix. B47 stays open until a real hearing shows no cut-off.
- **The spec states what `max_tokens` no longer does.** With a higher ceiling, `max_tokens` is no longer a hidden length stop. The answer checks are the only length rules. Among them, only the Closing has a hard limit, 120 words; the other word limits are guides that give warnings.
- **The prompt version moves to v7**, with new prompt fingerprints. B71's American spellings go in the same version: "recognizably", "favors" and `_neutralize`.
- **Owner records from 17 Dec:**
  - PR #110's live check goes into `docs/verification/step-11-limits.md`.
  - The key setup and the four real hearings go into a new step 13 verification file, marked as the owner's report.

Not in this change: the "cost incomplete" wording after an HTTP 400, B13, B152, B161, the model lists and any setting. The Closing that Gemini wrote over 120 words (hearing bf4f04be) is the pack's own hard limit working as it should. The repair is still the answer to that.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `answers`: a numbered list written on one line is split into its items, only when the numbers run in order.
- `prompts`: the answer format says each numbered item goes on its own line. Each turn has a thinking budget on top of the room for its answer. The spec also states that `max_tokens` is not a length rule.

`outputs` doesn't change: the token ceilings are still worked out from the format's limits. `llm` and `hearing` don't change: the request body already sends the budget, and a cut-off is already an `incomplete` failure that moves the speaker to a spare model.

## Impact

- **Code:**
  - `answers/parser.py`: the inline split.
  - `prompts/shared.py`: the format line.
  - `prompts/turns.py`: the two budgets.
  - `prompts/__init__.py`: `PROMPT_VERSION` v7.
  - `prompts/advocate.py`, `prompts/judge.py`, `prompts/arguments.py`: B71's spellings.
- **Tests:**
  - `tests/test_answers.py` and `tests/test_prompts.py`, with new v7 fingerprints.
  - The engine test with the scripted fake client.
  - One fixture with the Nova Pro answer text from hearing e1a074d0. Nothing else from that hearing is kept.
- **APIs, settings, database, dependencies:** none.
- **Cost:** more output tokens for models that think. At worst 2000 more per call: from about $0.006 a hearing (Nemotron 3 Super prices) to about $0.035 (Grok 4.3), and about $0.01 to $0.02 for a usual mixed lineup. No real call is made in the build or the tests.
- **Docs:**
  - `docs/how-it-works.md`, `docs/architecture.md` and `docs/roadmap.md`.
  - `docs/bug-report.md`: B47's note, B71 ticked after review.
  - `docs/status.md`.
  - `docs/verification/step-11-limits.md` and the new `docs/verification/step-13-first-real-hearing.md`.
