# 0009. How a hearing handles failure

- **Status:** Accepted
- **Date:** 2026-12-03 (PR [#57](https://github.com/SZ-io/Verdikt/pull/57), issue
  [#26](https://github.com/SZ-io/Verdikt/issues/26))

## Context

A hearing makes seven model calls at the least, and any of them can go wrong in two ways. The
call can fail: PR [#55](https://github.com/SZ-io/Verdikt/pull/55) gave every failure one of six
kinds (`auth`, `credit`, `bad_request`, `incomplete`, `transient`, `provider`), and the client
already retries short-lived failures within one deadline of 120 s per call. Or the call can
work but the answer cannot be read back against the case pack's format (step 7). The case pack
gives each judge "all four arguments", so a hearing cannot go on without one of them. Every
retry costs money, and a visitor waits for every call. The step 8 survey and the planning of
the `hearing-engine` change set the rules below (issue #26, decisions 1 to 3).

## Decision

- **One speaker's turn:** call, then check the answer. An answer that cannot be read gets one
  repair request on the same model, then it is checked again. If it still fails, or if the call
  failed, the speaker moves to a spare model, which starts again from the original messages.
  At most two models per speaker (`MAX_MODELS_PER_SPEAKER` in `hearing/engine.py`). No spare left
  counts the same as reaching that limit.
- **A call error goes straight to a spare:** no repair (there is no complete answer to repair)
  and no new try on the same model (the client has already retried what was worth retrying).
- **`auth` and `credit` stop the hearing at once:** every model uses the same key, so no spare
  could help. Every other kind allows a spare.
- **An advocate with no valid argument fails the hearing;** the judges are not called.
- **A judge with no valid ruling counts as "not given";** the hearing finishes with the count.
  A hearing that fails during the judges keeps the rulings already done and has no count.
- **When the hearing stops,** the speakers still running are cancelled at once and their model
  streams are closed. Their unfinished attempts are recorded as cancelled, with usage unknown.
  Finished answers stay in the record.
- **A failed attempt's text is discarded and its cost counted,** marked unknown when the
  provider reported none, so the totals never claim to be exact when they are not.

## Alternatives considered

- A new try on the same model after a call error: rejected, the client already retries
  transient failures, and the other kinds are not helped by trying the same model again.
- More than one repair: rejected, each repair is one more paid call to a model that has
  already failed the format once; a spare is tried instead.
- Unlimited spares: rejected, the cost of one speaker would have no limit.
- Going on with three arguments: rejected, the case pack gives each judge all four.
- Advocates one after another: rejected, "separately" in the case pack means each from the case
  file only, not one at a time; in parallel the hearing is faster and the result is the same.
- Reporting progress through an async generator instead of a callback: rejected, a generator
  stops when its reader stops reading, so a page closing would stop the hearing (B46).

## Consequences

- Good: every failure has one plan, tested offline with the scripted fake client, and every
  attempt, switch and repair is in the record.
- Good: the cost of one speaker is limited: at most four calls (two models, each with one
  repair).
- Bad: one advocate that cannot answer wastes what the others have spent so far; cancelling
  them at once keeps that small.
- Bad: no overall time or cost limit yet. The worst case is four calls of up to 120 s each per
  speaker, about 8 minutes for the advocates and then about 8 more for the judges. A cost
  ceiling for a whole hearing comes later (`budget.py`).
  *Note, 2026-12-16 (PR for #109):* it was left out on purpose, and `budget.py` was dropped
  ([0012](0012-real-and-offline-hearings.md)). The key's own $10 limit is the ceiling: a spent
  key is a `credit` failure, which ends the hearing and keeps what was written. A call whose cost
  can't be used is kept too, with its cost marked unknown.
- Bad: a `bad_request` (for example a prompt that is too long) will probably fail on the spare
  too; the limit of two models stops it there.

Note: file paths updated after the package refactor (PRs #63, #64); the decision is unchanged.
