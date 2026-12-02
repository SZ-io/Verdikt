# Code health check

**What it delivered:** a review of everything built through step 6, and fixes for what it found:
a lookup table of task texts per turn, the "including the deceased" line only when the deceased
speaks, and tests that always run offline with fake models, even when model settings are set in
the terminal.

## Planning
- Issue: [#13](https://github.com/SZ-io/Verdikt/issues/13), milestone "Step 6: Prompts".
- OpenSpec change: none.

## Branch, PR and merge
- Branch `refactor/health-check-fixes`, PR [#14](https://github.com/SZ-io/Verdikt/pull/14), merge commit `4b84411`, 2026-10-21.

## Checks at merge
- Tests: 191 passed (PR description).
- CI: `test` and `docker` passed.

## Review
- The health check found B7–B13. B7, B8 and B9 were fixed in PR #14.
- The review of PR #14 found B14 (nothing checked that requests ask OpenRouter to report usage
  and cost); the re-check found B15 (nothing proved the tests clear a real API key). Both were
  fixed in PR #14.

## Open items carried forward
- B10 (the judge's answer format defined in more than one place): fixed later in PR #41.
- B11 (a shared global cache): fix at step 8.
- B12 (response time includes waiting between retries): fix at step 10.
- B13 (nothing forces one model per company): fix at step 13.
