# Design

## Context

See proposal.md for the why. The facts that shape the design:

- **How a list is read.** `_split` (`answers/parser.py`) gives each section its lines. `lines[0]` is the text after the label, on the label's line. `_items` matches its `_ITEM` pattern only at the start of a line. So `Argument: 1. … 2. … 3. …` becomes one item. `_count_rule` (`answers/results.py`) then gives "Argument has 1 items; it needs exactly 3."
- **Why the repair can't fix it.** The repair request (`prompts/repair.py`) repeats that message and `format_instructions` (`prompts/shared.py`), which says only "Number them 1 to 3." A model that thinks it already did that sends the same text back. Nova Pro's first answer and its repair in hearing e1a074d0 are byte-identical.
- **Where the ceilings come from.** `TurnLimits` (`prompts/turns.py`) already sets `max_tokens` as the room for the answer plus `max_reasoning_tokens`. The budgets are 0 for the argument and 1000 for the ruling, so the ceilings are 1216 and 2431. These are exactly the cut-off points seen in the real hearings.
- **How the budget is sent.** `_request_body` (`llm/openrouter.py`) sends the budget as `"reasoning": {"max_tokens": N}`. A budget of 0 asks the model not to think. Some models think anyway; others refuse 0 with HTTP 400.
- **The repair request is fingerprinted** (prompts spec, "Prompt text changes need a new prompt version"). So any change to `format_instructions` changes every fingerprint.
- **Calls are already limited.** `OpenRouterClient` has a 120 s deadline per call (`call_timeout_s`). A speaker may use at most 2 models (`MAX_MODELS_PER_SPEAKER`).

## Goals / Non-Goals

**Goals:**
- The four real failures seen on 17 Dec, the two kinds above, don't happen again for the same reasons.
- The tests stay offline.
- One small PR.

**Non-Goals:**
- Splitting inline bullets ("- a - b").
- Reading reasoning tokens apart from other output tokens.
- A different budget per model.
- Changing the repair request's own wording.
- The pools of model ids and any setting.
- Making the Closing's hard 120-word limit softer.

## Decisions

### D1. Split one line, before the indentation rule
`_items` gets one step before it builds `matches`. Each line that starts with an item marker numbered 1 ("1." or "1)", bold allowed, as `_ITEM` already allows) is replaced by its pieces. The step looks for " 2." (or " 2)"); when found, it cuts there and then looks for " 3.", and so on. Only the next number counts, so "Season 8. Episode" and a gap ("1. … 3. …") are left as text. Each piece becomes its own line, at the indentation of the line it came from. The B34 rule then works on the lines as before.

- The pieces keep the original line's indentation. So an inline list on the label line still gets "the first marker always starts an item", and its later pieces sit at the reference indentation.
- The split runs only on a line that starts with "1." or "1)", and only at later numbers in order. Lines that are already one item per line are left alone, so the B34 layouts read as before. That includes the staircase, which stays one point with a `wrong_count` error. B34's note accepted that, and nothing here changes it.
- The rule also covers the judges' Reasons, since they go through the same `_items`.

*Alternatives:*
- **Split only when the count is too low.** That adds a second pass and a dependence on the count rule. The in-order condition is already strict enough.
- **Split only `lines[0]`, the label line.** Real answers put the inline list there, but a list on the next line ("Argument:" then "1. … 2. … 3. …") is just as likely. The rule should not care which line it is.
- **Only change the repair request.** It depends on the model, and Nova Pro showed that one repeat of the format is not enough.

### D2. One phrase in the answer format, not in the repair message
`format_instructions` adds, for list sections only, that each numbered item goes on its own line, for example "Number them 1 to 3, each on its own line." The repair request repeats the format, so it carries the phrase too. The `wrong_count` message in `answers/results.py` does not change, so stored problems and their codes stay the same.

The parser fix alone handles every case seen so far. The phrase is cheap prevention, and it rides on the v7 bump that B71 was waiting for.

### D3. A budget of 2000 for both turns
`LIMITS` in `prompts/turns.py` sets `max_reasoning_tokens=2000` for `Turn.ARGUMENT` and `Turn.RULING`. Nothing else in `TurnLimits` changes, so `answer_tokens` stays 1216 and 1431, and `max_tokens` becomes 3216 and 3431. The fake client ignores both values. The request body is unchanged.

*Why 2000:* above every cut-off seen, 1216 and 2431, and still small next to what one reply costs.
*Alternatives:*
- **`reasoning.effort: "low"`.** Not every provider maps it, and it gives no number to add to `max_tokens`.
- **Leaving `reasoning` out when the budget would be 0.** The models then think by default, with no cap.
- **A budget per model, in settings.** Model lists and settings are out of scope.

### D4. The fixture: one text file
The two Nova Pro answers of hearing e1a074d0 (the first try and its repair) are byte-identical, so one file stands for both: `tests/data/real-answers/nova-pro-inline-list.txt`. It holds the answer text only, read once from `~/verdikt-scratch/step13/real.db` with a read-only connection. It contains no key, id, seed or model call. The file has no key-like strings: a read script found none of `sk-`, "key", "token", "secret" or runs of 24 or more letters and digits. The CI secret scan also runs on it in the PR.

A comment in the test says where the text came from. The same text from Gemini 3.1 Flash-Lite (hearing 2e2ed8ea) is not kept: it also has a 121-word Closing, which mixes two errors into one fixture.

### D5. B71 and the version
B71 changes these spellings:
- "recognisably" becomes "recognizably" (`prompts/advocate.py` and the quote in `docs/how-it-works.md`).
- "favours" becomes "favors" (`prompts/judge.py`).
- `_neutralise` becomes `_neutralize` (`prompts/arguments.py` and its callers).

`PROMPT_VERSION` becomes `"v7"`. The fingerprint table in `tests/test_prompts.py` gets a v7 entry, and the earlier ones are kept as they are.

## Risks / Trade-offs

- **[A model ignores the budget and still overruns 3216 or 3431]** → The call fails as `incomplete` and the speaker moves to a spare model, as today. The real hearings of 20 Dec showed the budget works for MiniMax M3 and Nemotron 3 Super; MiMo V2.6 Pro ignored it, was cut off at 3431, and the spare gave the ruling. B47 is closed on that. A model that does this every time is a matter for the model lists, which are out of scope.
- **[Slower calls]** → More thinking means a longer reply. Most calls in the real hearings took about 3 to 18 s. The slowest, MiMo V2.6 Pro, took 74 s to reach 2431 tokens; at that speed 3431 tokens take about 104 s, still inside the 120 s deadline. (On 20 Dec it reached 3431 in 44 s.) A call that runs out of time is `transient` and moves to a spare model. The time limit doesn't change.
- **[More cost]** → At most 2000 more output tokens per call, for models that think. At worst, 7 calls × 2000 = 14,000 tokens a hearing:

  | Model | Price out (per 1M tokens) | Extra cost per hearing |
  |---|---|---|
  | nemotron-3-super | $0.40 | $0.006 |
  | deepseek-v4.1-flash | $0.48 | $0.007 |
  | gpt-6-luna | $0.50 | $0.007 |
  | mimo-v2.6-pro | $0.87 | $0.012 |
  | minimax-m3 | $1.20 | $0.017 |
  | grok-4.3 | $2.50 | $0.035 |

  A mixed lineup adds about $0.01 to $0.02, and twice that for a speaker that needs a repair. The $10 key limit still covers hundreds of hearings.
- **[Longer visible text]** → `max_tokens` is no longer a hidden stop. A model that doesn't think could write up to about 2000 tokens past the word guides. Only the Closing's hard limit (120 words) fails an answer; the other guides warn. The prompts spec now says so ("The token ceiling is not a length rule"). The page already holds long text in closed boxes with "Show all".
- **[The split cuts real text]** → A one-line item whose text holds " 2. " after a "1." would be cut. A first item containing text like "(see rule 2) and" or "in fact 2. She" is cut there. What happens then, checked with the parser:
  - An argument with its points on separate lines then has 4 points: a `wrong_count` error, which goes to repair.
  - A ruling's Reasons on separate lines is accepted, with one reason cut in two and only a `numbering` warning (and `over_count_guide` if that makes more than 4).
  - When the whole list is on one line, the number in the text takes the place of the real "2.". The count stays right, but items 1 and 2 are cut in the wrong places, with no error and no warning. This holds for both formats.

  No text is lost in any of them, only the marker. None of the 37 real answers of 17 and 20 Dec showed it. The owner accepted and deferred this risk (20 Dec); the one-line case was added to this list after that decision.
- **[The fingerprints change]** → Expected: v7. Saved hearings keep their recorded version.

## Migration Plan

No data or setting changes. Deploy as usual. Hearings saved before v7 still open and keep "v6". To roll back, revert the PR: the parser and the budgets go back together, and no stored data depends on them.
