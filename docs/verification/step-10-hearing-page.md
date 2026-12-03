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
  Independent review: see PR #69.

## Open items carried forward
- B87 (`SINGLE_MODELS` with one entry accepted at startup) and B91 (the ticked B83-B85 still
  listed under "Open"): Fix at #67.
- B12 (measured response time includes waiting between retries): Fix at step 10; not yet in
  #67's or #68's list.
- The screenshot of a real hearing for the README (B41): after #68.
