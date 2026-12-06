# Design

## Context

See proposal.md (Why). Today `FakeClient.stream` cuts its text into 16-character pieces (`_split_into_pieces`) and yields them back to back, so a demo hearing finishes in milliseconds. The app makes its one client in the lifespan through `get_client(settings)`: `FakeClient()` with no key, `OpenRouterClient(key)` with one. `OpenRouterClient` already takes injected `sleep` and `clock` functions for its retry waits (B12), so tests never measure time.

Render has no environment variables and an empty Docker Command (checked by the owner on 3 Dec, recorded in `docs/verification/step-10-hearing-page.md`), so the image's `ENV` and `CMD` are what runs live.

Measured on main with the unpaced fake client, seeds 0 to 29: the longest advocate answer is 69 pieces in multi mode (68 single), the longest ruling 80 (77), and the longest advocate-then-judge path 148 pieces (145). A hearing has 444 to 512 events.

## Goals / Non-Goals

**Goals:**
- A demo hearing on the live site streams visibly, for about 12 to 15 s, with no setting on Render.
- Tests, `uv run` and the offline demos stay instant.
- Tests check the pace by counting calls to an injected sleep, never by measuring time.

**Non-Goals:**
- Pacing or slowing the real client, or changing its time limits.
- Making the pace look like a real model (variable speed, a long first-token wait).
- Choosing the pace per hearing or per visitor.

## Decisions

### D1. The pause sits between pieces, in one place
One small helper in `fake.py` hands out a text's pieces and awaits `sleep(pace_s)` between one piece and the next, only when `pace_s > 0`. The normal answer, a scripted `Reply` and a `Fail`'s `after_text` all go through it, so a scripted failure in a paced test behaves like an unscripted answer. `Hold` is unchanged: it waits on its event, then its next step is paced as usual.

No pause before the first piece or after the last: N pieces give exactly N - 1 pauses (an easy count to test), the first text appears at once, and a scripted failure is raised right after its last piece. Alternative: a pause before every piece (simpler loop, but one extra pause per answer and a delay before anything shows). Rejected.

`latency_s` in the usage is still measured with `time.monotonic()` from the start of the call, so a paced answer reports the time it really took (about 7 s per speaker at 0.1 s). That is honest for a simulated answer, and the fingerprint test of the unscripted fake client (`tests/test_llm_fake.py`) covers text and fixed usage fields only, so it stays the same.

### D2. The sleep is injected, as in the real client
`FakeClient(script=None, *, pace_s=0.0, sleep=asyncio.sleep)`. Tests pass a recording sleep (`async def sleep(s): calls.append(s)`), or one that waits on an `asyncio.Event` to hold a hearing in the middle of a pause. Alternative: monkeypatching `asyncio.sleep` (it would catch every sleep in the process, the engine's and the test's included). Rejected. The client refuses a negative or non-finite `pace_s` with a `ValueError` at creation, since tests and demos build it directly, not only through settings.

### D3. The setting: 0 to 1 s, checked by Pydantic
`demo_pace_s: float = Field(default=0.0, ge=0, le=1, allow_inf_nan=False)` in `config.py`. Pydantic refuses `junk` (not a number), `-0.1`, `1.5`, and with `allow_inf_nan=False` also `nan` and `inf` (a `nan` passes `ge`/`le` checks otherwise, since every comparison with it is false). The lifespan loads `Settings()` before anything else, so a bad value stops the app from starting, as with `SINGLE_MODELS` (B87).

Why 1 s as the ceiling: at 1 s a demo hearing takes about 2.5 minutes and holds a running slot all that time; anything slower is a typo, not a demo. The setting stays in seconds, like the code's other time constants (`KEEPALIVE_S`, `SHUTDOWN_WAIT_S`).

### D4. Only the fake client gets the pace
`get_client` becomes `FakeClient(pace_s=settings.demo_pace_s)` in demo mode; the `OpenRouterClient(...)` line does not change. The offline demos (`demos/fake.py`, `demos/hearing.py`) build `FakeClient()` directly, so they stay instant whatever the setting.

### D5. The image sets the pace, not Render
`ENV DEMO_PACE_S=0.1` goes on its own line in the runtime stage of the `Dockerfile`, next to the existing `ENV`, with a comment. The repo stays the one place the live site's behavior is set (Render has no environment variables), and a local `docker run` behaves like the live site. `docker run -e DEMO_PACE_S=0 ...` turns it off. A test reads that line from the `Dockerfile` and loads its value through `Settings`, so the image cannot ship a value the app refuses.

### D6. Settings cleared in tests, junk in CI
`DEMO_PACE_S` joins `MODEL_SETTINGS` in `tests/conftest.py` (its comment widens to "settings that would make tests use real models, the internet, other pools, or a pace"), and `TERMINAL_VALUES` in `tests/test_offline_settings.py`. CI's test job sets `DEMO_PACE_S: junk`, an invalid value: if the fixture ever stopped clearing it, `Settings` would fail to load and the suite would fail. `docs/architecture.md` section 6 changes from "all eight of those settings ... three of them invalid" to nine and four.

## What was checked: no limit makes a paced hearing fail or run long

Both modes have the same shape (four advocates at once, then three judges at once) and the fake client never fails unless scripted, so what follows holds for multi and single alike. Checked in the code on main:

- **The real client's 120 s call deadline** (`OpenRouterClient`): not on this path; the fake client has no deadline.
- **The engine** (`hearing/engine.py`): no `wait_for`, `timeout` or deadline around a model call; each phase (the advocates, then the judges) runs its speakers in one `TaskGroup` (`_phase`). Nothing times out at 7 s per speaker.
- **The stream's keep-alive** (`KEEPALIVE_S = 15`): events arrive every 0.1 s, and the judges start as soon as the last argument is done, so the stream is never quiet that long. A keep-alive would not fail anything anyway.
- **The runner's limit** (`MAX_RUNNING_HEARINGS = 3`, no queue): a paced hearing holds its slot for about 14 s. A fourth start in that time gets 503 with `Retry-After: 30`, which is longer than a hearing, so a client that waits as told gets in. No hearing fails because of it.
- **Finished hearings kept** (20): unchanged.
- **Graceful shutdown, the runner** (`SHUTDOWN_WAIT_S = 5`): cancelling a task stuck in `asyncio.sleep` ends it at once, so a paced hearing is stopped well within the wait (the new runner scenario).
- **Graceful shutdown, uvicorn** (`--timeout-graceful-shutdown 10` in the `CMD`): on a redeploy, uvicorn waits up to 10 s for open connections before the lifespan stops the runner. A hearing started less than about 4 s before a redeploy outlives that wait, so its open stream is cut without `hearing_stopped`. This is the trade-off already written in the `Dockerfile` comment and the PR #70 verification; at 14 s it can now happen, where at milliseconds it could not. Redeploys are rare and the hearing is in memory only, so this is left as it is (step 9 and the page's "connection lost" banner in #68 cover it).
- **CI's docker job**: it builds the image and starts it with only `PORT` set, so `DEMO_PACE_S=0.1` from the image applies; it then polls `/healthz` for up to 20 s. `Settings` is loaded in the lifespan before uvicorn serves anything, so if the image's value were refused, `/healthz` would never answer and the job would fail. The job runs no hearing, so it is not slowed by the pace. Adding a paced hearing to it would add about 15 s to every CI run and check nothing the local `curl -N` run does not; not added.
- **CI's test job and local runs**: the pace defaults to 0, `conftest.py` clears the variable and the demos build their own client, so no test or demo waits.
- **Render's proxy**: not checkable before merge. Data flows every 0.1 s, so no idle timeout applies; the live check after merge (recorded in #72's PR) shows whether events arrive one by one.

## Risks / Trade-offs

- [The pace makes demo hearings hold a running slot 14 s] → 3 slots and `Retry-After: 30` (above); step 11 adds the per-visitor limits.
- [A redeploy can cut a paced hearing's open stream] → the documented trade-off above; the page's banner (#68) says the connection was lost.
- [A paced hearing's latencies look like a slow model] → every fake usage is marked `simulated`, and demo mode is marked on the page (#68).
- [Someone sets `DEMO_PACE_S` in Render later and forgets] → the range check caps it at 1 s; the verification file notes that Render's environment is empty.

## Migration Plan

Merging deploys the new image to Render (Auto-Deploy "On Commit"), with the pace on. Before merge, a local paced run is followed with `curl -N`, timestamping each line, to show the pieces arriving over time; it is recorded in the verification file. After merge, the live paced check is recorded in #72's PR. To roll back without a code change, set `DEMO_PACE_S=0` in Render's environment; otherwise revert the PR.
