# Proposal

## Why

The live stream (PR #70) works on the live site, but a demo hearing ends in milliseconds, so every event arrives in one burst. That leaves one thing unproven: that Render's proxy passes events through one by one instead of holding them back. The hearing page (#68) needs a demo hearing that visibly streams, and so do visitors. A short pause between the fake client's pieces of text, set on in the Docker image, gives both. Issue #71, step 10 part 3 of 6.

## What Changes

- The fake client gets a pace: a pause of `pace_s` seconds between the pieces of text it hands out, waited through an injected sleep function (`asyncio.sleep` by default). The default pace is 0, which keeps it exactly as it is today. The pace never changes the text, the usage numbers other than latency, the scripts or the record of calls. The real OpenRouter client is not touched.
- A new setting, `DEMO_PACE_S` (seconds, default 0), passed to the fake client when the app starts in demo mode. Startup refuses a value that is not a number, is negative, is not finite, or is above 1.
- The `Dockerfile` sets `ENV DEMO_PACE_S=0.1`. Render has no environment variables and an empty Docker Command, so the image's `ENV` and `CMD` apply on the live site with nothing to set there. Tests and `uv run` stay instant.
- At 0.1 s a demo hearing takes about 12 to 15 s in either mode (the four advocates in parallel, then the three judges in parallel; at most 148 pieces in a row on that path across seeds 0 to 29).
- Shutdown still stops a paced hearing at once, even in the middle of a pause, and it ends with `hearing_stopped` (a new test).
- Tests: `tests/conftest.py` clears `DEMO_PACE_S` with the other settings, and CI's test job sets a junk value for it, like the others. `docs/architecture.md` currently says "all eight of those settings" and "three of them invalid"; it becomes nine and four.
- Verification (`docs/verification/step-10-hearing-page.md`): the PR #70 live check, done on 3 Dec after merge, is recorded there; before merge, a local paced run is followed with `curl -N` to show the pieces arriving over time. The live paced check can only run after this merges, so its result goes in #72's PR.
- Docs: `docs/how-it-works.md`, `docs/roadmap.md`, `README.md` and `docs/architecture.md` wherever they describe settings or the fake client.
- Not in this change: the hearing page (#68), the page foundations (#72), any change to the real client or its time limits, and the true 15 s keep-alive check on the live site (step 13).

## Capabilities

### New Capabilities
None.

### Modified Capabilities
- `llm`: two added requirements: the fake client can pace its pieces through an injected sleep, and the `DEMO_PACE_S` setting sets the demo pace (default 0, range checked at startup, never used by the real client). One modified requirement, "Without a script, the fake client is unchanged": it also holds at any pace.
- `runner`: one modified requirement, "A crash or a shutdown ends every hearing with a final event": a new scenario, shutdown during a pause.

`hearing`, `stream`, `lineup`, `answers`, `outputs`, `case` and `prompts` are unchanged.

## Impact

- Code: `llm/fake.py` (the pace and the sleep), `llm/__init__.py` (`get_client` passes the pace), `config.py` (the setting), `Dockerfile` (one `ENV` line). The engine, the runner, the stream routes and the real client do not change.
- Tests: `tests/test_llm_fake.py`, `tests/test_offline_settings.py`, `tests/test_app.py`, `tests/test_runner.py`, `tests/conftest.py`; a check that the `Dockerfile`'s value loads as a valid setting. No timing measurements: a recording sleep counts the pauses.
- CI: one new junk value in the test job's environment. The docker job is unchanged; it now also proves the image's `DEMO_PACE_S` is accepted, because the app does not start (and `/healthz` fails) if it is not.
- APIs: none. No new dependencies.
- Risk: a paced demo hearing holds one of the `MAX_RUNNING_HEARINGS` slots (3) for about 14 s instead of milliseconds, so a busy live site refuses starts sooner (503 with `Retry-After: 30`, longer than one hearing). The proposal for PR #70 said a demo hearing takes milliseconds; that line is history, and the docs that still say so are updated here.
- No prompt text changes, so `PROMPT_VERSION` stays.
