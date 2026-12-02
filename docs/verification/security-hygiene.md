# Security and repo hygiene

**What it delivered:** an MIT license, `SECURITY.md` (private reporting, and how the app protects
its key and budget today), templates for issues and pull requests, and a `secrets` CI job that
scans the full history with gitleaks on every pull request and every push to `main`.

## Planning
- Issue: [#24](https://github.com/SZ-io/Verdikt/issues/24), milestone "Docs foundation".
- OpenSpec change: none (docs and tooling only).

## Branch, PR and merge
- Branch `chore/repo-hygiene`, PR [#40](https://github.com/SZ-io/Verdikt/pull/40), merge commit `2a8d6d6`, 2026-12-01.

## Checks at merge
- Tests: 355 passed. No count was recorded; this one comes from running pytest at the merge
  commit.
- CI: `test`, `docker` and `secrets` passed (the first PR with the `secrets` job).

## Review
The review of PR #40 found B31–B33, all fixed in PR #40:
- B31: the docs issue template added an OpenSpec exemption the workflow did not have; CLAUDE.md
  and how-it-works now say a change is needed only when the app's behavior changes.
- B32: SECURITY.md and how-it-works said every push is scanned, but CI scans pull requests and
  pushes to `main`.
- B33: the step 13 roadmap row did not mention the OpenRouter credit limit.

## Open items carried forward
None.
