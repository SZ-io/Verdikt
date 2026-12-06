# Step 10: Hearing page

**What it delivered:** step 10 is six pull requests (#28). So far, the design mockup of the
hearing page (#66): a static HTML mockup with its labels fixed to the case pack, desktop and
phone screenshots, and the event-to-page contract, in `docs/design/`. Docs only. Then the routes
and live stream (#67): `POST /hearings` and `GET /hearings/{id}/events` (Server-Sent Events),
with fixes for B12, B87 and B91. Then the demo pace (#71): the fake client pauses between pieces
of text (`DEMO_PACE_S`, 0.1 s in the Docker image), so a demo hearing visibly streams. Still to
come: the page foundations (#72), the page itself (#68) and the speaker filter (#73).

## Planning
| PR | Issue | Milestone | OpenSpec change |
|---|---|---|---|
| [#69](https://github.com/SZ-io/Verdikt/pull/69) | [#66](https://github.com/SZ-io/Verdikt/issues/66) Hearing page mockup | Step 10: Hearing page | None (design and docs only) |
| [#70](https://github.com/SZ-io/Verdikt/pull/70) | [#67](https://github.com/SZ-io/Verdikt/issues/67) Hearing routes and live stream | Step 10: Hearing page | `hearing-stream` |
| [#74](https://github.com/SZ-io/Verdikt/pull/74) | [#71](https://github.com/SZ-io/Verdikt/issues/71) Demo pace | Step 10: Hearing page | `demo-pace` |
| To come | [#72](https://github.com/SZ-io/Verdikt/issues/72) Page foundations | Step 10: Hearing page | None (look only, no behavior change) |
| To come | [#68](https://github.com/SZ-io/Verdikt/issues/68) Hearing page | Step 10: Hearing page | `hearing-page` (planned) |
| To come | [#73](https://github.com/SZ-io/Verdikt/issues/73) Speaker filter | Step 10: Hearing page | To be decided |

## Branches, PRs and merges
| PR | Branch | Merge commit | Date |
|---|---|---|---|
| #69 (mockup) | `docs/hearing-page-mockup` | Merge: see PR #69 | See PR #69 |
| #70 (routes and live stream) | `feat/hearing-stream` | Merge: see PR #70 | See PR #70 |
| #74 (demo pace) | `feat/demo-pace` | Merge: see PR #74 | See PR #74 |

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
- Live check of PR #70 after merge (3 Dec, on the live site, recorded in PR #74): `POST
  /hearings` returned 201 with a `Location` header and a body of exactly `{"id", "url"}`.
  `curl -N` on its events streamed ids 0 to 494 and ended with `hearing_finished`. The count's
  label was correct ("Count of rulings (not the court's verdict)"), and `client_attempts` was
  present in the usage. The headers seen at Render's edge were `content-type: text/event-stream`
  and `cache-control: no-cache`. `x-accel-buffering` was not shown, most likely consumed by
  Render's proxy. Unbuffered delivery was still unproven, because a demo hearing ended in
  milliseconds, so every event arrived at once whatever the proxy did; the demo pace (#71) was
  added to check it. The true 15 s keep-alive check on the live site moved to step 13.

### Demo pace (#71, PR #74)
- 777 tests pass offline (754 on main), with `ruff check`, `ruff format --check` and
  `openspec validate demo-pace --strict`. CI at merge: see PR #74. With CI's nine junk values
  exported, all 777 pass; with `DEMO_PACE_S` taken out of the `conftest.py` fixture (a scratch
  edit, reverted), 158 fail, so CI notices if the fixture stops clearing it. `PROMPT_VERSION` is
  unchanged (no prompt text changed). `git diff main` is empty for `src/verdikt/runner.py`,
  `src/verdikt/hearing/`, `src/verdikt/llm/openrouter.py` and `src/verdikt/prompts/`.
- No test measures time. A recording sleep counts the pauses; the shutdown test uses a sleep
  that never returns until cancelled, inside the hang guard, with a wait limit far beyond it.
- Tests per requirement (OpenSpec change `demo-pace`):
  - The fake client can pace its pieces: `tests/test_llm_fake.py` (N pieces give N - 1 calls of
    0.1; none at pace 0; a scripted `Reply` and a `Fail` with text before it are paced, and the
    failure keeps its kind; -1, `inf` and `nan` refused).
  - `DEMO_PACE_S` sets the demo pace: `tests/test_app.py` (default 0; 0, 0.1 and 1 accepted;
    `junk`, `-0.1`, `nan`, `inf` and `1.5` refused; the app does not start with -1; demo mode's
    client has pace 0.1; with a key, the real client and no pace; the `Dockerfile`'s `ENV
    DEMO_PACE_S` line loads as 0.1, and a scratch edit to 1.5 failed it, reverted),
    `tests/test_offline_settings.py` (a terminal value never reaches the tests).
  - Without a script, the fake client is unchanged: `tests/test_llm_fake.py` (the same pieces
    and usage apart from latency at pace 0.1; the unscripted fingerprint still matches).
  - Shutdown during a pause: `tests/test_runner.py` (multi and single; every advocate mid-pause;
    the hearing is "stopped", the reader's last event is `hearing_stopped` with reason shutdown,
    all four running attempts are cancelled, no task left running).
- Timeouts and limits, in both modes: reviewed in the change's design.md ("What was checked").
  Nothing times out a 14 s demo hearing: the real client's 120 s deadline is not on this path,
  the engine has no timeout around a call, events arrive every 0.1 s so the 15 s keep-alive never
  fires, a hearing holds one of three running slots for about 14 s (`Retry-After: 30` is
  longer), and the runner's shutdown cancels a pause at once (tested). uvicorn's 10 s graceful
  shutdown can now cut the stream of a hearing started in the last few seconds before a
  redeploy (the documented trade-off). CI's docker job is unchanged: it starts the image, whose
  `DEMO_PACE_S=0.1` applies, and `/healthz` answers only if the app accepted it; it runs no
  hearing (decided with the owner: a paced hearing there would add about 15 s to every run).
- Render: no environment variables and an empty Docker Command (checked by the owner on 3 Dec,
  above), so the image's `ENV DEMO_PACE_S=0.1` and its `CMD` apply on the live site.
- Local paced run before merge (`DEMO_PACE_S=0.1 uv run uvicorn verdikt.main:app`, then
  `POST /hearings` and `curl -N` on the events, each line stamped on arrival with
  `perl -MTime::HiRes=time -ne 'printf "%.3f %s", time, $_'`): both starts gave 201 with
  `Location` and `{"id", "url"}`; the stream had `text/event-stream`, `cache-control: no-cache`
  and `x-accel-buffering: no`.

  | Mode | Events | First to last | Largest gap | Arguments done | Last ruling |
  |---|---|---|---|---|---|
  | multi | 474 (ids 0-473) | 13.82 s | 0.104 s | +6.24 to +6.55 s | +13.82 s |
  | single | 470 (ids 0-469) | 13.84 s | 0.103 s | +6.05 to +6.76 s | +13.84 s |

  Events arrived in every one of the 14 seconds (13 to 49 a second), each run ending with
  `hearing_finished`. Locally there is no proxy, so this shows the app sends the pieces over
  time; whether Render passes them on one by one is the live check below.
- Live paced check: it can only run after merge (Render deploys from main), so its result is
  recorded in #72's PR.
- Bugs: B101 found during the build (the mockup's "Too busy" state hard-codes "about 60
  seconds"; the app sends `Retry-After: 30`), logged for #68. Nothing in this change.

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
- Independent review of PR #74: passed (ready to merge), 777 tests. One finding, B102 (low, docs
  only: the roadmap's step 10 row did not link PR #74, and B101's "Found" line named issue #71 as
  the PR). Fixed in PR #74 (8b359a3): the row now links PR #74 like the others, and B101 says
  "build of PR #74 (#71)".
- Re-check of PR #74: passed (ready to merge), no new findings. B102 confirmed fixed and moved to
  "Fixed" in `docs/bug-report.md`.

## Open items carried forward
- B100 (the proposal's 400 rule): fixed in PR #70, confirmed by the second re-check.
- The live-site `curl -N` check of PR #70: done on 3 Dec (above); unbuffered delivery still to
  be shown by the live paced check.
- B102 (the roadmap link and B101's wording): fixed in PR #74, confirmed by the re-check.
- PR #74: the OpenSpec archive as the last commit.
- The live paced check (events one by one through Render): after PR #74 merges, recorded in
  #72's PR.
- B101 (the mockup's fixed 60-second wait): #68.
- The 15 s keep-alive check on the live site: step 13.
- The screenshot of a real hearing for the README (B41): after #68.
