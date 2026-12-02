# Step 3: The case

**What it delivered:** `case.py`, the case as frozen dataclasses copied word for word from the
draft case dossier, a drift test that checks every stored string against the dossier, and a home
page that shows the charge and the agreed facts. The case pack replaced the dossier later (PR #33,
see [case-pack.md](case-pack.md)).

## Planning
- Issue: [#4](https://github.com/SZ-io/Verdikt/issues/4), milestone "Step 3: The case".
- OpenSpec change: none.

## Branch, PR and merge
- Branch `feat/case-file`, PR [#5](https://github.com/SZ-io/Verdikt/pull/5), merge commit `b88a93e`, 2026-10-19.

## Checks at merge
- Tests: 52 passed. No count was recorded; this one comes from running pytest at the merge commit.
- CI: `test` and `docker` passed.

## Review
Not recorded.

## Open items carried forward
None.
