# Docs foundation

**What it delivered:** a README for graders and visitors (PR #45), a one-page project intent
(PR #48), and decision records for eight key decisions in `docs/adr/`, replacing the early
decision notes (PR #49), and this verification evidence for every finished piece of work
(PR #50). Then, after step 8 and the refactor, `docs/architecture.md`: the engineer's map of the
code and its tests, with seven new tests for the two import rules it states (PR #65). Docs only,
apart from that one test file.

## Planning
| PR | Issue | Milestone | OpenSpec change |
|---|---|---|---|
| [#45](https://github.com/SZ-io/Verdikt/pull/45) | [#42](https://github.com/SZ-io/Verdikt/issues/42) | Docs foundation | None (docs only) |
| [#48](https://github.com/SZ-io/Verdikt/pull/48) | [#43](https://github.com/SZ-io/Verdikt/issues/43) | Docs foundation | None (docs only) |
| [#49](https://github.com/SZ-io/Verdikt/pull/49) | [#38](https://github.com/SZ-io/Verdikt/issues/38) | Docs foundation | None (docs only) |
| [#50](https://github.com/SZ-io/Verdikt/pull/50) | [#44](https://github.com/SZ-io/Verdikt/issues/44) | Docs foundation | None (docs only) |
| [#65](https://github.com/SZ-io/Verdikt/pull/65) | [#39](https://github.com/SZ-io/Verdikt/issues/39) | Docs foundation | None (docs, plus a test-only file; no behavior change) |
| [#106](https://github.com/SZ-io/Verdikt/pull/106) | [#105](https://github.com/SZ-io/Verdikt/issues/105) | None | None (docs only) |

## Branches, PRs and merges
| PR | Branch | Merge commit | Date |
|---|---|---|---|
| #45 | `docs/readme` | `601d5c1` | 2026-12-02 |
| #48 | `docs/intent` | `f84429b` | 2026-12-02 |
| #49 | `docs/adrs` | `29d9839` | 2026-12-02 |
| #50 | `docs/verification` | Merge: see PR #50 | See PR #50 |
| #65 | `docs/architecture` | Merge: see PR #65 | See PR #65 |
| #106 | `claude-md-short-105` | Merge: see PR #106 | See PR #106 |

## Checks at merge
- Tests (PR descriptions): #45 458 tests; #48 468 passed; #49 468 passed; #50 468 passed.
- CI: `test`, `docker` and `secrets` passed on #45, #48 and #49. #50: CI at merge: see PR #50.
- #65: 701 tests pass locally (694 before; 7 new in `tests/test_architecture.py`). Ruff lint and
  format check pass. CI at merge: see PR #65.

## Review
- PR #45: the review found B39 (the fake demo described wrongly), B40 ("Run it locally" suggested
  a hearing runs locally), B41 (no screenshot and no cost and safety limits) and B42 (advocates
  said to write in parallel); the re-review found B43 (the demos said to run hearings). All fixed
  in PR #45 and confirmed by the re-review.
- PR #48: the review found B55 (two steps paired with the wrong PR) and B56 (one repair request
  assumed to always fix an answer), both fixed in PR #48 and confirmed by the re-review.
- PR #49: the review found B57–B61, citation errors in the decision records, all fixed in PR #49
  and confirmed by the re-review.
- PR #50: B62 (B48's stale "awaiting review") and B63 (ticked bugs under "Open") were found while
  writing the files; both were fixed in PR #50 and confirmed by its review. The review found B64
  (a verification file cannot hold its own merge commit, and PR #50 had no entry), fixed in PR #50
  by the rule in [README.md](README.md#when-a-file-is-written). Later review rounds: see PR #50.
- PR #65: the survey for #39 found B86 (five ADRs still named the single-file modules removed
  by the refactor), fixed in PR #65, and B87 (a one-entry `SINGLE_MODELS` setting is accepted at
  startup), carried forward. It also found two CLAUDE.md lines still saying every hearing uses
  seven distinct models, fixed in PR #65. The independent review found B88 (CI set junk values
  for only five of the eight settings the test fixture clears), B89 (the speaker's-turn diagram
  left out a failed repair call) and B90 ("two new tests" where there are seven), all minor
  (docs and CI), all fixed in PR #65. It also added a note to B87 (a check on the setting must
  count distinct ids). The re-check passed (ready to merge): B86 and B88-B90 confirmed fixed. It
  found B91 (the ticked B83-B85 still listed under "Open"), carried forward. The three Mermaid
  diagrams in `docs/architecture.md` were checked visually on GitHub and render.

## Open items carried forward
- The screenshot from B41 is marked planned for step 10.
- B87 (`SINGLE_MODELS` with one entry accepted at startup): Fix at step 10 (#28).
- B91 (the ticked B83-B85 still listed under "Open" in `docs/bug-report.md`): Fix at the next
  PR that touches that file.

## CLAUDE.md under 200 lines (#105, PR #106)

**What it delivered:** CLAUDE.md went from 210 to 177 lines (`wc -l`), because the lecturer wants
it under 200. Docs only: no UI change, no Safari check needed.

- **Compared before replacing:** a word-by-word diff of the old and the new file. Every file and
  folder name, setting name, rule, number and command is still there. The only differences, all
  intended:
  - lines joined, reflowed or moved next to related ones;
  - the how-it-works, roadmap and bug-report rules moved from "Workflow" into "Definition of done
    for each PR", said once;
  - the repeated `PROMPT_VERSION` line in "Spec workflow" and the repeated debate line in
    "Approach and scope" removed (each rule is still stated once elsewhere);
  - batch mode now says "A batch mode (step 12) was planned, then skipped.";
  - "behaviour" is now "behavior".
- **Who reads CLAUDE.md:** no test or workflow reads it. The docs that link to it, name its
  sections or quote it are still right, so none changed.
- **Checks:** 1515 pytest and 158 Node tests pass, the same as on main; `ruff check` and
  `ruff format --check` clean. CI at merge: see PR #106.
- Independent review: skipped by owner (docs-only; word-by-word diff checked in the build).
- **Carried forward to the step 11 PR:** the README, `docs/roadmap.md` and `docs/intent.md` still
  list batch mode as planned or optional. They were out of date before this PR.
