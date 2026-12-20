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

### The secret scan
The first CI runs of PR #110 failed in the `secrets` job: gitleaks flagged a made-up test key in
`tests/test_real.py` and `tests/test_start_form.py`. It is not a real key. It is the value that
`.gitleaks.toml` already allowed in `tests/test_llm_openrouter.py`. The scan reads the whole
history, so a later commit could not clear it. With the owner's approval, the exception now names
those two files too. It stays narrow: only that exact value, only in the three named files, and only
for the one rule that flags it. All three CI jobs have passed since.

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
- **Owner's Safari check** (16 Dec 2026, about 19:46-19:48 UTC+2, locally on this branch, with fake
  clients). Owner's report: a real (fake-client) hearing and an offline hearing both worked; with
  the budget used up, the real part is gray and offline hearings still work. Two Safari screenshots,
  kept by the owner and not in the repo, show (a) the home page with the budget used up, both mode
  choices and Start gray, and the offline box normal; (b) `/hearings` with real and offline rows, "no
  cost" for the offline ones and one partial cost. Opening hearings from the list and phone width
  were not part of the owner's report; the builder's and the reviewer's browser checks cover them.
- **Independent review:** one fresh session in two parts, because the first prompt was cut off when
  pasted. Both parts: READY TO MERGE, no new bugs, B23 and B164 confirmed fixed.
- **Not filed** (seen by the review, not logged as bugs):
  - (a) A 403 for the key's limit that comes without `limit_source` would try spare models instead
    of showing the budget message, and the provider's text could reach the export
    (`_refusal_kind` in `llm/openrouter.py`). It is in step 13's real checks
    ([#31](https://github.com/SZ-io/Verdikt/issues/31)).
  - (b) Real starts are checked one at a time, up to 5 seconds each (`RealHearings.start` in
    `real.py`), so many presses during an OpenRouter outage would make a visitor wait. Offline
    hearings are not affected.

## Live check after the merge (owner's report)
On 17 Dec 2026, about 08:09 UTC+2, in Safari on the live site:
- The real part is gray, with the line "Real hearings aren't open right now" (owner's screenshot).
- An offline hearing works (owner's report, no screenshot).
- `/hearings` lists that day's hearing and the one of 16 Dec 08:49 UTC, both "Offline" and
  "no cost" (owner's screenshot).
- Opening the old hearing was not reported.

The two screenshots are kept by the owner and are not in the repo. One shows the home page's gray
real part with its line; the other shows the `/hearings` list with the two rows.

## Open items carried forward
- Content-Security-Policy and B126 (a HEAD request gets 405): deferred by the owner, not needed for
  this course site.
