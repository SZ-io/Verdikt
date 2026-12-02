# 0006. Following the case pack's flow: separate arguments, no debate round

- **Status:** Accepted
- **Date:** 2026-12-01 (PR [#36](https://github.com/SZ-io/Verdikt/pull/36))

## Context

The first plan was a multi-round debate: opening statements, two or three exchange rounds,
closing statements, then three judges' opinions. A "real multi-round debate where speakers
answer each other" was one of the project's chosen angles. The official case pack then set a
different sequence: each advocate argues once, separately, from the charge sheet; then each
judge reads the charge sheet and all four arguments, separately, and rules.

## Decision

Two turns replace the old ones. Each advocate writes one argument, with the case file only: no
transcript, no other argument, no list of the other speakers. Each judge reads the case file
and all four arguments, in an order the hearing picks per judge, and writes one ruling, in
parallel, never seeing another ruling. Judges see each speaker's name and side, never the
advocate profiles.

## Alternatives considered

- The earlier flow of openings, exchange rounds and closings: replaced, because the case pack
  sets the sequence (proposal of the `case-pack-prompts-v4` change).
- A rebuttal round: not built. The arguments block is a general helper, so a later round could
  reuse it; CLAUDE.md lists it as an optional extra, not in scope.

## Consequences

- Good: the flow matches the course material, which is the source of truth.
- Bad: the order of the arguments could bias a judge. The prompt says the order carries no
  weight, and step 8 seeds the order per judge (design of `case-pack-prompts-v4`).
- Bad: the judge's input grows to the case file plus four arguments, about 5–6k tokens.
