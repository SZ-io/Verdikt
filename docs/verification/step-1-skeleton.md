# Step 1: Skeleton

**What it delivered:** a minimal FastAPI app with `/` (one server-rendered page) and `/healthz`, a
two-stage Docker image that listens on `$PORT`, and GitHub Actions running ruff, pytest and a
Docker build that checks `/healthz`. The project was also renamed to `verdikt`.

## Planning
- Issue: [#1](https://github.com/SZ-io/Verdikt/issues/1), milestone "Step 1: Skeleton".
- OpenSpec change: none (OpenSpec was adopted later, in PR #32).

## Branch, PR and merge
- Branch `chore/skeleton`, PR [#2](https://github.com/SZ-io/Verdikt/pull/2), merge commit `176a1ec`, 2026-10-19.

## Checks at merge
- Tests: 3 passed. No count was recorded; this one comes from running pytest at the merge commit.
- CI: `test` and `docker` passed.

## Review
Not recorded.

## Open items carried forward
None.
