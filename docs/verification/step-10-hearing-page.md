# Step 10: Hearing page

**What it delivered:** step 10 is three pull requests. So far, the design mockup of the hearing
page (#66): a static HTML mockup with its labels fixed to the case pack, desktop and phone
screenshots, and the event-to-page contract, in `docs/design/`. Docs only. Then the routes and
live stream (#67): `POST /hearings` and `GET /hearings/{id}/events` (Server-Sent Events), with
fixes for B12, B87 and B91. Still to come: the page itself (#68).

## Planning
| PR | Issue | Milestone | OpenSpec change |
|---|---|---|---|
| [#69](https://github.com/SZ-io/Verdikt/pull/69) | [#66](https://github.com/SZ-io/Verdikt/issues/66) Hearing page mockup | Step 10: Hearing page | None (design and docs only) |
| [#70](https://github.com/SZ-io/Verdikt/pull/70) | [#67](https://github.com/SZ-io/Verdikt/issues/67) Hearing routes and live stream | Step 10: Hearing page | `hearing-stream` |
| To come | [#68](https://github.com/SZ-io/Verdikt/issues/68) Hearing page | Step 10: Hearing page | `hearing-page` (planned) |

## Branches, PRs and merges
| PR | Branch | Merge commit | Date |
|---|---|---|---|
| #69 (mockup) | `docs/hearing-page-mockup` | Merge: see PR #69 | See PR #69 |
| #70 (routes and live stream) | `feat/hearing-stream` | Merge: see PR #70 | See PR #70 |

## Checks at merge
- Mockup PR: the test count and ruff results are in the PR description (no code changed). CI at
  merge: see PR #69.
- The mockup was opened in headless Chrome in all eleven of its states; each speaker state
  (waiting, speaking, retrying, done, failed, not given, stopped) shows where expected. The
  screenshots were taken the same way.
- Routes and live stream PR: 754 tests pass offline (701 on main before it), with
  `ruff check`, `ruff format --check` and `openspec validate hearing-stream --strict`. CI at
  merge: see PR #70. `git diff main` is empty for `src/verdikt/runner.py`,
  `src/verdikt/hearing/engine.py` and `src/verdikt/prompts/`; `PROMPT_VERSION` is unchanged
  (no prompt text changed).
- Tests per requirement (OpenSpec change `hearing-stream`):
  - Started over HTTP with a mode only; 503 with `Retry-After`; demo mode only:
    `tests/test_stream.py` (multi and single starts, five bad bodies refused, a lineup that
    cannot be drawn gives 500, too busy, shutting down, 403 with a key set through the lifespan).
  - SSE unchanged, resume, not found, keep-alive, a client leaving: `tests/test_stream.py`
    (every event's id, type and data equal to the runner's events; headers; events while
    running; a crash ends with `hearing_stopped`; resume with no repeats or gaps; 400 for six
    bad `Last-Event-ID` values with no reader opened (19 and 5000 digits among them), 400 before
    404 for 5000 digits, 18 digits still accepted; 204 for N - 1 and N + 5; the 204 closes
    its reader; 200 for N - 3; a running hearing read up to date stays open; 404 for a never
    started and a dropped hearing; keep-alive with `KEEPALIVE_S` patched; the 15 s value;
    disconnect mid-hearing; 20 early disconnects with no error logged; `/openapi.json` builds and
    `/docs` answers).
  - Events only grow: `tests/test_event_fields.py` and `tests/data/event_fields.json` (13 types,
    212 paths). A scratch edit that removed a field and one that added a field without a
    default each failed it, with the path in the message; reverted.
  - Usage and attempts (B12): `tests/test_llm_openrouter.py` (a fake clock moved by a fake
    sleep: one attempt; a 5 s retry wait left out; a failure after a retry),
    `tests/test_llm_fake.py`, `tests/test_hearing.py` (every usage has `client_attempts` 1; old data
    without it reads back).
  - Two different single models (B87): `tests/test_lineup.py` and `tests/test_app.py` (the app
    does not start with one model, or the same model twice).
- FastAPI's built-in `fastapi.sse` was dropped during the build (design D6): in FastAPI 0.148
  it logged a `BrokenResourceError` traceback whenever a client left while events were queued.
  Under real uvicorn, 10 early disconnects gave 12 tracebacks; with our own response, 10 gave
  none, and the reply had `text/event-stream`, `Cache-Control: no-cache` and
  `X-Accel-Buffering: no`.
- `uvicorn --timeout-graceful-shutdown 10` was checked locally: the app started and stopped
  cleanly on SIGTERM. The image itself is built and checked by CI's docker job (no Docker on the
  build machine).
- Pre-merge: Render's environment `SINGLE_MODELS` must be unset or hold two or more different
  ids, or the app will not start (B87). Checked by the owner on 2026-12-03: Render has no
  environment variables set at all, so `SINGLE_MODELS` takes its default (two fake models) and
  there is no `OPENROUTER_API_KEY` (demo mode, so starting hearings is allowed). Also checked by
  the owner: Render's Docker Command field is empty, so Render runs the Dockerfile's `CMD`, with
  `--timeout-graceful-shutdown 10`; Auto-Deploy is "On Commit".
- Post-merge (Render deploys from main): `curl -N` the live site. `POST /hearings` should give
  201, and `GET /hearings/<id>/events` should show `text/event-stream`, `Cache-Control:
  no-cache` and `X-Accel-Buffering: no`, with the events arriving one by one. To be recorded
  here in a follow-up. The true 15 s keep-alive check on the live site moved to step 13.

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
- Independent review of PR #70: found B96 (medium: a `Last-Event-ID` of more than 4300 digits
  reached `int()`, which refuses it, and gave 500 with a traceback, even before the 404 of an
  unknown id; the header is now capped at 18 digits, so it gets 400), B97 (minor: the
  architecture doc linked to the change's spec, which the archive moves, and said the hearing
  page already shows the usage), B98 (minor: the README said a hearing cannot be run on the live
  site; over the API it now can) and B99 (minor: no test of `/docs`). All four fixed in PR #70,
  awaiting re-check. B12, B87 and B91 were confirmed by this review.
- Re-check of PR #70: confirmed B96-B99 fixed (b4b64bf). For B96, bad headers got 400 for both
  a known and an unknown id, before `int()` and before the id is looked up: through TestClient
  (19 digits, 5000 nines, 4301 zeros, an empty value, `+1`, `-0`, `0x1`, `1_0`, spaces, a tab, a
  newline) and through real uvicorn over a raw socket (19 and 5000 digits, an empty value,
  trailing spaces, non-ASCII digits), with no traceback in the log. 18 nines gives 204 on an
  ended hearing and 404 on an unknown one. With the old regex restored, three tests fail. B12, B87, B91 and B96-B99 are now under "Fixed" in `docs/bug-report.md`. It found
  B100 (minor, docs only: the change's proposal still stated the 400 rule without the 18-digit
  cap). Fixed in PR #70.
- Second re-check of PR #70: passed (ready to merge), no new findings. B100 confirmed fixed
  (14a4615) and moved to "Fixed" in `docs/bug-report.md`.

## Open items carried forward
- B100 (the proposal's 400 rule): fixed in PR #70, confirmed by the second re-check.
- The live-site `curl -N` check of PR #70: after merge.
- The 15 s keep-alive check on the live site: step 13.
- The screenshot of a real hearing for the README (B41): after #68.
