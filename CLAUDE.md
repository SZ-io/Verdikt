# CLAUDE.md

## What this project is
A university course project: a web app that runs an AI courtroom hearing, case T-001 "The Realm v. Jon Snow".
Jon Snow is accused of intentionally killing Daenerys Targaryen. The court decides one question:
was the killing justified as the necessary defense of others and of the realm?

The full canonical text (charge sheet, agreed factual record, question, the four character profiles, the three judge profiles) is in
`docs/case-dossier.md`. That file is the source of truth. `src/verdikt/case.py` holds the case data in code, built from the dossier. If it exists, edit it and do not recreate it. If it doesn’t exist yet, create it by copying the facts and profiles faithfully from the dossier, not paraphrasing them. If the code and the dossier ever disagree, the dossier wins.

Seven entities, each backed by a DIFFERENT language model:
- Representatives (characters, NOT lawyers): Daenerys Targaryen and Grey Worm (prosecution seat), Jon Snow and Tyrion Lannister (defense seat).
- Judges: three judge profiles adapted from the judicial methods of Aharon Barak, Menachem Elon and Meir Shamgar. They adapt method only; never impersonate the real people or claim what they would decide.

When the lecturer's requirements for this semester arrive, update this file and `docs/case-dossier.md` first.

## The three judges (background so the prompts are good)
These are real, retired justices of Israel's Supreme Court (verify the details below against reliable sources before quoting them in the README). The dossier turns each one's judicial METHOD into a profile
for a model to follow. The judge prompts must use the dossier profile text, and must say clearly: you follow this method;
you are not that person; do not predict what he would have decided.

- Aharon Barak (Supreme Court justice from 1978, President of the Court 1995-2006). Systematic and rights-centered. Purposive interpretation: reads a rule
  by its purpose and the values of a democratic state, not just its words. Accepts an active role for courts in limiting public power.
  Writes in a clear ladder: define terms, state a principle, split it into tests (lawful authority, proper purpose, rational fit, least harmful
  means, proportionality), apply each in order. Risk: a big conceptual system can make contested choices look inevitable.
  Questions this method naturally raises here: was there a lawful power, and were safer alternatives tried?
- Menachem Elon (Supreme Court justice from 1977, later Deputy President). A scholar of Jewish law who treats it as a living legal source. Values human dignity,
  community responsibility and continuity, but insists courts have limited authority and should not turn "fairness" into a license to
  supervise every choice. Writes long, learned opinions that move through sources, history and consequences before the holding.
  Risk: historical discussion can bury the controlling point. Questions this method raises here: the moral and institutional context, and who is entitled to judge a ruler.
- Meir Shamgar (Supreme Court justice from 1968, President of the Court 1983-1995). Sober, institutional, exact about who holds which power.
  Identifies offices, powers and duties before moral intuition. Public ends need legal means. Formal, controlled, fact-heavy
  opinions: reconstruct the chronology, isolate the governing rule, decide no more than necessary. Risk: measured language can
  make a deep value choice look merely technical. Questions this method raises here: Jon's lack of formal authority and the exact sequence of events.

Why three different methods: the same transcript should be able to produce different opinions, because the judges weigh
different things. That disagreement is the point, not a bug. Judges must not see each other's opinions.

## How the lecturer will grade
He opens the live website, runs a hearing as an ordinary user (no instructions, no API key), and inspects the GitHub repo and README.
So three things matter equally:
1. The live site works on the first try, with no setup from him.
2. The repo shows real engineering: readable history, issues, PRs, passing CI, tests.
3. The README lets a stranger understand and run the project in minutes.

## Hard rules from the dossier
- The agreed factual record is canonical. Never randomize, drop or add facts.
- A seat fixes only a procedural role, not an opinion. Representatives may concede points or change position.
- Agents argue only from the case file and the transcript, never from memory of the TV show.
- Judges are never told who should win. They see the full transcript only.
- Each judge writes their own opinion: `justified` / `not_justified` plus reasons. No sentence.
- Opinions are never merged into one verdict by a model. A plain descriptive count ("2 justified, 1 not") may be shown, computed in code, labeled as a count and not as the court's verdict. UNRESOLVED: the lecturer may expect a majority verdict. Ask him before building anything beyond the count.

## Stack
- Python 3.12+, managed with uv. Commit `uv.lock`.
- FastAPI, Pydantic v2 (validate every model output), httpx (async) for OpenRouter, pydantic-settings for config.
- SQLModel. SQLite locally, Postgres in production.
- Frontend: server-rendered HTML with vanilla JS or HTMX. No React. Backend quality is the focus.
- Live streaming of speeches to the browser with Server-Sent Events.
- Tests: pytest + pytest-asyncio. Lint and format: ruff.
- Docker, GitHub Actions, cloud deploy.

## Layout (src layout, package `verdikt`, created with `uv init --package`)
```
src/verdikt/
  case.py        canonical case file, character and judge profiles
  prompts.py     all prompts, version controlled
  llm.py         the ONLY module that talks to OpenRouter (streaming, retries, usage/cost)
  lineup.py      choose seven distinct models per hearing
  hearing.py     the hearing engine (async event stream)
  opinions.py    parse and validate judge opinions (Pydantic)
  budget.py      cost ceilings and rate limits
  db.py, models.py   persistence
  main.py        FastAPI app and routes
  static/, templates/
tests/
docs/            short intent, spec, architecture notes
```

## Hearing flow
Plan (seed, seven distinct models, speaking order) -> opening statements -> 2 or 3 exchange rounds -> closing statements -> three judges write opinions independently (in parallel) as JSON.
Alternating sides within each round; who speaks first varies per run.

## Memory rules
- Models have no memory. In every turn, send the transcript so far, so each speaker can answer what was actually said.
- Never carry memory between hearings. Every hearing is independent.
- Every finished hearing is persisted (plan, models, transcript, opinions, tokens, cost, latency, errors) and can be reopened without re-running anything.

## Models
- Every entity must use a different model. Reshuffle model-to-role assignment each run.
- Never hardcode model ids from memory. Read OpenRouter's live catalog and pick recent, cheap text models, one per family. Verify before use.
- If a model fails after retries, move that entity to an unused spare model and record the substitution. Never silently invent output.
- Cap reasoning/thinking tokens and set `max_tokens` per speech to control cost.

## The site is public and the API key is mine: protect the money
- The OpenRouter key lives only on the server (env var). Never in the repo, the client or logs.
- Hard credit limit on the key in the OpenRouter dashboard (last line of defense).
- Per-hearing cost ceiling: stop and record the failure when exceeded.
- Rate limit per IP and a daily global cap. At the cap, the site keeps working and shows past hearings plus a clear message.
- Show tokens, cost and latency per call and in total in the UI.

## Differentiation (this must feel like my own project, not a copy)
- Do NOT read, clone or reuse any other student's repo. Build from the dossier and this file only.
- My angles: FastAPI/Python and DevOps depth (Docker, CI, early deploy, cost and latency monitoring), real multi-round debate where speakers answer each other, live streaming, and a batch mode that runs many hearings and reports how outcomes vary by model and role.
- I must understand every line. Prefer small, readable code over clever code. Explain non-obvious decisions in short docs.

## Workflow
- Deploy a minimal skeleton EARLY (one page, Docker, auto-deploy from GitHub) so hosting problems appear in week one.
- One GitHub issue per piece of work, one branch per issue, merge through a PR with passing CI. Small commits with clear messages.
- Never commit `.env` or any key. Commit `.env.example` with empty values.
- Do not commit, push, deploy or spend model credits unless I ask.
- Keep the app working at every merge.
- Every step adds or updates its section in docs/how-it-works.md, in plain language for a non-technical reader, in the same PR as the code.

## Commands
- `uv sync`: install everything from the lockfile
- `uv run uvicorn verdikt.main:app --reload`: run the server
- `uv run pytest`: tests (must work offline, with a fake model client)
- `uv run ruff check . && uv run ruff format .`: lint and format
- Provide a demo mode with simulated model responses when no key is set, so tests and local runs cost nothing.

## README must contain
Link to the live site at the top, a screenshot, 3-line description, architecture diagram, how to run locally in 2 to 3 commands, how the seven models are chosen, cost and safety limits, how to run tests, CI badge.

## Open questions for the lecturer
1. Same requirements as last semester?
2. Does he want a majority verdict, or separate opinions as in the dossier?
3. Is a separate model per entity required, or is one shared model also acceptable?
4. Must the app be live and public, and who pays for the API key?
5. Required submission format (repo link only, report, demo)?
