# Step 9: Saving hearings

**What it delivered:** step 9 is four pull requests (#27): every hearing that ends is saved, so it
can be reopened without running it again. So far, the B50 fix (#82): a checked answer
(`ParseResult`) refuses contradictory states before any hearing is saved, so a saved hearing can
never load one. Next: saving every ended hearing (#83), reopening a saved hearing and exporting it
as JSON (#84), and the past hearings page (#85).

## Planning
The plan comes from a read-only survey on 9 Dec, after step 10 (PR #81) merged. It split step 9
into four issues and recorded the owner's decisions in umbrella #27 (events, result and summary
columns in one table; saved once, when a hearing ends, in every end state; sync SQLModel with
`create_all`; SQLite locally and in CI, Postgres on Render; the app works as today without
`DATABASE_URL`).

| PR | Issue | Milestone | OpenSpec change |
|---|---|---|---|
| [#86](https://github.com/SZ-io/Verdikt/pull/86) | [#82](https://github.com/SZ-io/Verdikt/issues/82) B50: a ParseResult refuses contradictory states | Step 9: Saving hearings | None (bug fix B50: the code now matches its design) |

## Branches, PRs and merges
| PR | Branch | Merge commit | Date |
|---|---|---|---|
| #86 (B50 fix) | `fix/parse-result-states` | Merge: see PR #86 | See PR #86 |

## Checks at merge
- B50 PR: 997 tests pass offline (988 on main before it), with `ruff check` and
  `ruff format --check`; 122 Node tests pass. CI at merge: see PR #86. `PROMPT_VERSION` is
  unchanged (no prompt text changed).
- What changed: one after-validator on `ParseResult` (`src/verdikt/answers/results.py`). A
  result is refused when it has errors and an answer, neither, an answer in the other known
  format, or an error code among the warnings (or the reverse). Each refusal says what is wrong
  in one plain sentence. `parse()` already built only valid results, so the parser, the engine
  and the committed event fixtures are unchanged.
- Tests (`tests/test_answers.py`): five valid states load (an answer, an answer with a warning,
  a ruling, errors, errors with no labels), and one test per refused state. With the validator
  removed, the four refusal tests fail (checked once, then restored). Every existing test passes
  unchanged, the storage round trips included.
- The same PR records PR #81's live check in
  [step-10-hearing-page.md](step-10-hearing-page.md) ("Live checks"), with its two screenshots.

## Review
- Independent review of PR #86: to do.

## Open items carried forward
- B50: fixed in PR #86; ticked only after the re-check confirms it.
- B131 (how-it-works still listed the checked answers and the count on the website as not
  built): found in this PR's build and fixed in PR #86; ticked only after the re-check confirms it.
- B126 (HEAD gets 405 on the pages and `/healthz`): open, fix at step 11.
