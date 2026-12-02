# Independent audit

**What it delivered:** fixes for an outside review of the code: tests that ignore a `.env` file,
every OpenRouter reply checked before it is read, cut-off, empty or unpriced replies reported as
failures, no model id in fake text, and a prompt fingerprint that covers more than one roster.

## Planning
- Issue: [#15](https://github.com/SZ-io/Verdikt/issues/15), milestone "Step 6: Prompts".
- OpenSpec change: none.

## Branch, PR and merge
- Branch `fix/audit-findings`, PR [#16](https://github.com/SZ-io/Verdikt/pull/16), merge commit `8cb9ad2`, 2026-10-21.

## Checks at merge
- Tests: 216 passed (PR description).
- CI: `test` and `docker` passed.

## Review
- The audit found B16–B20, all fixed in PR #16: B16 (tests read a real key from `.env`), B17
  (malformed replies crashed the client with the wrong error), B18 (cut-off, empty or unfinished
  replies, or ones with no cost, counted as a success), B19 (fake replies named the model), B20
  (the fingerprint covered only this case's roster).
- The review of PR #16 found B21–B25, all left open with a later fix (below).

## Open items carried forward
- B21 (content filter or provider error counts as complete): fix at step 8.
- B22 (a broken stream loses usage already reported): fix at step 8.
- B23 (the cost field accepts text, true and negative numbers): fix at step 11.
- B24 (a corrupt compressed reply raises the wrong error): fix at step 8.
- B25 (a stuck model can hold a call open forever): fix at step 8.
