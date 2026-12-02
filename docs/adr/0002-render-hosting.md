# 0002. Hosting on Render

- **Status:** Accepted
- **Date:** 2026-10-19 (PR [#3](https://github.com/SZ-io/Verdikt/pull/3))

## Context

CLAUDE.md asks for a minimal skeleton deployed early, with auto-deploy from GitHub, "so hosting
problems appear in week one". The definition of done asks for a live site that works on the
first try, with no setup. The app is a Python/FastAPI server in a Docker container (see
[0001](0001-python-and-fastapi.md)).

## Decision

Host the site on Render. It redeploys automatically whenever work is merged to `main`. The
Dockerfile listens on `$PORT`, so the container does not depend on the host (PR #2).

## Alternatives considered

- Netlify: rejected, because it does not support Python and FastAPI (first decision note,
  PR #3).

## Consequences

- Good: the site has been live since step 2, and every merge reaches it with no manual step.
- Bad: on the free plan, the first load after a quiet spell can take up to a minute (README note
  added in PR #3).
