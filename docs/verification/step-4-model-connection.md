# Step 4: Model connection

**What it delivered:** `llm.py`, the only module that talks to a model provider: an async
OpenRouter client (streaming, retries, usage and cost, the key never logged) and a free, offline,
deterministic fake client used in demo mode and in every test. Also settings, the `fake_demo`
script and the start of `docs/how-it-works.md`.

## Planning
- Issue: [#6](https://github.com/SZ-io/Verdikt/issues/6), milestone "Step 4: Model connection".
- OpenSpec change: none.

## Branch, PR and merge
- Branch `feat/llm-client`, PR [#7](https://github.com/SZ-io/Verdikt/pull/7), merge commit `330fe8e`, 2026-10-19.

## Checks at merge
- Tests: 81 passed. No count was recorded; this one comes from running pytest at the merge commit.
- CI: `test` and `docker` passed.

## Review
Not recorded. Problems in `llm.py` were found later by the health check (B12) and the
independent audit (B17, B18, B19); see [health-check.md](health-check.md) and
[independent-audit.md](independent-audit.md).

## Open items carried forward
None recorded at merge.
