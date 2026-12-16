# 0010. An in-memory hearing runner in a single process

- **Status:** Accepted
- **Date:** 2026-12-03 (PR [#60](https://github.com/SZ-io/Verdikt/pull/60), issue
  [#53](https://github.com/SZ-io/Verdikt/issues/53))

## Context

The hearing engine ([0009](0009-how-a-hearing-handles-failure.md)) runs one hearing when someone
calls it and waits. The live page (step 10) needs more. A hearing has to run in the background,
be found again by an id and be followed by readers who may join late or leave. It also has to
keep running when the browser closes, and only a few may run at once. The site is hosted on
Render's free plan ([0002](0002-render-hosting.md)): one instance with 512 MB of memory, which
redeploys on every merge and sleeps after about 15 minutes with no incoming requests. Saving
hearings is step 9, after the page. The step 8 survey for issue #53 set the rules below
(decisions D1 to D11).

## Decision

- **One runner per app, in memory.** The app's lifespan creates one `HearingRunner` (in
  `runner.py`), with the settings, one model client and one model catalog. Each hearing runs as
  its own asyncio task, and its id is `uuid4().hex`.
  *Note, 2026-12-16 (PR for #109):* the app now has one runner per kind of hearing, offline always
  and real when a key is set ([0012](0012-real-and-offline-hearings.md)). Each has its own client,
  settings, limit and memory of 20 ended hearings. It is still one process.
- **One shared event log per hearing.** Each reader keeps its own position in the log. A late
  reader gets every event from the start, nothing is dropped, and the engine never waits for a
  reader.
- **A limit, with no queue.** At most `MAX_RUNNING_HEARINGS` hearings run at once (default 3).
  A start over the limit is refused at once with a clear message.
- **Bounded memory.** The last 20 hearings that ended stay in memory; the oldest is dropped
  first.
- **A clean shutdown.** New starts are refused and running hearings are cancelled. After about
  5 s each one is marked stopped and gets a final event, so every reader ends. Then the client
  is closed.
- **A single process.** The Dockerfile runs one uvicorn process, with no `--workers`, and a
  comment says why: every request must reach the process whose memory holds the hearing.

## Alternatives considered

- Several worker processes sharing hearings through a broker such as Redis: rejected. It
  needs one more service, which costs money on Render, and more parts to test, for a course
  demo that runs a few hearings at a time.
- A queue for starts over the limit: rejected. A visitor would wait with no feedback, and a
  queue needs its own limit.
- A bounded queue per reader instead of one shared log: rejected. A late reader would get
  nothing from the past, and a full queue must either drop events or make the hearing wait.

## Consequences

- Good: small and testable offline. Every rule is tested with the fake client, with no
  extra service.
- Good: a page closing never stops a hearing, and a slow reader never slows one.
- Bad: a restart or a redeploy loses every hearing in memory, running or ended, until step 9
  saves them.
  *Note, 2026-12-10 (PR for #83):* ended hearings are now saved to a database when
  `DATABASE_URL` is set ([0011](0011-saving-hearings.md)). A restart still loses running
  hearings, and the site can't reopen a saved one until #84. Saved, but not reopened yet.
  *Note, 2026-12-10 (PR for #84):* a saved hearing now reopens from its link after a restart
  ([0011](0011-saving-hearings.md)'s note); running hearings are still lost.
- Bad: one process limits how far the site can scale. More processes would need shared storage
  first.
- Bad: Render's free instance sleeps after about 15 minutes with no incoming requests. Fake
  hearings take seconds. A real hearing (step 13) that no one is watching could be stopped by
  the instance going to sleep.
