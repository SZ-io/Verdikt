# CLAUDE.md

## What this project is
A university course project: a web app that runs an AI hearing of one fictional case, TRB-JS-001 "The killing of Daenerys Targaryen".
Jon Snow killed Daenerys Targaryen on purpose. The court decides one question: was Jon Snow justified in killing her,
judged by what he knew at that moment and what he could sensibly expect to happen next? Moral and political judgment, not criminal law.

The official course material is `docs/case-pack.md` (the Jon Snow Case Asset Pack): charge sheet, agreed facts, open questions,
evidence rules, the four advocate profiles and the three judge profiles. That file is the source of truth: if the code and the pack
ever disagree, the pack wins. `src/verdikt/case.py` holds the case data in code, copied word for word from the pack (a test checks
this). Edit it; do not recreate it, and do not paraphrase. One exception: each speaker's `description`, a short neutral text for
visitors (the Characters page), is not from the pack. It states only facts the pack states, is never sent to a model, and the
pack-match test skips that one field by name. If the project requirements change, update this file and `docs/case-pack.md` first.

Seven entities. A hearing runs in one of two modes (a lecturer requirement): multi-model, where each entity is backed by a
DIFFERENT language model, or single-model, where all seven use one model:
- Four advocates, who are the characters themselves speaking in character: Jon Snow and Tyrion Lannister (defense), Daenerys Targaryen and Grey Worm (prosecution).
- Three judges: Judge A — Duty and Right (based on Kant), Judge B — Harm and Liberty (based on Mill), Judge C — Power and Responsibility (based on Arendt).

## The three judges (background so the prompts are good)
Each judge profile turns ideas from three books by one thinker into working rules. The judge prompts use the pack's profile text
(main focus, the three books, the questions the judge must ask, what matters most, limits, ruling) and must say clearly:
you follow this profile; you are not that thinker; do not predict what they would have decided.

- Judge A (Kant: Groundwork of the Metaphysics of Morals, The Metaphysics of Morals, Perpetual Peace): the general rule behind Jon's act,
  equal respect for every person, and lawful public authority. A good result alone cannot make a forbidden rule right.
- Judge B (Mill: Utilitarianism, On Liberty, Considerations on Representative Government): the likely results for everyone, counted fairly,
  as things looked at that moment, including effects on institutions. Beware head-counting that excuses tyranny.
- Judge C (Arendt: The Human Condition, On Violence, Eichmann in Jerusalem): power versus violence, a shared political life with many voices,
  and each person's own responsibility. A promise of a good future cannot excuse a violent method.

Why three different profiles: the same arguments should be able to produce different rulings, because the judges weigh
different things. That disagreement is the point, not a bug. Judges must not see each other's rulings.

## Definition of done
A visitor opens the live site and runs a hearing with no setup and no API key. The project is done when:
1. The live site works on the first try, with no setup.
2. The repo shows real engineering: readable history, issues, PRs, passing CI, tests.
3. The README lets a newcomer understand and run the project in minutes.

### Definition of done for each PR
- CI green (test, docker, secrets). Tests added or updated for new behavior. PROMPT_VERSION bumped if prompt text changed.
- docs/how-it-works.md (each step's section, in plain language for a non-technical reader) and docs/roadmap.md updated in the same PR.
- Bugs found are logged in docs/bug-report.md, a short entry each with a 'Fix at' step. A bug is ticked only after an independent review confirms the fix.
- Independent fresh-session review passed. OpenSpec change archived as the last commit (if the PR has one).
- A docs/verification/ file for this step, written in the same PR and linking it. It says "Merge: see PR #N"
  instead of a commit hash: main accepts only PRs, so nothing is filled in after a merge, and the PR records the merge commit and date.

## Hard rules from the case pack
- The agreed factual record is canonical. Never randomize, drop or add facts.
- Each advocate argues the side the pack assigns (their Task), honestly: they state the strongest point against them fairly and answer it, admit what their profile says to admit, and name a real doubt.
- Evidence: only the agreed facts and the HBO series up to Season 8, Episode 6. Jon is judged by what he could know at the time. Every guess or "what if" is labeled as a guess. Novels, interviews, fan theories and criminal law are not evidence.
- Judges are never told who should win. They see the case file and the advocates' arguments only.
- Each judge writes their own ruling in the pack's format: Verdict (exactly `JUSTIFIED` or `NOT JUSTIFIED`), Main principle, Reasons (at least two), Strongest objection, Doubt. No sentence.
- Rulings are never merged into one verdict, by a model or by code: the case pack keeps the verdicts apart. A plain descriptive count ("2 justified, 1 not justified, 0 not given") may be shown, computed in code, labeled "Count of rulings (not the court's verdict)". No winner and no majority verdict.

## Stack
- Python 3.12+, managed with uv (commit `uv.lock`). FastAPI, Pydantic v2 (validate every model output), httpx (async) for OpenRouter, pydantic-settings for config.
- SQLModel: SQLite locally, Postgres in production. Tests: pytest + pytest-asyncio. Lint and format: ruff. Docker, GitHub Actions, cloud deploy.
- Frontend: server-rendered HTML with vanilla JS or HTMX. No React. Backend quality is the focus. Live streaming of speeches to the browser with Server-Sent Events.

## Layout (src layout, package `verdikt`, created with `uv init --package`)
Each package's __init__.py re-exports its public names: import from the package, not its files.
```
src/verdikt/
  config.py      settings from environment variables (pydantic-settings)
  case.py        canonical case file, character and judge profiles
  prompts/       all prompts, version controlled (PROMPT_VERSION is in __init__.py)
    turns.py: the two turns, each one's answer format and token ceilings; shared.py: the case file, the format instructions, the evidence rule;
    advocate.py: the advocate's prompt; judge.py: the judge's prompt; arguments.py: the advocates' arguments, rebuilt and fenced off for the judges;
    repair.py: the repair request
  outputs.py     the one definition of the advocate and judge answer formats (sections, pack wording, limits)
  llm/           the ONLY package that talks to OpenRouter (streaming, retries, usage/cost)
    types.py: messages, usage, the demo voice, failure kinds, the client interface; fake.py: the fake client (offline hearings and tests);
    fake_text.py: the fake client's sentences, each side's own and the judges' (text only); openrouter.py: the real OpenRouter client;
    catalog.py: OpenRouter's live list of models, and its cache (ModelCatalog); credit.py: the credit left on the key, remembered for a minute (CreditCheck)
  lineup/        choose each speaker's model per hearing (seven distinct models, or one model for all seven)
    types.py: the lineup, its spares and swaps; draw.py: the seeded draws (multi-model and single-model);
    from_settings.py: drawing from settings, checked against the catalog
  hearing/       the hearing engine: run one hearing, report events through a callback, return its record
    records.py: the hearing record; events.py: the events reported while it runs; engine.py: run_hearing
  answers/       read advocate and judge answers back against outputs.py (Pydantic), and the verdict count
    text.py: counting words and sentences, tidying a verdict; results.py: the problem codes, the models built from the formats, ParseResult;
    parser.py: splitting an answer into sections and items, and parse(); count.py: the plain count of the rulings
  runner.py      run hearings of one kind (real or offline) in the background: an id each, readers that follow the events, a limit on how many run at once, each ended hearing handed to the store once
  real.py        may a real hearing start: joins the key's credit and the real runner (RealHearings, RealState)
  storage/       save every ended hearing to a database (optional: DATABASE_URL); only it imports sqlmodel/sqlalchemy
    db.py: the URL (postgres:// -> psycopg 3), the engine and its timeouts, hiding the password; models.py: HearingRow, the one table (hearings), STORAGE_VERSION
    store.py: HearingStore (save, load, find, summaries, close), find's errors (UnreadableHearing, StorageUnavailable), the row of an ended hearing,
      HearingSummary (one row of the past hearings list), open_store (off / on / error)
  reopen.py      find a hearing in memory first, then in the store; its JSON export (HearingExport)
  main.py        FastAPI app, its lifespan (settings, the store, and one runner per kind with its own client and catalog: offline always, real with a key), routes and /healthz
  labels.py      the words on the pages (titles, headings, status texts); words only
  page/          the pages' data, built on the server (no routes; main.py renders it)
    data.py: build_page_data: the cast, headings, count label, words, the hearing's kind, events and export URLs; the message pages' data (not found, by storage state)
    start.py: build_start_data: the home page's two start boxes (modes, default mode, start and state URLs, words)
    past.py: build_past_data: the past hearings page (the page number check, each row's text, the paging links)
    speakers.py: build_speakers: the one speaker list the hearing page, the home page's portrait row and the Characters page share
    characters.py: build_characters_data: the Characters page's groups (each seat, then the judges), each speaker with its description
    avatars.py: a speaker's avatar file (SVG, then PNG, then the committed JPEGs) or the initials shown instead; static_files.py: NoCacheStaticFiles: the /static mount, Cache-Control: no-cache on every file (B125)
  demos/         offline demo scripts: hearing, fake, lineup, prompts (python -m verdikt.demos.<name>)
  templates/     Jinja2: base.html (the one base layout; its theme block names the page's theme on <body>: home by default, winter on characters.html, storm on hearing.html), partials/ (one per page part), one file per page (hearings.html: the past hearings list; message.html: not found, or a saved hearing that can't be reopened); partials/entry_card.html is the reusable card that links to another page; partials/back_link.html is the link back to the case at the top of the past hearings page, of a hearing's page and of the Characters page; characters.html is the Characters page (partials/character_card.html one speaker, partials/portrait_row.html the home card's row of portraits); partials/role_line.html is a speaker's role line (an advocate's in two lines); partials/start_form.html is the box that starts a real hearing, partials/offline_form.html the one below it, partials/start_controls.html the button and messages both share; partials/snow.html the falling snow's layers (included twice by base.html, outside <main>: the back layers, and with front set the front wind), partials/snow_toggle.html the snow button (before <main>); base.html's scripts block loads js/site/main.js by default, and index.html and hearing.html override it with their own module (one script per page)
  static/        tokens.css (every color, font family, font size, spacing, radius and shadow; three dark themes: :root = home, .theme-winter and .theme-storm override colors; also the snow tokens, the tiles' file names among them), page.css (uses only the tokens), avatars/ (the seven speakers' pictures, <key>.jpg), snow/ (the seven snow tiles, SVG, one flake color), icons/ (the site icon: icon.svg, favicon.ico, apple-touch-icon.png; main.py also serves it at the root addresses)
    js/hearing/    the hearing page's ES modules, no framework, no build step:
      state.js: the starting state, from the page data (pure); handlers.js: the event-type -> handler table (pure);
      reducer.js: apply(state, index, event): skip seen indexes, dispatch (pure); view.js: what each card and the page show, announcements (pure);
      filter.js: the speaker filter: which parts show, where a shown box goes (pure); stream.js: the EventSource: open, close on a final event, report a closed stream;
      render.js: writes the views into the page, textContent only; main.js: wires them together; the only script the page loads
    js/start/      the home page's two start boxes (#76, #109): reply.js: one request at a time for both, the reply, the banners, the reset after Back (pure);
      real.js: the real box's states: which line shows, what is gray (pure); main.js: wires the forms, fetch and pageshow to them; the only script the home page loads
    js/snow/       the snow button (#99), set up by every page's one script: preference.js: the remembered choice, the storage passed in (pure);
      toggle.js: the snow-on class on <html>, aria-pressed, the click, pageshow
    js/site/main.js  the script of the pages with none of their own (Characters, past hearings, message pages): the snow button only
tests/           pytest, flat: test_<topic>.py
  js/            node --test: hearing/ (the pure modules, one file per module), start/ (reply.js, real.js, and main.js with a fake page, fetch and timeout),
                 snow/ (preference.js, and toggle.js with a fake page and window), browser_names.js (the shared "names no browser object" check for the pure modules' tests)
  data/events/   event fixtures from real offline hearings, plus the two pages' data, made by tests/make_event_fixtures.py
  data/real-answers/  answer texts real models wrote, text only (no ids, keys or costs)
docs/            short intent, spec, architecture notes
```

## Hearing flow
The case pack's sequence: plan (seed; seven distinct models in multi-model mode, one model in single-model mode) -> each of the four advocates writes one argument separately,
from the same charge sheet, without seeing any other argument -> each judge reads the charge sheet and all four arguments (in an order the
hearing picks per judge) and writes one ruling separately (in parallel), never seeing another judge's ruling.
Both answer in the labeled sections defined in `outputs.py`, never JSON. No rebuttals: advocates answering each other is an optional extra, not in scope.

## Memory rules
- Models have no memory. Every call carries everything that speaker may see: advocates get the case file only; judges get the case file and every advocate's argument.
- Never carry memory between hearings. Every hearing is independent.
- Every finished hearing is persisted (plan, models, arguments, rulings, tokens, cost, latency, errors) and can be reopened without re-running anything.

## Models
- Two modes. Every hearing records which one it ran in, and the prompts are the same in both.
  - Multi-model (built, the default): every entity uses a different model. Reshuffle model-to-role assignment each run with
    a recorded seed. One model per family (different provider for each entity) when the REQUIRE_DISTINCT_FAMILIES setting is
    on, which it must be once real ids are used.
  - Single-model (built): all seven entities use one model, chosen from a short SINGLE_MODELS list in settings (at least
    two entries); the first entry is the default. The HEARING_MODE setting (multi or single) picks the mode when none is chosen. One model per family does not apply. If the model fails after retries, that entity moves
    to the next model in the list, and the substitution is recorded.
- Two candidate pools in settings for multi-model mode: a judge pool (stronger models) and a representative pool. Never hardcode model ids in code.
- OpenRouter's live catalog is only used to drop configured models that no longer exist. It never adds models.
- In multi-model mode, if a model fails after retries, move that entity to an unused spare from the same pool and record the substitution. Never silently invent output.
- Cap reasoning/thinking tokens and set `max_tokens` per speech to control cost.

## Cost and abuse protection
- The OpenRouter key lives only on the server (env var). Never in the repo, the client or logs.
- The spending stop: a $10 total limit on the key in the OpenRouter dashboard, with no reset. A real hearing starts only after a fresh check that the key has enough left
  (MIN_CREDIT_PER_HEARING_USD for each one running); a key that runs out ends the hearing and keeps what was written. No amount ever reaches the browser.
- Offline hearings (ready-made text, no AI, no cost) always work, with no key or a spent one.
- Left out on purpose (ADR 0012): a limit per visitor, a cap on open streams, a cost ceiling per hearing, a daily cap.
- Show a real hearing's tokens, cost and latency per call and in total in the UI. An offline hearing shows none.

## Approach and scope
- Build only from the case pack (docs/case-pack.md) and this file. No external code from other projects.
- Focus areas: FastAPI/Python with DevOps depth (Docker, CI, early deploy, cost and latency monitoring) and live streaming. A batch mode (step 12) was planned, then skipped.
- Code must be small and readable over clever. Every non-obvious decision is explained in short docs.

## Workflow
- Deploy a minimal skeleton EARLY (one page, Docker, auto-deploy from GitHub) so hosting problems appear in week one.
- One GitHub issue per piece of work, one branch per issue, merge through a PR with passing CI. Small commits with clear messages.
- Never commit `.env` or any key. Commit `.env.example` with empty values.
- Do not commit, push, deploy or spend model credits unless I ask.
- Keep the app working at every merge.

## Spec workflow (OpenSpec)
- An OpenSpec change (propose, apply, archive) is needed when a change alters how the app behaves. Each one has one issue, one branch and one PR.
- Docs-only work, tooling and bug fixes that don't change agreed behavior need no OpenSpec change. Bug fixes stay in docs/bug-report.md as normal bug issues.
- Setup on a new machine: `brew install openspec`, then `openspec init --tools claude` (skills install to ~/.agents/skills, outside the repo).

## Commands
- `uv sync`: install everything from the lockfile
- `uv run uvicorn verdikt.main:app --reload`: run the server
- `uv run pytest`: tests (must work offline, with a fake model client)
- `uv run ruff check . && uv run ruff format .`: lint and format
- Every hearing has a kind, set when it starts: real (real models, needs a key) or offline (the fake client's ready-made text). Offline needs no key, so tests and local runs cost nothing.

## README must contain
Link to the live site at the top, a screenshot, 3-line description, architecture diagram, how to run locally in 2 to 3 commands, how the seven models are chosen, cost and safety limits, how to run tests, CI badge.
