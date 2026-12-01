# Verdikt

[![CI](https://github.com/SZ-io/Verdikt/actions/workflows/ci.yml/badge.svg)](https://github.com/SZ-io/Verdikt/actions/workflows/ci.yml)

An AI courtroom hearing for case TRB-JS-001, *The killing of Daenerys Targaryen*: was Jon Snow justified?
Four advocates argue the case and three judges, each with a profile based on a different thinker, write separate rulings.
Every one of the seven speakers is backed by a different language model.

> Work in progress: the deployment skeleton is live. The hearing, screenshot and architecture diagram follow.

**Live site:** https://verdikt-r1dx.onrender.com/
(On the free plan, the first load after inactivity can take up to a minute.)

**Roadmap:** [what's built and what's next](docs/roadmap.md)

## Run locally

Requires [uv](https://docs.astral.sh/uv/).

```sh
uv sync
uv run uvicorn verdikt.main:app --reload
```

Then open http://localhost:8000.

With Docker:

```sh
docker build -t verdikt .
docker run -p 8000:8000 verdikt
```

## Tests and lint

```sh
uv run pytest
uv run ruff check . && uv run ruff format --check .
```

The case text comes from the official case pack, [`docs/case-pack.md`](docs/case-pack.md).
For a plain-language tour of how the project works, see [`docs/how-it-works.md`](docs/how-it-works.md).

## License and security

MIT, see [`LICENSE`](LICENSE). To report a security problem privately, and to see how the app
protects its API key and its budget, read [`SECURITY.md`](SECURITY.md).
