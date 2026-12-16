# Step 11: Limits

**What it delivered:** two kinds of hearing side by side. A real hearing starts only after a fresh
check that the OpenRouter key has enough credit left; an offline hearing, with ready-made text, is
free and always works. The home page says why when real hearings can't start. A key that runs out
during a hearing ends it and keeps what was written. Step 12 (batch mode) was skipped by the owner.

## Planning
Issue [#109](https://github.com/SZ-io/Verdikt/issues/109), part of
[#29](https://github.com/SZ-io/Verdikt/issues/29), milestone "Step 11: Limits". OpenSpec change
`real-and-offline-hearings` (`page`, `stream`, `runner`, `llm` and `hearing` deltas, and a new
`real-hearings` spec). Built in two halves with a stop between them: the server, then the pages and
docs. The owner approved the look of the two boxes from a mockup. The decision, and what is left out
on purpose, is in [ADR 0012](../adr/0012-real-and-offline-hearings.md).

## Branch, PR and merge
Branch `real-and-offline-hearings-109`, PR [#110](https://github.com/SZ-io/Verdikt/pull/110).
Merge: see PR #110.

## Checks
- At the opening of the PR: 1667 pytest tests pass offline, with `ruff check` and
  `ruff format --check`; every Node test passes. CI at merge: see PR #110. `PROMPT_VERSION` is
  unchanged (no prompt text changed).
- The database table is unchanged: in `storage/` only one comment changed. The kind is read from the
  `simulated` column, which every saved row already has.
- **Nothing jumps between the real box's states.** Measured in headless Chrome, with fake clients
  and a fake credit check, at 1280 and 375 px. States: checking, open, budget used up, can't check,
  not open, and refused at the press (the press itself at 1280 px). All 88 visible elements measured
  kept their position and size in every state. The page stays 2601 px tall at 1280 and 3344 px at
  375. Every text fits, and nothing scrolls sideways.
- **The owner's setup steps** (README, "Open real hearings") were followed with a made-up key and
  real-looking model names, with every connection blocked: the page's state is "We can't check the
  budget right now", a real start is refused with 403, an offline one starts, and no model was
  called (the only address asked for was the credit check's, and it was blocked).

### Tested only with made-up replies
No real API call was made. These wait for a real key in step 13
([#31](https://github.com/SZ-io/Verdikt/issues/31)):
- the reply with the key's remaining credit, and how soon it drops after a hearing;
- how OpenRouter refuses a key that has reached its limit (402 or 403, and its `limit_source`);
- the temporary 402 when several calls run at once;
- whether $1 per hearing is the right minimum.

### Screenshots
Kept on the owner's computer, not in the repo. Each at 1280 and 375 px, with no sideways scrolling,
made-up model names and no key or credit amount: the home page with real hearings open
(`home-open`), the home page with the budget used up (`home-budget`), a finished offline hearing
(`hearing-offline`), a real hearing ended by the budget (`hearing-budget-ended`), and `/hearings`
with both kinds (`past-both`).

## Review
- Owner's Safari check: not done yet.
- Independent review: not done yet.

## Open items carried forward
- B23 (a cost that can't be used) is built here, and is ticked only after the review confirms it.
- Content-Security-Policy and B126 (a HEAD request gets 405): deferred by the owner, not needed for
  this course site.
