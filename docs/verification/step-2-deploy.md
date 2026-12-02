# Step 2: Deploy

**What it delivered:** the live site on Render, which redeploys by itself whenever work is merged
to `main`, and a link to it at the top of the README, with a note that the first load after a
quiet spell can take up to a minute.

## Planning
- Issue: [#19](https://github.com/SZ-io/Verdikt/issues/19), milestone "Step 2: Deploy". The issue was created afterward, on
  2026-11-16, "to track completed work"; PR #3 does not close it.
- OpenSpec change: none.

## Branch, PR and merge
- Branch `docs/readme-live-url`, PR [#3](https://github.com/SZ-io/Verdikt/pull/3), merge commit `915f1c2`, 2026-10-19.

## Checks at merge
- Tests: 3 passed. No count was recorded; this one comes from running pytest at the merge commit.
- CI: `test` and `docker` passed.

## Review
Not recorded.

## Open items carried forward
None.
