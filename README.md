# Verdikt

Seven AI models hold a hearing on one fictional case: four argue it, three judge it, and the rulings stay apart.

[![CI](https://github.com/SZ-io/Verdikt/actions/workflows/ci.yml/badge.svg)](https://github.com/SZ-io/Verdikt/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

**Live site:** https://verdikt-r1dx.onrender.com/
(the free hosting plan puts the site to sleep when it is quiet, so the first load can take up to a minute)

The home page offers two ways to start a hearing, each shown live on its own page:

- **Offline hearing:** ready-made text, no AI. It is free and always works.
- **Real hearing:** real AI models argue and judge. It is open to every visitor, with no key or
  setup, and **it spends the owner's credit** (the ones so far cost up to $0.03 each). When the
  budget is used up, the page says so and offline hearings go on working.

The Characters page introduces the seven speakers, and the past hearings page reopens the hearings
that already ran.

| The home page, with real hearings open | A finished offline hearing |
|---|---|
| ![The home page: the case, the two modes of a real hearing, and the offline hearing](docs/verification/screenshots/home-real-open-desktop.png) | ![A finished offline hearing: four arguments, three separate rulings and the plain count of rulings](docs/verification/screenshots/hearing-finished-desktop.png) |

## Contents

- [What Verdikt is](#what-verdikt-is)
- [How a hearing works](#how-a-hearing-works)
- [The case](#the-case)
- [Models](#models)
- [What's built and what's next](#whats-built-and-whats-next)
- [Tech stack](#tech-stack)
- [Run it locally](#run-it-locally)
- [Cost and safety limits](#cost-and-safety-limits)
- [Tests and quality](#tests-and-quality)
- [How the project is built](#how-the-project-is-built)
- [Documentation map](#documentation-map)
- [Security, course and license](#security-course-and-license)

## What Verdikt is

Verdikt is a web app that runs an AI hearing of one fixed case from the official course pack:
did Jon Snow have the right to kill Daenerys Targaryen? Four advocates, played in character by
Jon Snow, Tyrion Lannister, Daenerys Targaryen and Grey Worm, each write one argument. Three
judges, each following a profile built on a different thinker (Kant, Mill, Arendt), each write
their own ruling. The rulings are never merged into one verdict; the app shows only a plain
count of them.

## How a hearing works

This is the flow from the case pack. Real and offline hearings both follow it, and the hearing
page shows it live in the browser.

```mermaid
flowchart TD
  P["Plan: a recorded seed; a different model for each speaker (multi-model)<br/>or one model for all seven (single-model)"]
  P --> A1["Jon Snow<br/>(defense)"]
  P --> A2["Tyrion Lannister<br/>(defense)"]
  P --> A3["Daenerys Targaryen<br/>(prosecution)"]
  P --> A4["Grey Worm<br/>(prosecution)"]
  A1 & A2 & A3 & A4 --> C1{"Each argument checked<br/>against the format<br/>(one repair request if broken,<br/>then one spare model)"}
  C1 --> J1["Judge A<br/>Duty and Right"]
  C1 --> J2["Judge B<br/>Harm and Liberty"]
  C1 --> J3["Judge C<br/>Power and Responsibility"]
  J1 & J2 & J3 --> C2{"Each ruling checked<br/>against the format<br/>(one repair request if broken,<br/>then one spare model)"}
  C2 --> R["Three separate rulings, shown side by side,<br/>plus a plain count.<br/>Never a merged verdict."]
```

- The four advocates argue separately and at the same time, each from the same case file,
  without seeing each other. An advocate with no valid argument stops the hearing.
- The three judges rule in parallel. Each reads the case file and all four arguments, in an
  order set by the seed, never another judge's ruling, and is never told who should win. A judge
  with no valid ruling counts as "not given".
- Each answer uses labeled sections from the case pack, not JSON. A ruling's verdict is exactly
  `JUSTIFIED` or `NOT JUSTIFIED`.
- The count is computed in code and labeled "Count of rulings (not the court's verdict)",
  for example "2 justified, 1 not justified, 0 not given". There is no winner and no majority.

The code behind this flow (packages, the order of calls, failure handling) is described for
engineers in [`docs/architecture.md`](docs/architecture.md).

## The case

**TRB-JS-001, "The killing of Daenerys Targaryen".** After the fall of King's Landing, Jon Snow
stabbed Daenerys Targaryen to death in the throne room, on purpose. The question: was he
justified, judged by what he knew at that moment and what he could sensibly expect to happen
next? This is a moral and political judgment, not criminal law. The only evidence is the agreed
facts and the HBO series up to Season 8, Episode 6.

The full case pack (charge sheet, agreed facts, open questions, evidence rules, advocate and
judge profiles) is in [`docs/case-pack.md`](docs/case-pack.md). It is the source of truth: the
case data in `src/verdikt/case.py` is copied from it word for word, and a test checks this.

## Models

| Mode | What it means | Status |
|---|---|---|
| Multi-model | Each of the seven speakers gets a different model, and on the live site a different model family (the `REQUIRE_DISTINCT_FAMILIES` setting). A recorded seed reshuffles who gets which model each run, so a draw can be repeated. Judges come from a pool of stronger models; spares replace a model that fails. | Built (the draw, step 5; run by the hearing engine, step 8, PR #57) |
| Single-model | All seven speakers use one model chosen from a short owner-set list (`SINGLE_MODELS`, at least two). If the model fails for one speaker, only that speaker moves to the next model in the list, and the hearing is recorded as "single-model with substitution". | Built (step 8: the lineup, PR #56, [#34](https://github.com/SZ-io/Verdikt/issues/34); run by the hearing engine, PR #57) |

A visitor picks the mode of a real hearing on the home page, never a model. The `HEARING_MODE`
setting (`multi` or `single`, default `multi`) is the mode picked at first. Model ids live
only in settings (`JUDGE_MODELS`, `REPRESENTATIVE_MODELS`, `SINGLE_MODELS`), never in code.

Every hearing is one of two kinds, set when it starts:

- **Real:** real models, paid for with the OpenRouter key. It needs a key, real model names in all
  three lists, and enough credit left on the key, checked again at every start
  ([how to open real hearings](#open-real-hearings-for-the-owner)). Open on the live site
  since 21 December 2026.
- **Offline:** ready-made text from a fake client. No AI, no key, no cost, and it always works.
  The `DEMO_PACE_S` setting (seconds, 0 to 1, default 0) adds a pause between pieces of its text,
  so a hearing can be watched as it streams; the Docker image sets 0.1, so an offline hearing on
  the live site takes about 14 seconds.

## What's built and what's next

| Step | What it delivers | Status |
|---|---|---|
| 1-2 | Skeleton, CI, Docker image, auto-deploy to Render | Done |
| 3 | The case file in code; the home page shows the charge and agreed facts | Done |
| 4 | One client for OpenRouter (streaming, retries, cost), plus the offline fake | Done |
| 5 | Lineup: seven distinct models per hearing, seeded, with spares | Done |
| 6 | Prompts for every advocate and judge, version controlled | Done |
| — | Case pack adopted word for word; security and repo hygiene | Done |
| 7 | Answers read back against the format, the repair request, the verdict count | Done |
| 8 | Hearing engine, including single-model mode | Done |
| 10 | Hearing page with live streaming | Done (design mockup, routes and live stream, demo pace, page foundations, the hearing page, the start form, the stale static files fix (#79) and the speaker filter (#73)) |
| 9 | Saving hearings | Done (the B50 fix, #82; saving every ended hearing, #83; reopening and export, #84; the past hearings page, #85) |
| — | UI polish | Done (the group-chat layout for the hearing page, #90; the Characters page, #93; layout fixes, #95; the look refresh, #97; snow and button motion, #99; advocate arguments in labeled parts, #101; each side's own demo sentences and the site icon, #103) |
| 11 | Limits: real and offline hearings side by side, and a spending stop ([what was left out, and why](docs/adr/0012-real-and-offline-hearings.md)) | Done (#109, PR #110) |
| 12 | Batch mode (optional) | Skipped |
| 13 | First real hearing with real models | Done (real hearings run locally and on the live site; [some checks were skipped on purpose](docs/verification/step-13-first-real-hearing.md#the-checks-that-were-skipped)) |

Details, with the pull request for each step: [`docs/roadmap.md`](docs/roadmap.md).

## Tech stack

| Area | Choice |
|---|---|
| Language | Python 3.12+, managed with [uv](https://docs.astral.sh/uv/) (`uv.lock` committed) |
| Web | FastAPI, server-rendered Jinja2 templates (one base layout and partials), plain CSS with every color, font and size in one tokens file; no frontend framework, no build step |
| Data and config | Pydantic v2 (every model answer is validated), pydantic-settings; SQLModel for saved hearings (SQLite locally and in tests, Postgres with psycopg 3 in production) |
| Models | OpenRouter through async httpx, in one package (`src/verdikt/llm/`) |
| Tests and lint | pytest, pytest-asyncio, ruff |
| Delivery | Docker, GitHub Actions, Render |
| Planning | [OpenSpec](openspec/) |

Live events reach the browser as Server-Sent Events, through a small streaming response of our
own in `main.py` (step 10). Ended hearings are saved to a database when `DATABASE_URL` is set
(step 9, [Saving hearings](docs/how-it-works.md#saving-hearings-storage)), and a saved hearing
reopens from its own link after a restart. An ended hearing can be downloaded as JSON from its
page (`/hearings/<id>/export.json`), with or without a database. The live site saves its hearings
to a hosted Postgres database (Neon, free plan), so they are listed at `/hearings` and outlive a
restart.

## Run it locally

Get the project first:

```sh
git clone https://github.com/SZ-io/Verdikt.git
cd Verdikt
```

You need Python 3.12 or newer; check with `python3 --version` (Windows: `py --version`).

With pip, from the project folder:

```sh
python3 -m venv .venv               # Windows: py -m venv .venv
source .venv/bin/activate           # Windows: .venv\Scripts\activate
python -m pip install --upgrade pip
pip install -e . --group dev
uvicorn verdikt.main:app --reload
```

The pip upgrade matters: `--group dev` (the test and lint tools) needs pip 25.1 or newer. pip
installs the newest versions that fit `pyproject.toml`. The commands further down need the
virtual environment active; in a new terminal, run the activate line again
(`source .venv/bin/activate`, or on Windows `.venv\Scripts\activate`).

With [uv](https://docs.astral.sh/uv/), which installs the exact versions in `uv.lock`:

```sh
uv sync
uv run uvicorn verdikt.main:app --reload
```

With uv, put `uv run` in front of the Python commands further down (the demos and the tests).

With Docker:

```sh
docker build -t verdikt .
docker run -p 8000:8000 verdikt
```

Then open http://localhost:8000. No key or setup is needed. Without a key, the real hearing box is
gray and offline hearings work: press "Start an offline hearing" to watch one on its own page
(see [Watching a hearing](docs/how-it-works.md#watching-a-hearing-the-hearing-page)). The image paces offline hearings
like the live site (`DEMO_PACE_S=0.1`); add `-e DEMO_PACE_S=0` to `docker run` to turn that
off. To run real hearings too, see [Open real hearings](#open-real-hearings-for-the-owner).

To configure the app, copy [`.env.example`](.env.example) to `.env`; never commit `.env`.
To save every ended hearing to a local file, set `DATABASE_URL=sqlite:///verdikt.db` (in `.env`
or the terminal); `/healthz` then says `"storage": "on"`, and a hearing's link keeps working
after you restart the server. Without it nothing is saved (`"storage": "off"`).

To watch a full hearing now, run one in the terminal, offline and for free:

```sh
python -m verdikt.demos.hearing
```

The four advocates argue, the three judges rule, and the count of rulings is printed. Add
`--failures` to see a repair request and a switch to a spare model.

### Open real hearings (for the owner)

Without this, the real hearing box is gray and everything else works. **Real hearings cost money.**
The same settings go in `.env` on your computer (with Docker, pass them with `-e`: the image never
holds `.env`), or on Render under the service's **Environment**.

1. **In the OpenRouter account:** buy at least $10 of credit, and keep automatic top-up off.
2. **Create a key** with a total limit of $10 that never resets. A key with no limit does not
   work here: the site then says it can't check the budget.
3. **Set the model lists,** as JSON lists of model ids from OpenRouter:
   - `JUDGE_MODELS`: at least 4 (3 judges and a spare);
   - `REPRESENTATIVE_MODELS`: at least 5 (4 advocates and a spare);
   - `SINGLE_MODELS`: at least 2 (one for the whole hearing and a spare).

   Set `REQUIRE_DISTINCT_FAMILIES=true`, so no two speakers share a model family (the part of the id
   before the "/"); the first two lists then need at least 7 families between them, with no model in
   both. Until all three lists are set, the site says real hearings aren't open.
4. **Set `OPENROUTER_API_KEY`** to the key, and restart the app.

The home page then says whether a real hearing can start. Each start needs
`MIN_CREDIT_PER_HEARING_USD` (default $1) left on the key for every real hearing running, the new
one included.

**When the $10 is used up,** the real box says so and offline hearings go on working. To add money,
do **both** by hand: buy credit in the OpenRouter account **and** raise the total limit on the key.
One alone is not enough ([why](docs/adr/0012-real-and-offline-hearings.md#decision)).
To close real hearings again, remove the key.

### Offline demos

These run in the terminal, use simulated answers and cost nothing:

| Command | What it shows |
|---|---|
| `python -m verdikt.demos.hearing` | A full hearing: the lineup, four arguments, three rulings and the count of rulings; `--failures` adds a repair and a switch to a spare, `--seed N` picks another seed |
| `python -m verdikt.demos.fake` | One simulated argument and three simulated rulings, each with a receipt (tokens, cost, time) and checked against its format, then the count of rulings |
| `python -m verdikt.demos.lineup` | Which model each speaker draws, how a seed repeats a draw, how a spare takes over |
| `python -m verdikt.demos.prompts` | The full instructions every advocate and judge receives |

## Cost and safety limits

| Limit | Status |
|---|---|
| Every model call sets `max_tokens`, so no answer can grow without limit | Built |
| Hidden reasoning ("thinking") tokens are capped on every call | Built |
| Tests and demos run offline with the fake client, so they never spend credits | Built |
| The API key lives only on the server, as an environment variable: never in the repository, the browser or the logs | Built |
| At most a few hearings of each kind run at once (`MAX_RUNNING_HEARINGS`, default 3); a start over the limit is refused at once, with no queue | Built (step 8, PR #60; per kind, step 11) |
| The database address (`DATABASE_URL`) is a secret, never logged; a database that is down or misconfigured never stops the site, it only stops saving (`/healthz` says `"storage": "error"`) | Built (step 9, #83) |
| A real hearing starts only after a fresh check that the key has enough credit left; a key that runs out ends the hearing and keeps what was written | Built (step 11, #109). The check works with the real key; a key that runs out is tested with made-up replies only |
| When no real hearing can start, the home page says why, with no amount, and offline hearings go on working | Built (step 11, #109) |
| A $10 total limit on the OpenRouter key, with no reset: the most that can be spent | Set by the owner on 17 Dec 2026 (step 13) |
| A limit per visitor, a cap on open streams, a cost ceiling per hearing and a daily cap | Left out on purpose ([ADR 0012](docs/adr/0012-real-and-offline-hearings.md#left-out-on-purpose)) |

How the key is kept on the server, and how to report a security problem:
[`SECURITY.md`](SECURITY.md).

## Tests and quality

```sh
pytest
ruff check . && ruff format --check .
node --test tests/js/
```

With uv: `uv run pytest` and `uv run ruff check . && uv run ruff format --check .`. The last
line tests the hearing page's scripts with Node's own test runner (Node 26.13.1, the version in
[`.node-version`](.node-version); no `npm install`, there are no packages).

- **Every test runs offline**: they use the fake model client and clear any model and database
  settings first, so they never spend credits; the storage tests use SQLite files only. Fidelity tests check that the case data and prompts match the case
  pack word for word.
- **CI** ([`ci.yml`](.github/workflows/ci.yml)) runs three jobs on every pull request and every
  push to `main`:
  - `test`: lint, format check, the test suite and the page scripts' Node tests;
  - `docker`: builds the image, starts it and checks `/healthz`;
  - `secrets`: gitleaks scans the whole git history for keys and passwords.
- **Branch protection:** `main` accepts changes only through a pull request with all three jobs
  green; force pushes and deleting the branch are blocked.
- **Page checks:** the templates and stylesheets name no character and no speaker id, have no
  inline styles, keep every color, font family and length in `static/tokens.css`, and their
  text colors pass WCAG AA contrast ([`tests/test_page_style.py`](tests/test_page_style.py)).
  The page's scripts never use `innerHTML` or `eval`, and the templates hold no `on…=` handlers.
- **Hearing page scripts:** the modules that decide what the page shows touch no browser
  object, so Node tests replay real recorded hearings through them
  ([`tests/js/hearing/`](tests/js/hearing/)).
- **Testing strategy:** what keeps the tests offline and what each area's tests cover, in
  [`docs/architecture.md`](docs/architecture.md#6-testing-strategy).

## How the project is built

```mermaid
flowchart LR
  I[Issue] --> O["OpenSpec change<br/>(behavior changes only)"] --> B[Branch] --> PR[Pull request] --> CI[CI green] --> R["Independent review<br/>(fresh session)"] --> A[Archive the change] --> M[Merge]
```

- One issue, one branch and one pull request per piece of work, in small commits.
- A change to how the app behaves starts as an OpenSpec change: proposal, design, tasks, then a
  spec update when it is archived. Docs-only work and plain bug fixes skip this step. Current
  specs: [`openspec/specs/`](openspec/specs/); past changes: [`openspec/changes/archive/`](openspec/changes/archive/).
- Every bug found is logged in [`docs/bug-report.md`](docs/bug-report.md), and ticked only after
  an independent review confirms the fix.
- Prompt text is versioned: any change bumps `PROMPT_VERSION` in `src/verdikt/prompts/__init__.py`.

## Documentation map

| Document | What it covers | Status |
|---|---|---|
| [`docs/intent.md`](docs/intent.md) | Problem, audience, goals, principles, course requirements, scope, definition of done | Done |
| [`docs/case-pack.md`](docs/case-pack.md) | The official course case pack: the source of truth | Done |
| [`docs/how-it-works.md`](docs/how-it-works.md) | Each part of the app, in plain language | Done, grows each step |
| [`docs/roadmap.md`](docs/roadmap.md) | Steps, status and pull requests | Done, grows each step |
| [`docs/bug-report.md`](docs/bug-report.md) | Every bug found and how it was fixed | Done, grows each step |
| [`docs/adr/`](docs/adr/) | One decision record per key decision: context, decision, alternatives, consequences | Done |
| [`openspec/`](openspec/) | Specs and archived OpenSpec changes | Done |
| [`SECURITY.md`](SECURITY.md) | Reporting a problem; how the key and budget are protected | Done |
| [`CLAUDE.md`](CLAUDE.md) | Project rules for AI-assisted development | Done |
| [`docs/verification/`](docs/verification/) | How each finished step was planned, checked and reviewed | Done, grows each step |
| [`docs/architecture.md`](docs/architecture.md) | For engineers: packages and their rules, one hearing step by step, failure handling, records and events, testing strategy | Done |
| [`docs/design/`](docs/design/hearing-page.md) | The hearing page's design mockup: screenshots, speaker states, which event fills which part of the page (the page follows it; the built page's screenshots are in the verification notes) | Done |

## Security, course and license

- **Security:** to report a problem privately, and to see how the app protects its API key and
  budget, read [`SECURITY.md`](SECURITY.md).
- **Course:** built for the Agentic Software Engineering course at HIT (Holon Institute of
  Technology), 2026.
- **License:** MIT, see [`LICENSE`](LICENSE).
