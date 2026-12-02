# Step 5: Lineup

**What it delivered:** `lineup.py`, a seeded, repeatable draw that gives each of the seven
speakers a different model from a judge pool and a representative pool, with spares and recorded
substitutions, an optional one-model-per-family rule, and an optional, cached check against
OpenRouter's model list. Also the `lineup_demo` script.

## Planning
- Issue: [#8](https://github.com/SZ-io/Verdikt/issues/8), milestone "Step 5: Lineup".
- OpenSpec change: none.

## Branch, PR and merge
- Branch `feat/lineup`, PR [#9](https://github.com/SZ-io/Verdikt/pull/9), merge commit `c67b8c1`, 2026-10-20.

## Checks at merge
- Tests: 113 passed. No count was recorded; this one comes from running pytest at the merge commit.
- CI: `test` and `docker` passed.

## Review
Not recorded. The health check later found B11 (the shared catalog cache) and B13 (nothing forces
one model per company once real ids are used); see [health-check.md](health-check.md).

## Open items carried forward
None recorded at merge.
