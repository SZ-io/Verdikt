# The Tribunal

[![CI](https://github.com/SZ-io/tribunal/actions/workflows/ci.yml/badge.svg)](https://github.com/SZ-io/tribunal/actions/workflows/ci.yml)

An AI courtroom hearing for case T-001, *The Realm v. Jon Snow*.
Four characters argue the case and three judges, each following a different judicial method, write separate opinions.
Every one of the seven speakers is backed by a different language model.

> Work in progress: this is the deployment skeleton. The live link, screenshot and architecture follow.

## Run locally

Requires [uv](https://docs.astral.sh/uv/).

```sh
uv sync
uv run uvicorn tribunal.main:app --reload
```

Then open http://localhost:8000.

With Docker:

```sh
docker build -t tribunal .
docker run -p 8000:8000 tribunal
```

## Tests and lint

```sh
uv run pytest
uv run ruff check . && uv run ruff format --check .
```

The case text comes from [`docs/case-dossier.md`](docs/case-dossier.md).
