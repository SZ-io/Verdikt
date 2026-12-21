# 0012. Two kinds of hearing, and one spending limit

- **Status:** Accepted
- **Date:** 2026-12-16 (issue [#109](https://github.com/SZ-io/Verdikt/issues/109), OpenSpec change
  `real-and-offline-hearings`, umbrella [#29](https://github.com/SZ-io/Verdikt/issues/29))

## Context

One setting decided everything: with no OpenRouter key the whole site was a demo, and with a key
no hearing could start, because nothing limited the spending yet. So the site could never offer
real hearings and still work for a visitor once the money was gone. Step 11 had planned four
limits: a cost ceiling per hearing, a limit per visitor, a cap on open streams and a daily cap.
This is a course site with a handful of users. The case pack was read for all four: it asks for
none of them.

## Decision

- **Two kinds of hearing, side by side.** A *real* hearing uses real models and costs money. An
  *offline* hearing is ready-made text from the fake client: no AI, no network, no cost. A
  hearing's kind is set when it starts and never changes. Offline hearings can always be started,
  with or without a key.
- **One runner per kind,** each with its own client, settings, limit on hearings running at once
  and memory of ended hearings. Still one process. Offline hearings never use the model settings
  made for real ones.
- **The spending limit is the OpenRouter key's own: $10 in total, with no reset,** and automatic
  top-up off on the account. OpenRouter enforces it, so a mistake in our code can't get past it.
- **A fresh check before every real start.** The app reads what is left on the key. Less than
  `MIN_CREDIT_PER_HEARING_USD` (default $1) for each real hearing running, the new one included,
  and it does not start. If the credit can't be read, or the key has no limit, it does not start
  either. The page is told only a state (open, budget used up, not open, can't check), never an
  amount.
- **A key that runs out during a hearing ends that hearing.** No other model is tried, since they
  all use the same key, and what was already written is kept.
- **The kind needs no new column.** The saved row's `simulated` already means exactly "offline".

**When the $10 is used up, the owner does BOTH of these by hand:**

1. buys credit in the OpenRouter account, **and**
2. raises the total limit on the key.

One alone is not enough. With only the credit bought, the key is still at its limit and the box
stays gray. With only the limit raised, the site says real hearings are open while OpenRouter
refuses the calls, because the app can read the key's limit but not the account's balance.

## Left out on purpose

| Left out | Why it is not needed here |
|---|---|
| A limit per visitor | A handful of users. The most that one visitor can spend is what is left on the key. |
| A cap on open streams | Watching costs nothing: a stream only reads a hearing that is already in memory. |
| A cost ceiling per hearing | The key's limit stops a hearing that costs too much, and the hearing keeps what was written. |
| A daily cap | The $10 is a total, so no number of days can spend more. |

## Alternatives considered

- One site-wide switch, demo or real, as before: rejected. When the money ran out, the site would
  have nothing to show.
- One runner with two clients and two counters: rejected, more changes in the most delicate file
  and in most of its tests.
- Counting the spending ourselves, in the database: rejected. The site must work without a
  database, and OpenRouter already keeps the exact number.
- A new `kind` column: not needed (see above), and the live table would have to be changed by hand.

## Consequences

- Good: the most that can be lost is about $10, and the site keeps working when it is spent.
- Good: little code. No per-visitor data is kept, and nothing counts days.
- Bad: one visitor can use up the whole $10. If that happens, a limit per visitor is the next step.
- Bad: $1 per hearing is a guess. Step 13 sets it from the first real hearings' costs.
  (2026-12-21: the finished ones cost $0.0062 to $0.029, and the owner keeps $1 as a safe margin.)
- Bad: adding money takes two steps by hand, and forgetting one is confusing (above).
- Bad: OpenRouter's refusals and the remaining credit were tested only against its public
  documentation, with made-up replies. Step 13
  ([#31](https://github.com/SZ-io/Verdikt/issues/31)) checks them with a real key.
  (2026-12-21: the credit was read with a real key; the owner skipped the refusals,
  [with the reasons](../verification/step-13-first-real-hearing.md#the-checks-that-were-skipped).)
