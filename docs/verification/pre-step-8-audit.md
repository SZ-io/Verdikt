# Pre-step-8 audit

**What it delivered:** a check of everything before the hearing engine, with fixes: both modes
(multi-model and single-model) written into CLAUDE.md, tests cut off from the network, a fix to the
sentence count, five missing tests, and "ruling" for the judges' decision everywhere
(`PROMPT_VERSION` v6).

## Planning
- Issue: [#46](https://github.com/SZ-io/Verdikt/issues/46), milestone "Step 8: Hearing engine". The audit's 11 findings (F1–F11)
  and the decision for each are in the issue.
- OpenSpec change: none (bug fixes, docs and test tooling).

## Branch, PR and merge
- Branch `fix/pre-step-8-audit`, PR [#47](https://github.com/SZ-io/Verdikt/pull/47), merge commit `57d4975`, 2026-12-02.

## Checks at merge
- Tests: 468 passed (PR description).
- CI: `test`, `docker` and `secrets` passed.

## Review
- The audit found B44–B54.
- The review of PR #47 confirmed the fixes for B44 (both modes in CLAUDE.md), B48's network block,
  B49 ("No." before a word now ends a sentence), B51 (five new tests), B52 (old-flow words
  replaced; prompts v6), B53 (two untrue doc lines) and B54 (the `main` ruleset now requires
  branches to be up to date, an owner setting).

## Open items carried forward
- B22 (a broken stream loses usage already reported): moved to step 8 by this audit.
- B45 (a failed call does not say what kind of failure it was): fix at step 8.
- B46 (abandoned streams; no startup or shutdown setup): fix at step 8.
- B47 (reasoning caps not checked with real providers): fix at step 13.
- B48, scripted fake-client failures: fix at step 8.
- B50 (a `ParseResult` can hold contradictory states): fix before step 9.
