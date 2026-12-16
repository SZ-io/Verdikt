# Decision records

A decision record (ADR) explains one key decision: why it was made, what else was considered and
what it costs.

## Format

Each record is one short file, numbered `NNNN-short-title.md`, with:

- **Status:** Proposed, Accepted, or Superseded by a later record.
- **Date:** when the decision was made, from git history or the pull request.
- **Context:** the situation and the forces behind the decision.
- **Decision:** what was decided.
- **Alternatives considered:** only those written down at the time; "None recorded" otherwise.
- **Consequences:** what gets better and what gets worse.

Every line is based on what is recorded:

- [`CLAUDE.md`](../../CLAUDE.md), as it is now and in its git history;
- the issues and pull requests;
- the `proposal.md` and `design.md` files in [`openspec/changes/archive/`](../../openspec/changes/archive/);
- git commits;
- [`docs/intent.md`](../intent.md);
- the old decision note, `docs/decisions.md`, retired when these records replaced it.

A record with more than one date lists each one with its source.
A record is not rewritten when a decision changes; a new record supersedes it.

## Index

| # | Title | Status | Date |
|---|---|---|---|
| [0001](0001-python-and-fastapi.md) | Python and FastAPI | Accepted | 2026-10-19 |
| [0002](0002-render-hosting.md) | Hosting on Render | Accepted | 2026-10-19 |
| [0003](0003-openrouter-gateway-and-two-modes.md) | OpenRouter as the one model gateway, with multi-model and single-model modes | Accepted | 2026-10-19; 2026-12-02 |
| [0004](0004-rulings-never-merged.md) | Rulings are never merged; only a count, computed in code | Accepted | 2026-12-01 |
| [0005](0005-fake-client-first.md) | A fake client first: offline tests and no spending until step 13 | Accepted | 2026-10-19 |
| [0006](0006-case-pack-flow.md) | Following the case pack's flow: separate arguments, no debate round | Accepted | 2026-12-01 |
| [0007](0007-labeled-sections-not-json.md) | Labeled sections instead of JSON for answers | Accepted | 2026-12-01 |
| [0008](0008-openspec-and-fresh-session-reviews.md) | OpenSpec for changes to behavior, with independent fresh-session reviews | Accepted | 2026-10-21; 2026-12-01 |
| [0009](0009-how-a-hearing-handles-failure.md) | How a hearing handles failure | Accepted | 2026-12-03 |
| [0010](0010-in-memory-hearing-runner.md) | An in-memory hearing runner in a single process | Accepted | 2026-12-03 |
| [0011](0011-saving-hearings.md) | Saving every ended hearing to a database | Accepted | 2026-12-10 |
| [0012](0012-real-and-offline-hearings.md) | Two kinds of hearing, and one spending limit | Accepted | 2026-12-16 |
