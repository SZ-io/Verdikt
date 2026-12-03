# Build stage: install dependencies and the app into a virtual environment with uv.
FROM python:3.12-slim AS build

COPY --from=ghcr.io/astral-sh/uv:0.13.1 /uv /bin/uv

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

WORKDIR /app

# Dependencies first, so this layer is cached until the lockfile changes.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY README.md ./
COPY src ./src
RUN uv sync --frozen --no-dev --no-editable


# Runtime stage: only Python and the finished virtual environment, no uv, no build tools.
FROM python:3.12-slim

RUN useradd --create-home --uid 1000 app
COPY --from=build --chown=app:app /app/.venv /app/.venv

ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PORT=8000

# Demo mode: the fake client waits 0.1 s between pieces of text, so a demo hearing on the live
# site streams visibly (about 14 s) with no setting on the host. Tests and `uv run` keep the
# default of 0. Turn it off with `docker run -e DEMO_PACE_S=0 ...`. Checked by tests/test_app.py.
ENV DEMO_PACE_S=0.1

USER app
EXPOSE 8000

# Shell form so $PORT is read at start-up: hosting platforms set it, locally it defaults to 8000.
# One process only (no --workers): running hearings live in this process's memory, so every
# request must reach the same process. See docs/adr/0010-in-memory-hearing-runner.md.
# --timeout-graceful-shutdown 10: on a redeploy, uvicorn waits for open connections before it
# shuts the runner down, and a live event stream stays open until then, so without a limit a
# redeploy could stall. After 10 s open streams are cut off: a visitor watching a hearing loses
# it without a "hearing stopped" event, and a reconnect gets 404, as hearings live in memory.
CMD uvicorn verdikt.main:app --host 0.0.0.0 --port $PORT --timeout-graceful-shutdown 10
