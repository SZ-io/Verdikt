# Step 10: Hearing page

**What it delivered:** step 10 is three pull requests. So far, the design mockup of the hearing
page (#66): a static HTML mockup with its labels fixed to the case pack, desktop and phone
screenshots, and the event-to-page contract, in `docs/design/`. Docs only. Still to come: the
routes and live stream (#67) and the page itself (#68).

## Planning
| PR | Issue | Milestone | OpenSpec change |
|---|---|---|---|
| [#69](https://github.com/SZ-io/Verdikt/pull/69) | [#66](https://github.com/SZ-io/Verdikt/issues/66) Hearing page mockup | Step 10: Hearing page | None (design and docs only) |
| To come | [#67](https://github.com/SZ-io/Verdikt/issues/67) Hearing routes and live stream | Step 10: Hearing page | `hearing-stream` (planned) |
| To come | [#68](https://github.com/SZ-io/Verdikt/issues/68) Hearing page | Step 10: Hearing page | `hearing-page` (planned) |

## Branches, PRs and merges
| PR | Branch | Merge commit | Date |
|---|---|---|---|
| #69 (mockup) | `docs/hearing-page-mockup` | Merge: see PR #69 | See PR #69 |

## Checks at merge
- Mockup PR: the test count and ruff results are in the PR description (no code changed). CI at
  merge: see PR #69.
- The mockup was opened in headless Chrome in all eleven of its states; each speaker state
  (waiting, speaking, retrying, done, failed, not given, stopped) shows where expected. The
  screenshots were taken the same way.

## Review
- Mockup PR: the survey compared the draft (made outside the repo) with `case.py`,
  `outputs.py`, `hearing/events.py`, the engine and the runner, and fixed every difference in
  the PR (listed in its description): role lines, judge labels, verdicts, the count and its
  label, the section headings, a "stopped" state, the usage line and the contract table.
- Independent review of PR #69: found B92 (medium: after an `auth` or `credit` failure the
  contract left the failing speaker in "Retrying"; it now shows "Failed", and no card is left
  "Speaking" or "Retrying" when a hearing fails or stops), B93 (minor: a speaker cancelled
  mid-turn does get `attempt_failed` with outcome `cancelled`; only one that never started
  depends on the end), B94 (minor: the "Ruling not given" sample counted two calls for two
  models with a repair each; now four) and B95 (minor: Jon's sample stated a prediction as
  certain; now labeled as his guess). All fixed in PR #69. The re-taken
  screenshots were pixel-identical, so none changed. B12 was moved to #67 in this PR.
- Re-check of PR #69: passed (ready to merge), no new findings. B92-B95 confirmed fixed. B12
  moved to #67; B87 and B91 carried forward to #67.

## Open items carried forward
- B87 (`SINGLE_MODELS` with one entry accepted at startup) and B91 (the ticked B83-B85 still
  listed under "Open"): Fix at #67.
- B12 (measured response time includes waiting between retries): Fix at #67 (added to its
  "Bugs fixed" list).
- The screenshot of a real hearing for the README (B41): after #68.
