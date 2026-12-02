# 0001. Python and FastAPI

- **Status:** Accepted
- **Date:** 2026-10-19 (PR [#2](https://github.com/SZ-io/Verdikt/pull/2))

## Context

The project needs a web server that calls several language models, streams their answers to
the browser, checks every answer and stores finished hearings. The project's chosen focus is
"FastAPI/Python with DevOps depth" ([`CLAUDE.md`](../../CLAUDE.md), Approach and scope), and
"Backend quality is the focus" (CLAUDE.md, Stack). The first decision note recorded it in one
line: "using python and FastAPI for this project".

## Decision

Python 3.12+, managed with uv, with FastAPI, Pydantic v2 to validate every model output, async
httpx for the model calls and pydantic-settings for configuration. The frontend is
server-rendered HTML with vanilla JS or HTMX, not React. The skeleton (one page, `/healthz`,
Docker, CI) was built first, in PR #2, and deployed on Render in step 2 (PR
[#3](https://github.com/SZ-io/Verdikt/pull/3)).

## Alternatives considered

- For the server language and framework: None recorded.
- For the frontend: React, ruled out in CLAUDE.md ("No React. Backend quality is the focus.").

## Consequences

- Good: Pydantic validates every model output and every setting (CLAUDE.md, Stack).
- Good: the effort goes to the backend, which CLAUDE.md names as the focus.
- Bad: None recorded.
