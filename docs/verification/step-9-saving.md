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
- Independent review of PR #86: one finding, B132 (Low, docs only: PR #81's live-check entry
  said more than its two screenshots show). B50 and B131 confirmed fixed; all four refused
  states are also refused when loaded from JSON and inside a saved `hearing_finished` event.
  B132 fixed in PR #86 (the entry says which parts are the owner's report, issue #82, and each
  screenshot is captioned by what it shows).
- Re-check of PR #86 (Sonnet): B132 confirmed fixed; no new findings. Ready to merge.
- Safari check: not needed (no change to the pages in this PR).

## Open items carried forward
- B50: fixed in PR #86, confirmed by the review.
- B131 (how-it-works still listed the checked answers and the count on the website as not
  built): found in this PR's build, fixed in PR #86, confirmed by the review.
- B132 (the live-check entry said more than its screenshots show): fixed in PR #86, confirmed by
  the re-check.
- B126 (HEAD gets 405 on the pages and `/healthz`): open, fix at step 11.
