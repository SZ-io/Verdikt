# 0004. Rulings are never merged; only a count, computed in code

- **Status:** Accepted
- **Date:** 2026-12-01 (PR [#41](https://github.com/SZ-io/Verdikt/pull/41))

## Context

Three judges, each following a different profile, write their own ruling. The same arguments
can lead them to different rulings, and CLAUDE.md calls that disagreement "the point, not a
bug". The first CLAUDE.md asked the lecturer "Does he want a majority verdict, or separate
opinions as in the dossier?" and said "UNRESOLVED: the lecturer may expect a majority verdict."
PR [#10](https://github.com/SZ-io/Verdikt/pull/10) (commit `c5446bf`) turned this into an open
decision: "Build nothing beyond the count until this is decided". The official case pack then
settled it: it keeps the verdicts apart.

## Decision

No model and no code merges the rulings into one verdict. The only summary is a plain count,
computed in code by `count_verdicts` in `answers/count.py`: one number per allowed verdict plus "not
given", labeled "Count of rulings (not the court's verdict)". It has no winner, majority or
verdict field. Judges never see each other's rulings.

## Alternatives considered

- A majority verdict: an open question for the lecturer from the start; removed in PR #41,
  because the case pack says verdicts are never merged (proposal of the `output-validation`
  change).

## Consequences

- Good: each ruling is shown whole, in the pack's format, and the differences between the
  profiles stay visible.
- Good: the count is plain code with tests, so it cannot be worded as a verdict by a model.
- Bad: None recorded.

Note: file paths updated after the package refactor (PRs #63, #64); the decision is unchanged.
