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
- The live site makes no model calls yet. No key is set on the hosting service before the
  limits of step 11 exist.

### The database address

- Saved hearings go to the database named by the `DATABASE_URL` environment variable, which can
  hold a password. Like the key, it lives only on the server and is stored as a secret value.
- It is never logged as given: a message shows it with the password hidden, and the password
  is removed from any error text, tracebacks included (`src/verdikt/storage/db.py`). Tests check
  this with a fake password.
- A saved hearing never holds the key or the address: the row is built from the hearing alone.
- The JSON export of a hearing (`/hearings/<id>/export.json`) holds the same six fields from
  memory or from the database, and never the key or the address (tested with fake ones). A
  saved hearing that can't be read, or a database that can't be read, gets a plain 500 or 503
  with no error details; the log line names the hearing, with the password hidden.
- Unset, nothing is saved. A database that can't be opened never stops the site
  (`/healthz` says `"storage": "error"`).

### Cost

- With no key, the app runs in demo mode: a fake client writes simulated answers offline, for
  free. All tests and demo scripts run this way, and the tests clear any model and database
  settings first.
- Every model call must set `max_tokens`, and the hidden "thinking" is capped as well, so no
  single answer can grow without limit.
- At most a few hearings run at once: `MAX_RUNNING_HEARINGS`, 3 by default. A start over the
  limit is refused at once, with no queue (`src/verdikt/runner.py`).
- Planned (step 11): a cost ceiling per hearing, a limit per visitor and a daily cap.
- Planned (step 13, before the first real hearing): a hard credit limit on the key in the
  OpenRouter dashboard, as the last line of defense.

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
