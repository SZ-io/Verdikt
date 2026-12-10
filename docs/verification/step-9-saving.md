# Step 9: Saving hearings

**What it delivered:** step 9 is four pull requests (#27): every hearing that ends is saved, so it
can be reopened without running it again. So far, the B50 fix (#82): a checked answer
(`ParseResult`) refuses contradictory states before any hearing is saved, so a saved hearing can
never load one. Then saving every ended hearing (#83): when `DATABASE_URL` is set, each hearing
is saved once when it ends, in every end state; it is saved, but not reopened yet. Next:
reopening a saved hearing and exporting it as JSON (#84), and the past hearings page (#85).

## Planning
The plan comes from a read-only survey on 9 Dec, after step 10 (PR #81) merged. It split step 9
into four issues and recorded the owner's decisions in umbrella #27 (events, result and summary
columns in one table; saved once, when a hearing ends, in every end state; sync SQLModel with
`create_all`; SQLite locally and in CI, Postgres on Render; the app works as today without
`DATABASE_URL`).

| PR | Issue | Milestone | OpenSpec change |
|---|---|---|---|
| [#86](https://github.com/SZ-io/Verdikt/pull/86) | [#82](https://github.com/SZ-io/Verdikt/issues/82) B50: a ParseResult refuses contradictory states | Step 9: Saving hearings | None (bug fix B50: the code now matches its design) |
| [#87](https://github.com/SZ-io/Verdikt/pull/87) | [#83](https://github.com/SZ-io/Verdikt/issues/83) Save every ended hearing | Step 9: Saving hearings | `save-hearings` (new `storage` spec; `runner` delta) |

## Branches, PRs and merges
| PR | Branch | Merge commit | Date |
|---|---|---|---|
| #86 (B50 fix) | `fix/parse-result-states` | Merge: see PR #86 | See PR #86 |
| #87 (saving) | `feat/save-hearings` | Merge: see PR #87 | See PR #87 |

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

## Saving every ended hearing (#83, PR #87)

### Planning
- Decisions from the survey in umbrella #27, refined in the OpenSpec change `save-hearings`
  (proposal, design D1-D10, the new `storage` spec and a `runner` delta), approved by the
  owner before the build. Built in two halves with a stop and report between them.
- The owner's additions at the stop: CI's junk `DATABASE_URL` is never a Postgres URL; loaded
  times are UTC-aware; a malformed `DATABASE_URL` gives storage `error`, never a crash; a hearing
  that ends late, after shutdown saved it as stopped, is saved exactly once; docs say "saved, but
  not reopened yet (#84)"; `simulated` comes from the hearing page's own source
  (`settings.demo_mode`); Render's shutdown delay (30 s by default, render.com, "How Render
  handles zero-downtime deploys") keeps `SAVE_WAIT_S = 5`.

### Checks at merge
- 1114 tests pass offline (997 on main before), also with `DATABASE_URL` set to CI's junk value;
  `ruff check` and `ruff format --check` clean; 122 Node tests pass. CI at merge: see PR
  #87. `PROMPT_VERSION` is unchanged (no prompt text changed).
- The Docker image was not built on the build machine (Docker was not running); CI's `docker`
  job builds it and checks `/healthz` on the PR.
- Checked with a mutation each: with `redact` disabled, the three password tests fail; with the
  runner's once-only guard removed, the late-finish test fails (both restored). The tests added
  for B136, B139 and B140 were each run without their fix first, and failed.
- By hand, with `uv run uvicorn verdikt.main:app` on the build machine: with no `DATABASE_URL`,
  `/healthz` gave `{"status":"ok","storage":"off"}`; with a SQLite file it gave `"on"`, and a demo
  hearing started with `POST /hearings` was in the file as `finished`, 485 events, ruling counts
  `{"JUSTIFIED": 2, "NOT JUSTIFIED": 1, "not given": 0}`, `simulated` 1, `events` 68 254 and
  `result` 27 425 characters; with a SQLite file in a missing folder it gave `"error"`, and the
  `STORAGE ERROR` line was in uvicorn's output.
- Row size: a demo hearing (seeds 1-3) is about 470-500 events, `events` 66-70 kB and `result`
  27-28 kB, so about 95 kB per row.

### What changed
- New `src/verdikt/storage/`:
  - `db.py`: the URL (`postgres://` and `postgresql://` to `postgresql+psycopg`; SQLite files as
    they are; any other scheme and in-memory SQLite refused), the engine with every wait capped
    at 5 s, `hidden_url` and `redact`;
  - `models.py`: the `hearings` table, 18 columns (design D2);
  - `store.py`: `HearingStore` (save, load, close), `row_from`, `SavedHearing`, `EventLog`, and
    `open_store` (off, on, error).
- `config.py`: `DATABASE_URL` (`SecretStr | None`). `.env.example`: a SQLite example.
- `runner.py`: `EndedHearing` and `HearingSaver`; `_end`, the one place a hearing ends, hands it
  to the saver once in a worker thread; `aclose()` then waits at most `SAVE_WAIT_S = 5` s for
  pending saves.
- `main.py`: the lifespan opens the store and closes it between the runner and the client;
  `/healthz` adds `"storage"`.
- Dependencies: `sqlmodel` 0.0.50 and `psycopg[binary]` 3.3.10 (SQLAlchemy 2.1.10).
- Tests: new `tests/test_storage.py`; storage tests in `tests/test_runner.py` and
  `tests/test_app.py`; the database rule in `tests/test_architecture.py`; the storage names in
  `tests/test_packages.py`; conftest's `CLEARED_SETTINGS` adds `DATABASE_URL`, and CI sets
  `DATABASE_URL: junk-database-url-for-ci`.
- Docs: ADR 0011 and a dated note in ADR 0010; architecture.md; a "Saving hearings" section in
  how-it-works.md; README; SECURITY.md; CLAUDE.md's layout; intent.md; the roadmap; the mockup's
  404 line; issue #83's wording.

### Review
- Independent review of PR #87: B133 and B134 confirmed fixed; three Low findings, B136 (a
  password with an unencoded "@" partly logged), B137 (a shutdown test released its held save
  only after the assert) and B138 (this file did not say a Safari check was not needed).
- First re-check: B136, B137 and B138 confirmed fixed; two new findings, B139 (Medium: a
  password in the URL's query logged in full) and B140 (Low: a working URL with an "@" in its
  path or query refused).
- Second re-check: B139 and B140 confirmed fixed; two new Low findings, B141 (a password with an
  unencoded "/" and "@" accepted, and its tail logged) and B142 (a URL with a query but no path
  can log part of a query password). Both deferred by owner: they need a hand-written
  `DATABASE_URL` with unencoded special characters in the password, and the owner only pastes
  Render's URL, which is percent-encoded.
- Result: B133, B134 and B136-B140 fixed in PR #87; B141 and B142 deferred by owner.
- Safari check: not needed (no change to the pages in this PR).

### Open items carried forward
- B133 (empty ruling counts saved as the JSON text `'null'`) and B134 (a time in another zone
  saved as a different moment): found by the new tests and fixed in this PR before release;
  confirmed fixed by the review of PR #87 (moved to "Fixed" in docs/bug-report.md).
- B135 (the not-found page says hearings are kept in memory only): open, fix at #84.
- B141 and B142 (hand-written URLs with unencoded special characters in the password): open,
  deferred by owner.
- B126 (HEAD gets 405 on the pages and `/healthz`): open, fix at step 11.
