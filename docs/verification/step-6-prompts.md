# Step 6: Prompts

**What it delivered:** `prompts.py`, everything each character and judge is told, built from the
case data: a fixed system message and a per-turn user message, code-written blocks around each
speech so no speech can pose as another speaker, a JSON answer for judges, lengths and token
limits per turn in one table, and `PROMPT_VERSION` v1 guarded by a fingerprint test. The case pack changed the flow and formats later (PRs #33
and #36, see [case-pack.md](case-pack.md)).

## Planning
- Issue: [#11](https://github.com/SZ-io/Verdikt/issues/11), milestone "Step 6: Prompts".
- OpenSpec change: none.

## Branch, PR and merge
- Branch `feat/prompts`, PR [#12](https://github.com/SZ-io/Verdikt/pull/12), merge commit `bc3a723`, 2026-10-20.

## Checks at merge
- Tests: 186 passed. No count was recorded; this one comes from running pytest at the merge
  commit.
- CI: `test` and `docker` passed.

## Review
The first review of step 6 found five bugs, all fixed in PR #12 ("Review fixes" in the PR):
- B1: a speech could fake another speaker's turn; each speech now sits in its own code-written
  block, and any "<" inside it is made harmless.
- B2: some safety rules were tested only indirectly; direct tests were added.
- B3: two comments disagreed about the `max_tokens` limit.
- B4: a speech record could be created in an impossible state; such records are refused.
- B5: prompt sections did not follow the dossier's order.

B6 (a judge's hidden thinking could use up the room for its answer) was found by reading the
prompts and also fixed in PR #12.

## Open items carried forward
None recorded at merge.
