# Case pack

**What it delivered:** the official case pack adopted word for word. `docs/case-pack.md`
replaced the draft dossier; `case.py` holds its data (PR #33, prompts v3); the prompts follow its
flow and answer formats, with `outputs.py` as the one format definition (PR #36, prompts v4); and
tests check that every text sits in its own place, in order (PR #37).

## Planning
| PR | Issue | Milestone | OpenSpec change |
|---|---|---|---|
| [#33](https://github.com/SZ-io/Verdikt/pull/33) | [#22](https://github.com/SZ-io/Verdikt/issues/22) | Case pack | `adopt-case-pack-data`, archived in [`2026-12-01-adopt-case-pack-data/`](../../openspec/changes/archive/2026-12-01-adopt-case-pack-data/) |
| [#36](https://github.com/SZ-io/Verdikt/pull/36) | [#23](https://github.com/SZ-io/Verdikt/issues/23) | Case pack | `case-pack-prompts-v4`, archived in [`2026-12-01-case-pack-prompts-v4/`](../../openspec/changes/archive/2026-12-01-case-pack-prompts-v4/) |
| [#37](https://github.com/SZ-io/Verdikt/pull/37) | [#35](https://github.com/SZ-io/Verdikt/issues/35) | Case pack | None (bug fix, B28) |

## Branches, PRs and merges
| PR | Branch | Merge commit | Date |
|---|---|---|---|
| #33 | `feat/case-pack-data` | `c35b175` | 2026-12-01 |
| #36 | `feat/case-pack-prompts-v4` | `c5f615c` | 2026-12-01 |
| #37 | `fix/b28-ordered-fidelity` | `fa5223a` | 2026-12-01 |

## Checks at merge
- Tests (PR descriptions): #33 324 passed; #36 345 passed; #37 355 passed.
- CI: `test` and `docker` passed on all three.

## Review
- PR #33: the review found B27 (the judge prompt did not say the profile draws on three books),
  fixed in PR #33, and B28 (the fidelity tests would not catch reordered texts), fixed in PR #37.
  PR #33 also fixed B26 from the review of PR #32.
- PR #36: the review found B29 (some text still described the old flow) and B30 (a spec scenario
  asked for a word limit on the Verdict line), both fixed in PR #36.
- PR #37: the review confirmed B28: swapping two middle facts, two open questions, two judge
  questions, or two advocate profile parts each fails the new tests.

## Open items carried forward
B10 (one definition of the answer format): the definition was created here (#36); the checker
that follows it came in step 7 (PR #41).
