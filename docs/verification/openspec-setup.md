# OpenSpec setup

**What it delivered:** the OpenSpec scaffold (`openspec/specs`, `openspec/changes/archive`) and
`openspec/config.yaml` with the project context, a "Spec workflow (OpenSpec)" section in
CLAUDE.md, and a plain-language section in how-it-works and a row in the roadmap. No code changes.

## Planning
- Issue: [#20](https://github.com/SZ-io/Verdikt/issues/20), milestone "Workflow: OpenSpec and review".
- OpenSpec change: none (this PR set OpenSpec up; no change or spec was created yet).

## Branch, PR and merge
- Branch `chore/adopt-openspec`, PR [#32](https://github.com/SZ-io/Verdikt/pull/32), merge commit `77c59b8`, 2026-12-01.

## Checks at merge
- Tests: 216 passed (PR description).
- CI: `test` and `docker` passed.

## Review
The review of PR #32 found B26 (CLAUDE.md and `openspec/config.yaml` described different
hearing flows), fixed in PR #33.

## Open items carried forward
B26, fixed in the next PR (#33).
