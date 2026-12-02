# Docs foundation

**What it delivered:** a README for graders and visitors (PR #45), a one-page project intent
(PR #48), and decision records for eight key decisions in `docs/adr/`, replacing the early
decision notes (PR #49). Docs only.

## Planning
| PR | Issue | Milestone | OpenSpec change |
|---|---|---|---|
| [#45](https://github.com/SZ-io/Verdikt/pull/45) | [#42](https://github.com/SZ-io/Verdikt/issues/42) | Docs foundation | None (docs only) |
| [#48](https://github.com/SZ-io/Verdikt/pull/48) | [#43](https://github.com/SZ-io/Verdikt/issues/43) | Docs foundation | None (docs only) |
| [#49](https://github.com/SZ-io/Verdikt/pull/49) | [#38](https://github.com/SZ-io/Verdikt/issues/38) | Docs foundation | None (docs only) |

## Branches, PRs and merges
| PR | Branch | Merge commit | Date |
|---|---|---|---|
| #45 | `docs/readme` | `601d5c1` | 2026-12-02 |
| #48 | `docs/intent` | `f84429b` | 2026-12-02 |
| #49 | `docs/adrs` | `29d9839` | 2026-12-02 |

## Checks at merge
- Tests (PR descriptions): #45 458 tests; #48 468 passed; #49 468 passed.
- CI: `test`, `docker` and `secrets` passed on all three.

## Review
- PR #45: the review found B39 (the fake demo described wrongly), B40 ("Run it locally" suggested
  a hearing runs locally), B41 (no screenshot and no cost and safety limits) and B42 (advocates
  said to write in parallel); the re-review found B43 (the demos said to run hearings). All fixed
  in PR #45 and confirmed by the re-review.
- PR #48: the review found B55 (two steps paired with the wrong PR) and B56 (one repair request
  assumed to always fix an answer), both fixed in PR #48 and confirmed by the re-review.
- PR #49: the review found B57–B61, citation errors in the decision records, all fixed in PR #49
  and confirmed by the re-review.

## Open items carried forward
None. The screenshot from B41 is marked planned for step 10.
