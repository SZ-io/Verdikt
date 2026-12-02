# Step 7: Output formats and validation

**What it delivered:** `answers.py`, which reads every advocate argument and judge ruling back
into checked data built from the one format definition in `outputs.py`: the case pack's rules are
errors, our own limits are warnings. A broken answer gets a repair request (run in step 8), and
`count_verdicts` counts the verdicts without merging them. `PROMPT_VERSION` v5.

## Planning
- Issue: [#25](https://github.com/SZ-io/Verdikt/issues/25), milestone "Step 7: Structured outputs".
- OpenSpec change: `output-validation`, archived in
  [`openspec/changes/archive/2026-12-01-output-validation/`](../../openspec/changes/archive/2026-12-01-output-validation/).

## Branch, PR and merge
- Branch `feat/output-validation`, PR [#41](https://github.com/SZ-io/Verdikt/pull/41), merge commit `059eba5`, 2026-12-01.

## Checks at merge
- Tests: the PR description records 448; running pytest at the merge commit gives 458 passed.
- CI: `test`, `docker` and `secrets` passed.

## Review
- The review of PR #41 found B34–B37, all fixed in PR #41:
  - B34: sub-bullets under a numbered point were read as separate points; items now follow an
    indentation rule.
  - B35: a two-sentence Position passed when the first sentence ended in "no." or "st.".
  - B36: the design note described a different `ParseResult` from the code.
  - B37: the roadmap said a broken answer already got a repair request.
- The re-review found B38 (stored data with an unknown format loaded without error when the
  answer failed), fixed in PR #41.
- The re-review confirmed B35 and B36, and a second re-review confirmed B34 and B38. The review
  also confirmed B10 (one definition of the answer format), found by the health check and fixed
  here.

## Open items carried forward
None new. B35's note left one rare case as is (a capitalized "No." ending a sentence); the
pre-step-8 audit closed it with B49 (PR #47).
