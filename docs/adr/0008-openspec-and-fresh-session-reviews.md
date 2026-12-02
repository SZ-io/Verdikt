# 0008. OpenSpec for changes to behavior, with independent fresh-session reviews

- **Status:** Accepted
- **Date:** 2026-10-21 (a bug is ticked only after an independent review, PR
  [#14](https://github.com/SZ-io/Verdikt/pull/14)); 2026-12-01 (OpenSpec for each piece of work,
  PR [#32](https://github.com/SZ-io/Verdikt/pull/32); OpenSpec only for changes in behavior, PR
  [#40](https://github.com/SZ-io/Verdikt/pull/40), B31; fresh-session review and archiving as the
  last commit, PR [#41](https://github.com/SZ-io/Verdikt/pull/41), commit `297ffd1`)

## Context

The repository must show real engineering: readable history, issues, pull requests, passing CI
and tests. Earlier steps were followed by a health check (PR
[#14](https://github.com/SZ-io/Verdikt/pull/14)) and an independent audit (PR
[#16](https://github.com/SZ-io/Verdikt/pull/16)), both of which found bugs. Issue
[#20](https://github.com/SZ-io/Verdikt/issues/20) set the goal: "every change starts from a
written plan".

## Decision

- A change that alters how the app behaves is an OpenSpec change: proposal, design (with the
  alternatives considered), tasks, then a spec update when it is archived. One issue, one branch
  and one pull request each. Docs-only work, tooling and bug fixes that do not change agreed
  behavior skip it.
- Every pull request passes an independent review in a fresh session before it is merged. The
  OpenSpec change is archived as the last commit, after that review. A bug is ticked in
  `docs/bug-report.md` only after an independent review confirms the fix.

## Alternatives considered

None recorded.

## Consequences

- Good: every behavior change has a written why and its rejected alternatives in
  `openspec/changes/archive/`, which several of these records draw on.
- Good: reviews keep finding bugs before merge (for example B44, B49 and B51–B54, confirmed by
  the review of PR [#47](https://github.com/SZ-io/Verdikt/pull/47)).
- Bad: OpenSpec does not let a modified requirement drop scenarios, so such requirements must be
  removed and added again (PR [#36](https://github.com/SZ-io/Verdikt/pull/36)).
