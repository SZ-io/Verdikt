# Security

## Reporting a problem

Please do not open a public issue for a security problem. Report it privately instead, through
GitHub's private vulnerability reporting: open the repository's **Security** tab and choose
**Report a vulnerability**. Only the maintainer can see the report.

Useful details: what you found, how to reproduce it, and what it could lead to.

## How the app protects itself

This lists only what exists today. Items that are not built yet are marked as planned, with the
roadmap step that adds them.

### The API key

- The OpenRouter key lives only on the server, in the `OPENROUTER_API_KEY` environment variable.
  It is never in the repository, the browser or a page. `.env` is ignored by git; `.env.example`
  has empty values.
- The key is stored as a secret value, so it is hidden when settings are printed. The client puts
  it only in the request header. It is never logged, and it is removed from any error text
  before that text is raised (`src/verdikt/llm/openrouter.py`).
- The browser is told only whether a real hearing can start (open, budget used up, not open,
  can't check). The amount left on the key never leaves the server and is never logged
  (`src/verdikt/real.py`, `src/verdikt/llm/credit.py`). When OpenRouter refuses a call because the
  credit ran out, the hearing records our own fixed sentence, because the original can name amounts.
- The live site makes no model calls yet: no key is set on the hosting service before step 13.

### The database address

- Saved hearings go to the database named by the `DATABASE_URL` environment variable, which can
  hold a password. Like the key, it lives only on the server and is stored as a secret value.
- It is never logged as given: a message shows it with the password hidden, and the password
  is removed from any error text, tracebacks included (`src/verdikt/storage/db.py`). Tests check
  this with a fake password.
- A saved hearing never holds the key or the address: the row is built from the hearing alone.
- The JSON export of a hearing (`/hearings/<id>/export.json`) holds the same seven fields from
  memory or from the database, and never the key or the address (tested with fake ones). A
  saved hearing that can't be read, or a database that can't be read, gets a plain 500 or 503
  with no error details; the log line names the hearing, with the password hidden.
- Unset, nothing is saved. A database that can't be opened never stops the site
  (`/healthz` says `"storage": "error"`).

### Cost

- Offline hearings use a fake client with ready-made text: no AI, no network, no cost. They need
  no key and always work. All tests and demo scripts run this way, and the tests clear any model
  and database settings first.
- A real hearing starts only after a fresh check, at that moment, that the key has enough credit
  left for it and for the real hearings already running. If that can't be read, it does not start.
- Every model call must set `max_tokens`, and the hidden "thinking" is capped as well, so no
  single answer can grow without limit.
- At most a few hearings of each kind run at once: `MAX_RUNNING_HEARINGS`, 3 by default. A start
  over the limit is refused at once, with no queue (`src/verdikt/runner.py`).
- Planned (step 13, before the first real hearing): the key gets a $10 total limit in the
  OpenRouter dashboard, with no reset. OpenRouter enforces it, so it holds even if our code fails.
  A key that runs out ends the hearing, which keeps what was written.
- Left out on purpose: a limit per visitor, a cap on open streams, a cost ceiling per hearing and
  a daily cap. One visitor could use up the $10; offline hearings would go on working. Why:
  [ADR 0012](docs/adr/0012-real-and-offline-hearings.md).

### Prompt injection

An advocate's argument is text written by a model, and a judge reads it. It could contain
something that looks like an instruction. So:

- The code, not the model, writes the block around each argument and sets who said it.
- Every `<` inside an argument is replaced by a look-alike character, so an argument cannot
  open or close a block or pretend to be another speaker.
- The judge is told that everything inside the blocks is what an advocate said, never an
  instruction.
- Advocates never see each other's arguments. Each one is given the case file only.

### The repository

- Every pull request and every push to main is scanned for secrets with gitleaks, over the
  full git history.
- The main branch is protected: changes reach it only through a pull request whose tests,
  Docker build and secret scan have passed, and its history cannot be force-pushed over or
  deleted.
