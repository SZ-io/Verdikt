# Architecture

How the code fits together and how it is tested, for an engineer reading or changing it.

- [`docs/how-it-works.md`](how-it-works.md) explains each part in plain language. This page does
  not repeat it; it links to the right section instead.
- The decision records in [`docs/adr/`](adr/) say why things are built this way.
- The specs in [`openspec/specs/`](../openspec/specs/) state the agreed behavior, one folder per
  area.

Everything below describes the code as it is. Planned work is in section 7 and is marked as
planned.

## 1. Packages and what depends on what

The app is one Python package, `verdikt`, under `src/verdikt/`. The big jobs are subpackages,
one file per job inside each (CLAUDE.md, Layout); the small ones are single modules.

| Part | Job | Plain-language guide |
|---|---|---|
| `case.py` | The case data, word for word from the case pack | [The case](../README.md#the-case) |
| `config.py` | Settings from environment variables, each with a safe default | [Run it locally](../README.md#run-it-locally) |
| `outputs.py` | The one definition of the argument and ruling formats | [The answer formats](how-it-works.md#the-answer-formats) |
| `llm/` | The model client interface, the fake client, the OpenRouter client, the model catalog, the credit left on the key (`credit.py`, #109) | [The LLM client](how-it-works.md#talking-to-the-ai-models-the-llm-client) |
| `lineup/` | Drawing each speaker's model for one hearing, with spares | [The lineup](how-it-works.md#choosing-the-seven-models-the-lineup) |
| `prompts/` | The messages each speaker gets, the repair request, `PROMPT_VERSION` | [The prompts](how-it-works.md#what-each-speaker-is-told-the-prompts) |
| `answers/` | Reading an answer back against `outputs.py`, and the count of rulings | [Reading the answers back](how-it-works.md#reading-the-answers-back-checking-the-format) |
| `hearing/` | The engine that runs one hearing, its record and its events | [The hearing engine](how-it-works.md#running-a-hearing-the-hearing-engine) |
| `runner.py` | Running hearings of one kind (real or offline) in the background inside the app, and handing each ended hearing to a saver | [The runner](how-it-works.md#running-hearings-in-the-app-the-runner) |
| `real.py` | Whether a real hearing may start: it joins the credit left on the key and the real runner (#109) | [Real and offline hearings](how-it-works.md#real-and-offline-hearings-the-two-kinds) |
| `storage/` | Saving every ended hearing to a database (optional, `DATABASE_URL`): the URL and engine, the `hearings` table, the store's save, load and find (reopening, with typed errors), the list of saved hearings' summaries (`summaries`, #85), and the storage state at startup | [Saving hearings](how-it-works.md#saving-hearings-storage) |
| `reopen.py` | Finding a hearing in memory first, then in the store, and building its JSON export (#84) | [Saving hearings](how-it-works.md#saving-hearings-storage) |
| `main.py` | The FastAPI app, its lifespan, its routes and the live event stream | [Starting and following a hearing from the web](how-it-works.md#starting-and-following-a-hearing-from-the-web-the-routes-and-the-live-stream) |
| `page/` | The pages' data, built on the server: the hearing page's cast from `case.py`, headings from `outputs.py`, the words, avatars or initials; the home page's two start boxes (modes, default mode, start and state URLs, words); the past hearings page (`past.py`, #85: the page check, each row's text, the paging links); the one speaker list (`speakers.py`, #93) and the Characters page's groups (`characters.py`, #93); the `/static` mount that says `no-cache` (B125) | [The hearing page](how-it-works.md#watching-a-hearing-the-hearing-page), [the start form](how-it-works.md#starting-a-hearing-from-the-home-page-the-start-form), [past hearings](how-it-works.md#finding-a-past-hearing-the-past-hearings-page), [the Characters page](how-it-works.md#meeting-the-speakers-the-characters-page) |
| `labels.py` | The words on the pages (titles, headings, status texts); words only | [How the pages get their look](how-it-works.md#how-the-pages-get-their-look-page-foundations) |
| `demos/` | Offline scripts: `python -m verdikt.demos.<name>` | [Offline demos](../README.md#offline-demos) |

Which part imports which. The dashed arrow to the scripts is not an import: the pages load them in
the browser (section 8).

```mermaid
flowchart TD
  main["main.py"] --> runner["runner.py"]
  main --> real["real.py"]
  real --> runner
  real --> llm
  main --> storage["storage/"]
  main --> reopen["reopen.py"]
  reopen --> runner
  reopen --> storage
  storage --> runner
  storage --> hearing
  storage --> prompts
  main --> lineup["lineup/"]
  main --> llm["llm/"]
  runner --> hearing["hearing/"]
  runner --> lineup
  runner --> llm
  hearing --> prompts["prompts/"]
  hearing --> answers["answers/"]
  hearing --> lineup
  hearing --> llm
  prompts --> answers
  prompts --> llm
  lineup --> llm
  subgraph base["Imported by any part; imports nothing above it"]
    outputs["outputs.py"] --> case["case.py"]
    config["config.py"]
    labels["labels.py"]
  end
  main --> page["page/"]
  page --> answers
  page -.-> js["static/js/hearing/, static/js/start/,<br/>static/js/snow/, static/js/site/<br/>the pages' scripts, in the browser"]
```

Notes on the diagram:

- `case.py`, `config.py` and `labels.py` import nothing from the app; only `main.py` and
  `page/` import `labels.py`. `page/` also imports `case.py`, `outputs.py`, `config.py` and
  `answers/` (for the count label); only `main.py` imports `page/`. `page/` never imports
  `storage/` or `runner.py`: the past hearings page takes the store's summaries through a small
  protocol (`page/past.py`), so it builds data from what it is given and never reads the
  database (`test_the_page_package_never_imports_the_store`). `outputs.py` imports only `case.py`.
- `llm/` imports `config.py` (for `get_client`) and `outputs.py`, the latter only under
  `if TYPE_CHECKING:` for a type hint. At run time `llm/` loads neither `outputs.py` nor
  `case.py`.
- `main.py` gets `ModelCatalog` through `verdikt.lineup`, which re-exports it from `llm/`. Its
  routes (`POST /hearings`, `GET /hearings`, `GET /hearings/{id}`, `GET /hearings/{id}/events`,
  `GET /hearings/{id}/export.json`) use only the runner's public methods, and reach saved
  hearings only through `reopen.py`, except the past hearings list (`GET /hearings`, #85), which
  asks the store's `summaries` directly: it lists saved hearings only, never the runner's memory.
- `real.py` imports `runner.py`, `llm/` (for `CreditCheck`) and `config.py`; only `main.py` imports
  it. `llm/credit.py` knows nothing about hearings, and the runner knows nothing about credit.
- `storage/` imports `runner.py` (for `EndedHearing` and the event types), `hearing/` (for
  `HearingResult`), `prompts/` (for `PROMPT_VERSION`) and `config.py`. The runner never imports
  `storage/`: it defines what it hands over (`EndedHearing`, and the `HearingSaver` interface
  with one `save` method), and `main.py` gives it the store. `main.py` (the lifespan) and
  `reopen.py` import `storage/`. `reopen.py` is the one module that knows both the runner and the
  store: it asks the runners first and the store second, and never puts a saved hearing back into
  the runner's memory. The runner imports neither.
- `demos/` imports most parts; nothing imports `demos/`, so it is left out of the diagram.

### The rules that keep it this way

| Rule | Why | Enforced by |
|---|---|---|
| No import cycles between parts | Each part can be read and tested on its own; the diagram stays a tree | `test_no_import_cycles_between_packages` in [`tests/test_architecture.py`](../tests/test_architecture.py) |
| Only `llm/` imports httpx, so only `llm/` talks to OpenRouter | One place for the key, retries, streaming and cost ([ADR 0003](adr/0003-openrouter-gateway-and-two-modes.md)) | `test_only_llm_imports_httpx` in the same file |
| Only `storage/` imports sqlmodel or sqlalchemy, so only `storage/` talks to the database | One place for the URL and its password, the table and its timeouts ([ADR 0011](adr/0011-saving-hearings.md)) | `test_only_storage_imports_the_database_libraries` in the same file |
| `page/` never imports `storage/` or `runner.py` | The pages' data is built from what the route hands over, so no page can read the database or a running hearing on its own (#85) | `test_the_page_package_never_imports_the_store` in the same file |
| Only `case.py` names the case and its people | The case stays swappable and word for word from the pack | `test_no_names_or_banned_words_in_our_source` in [`tests/test_prompts.py`](../tests/test_prompts.py) (case spec: "Only the case module names the case and its people") |
| Import from a package, not its files | The files inside a package can move without breaking callers | Each `__init__.py` re-exports its public names; [`tests/test_packages.py`](../tests/test_packages.py) checks them |

The tests for the import rules read the source with `ast` and never import it, so no setting is
read. They count every import, including those under `if TYPE_CHECKING:` and inside functions,
which is stricter than Python. Each check also runs on a small bad example (a fake cycle, a fake
httpx or sqlalchemy import in the wrong place) and must fail on it, so a broken check cannot
pass silently.

## 2. One hearing from start to end

The case pack's flow, as the code runs it. [ADR 0006](adr/0006-case-pack-flow.md) explains the
order; the README's [How a hearing works](../README.md#how-a-hearing-works) shows it from the
visitor's side.

```mermaid
sequenceDiagram
  participant R as HearingRunner
  participant L as lineup
  participant E as run_hearing
  participant P as prompts
  participant C as LLMClient
  participant A as answers
  R->>L: lineup_from_settings(mode, model, seed)
  L-->>R: Lineup (a model per speaker, spares, seed)
  R->>E: start a task: run_hearing(client, lineup, emit)
  E-->>R: emit HearingStarted
  par each of the four advocates
    E->>P: advocate_messages(representative, case)
    E->>C: stream(model, messages, max_tokens, max_reasoning_tokens, voice)
    C-->>E: text pieces, then one Usage
    E->>A: parse(argument format, text)
    A-->>E: ParseResult
  end
  E->>P: argument_from(each argument)
  par each of the three judges
    E->>P: judge_messages(profile, arguments in seeded order, case)
    E->>C: stream(model, messages, ...)
    C-->>E: text pieces, then one Usage
    E->>A: parse(ruling format, text)
  end
  E->>A: count_verdicts(rulings)
  E-->>R: emit CountReady, then HearingFinished(result)
  E-->>R: return HearingResult
```

What the diagram leaves out:

- Every step also emits events (`attempt_started`, `text`, `attempt_finished`, and so on;
  section 5). `emit` is a plain function that only appends to the runner's log. The engine
  never waits on it, and an error it raises is logged and ignored.
- `voice` is the advocate's `DemoVoice` (`llm/types.py`, #103): its side, and its place among that
  side's advocates. The engine builds it from the case and keeps it on the speaker, so a repair and
  a spare model get the same one; judges have none. Only the fake client uses it;
  `OpenRouterClient` accepts it and never sends it, as with `output_format`.
- Token ceilings come from `prompts/turns.py`: the longest answer the format allows, times
  `TOKENS_PER_WORD` and `SAFETY_MARGIN` (1216 for an argument, 1431 for a ruling), plus a budget
  of 2000 hidden reasoning tokens (`THINKING_TOKENS`), never 0: some models refuse 0, others think
  anyway (#111). So `max_tokens` is 3216 and 3431. It guards against a runaway reply and is not a
  length rule: only the Closing has a hard word limit, checked in `answers/`.
- Each judge reads the arguments in its own order, `judge_argument_order(seed, judge, advocates)`
  in `hearing/engine.py`, so the order is fixed by the seed and differs per judge.
- `argument_from` rebuilds each argument from its checked sections, and the judge prompt fences
  the arguments off as data ([prompts: guarding against tricks](how-it-works.md#guarding-against-tricks-in-the-arguments)).
- Advocates see the case file only, and judges never see another ruling. A model has no memory,
  so each call carries everything its speaker may see, and nothing is kept between hearings.

## 3. Failure handling

[ADR 0009](adr/0009-how-a-hearing-handles-failure.md) records the decisions and the
alternatives. This section maps them to the code.

A failed model call raises `LLMError` with a `FailureKind` (`llm/types.py`). The hearing reads
the kind, never the message.

| Kind | Typical cause | Effect on the hearing |
|---|---|---|
| `auth` | HTTP 401: the key was refused | Stops the hearing |
| `credit` | HTTP 402, or a 403 whose `limit_source` is the key's own limit: no credit left | Stops the hearing |
| `bad_request` | HTTP 400, 413, 422 | The speaker moves to a spare |
| `incomplete` | The reply was cut off, filtered, empty or had no usage | The speaker moves to a spare |
| `transient` | 408, 429, 5xx, network errors, the call deadline, a 402 for OpenRouter's temporary `openrouter_in_flight_budget` (the client already retried) | The speaker moves to a spare |
| `provider` | Any other 403, 404, an error inside the reply, any other status | The speaker moves to a spare |

`auth` and `credit` stop the hearing because every model uses the same key, so no spare can
help (`FailureKind.stops_hearing`). A `credit` error carries our own fixed sentence, never
OpenRouter's, because that text goes into the events and the export and can name amounts (#109).

One speaker's turn (`_turn` and `_try_model` in `hearing/engine.py`):

```mermaid
flowchart TD
  S["Call the model"] --> Q{"Call worked?"}
  Q -- "no: auth or credit" --> STOP["Stop the hearing"]
  Q -- "no: any other kind" --> SP
  Q -- yes --> P{"Answer readable?"}
  P -- yes --> OK["Given"]
  P -- no --> R["One repair request,<br/>same model"]
  R --> Q2{"Repair call worked?"}
  Q2 -- "no: auth or credit" --> STOP
  Q2 -- "no: any other kind" --> SP
  Q2 -- yes --> P2{"Readable now?"}
  P2 -- yes --> OK
  P2 -- no --> SP{"Fewer than 2 models used,<br/>and a spare left?"}
  SP -- yes --> S2["Switch to the spare,<br/>start from the original messages"] --> S
  SP -- no --> NG["Not given"]
```

- `MAX_MODELS_PER_SPEAKER = 2`, so one speaker makes at most four calls. A spare comes from
  `Lineup.substitute`: the next unused spare of the same pool in multi-model mode, or the next
  model in `SINGLE_MODELS` in single-model mode ([lineup spec](../openspec/specs/lineup/spec.md)).
- **An advocate not given** fails the hearing (`advocate_without_argument`), because each judge
  needs all four arguments. **A judge not given** counts as "not given", and the hearing still
  finishes with the count.
- **A stop** cancels the speakers still running. Each phase is an `asyncio.TaskGroup`; the first
  `_StopHearing` or `_AdvocateFailed` cancels its siblings, and a stop outranks a failed advocate.
  Cancelled attempts are recorded as `cancelled` with usage unknown, and every model stream is
  closed.
- **Cost:** a failed attempt's text is discarded, but its usage is counted. When the provider
  reported no usage, `cost_complete` is false, so the totals never claim to be exact. A cost that
  is not a finite number of 0 or more is unknown (`cost_usd` is None, B23): the answer is kept, it
  is left out of the sums, and `cost_complete` is false.
- **No exception escapes `run_hearing`** for a model failure. The result's `status` and
  `failure` say what happened. Only a programming error (for example a lineup that misses a
  speaker) raises.

## 4. The runner and the app lifespan

[ADR 0010](adr/0010-in-memory-hearing-runner.md) records why the runner is in memory and why
the app is one process, [ADR 0012](adr/0012-real-and-offline-hearings.md) why there are two; the [runner spec](../openspec/specs/runner/spec.md) has the rules.

- **Lifespan (`main.py`):** at startup it reads `Settings` and makes one `HearingRunner` per kind
  of hearing, each with its own model client (`get_client(kind, settings)`) and `ModelCatalog`
  (#109). Offline always: the fake client, paced by `DEMO_PACE_S` (0 s by default, 0.1 s in the
  Docker image, at most 1 s), on `offline_settings(settings)`, which puts every model setting back
  at its default. Real only when a key is set: `OpenRouterClient`, never paced. `app.state` keeps
  the settings, the offline runner (`runner`) and `real` (a `RealHearings`, which holds the real
  runner if there is one). It also opens the store
  (`open_store`, [ADR 0011](adr/0011-saving-hearings.md)), which gives the storage state: `off`
  with no `DATABASE_URL`, `on` when the `hearings` table is there, `error` when the database
  can't be opened (one `STORAGE ERROR` log line, password hidden; the app runs without saving).
  The store goes to both runners, and the state to `app.state.storage` for `/healthz`. At shutdown
  it closes the runners first, both together (`asyncio.gather`, so two take no longer than one), so
  no stream is cut mid-record and pending saves finish, then the store, then the clients. Settings are never read at import time.
- **Start:** `HearingRunner.start(mode, model, seed)` takes a slot before any `await`, draws a
  fresh lineup, starts `run_hearing` as its own asyncio task and returns a `uuid4().hex` id. It
  refuses at once with `RunnerBusy` at `MAX_RUNNING_HEARINGS` (default 3; no queue), and with
  `RunnerClosed` during shutdown. A lineup error goes back to the caller, and no hearing is
  created.
- **A real start (`real.py`, #109):** `RealHearings.start(mode)` runs under one lock, so two
  starts can't count on the same credit. It reads the credit fresh (`CreditCheck.remaining`, one
  GET to OpenRouter's key address, 5 s, no retry), then decides: unreadable or no limit on the key
  gives `unchecked`; less than `MIN_CREDIT_PER_HEARING_USD` gives `budget`; less than that for
  every real hearing running plus the new one gives `RunnerBusy` (the money is held, not gone);
  otherwise the real runner starts it. With no key, or a made-up name (`fake/`) left in any model
  list, it is `not_open`, with one startup log line naming the settings. `state()` gives the same
  answer for the page from a reply at most 60 s old, failures included.
- **Follow:** each hearing keeps one event log. `follow(id, start=n)` gives a reader every event
  from index `n`, then each new one, until the last. Readers keep their own positions, so a slow
  or departed reader never slows or stops the hearing.
- **Memory:** the last `KEEP_FINISHED_HEARINGS = 20` hearings that ended stay readable in each
  runner; the oldest is dropped first.
- **Endings:** `RunState` is `running`, `finished`, `failed` (the engine's own failure),
  `crashed` (an unexpected error) or `stopped` (shutdown). For the last two the runner adds its
  own final event, `hearing_stopped`, so every reader ends. On shutdown it waits up to
  `SHUTDOWN_WAIT_S = 5` seconds for cancelled hearings.
- **Saving (step 9, #83):** every ending goes through one method, `_end`, which hands the
  hearing to the saver (when there is one) exactly once, as an `EndedHearing`: id, state, start
  and end times (UTC), mode and seed from the lineup, case id, `simulated` (true exactly when the
  runner's kind is offline, #109), the events and the result. The save runs in a worker thread
  (`asyncio.to_thread`), so it never delays a reader or frees a slot late; a failure is logged
  with the id. A hearing that ignored its cancellation and finishes after shutdown saved it as
  stopped is not saved again. After the hearings' wait, shutdown waits at most
  `SAVE_WAIT_S = 5` seconds for pending saves and logs the id of any still running.
- **One process:** the Dockerfile runs uvicorn with no `--workers`, because a hearing lives in
  the memory of the process that started it. A restart loses every running hearing; ended ones
  are saved when `DATABASE_URL` is set, and reopen from the database after the restart (#84).
- **Routes (`main.py`, [stream spec](../openspec/specs/stream/spec.md)):**
  `POST /hearings` takes `{"kind": "real", "mode": …}` or `{"kind": "offline"}` (422 otherwise;
  an offline hearing always runs in multi-model mode, so all seven voices differ) and answers 201
  with `{"id", "url"}` and `Location`; 503 with `Retry-After: 30` (`RETRY_AFTER_S`) for
  `RunnerBusy` and `RunnerClosed`; 403 with `{"reason": "budget" | "not_open" | "unchecked"}` when
  a real hearing can't start. `GET /real-hearings` gives `{"state": …}` (the same three, or
  `open`) with `Cache-Control: no-store`, never an amount. `GET
  /hearings/{id}/events` decides its status in the `open_stream` dependency, before any 200:
  400 for a bad `Last-Event-ID` (at most 18 digits, B96), before any lookup; then the lookup
  (`reopen.find_hearing`: both runners' memory first, then the store when storage is on), with 404 for an
  unknown id, 500 for a saved row that can't be read (`UnreadableHearing`) and 503 with
  `Retry-After: 30` for a database that can't be read (`StorageUnavailable`); then 204 for an
  ended hearing, in memory or saved, already read to the end. A saved hearing's reader is a
  generator over its saved events, so it never waits. A reader opened there is closed on any
  early exit. The 404 text follows the storage state: on gives `not_found_body_saved`, off or
  error gives `not_found_body` (B135). `GET /hearings/{id}/export.json` uses the same lookup:
  200 with `Content-Disposition: attachment; filename="verdikt-hearing-<id>.json"`, 409 while
  the hearing runs, and the same 404, 500 and 503. `GET /hearings` (#85) is the past hearings
  page: `page` is read as plain text and checked first (`page.parse_page`: 1 to `MAX_PAGE` =
  1000, digits only, no leading zero), so a bad value never reaches the store and never gets a
  JSON 422; it gets 200 with "No hearings on this page". Storage off or error gives one shared
  200 message without asking the store; storage on asks `store.summaries(limit=21, offset=…)`
  in a worker thread (21: one more than a page tells whether "Older" shows), and a
  `StorageUnavailable` gives the 503 message page with `Retry-After: 30`.
- **The stream:** our own `EventStreamResponse`, not `fastapi.sse`, which in FastAPI 0.148 logged
  a `BrokenResourceError` traceback on every early disconnect (design D6 of the change). A reader
  task alone reads the follower, inside `aclosing`, and fills a queue; the body waits on the
  queue with `KEEPALIVE_S = 15` and sends `: ping` on a timeout, so a quiet spell never cuts a
  read. Any end cancels the reader task, which closes the follower; the hearing runs on.
- **Shutdown and open streams:** on SIGTERM uvicorn waits for open connections before the
  lifespan shuts the runner down, and a stream of a running hearing stays open until then. The
  Dockerfile's `--timeout-graceful-shutdown 10` cuts open streams after 10 s, so a redeploy
  cannot stall; those viewers get no `hearing_stopped`, and a reconnect gets 404. Only then
  does the lifespan's shutdown run (up to about 10 s: the hearings, then their saves), so a
  whole stop takes about 20 s at worst, inside Render's 30 s shutdown delay.

## 5. Records and events

Both are frozen Pydantic models (`hearing/records.py`, `hearing/events.py`), so they convert to
plain data and back. The stream sends the events to the browser in that form, and the hearing
page draws them (section 8); the store saves them (below).

**The record.** `run_hearing` returns one `HearingResult`:

- the hearing: `status` (`finished` or `failed`), `failure` (reason, speaker, message),
  `case_id`, `mode`, `seed`, `prompt_version`, every `SwitchRecord`,
  `single_model_with_substitution`, the `count` (`VerdictCount`, absent when the hearing failed),
  and total tokens and cost with `cost_complete`;
- one `SpeakerRecord` per speaker: role, starting and final model, `status` (`given`,
  `not_given`, `cancelled`, `not_run`), the accepted raw text and its `ParseResult`, a judge's
  `argument_order`, why the speaker gave up, and tokens and cost;
- one `AttemptRecord` per call: number, model, `purpose` (`first` or `repair`), `outcome` (`ok`,
  `call_failed`, `unreadable`, `cancelled`), failure kind or problems, the reply text, the
  `UsageRecord` and the latency measured by the engine.

Two latencies, on purpose. `UsageRecord.latency_s` is the client's: the time of the attempt
that produced the reply, with the waits between the client's own retries left out (B12).
`UsageRecord.client_attempts` says which of the client's attempts that was (1 when it did not
retry). These are the client's attempts within one call, not the engine's: each `AttemptRecord`
is one call the engine made. `AttemptRecord.latency_s` is the engine's own measure of that whole
call, retry waits included. The hearing page shows the usage's, added up per speaker over
every call (failed ones included), and marks the cost incomplete when a call reported none.

The rulings stay separate in the record. The count is computed in code, never merged into a
verdict ([ADR 0004](adr/0004-rulings-never-merged.md)).

**The events.** `HearingEvent` in `hearing/events.py` is a union of exactly **12 event types**,
told apart by their `type` field:

| `type` | When |
|---|---|
| `hearing_started` | First: mode, seed, prompt version, each speaker's starting model |
| `attempt_started` | A call begins (speaker, attempt number, model, first or repair) |
| `text` | A piece of the reply as it streams, tagged with its attempt |
| `attempt_finished` | The call ended and its answer was accepted, with usage |
| `attempt_failed` | The call failed, or its answer was unreadable; a reader drops that attempt's text |
| `repair_requested` | A repair is about to be asked, with the problems found |
| `substitution` | The speaker moved to a spare model |
| `argument_done` | An advocate is done (given or not); a given one carries its accepted, checked argument (`answer`, #101) |
| `ruling_done` | A judge is done, with the verdict or none |
| `count` | The plain count of rulings |
| `hearing_finished` | Last event of a finished hearing, carrying the result |
| `hearing_failed` | Last event of a failed hearing, carrying the failure and the result |

The runner's `hearing_stopped` (in `runner.py`) is **not** one of the 12. It is the runner's
own final event for a hearing the engine did not end (crashed or shut down). A reader of the
runner sees `RunnerEvent`, which is the 12 plus `hearing_stopped`: 13 types.

For one speaker, `attempt_started` comes before its `text`, which comes before that attempt's
`attempt_finished` or `attempt_failed` (hearing spec, "Progress is reported through events that
never wait"). Events from different speakers interleave.

**Events only grow.** The page reads these events as they arrive, and the store saves them, so
an event already sent or stored must keep reading back. Changes to events may only add: a new
event type, or a new field that has a default, at any depth (for example inside the result that
`hearing_finished` carries). No type or field is ever renamed or removed. The rule covers all 13
types, `hearing_stopped` included (hearing spec, "Events only grow").
[`tests/data/event_fields.json`](../tests/data/event_fields.json) pins every type and every field
path in its data, walked from the JSON schema (`result.speakers[].attempts[].usage.client_attempts`, for
example), and [`tests/test_event_fields.py`](../tests/test_event_fields.py) fails if a pinned
path is gone, or if a new one has no default or is not yet pinned. An addition on purpose adds
its paths to the file in the same pull request, so the review sees it.

`argument_done.answer` (#101) is the first field added under this rule. It has the argument
model's type (`ARGUMENT_MODEL`), so reading an event back checks it by the same rules as a checked
argument: three points, a one-sentence position, a closing of 120 words or fewer, no unknown
section. An event written before the field existed reads back with no answer, and older code
ignores the field, so a rollback still reads newer rows. The same answer is also in the result's
speaker record; the page uses only the event's (section 8). A trade-off: a hard rule tightened later
in `outputs.py` would make saved hearings with an answer (in this field or in `result`) unreadable,
so such a change must consider the saved hearings.

**The saved row** (`storage/models.py`, [ADR 0011](adr/0011-saving-hearings.md)). One row per
ended hearing in the `hearings` table: `id`, `created_at` and `ended_at` (UTC), `state`, `mode`,
`seed` (`BIGINT`), `prompt_version`, `case_id`, `simulated`, the token and cost totals and
`cost_complete` (empty without a result; `simulated` is true exactly for an offline hearing, so the
kind needed no new column, #109), `ruling_counts` (a JSON object such as
`{"JUSTIFIED": 2, "NOT JUSTIFIED": 1, "not given": 0}`, empty without a count), `event_count`,
`events` (text: a JSON array, each item exactly as the stream sent it), `result` (text: the
`HearingResult` JSON, empty for a crashed or stopped hearing) and `storage_version` (1). Loading
reads `events` and `result` with `model_validate_json`, so a saved record that breaks a rule of
the records is refused. A demo hearing's row is about 95 kB. The routes read a row through
`HearingStore.find`, which turns a validation or version error into `UnreadableHearing` and any
other error into `StorageUnavailable`, each logged once with the id and the password hidden.

The export (`reopen.HearingExport`, #84) is not the row: it is `{id, kind, state, created_at,
ended_at, events, result}`, with `events` exactly as the stream sends them and `result` null for
a crashed or stopped hearing. It is built from the runner's `snapshot` (the same `EndedHearing`
a saver gets) or from the saved row, and the two are byte-equal.

## 6. Testing strategy

Every test runs offline and costs nothing. `uv run pytest` runs them all; CI runs them on every
pull request ([README: Tests and quality](../README.md#tests-and-quality)).

### What keeps the tests offline and repeatable

- **The fake client** (`llm/fake.py`, [ADR 0005](adr/0005-fake-client-first.md)). With no
  script it gives a deterministic, `[SIMULATED]` answer in the requested format. Its sentences are
  in `llm/fake_text.py`. An argument with a `DemoVoice` uses only its side's passages, and only
  its own half of them (`passages[place % 2 :: 2]`), so no advocate sentence shows twice in a
  hearing; a ruling draws from one shuffled list of 14, so it never repeats itself. With a script,
  each model gets a list of steps: `Answer` (the normal answer), `Reply` (exact text, for broken
  answers), `Fail` (an `LLMError` of a given kind, optionally after some text) and `Hold`
  (nothing until an `asyncio.Event` is set). It records every call. Every failure path in
  section 3 is tested this way. It can also pace its text: `pace_s` seconds between one piece and
  the next, waited through an injected `sleep` (`asyncio.sleep` by default). Tests pass a sleep
  that records its calls, so they count the pauses and never time them; the pace is 0 unless set.
- **The network block.** An autouse fixture in `tests/conftest.py` makes any host lookup or
  socket connection raise; only local Unix sockets, which asyncio uses internally, are allowed.
  `tests/test_no_network.py` proves it. The real OpenRouter client is tested against
  `httpx.MockTransport`.
- **Settings cleared.** Another autouse fixture ignores `.env` and removes every model setting,
  the demo pace and `DATABASE_URL` from the environment, in any letter case (`CLEARED_SETTINGS`).
  `tests/test_offline_settings.py` proves it. CI sets junk values for all those settings
  (`.github/workflows/ci.yml`; some of them invalid, so `Settings` cannot even load them), so
  the suite fails if the fixture ever stops clearing one. The junk `DATABASE_URL` is not a URL
  at all: a stray one would give storage `error`, and the exact `/healthz` test would fail.
- **SQLite only.** The storage tests use SQLite files in `tmp_path`. No test opens a Postgres
  connection: psycopg connects through its own C library, which the network block can't stop,
  so Postgres URLs are only parsed. Tests that hold a save on a thread release it themselves in
  a `finally`, because the event loop's teardown waits for worker threads.
- **Restarts.** A restart in the reopen tests (#84) is a new, empty runner on the same SQLite
  file: the stream tests' `serve` fixture put on the app again with the same store. One test
  (`test_a_real_restart_reopens_a_saved_hearing`) runs two real app startups through the
  lifespan instead. The fixture `reopened-finished-multi.json` is a hearing saved and read back
  that way; the page's Node tests replay it to the same state as the live hearing. Postgres is
  checked by hand, in Docker (step 9's verification).
- **The list's SQL** (#85). `test_summaries_select_neither_the_events_nor_the_result` records
  every statement the store sends (SQLAlchemy's `before_cursor_execute`) and checks that the
  list never names `hearings.events` or `hearings.result`; a second test overwrites both
  columns with text that is not JSON and the list still works. The past hearings route's tests
  wrap the store's `summaries` in a spy, so they prove a bad `page`, storage off or error, and
  the home page never ask the store.
- **One wording, two languages** (#85). `tests/data/count-wording.json` holds counts and amounts
  with the exact text the hearing page shows. pytest checks the server's `count_text`, `money`
  and `VerdictCount` against it, and `tests/js/hearing/wording.test.js` checks `view.js`'s
  `pageView` against the same file, so the past hearings page and the hearing page can't drift
  apart. Money rounds an exact half up, as JavaScript's `toFixed` does (0.125 gives $0.13).
- **Fingerprints.** `tests/test_prompts.py` keeps a SHA-256 of every rendered prompt per
  `PROMPT_VERSION` and roster: changing prompt text without bumping the version fails.
  `tests/test_llm_fake.py` keeps two for the unscripted fake client's answers (plain speech and
  arguments without a voice; rulings and arguments in each voice), so the demo output cannot
  drift unnoticed.
- **Timing margins.** Timing checks assert only safe lower bounds with wide margins, never tight
  upper ones (`LATENCY_FLOOR_S` in `test_hearing.py`, B68 in `test_llm_openrouter.py`), and the
  runner tests use `Hold` steps instead of sleeps. A slow CI runner cannot fail them.
- **The name check.** No module except `case.py` may contain any word of a person's name from
  the case, the case title, or banned words (section 1).
- **The event fixtures** (#68): the contract between the runner and the hearing page.
  `tests/make_event_fixtures.py` runs six real offline hearings (the runner, the engine and a
  scripted fake client, with fixed settings, fixed seeds and no pace): finished in multi-model
  mode, finished in single-model mode with a repair and a switch, a ruling not given, an
  advocate with no argument, a refused key, and a shutdown. It saves each one's events in
  `tests/data/events/`, one JSON event per line, plus the page data of a hearing's page. The
  page's JS tests replay these files. `tests/test_event_fixtures.py` runs the generator again
  and fails if any file differs, checks that every event parses as a runner event, and that the
  files together use all 13 event types. When an event changes on purpose, run
  `uv run python tests/make_event_fixtures.py` and review the diff in the pull request.
  Two choices keep the files identical from run to run. Every `latency_s` is set to 1.0 after
  the run, because latency is measured on the wall clock; no clock is patched, since patching
  `time.monotonic` would also drive asyncio's loop clock, and a test proves the step changes
  nothing but latencies. And no fixture has two speakers cancelled at the same moment: such
  "cancelled" events can come in either order, so the scenarios hold one speaker at a time.

### What each area's tests cover

| Area | Test files | What they check |
|---|---|---|
| llm | `test_llm_fake.py`, `test_llm_openrouter.py`, `test_catalog.py` | Fake client scripts and determinism, each side's own sentences and no repeats (#103); status to kind mapping, retries, streaming, the call deadline, usage kept on failure; the catalog: its cache and refresh, and dropping unlisted models before a draw |
| lineup | `test_lineup.py` | Seeded draws in both modes, pools and spares, one model per family, the single-model list and its fallback, the mode and pool settings |
| prompts | `test_prompts.py` | Who sees what, the evidence and side rules, the answer formats, token limits, the repair request, fenced arguments, fingerprints, the name check |
| answers | `test_answers.py`, `test_outputs.py` | Reading answers back, forgiven noise, errors versus warnings, the count; the one format definition and the fake client answering in it |
| hearing | `test_hearing.py` | Order and isolation, seeded argument order, repair then spare, stop rules, cancellation, the record, event order, a full offline hearing, each advocate's demo voice and no sentence twice in a hearing (#103) |
| real hearings (#109) | `test_llm_credit.py`, `test_llm_refusals.py`, `test_real.py`, `test_real_start.py` | Reading the credit (bad replies, no limit, the one-minute memory, one shared request) and what is never logged; the 402 and 403 refusals; the decision for each amount, two starts at once; both kinds over HTTP, each kind's own limit, the 403 reasons, both runners in one app |
| runner | `test_runner.py` | Ids, readers from any index, the limit, memory bound, crash and shutdown endings; each ended hearing handed to the saver once (a late finish too), saves that never delay a reader, failed saves, the bounded wait for saves at shutdown |
| storage | `test_storage.py` | The setting and the URL (both Postgres forms, refused schemes, garbage), the table's columns and types, the row of each end state, round trips (UTC times, a broken row refused), failed saves, the key and the password never saved or logged, off/on/error at startup, end to end through the runner; the list of summaries (newest first, the id tie-break, limit and offset, rows left out, summary columns only, unavailable) |
| app | `test_app.py`, `test_offline_settings.py`, `test_no_network.py` | Pages and `/healthz` with the storage state, the lifespan (client, store, runner, shutdown order, hearings saved as stopped at shutdown); settings and the network block |
| page | `test_page_data.py`, `test_hearing_page.py`, `test_past_hearings.py`, `test_start_form.py`, `test_characters_page.py`, `test_event_fixtures.py`, `test_page_style.py` | The page data (cast, headings, words, avatars and initials, the shared speaker list, the Characters groups, the committed pictures' size and segments); the page route, its HTML and the not-found page; the past hearings page (the page check, row text, paging, storage states, the 503, the way back, the table's roles) and the entry cards; the Characters page (groups, cards, the back link, only the site script, the store never asked, the layout) and the home page's Characters card and portrait row; the event fixtures; the page-file checks |
| page scripts | `tests/js/hearing/*.test.js` (Node's own runner) | Every event type's effect on the cards, replay equals live (in one go, one by one, each event twice, seeded resumes), two cancellations in either order, connection lost, the views and the announcements, and that the deciding modules touch no browser object; `stream.js` against a fake `EventSource` (a temporary drop is not a lost connection); the speaker filter (`filter.test.js`): each choice's pressed flag and hidden parts, an unknown choice, the state and the announcements untouched, hidden cards kept up to date, where a shown box goes |
| stream | `test_stream.py`, `test_event_fields.py` | Starting over HTTP and every reply code, the SSE format, resuming, 204 and 404, keep-alive, disconnects (one, and many early ones with no error logged), the API description; every event type and field pinned |
| fidelity | `test_case.py` (and the case text checks in `test_prompts.py`) | Case data word for word from `docs/case-pack.md`, in the pack's order |
| architecture | `test_architecture.py`, `test_packages.py` | No import cycles, httpx only in `llm/`, the database libraries only in `storage/`; every public name still imports from its package |
| demos | `test_fake_demo.py`, `test_hearing_demo.py`, `test_lineup_demo.py`, `test_prompts_demo.py` | Each offline demo runs and prints what it should |

CI ([`ci.yml`](../.github/workflows/ci.yml)) has three jobs: `test` (ruff lint, format check,
pytest with junk settings, then `node --test tests/js/` on the Node version in `.node-version`,
with a 5-minute limit on that step, since a test's own timeout cannot stop a module that loops
forever),
`docker` (build the image, start it, check `/healthz`) and
`secrets` (gitleaks over the whole history).

## 7. The last steps, and what is still planned

The order is in [`docs/roadmap.md`](roadmap.md): step 10 comes before step 9.

- **Step 10, the hearing page.** The routes, the live stream (section 4) and
  the hearing page at `/hearings/<id>` (section 8, #68), the start form on the home page
  (section 8, #76) and the speaker filter (section 8, #73) are built, with no change to the
  engine or the runner. Step 10 is done.
- **Step 9, saving hearings.** Saving is built (#83): `storage/` (section 1), hooked into the
  runner where a hearing ends (section 4), with the row in section 5. Reopening and the export
  are built (#84): `reopen.py`, the page and stream routes falling back to the store, and
  `GET /hearings/{id}/export.json` (section 4), checked once by hand against Postgres in Docker.
  The past hearings page is built (#85): `HearingStore.summaries`, `page/past.py`, `GET
  /hearings` (section 4) and the entry cards (section 8), with its list query checked by hand
  against Postgres in Docker. Step 9 is done.
- **Step 11, limits.** Built (#109): two kinds of hearing, `real.py` and `llm/credit.py`
  (section 4). A cost ceiling per hearing, a limit per visitor, a cap on open streams and a daily
  cap are left out on purpose, and the `budget.py` planned for them was dropped
  ([ADR 0012](adr/0012-real-and-offline-hearings.md)). Step 11 is done.
- **Step 12, batch mode.** Skipped.
- **Step 13, the first real hearing.** Done. The first real hearings ran locally on 17 Dec
  2026 and led to the inline list split and the thinking budgets (#111); two more, on 20 Dec, finished
  with them. Since 21 Dec the live site has a key and runs real hearings (#113). The
  owner skipped the other checks that need a key, so OpenRouter's refusals are tested only with
  made-up replies ([the reasons](verification/step-13-first-real-hearing.md#the-checks-that-were-skipped)).

## 8. Front end

The foundations come from #72; the hearing page from #68; the start form from #76; the speaker
filter from #73; the group-chat layout from #90; the Characters page from #93; the advocates'
labeled parts from #101.

- **Routes** (all in `main.py`): `GET /` is the home page, thin: it calls
  `verdikt.page.build_start_data` and renders `index.html`. `GET /hearings/{id}` is a hearing's
  page, thin like `index()`: it looks the id up with `reopen.find_hearing` (the runner, then the
  store), calls `verdikt.page.build_page_data` and renders `hearing.html`, the same page for a
  hearing in memory and a saved one. An unknown id gets `message.html` with status 404 and the
  not-found text for the storage state; a saved hearing that can't be read gets `message.html`
  with 500, and a database that can't be read gets it with 503 and `Retry-After: 30` (#84). These
  are answered from inside that route, not from an app-wide handler, so the API's errors
  (`/hearings/{id}/events`, `/hearings/{id}/export.json`, unknown paths) stay JSON.
  `GET /hearings` is the past hearings page (#85), thin as well: it checks `page`, asks the
  store's `summaries` when storage is on, calls `verdikt.page.build_past_data` and renders
  `hearings.html`. Its states are the list, an empty list, "No hearings on this page" and "Past
  hearings aren't available" (storage off or error), all 200; a list that can't be read gets
  `message.html` with 503. `POST /hearings` on the same path is unchanged.
  `GET /characters` is the Characters page (#93), thin, loading only the site script (the
  snow button's, #99): it calls
  `verdikt.page.build_characters_data` and renders `characters.html`; it never asks the store or
  the runner. The home page's context also gets `speakers` (from `build_speakers`) and the seat
  values, for the Characters card's portrait row only.
- **Templates** (Jinja2, `src/verdikt/templates/`): `base.html` is the one base layout (viewport
  and `color-scheme` tags, `tokens.css` then `page.css`, a `content` block, a `page_class` block
  for a wider page, and a `theme` block that names the page's theme on `<body>`:
  `class="theme-home"` by default, `winter` from `characters.html`, `storm` from `hearing.html`;
  #97). The theme is on `<body>`, not `<main>`, so `<main>`'s markup is unchanged. `partials/` holds one file per page part: `case_header.html`,
  `charge_sheet.html`, `speaker_card.html`, `ruling_sections.html`, `status_line.html`,
  `banner.html` (rendered once per kind, hidden), `count.html`, `role_line.html` (#97, B155: an
  advocate's role line as two `.role-part` blocks split at the case data's " · ", which stays in
  the text in an `.sr-only` span; a judge's line whole), `noscript.html` (each page
  passes its own notice), `empty_state.html`, `start_form.html`, `entry_card.html` (#85: a
  title, one line and a quiet button to another page; reusable, the caller passes the four
  values) and `back_link.html` (#90: the quiet "← Back to the case" link, the first line of both
  the past hearings page and a hearing's page; its class stays `past-back`, so the past hearings
  page's HTML did not change). #93 adds `character_card.html` (one speaker on the Characters
  page: a square, `aria-hidden` picture or the initials, the name, the role line, the
  description) and `portrait_row.html` (the Characters card's decorative row: the advocates'
  group, one divider, the judges' group); `entry_card.html` includes the row only when the card
  passes `portraits`, so the Past hearings card's HTML is unchanged. A page extends the base and
  includes partials: `index.html` is the home page (the Characters card first, above the case
  header; then the two start boxes (`start_form.html`, real, and `offline_form.html`, which share
  `start_controls.html`), then the past hearings card, always shown: the home page never
  asks the store), `characters.html` the Characters page, `hearing.html` a hearing's page, `hearings.html` the past hearings page,
  `message.html` a page with only a message (not found, or a saved hearing that can't be
  reopened). Since #99 `base.html` also includes `partials/snow.html` twice, outside `<main>`
  (the back layers before it; with `front` set, the front wind after it), and
  `partials/snow_toggle.html` (the snow button) before `<main>`; and it ends with a `scripts`
  block whose default loads `js/site/main.js`. `index.html` and `hearing.html` override that
  block with their own module (their JSON data block stays in `content`), so every page loads
  exactly one script file. `hearing.html` holds one block, `data-field="export"`, with the download link to the
  export and the past hearings card, hidden until the page's script applies a final event
  (`view.js`'s `exportShown`); the script only shows or hides that block, and the card inside
  carries no `data-field`, `data-banner` or `data-filter`, since the script looks those up
  page-wide.
- **The past hearings page** (`hearings.html`, data from `page/past.py`): a table on a wider
  measure (`--measure-list`), with a caption, header cells with `scope="col"`, `<time>` for the
  start, and one "Open" button per row whose accessible name includes the start time. Below
  600 px the header row is hidden for the eye (kept for screen readers) and each row becomes a
  block: time and state, then kind, count and cost parted by a gap (no dots: a dot could start
  a wrapped line, #95), then Open; no sideways scrolling. Every
  state links back to the case at the top (a quiet brass link, underlined on hover and focus) and
  at the bottom (an outline button left of "Newer" and "Older"), the arrow in an
  `aria-hidden` span. The page loads only the site script (the snow button's, #99).
- **The Characters page** (`characters.html`, data from `page/characters.py`): the back link,
  the heading, then one group per seat and one for the judges, each headed by the speaker
  filter's word (`filter_defense`, `filter_prosecution`, `filter_judges`). Every speaker comes
  from `page/speakers.py:build_speakers`, the one list the hearing page and the home page's row
  also use, plus its `description` from `case.py`; the hearing page's data keeps its six fields.
  The grid is three columns inside `--measure-list`, two between 761 and 880 px (#97, B155: a
  role line's longer part needs 237 px at `--text-xs`), one column inside the 760 px query, the
  square picture on top (`aspect-ratio: 1`). The home card's portraits are `--portrait-size`,
  round, on the side colors (`.side-defense` now sets `--accent` too), and wrap a group at a time.
- **Data in:** the home page gets `case` (from `case.py`), `labels` (`LABELS` from
  `labels.py`) and `data` from `build_start_data`: the two modes with their labels and hints,
  the default mode (from `HEARING_MODE`), the start URL (`/hearings`), the address that says whether
  real hearings are open (`/real-hearings`), whether that is already known to be no (no key), and
  every word. It never holds a model id or an amount. A hearing's page also gets `data`, from the `page/` package: the cast in the
  case's order (key, name, side, role line, initials, avatar file), the section headings from
  `outputs.py`, the count label, every word from `labels.py`, whether the hearing is offline and
  the events URL. For an offline hearing `view.js` writes one fixed model line ("Ready-made text, no
  AI") on every card and leaves the usage and totals lines empty; the events and the export keep
  the made-up model names and zero costs (#109).
  The cast comes from `page/speakers.py:build_speakers` (#93), shared with the home page's
  portrait row and the Characters page.
  The template draws the cards (or the start form) from `data`, and the same dict goes into
  the page as one
  `<script type="application/json" id="page-data">` block (Jinja's `tojson`, which escapes `<`,
  `>` and `&`), so the cards and the scripts cannot disagree. Names, the title and the facts come
  only from `case.py`, and the words only from `labels.py`.
- **Look:** `static/tokens.css` defines every color, font family (system stacks only), font size,
  spacing value, radius and shadow as a CSS variable. Three page themes, all dark, in one
  slate-blue family (#97): `:root` is the home theme (also the past hearings page and the message
  pages), and `.theme-winter` (the Characters page, the lightest) and `.theme-storm` (a hearing's
  page, the darkest) override colors (and storm the card shadow, the halo and the strip) only. A theme block restates
  `--focus-color: var(--color-brass)`, since a `var()` resolves where it is declared and the
  `:root` ring would keep the home theme's brass. The token is still named brass: gold, except
  frost (`#e4ecf2`) on the Characters page. The body's background is the theme's color with a
  radial glow (`--color-glow`, `--glow-size`, `--glow-at`) that scrolls with the page (no
  `background-attachment: fixed`, broken on iOS Safari). Cards are lifted: one grouped rule gives
  `.panel`, `.card`, `.count`, `.entry-card`, `.character-card` and `.mode` the radius and
  `--shadow-card`, on solid backgrounds, so a bubble's tail still matches its bubble. The mode
  tiles: the whole label is the target, two equal columns from 601 px and stacked below; the
  radio is clipped (as `.sr-only`, never `display: none`); the chosen tile
  (`.mode:has(input:checked)`) changes only its border color (brass) and background
  (`--color-tile-chosen`), its border `--tile-border` wide either way, so nothing moves; keyboard
  focus rings the tile (`.mode:has(input:focus-visible)`, `--tile-focus-offset` out, clear of
  the chosen border). `static/page.css` uses only those
  variables; its only literal lengths are `1px` hairlines and the widths in `@media` conditions,
  where variables do not work. Brass is the focus ring and also a text color: the verdict and
  "Show all" (with its own contrast pair).
- **Button motion (#99):** `.button`, `.filter-button` and `.mode` fade their colors over
  `--motion-fast` (transitions only, no keyframes), lift by `--lift` on hover inside
  `@media (hover: hover)` only, and press to `--press-scale` on `:active`. Buttons exclude
  `:disabled` and `.is-busy`, and the busy start button has `transform: none`. Hover brightens by
  color tokens (`--color-panel-hover`, `--color-brass-hover`, one pair each per theme), not by
  `filter`. A hovered unchosen mode tile gets `--color-line-hover`, a brighter neutral border,
  never the brass: on a tile, brass means chosen. The snow button (`.snow-toggle`) moves the
  same way. The one reduced-motion rule also gives these four `transform: none` (and only these:
  the bubbles' tails keep their `translate`/`rotate`), and hides `.snow` and `.snow-toggle`.
- **Readable over the snow (#99):** one grouped rule gives `.status-line`, `.case-number`,
  `.case-header .note`, `.part-note`, `.totals` and `.export` a strip: `background` and a spread
  `box-shadow` (`--space-2`) in `--strip-color`, which changes no box, so the status line's
  reserved heights (B148) hold. The short lines are `width: fit-content`. Once the download block
  shows, the totals and the download line right under it share one strip (a `.totals::after` at
  `z-index: -1` over both, the totals' own strip off), so two widths never make steps.
  `--strip-color` is
  `transparent` in `:root` (home shows the case header too) and the panel in `.theme-storm`. The
  back link, `.case-header h1` and `.hearing-part > h2` get `text-shadow: var(--text-halo)`:
  `none` in `:root`, two blurs in storm's `--color-bg`.
- **Snow (#99).** Two containers, `.snow-back` (fixed, `z-index: -1`: `<body>` has no position
  or z-index, so it sits in the root's back layer, after the background and before every card)
  and `.snow-front` (fixed, `z-index: 1`, above the cards), each `aria-hidden`, `inset: 0`,
  `overflow: hidden` and `pointer-events: none`. Each holds a gust group (`.snow-gust`) and its
  moving layers (`.snow-layer`): `light-far`, `light-near`, `haze`, `far`, `mid` and `near` at
  the back, `wind` in front. A layer is an empty box with an SVG tile from `static/snow/` as a
  plain repeated background (no mask, no filter, no canvas); the files are named in
  `tokens.css` (`--snow-tile-url-*`), because "snow" is a CSS color name and `page.css` may hold
  none. Which layers show is a token: `--snow-light: block` and `--snow-blizzard: none` in
  `:root`, flipped in `.theme-storm`, so a theme's unused layers are `display: none`. The light
  layers fall straight down one tile per loop (`flake-fall`); a blizzard layer is centered,
  rotated to its own angle (`--snow-angle-*`, 13° to 20° below horizontal) and travels one
  tile along its own x axis (`flake-blow`), so a loop restarts with no jump. Each is sized
  from tokens to cover the window at every moment of its loop and the gust's sway
  (`--snow-span-x-13` and so on, in `vw` and `lvh`). The gust (`flake-gust`, storm only)
  changes only the group's opacity and transform. `.snow` is `display: none` until the script
  puts `.snow-on` on `<html>`; then the containers show and fade in (`flake-in`, 0.5 s). The
  flake color is `#ecf3f9`, in the tiles and as `--color-snow`; the front wind's opacity
  (`--snow-wind-opacity`, 0.26) keeps every storm text pair at 3:1 or more at the gust's peak.
- **The snow button (#99)** (`partials/snow_toggle.html`, `.snow-toggle`): a `type="button"`
  with `aria-pressed` and `data-snow-toggle`, `hidden` in the HTML. Its name is the snow word
  (`labels.snow`); the state words sit in an `aria-hidden` span, both in one grid cell, CSS
  showing the one `aria-pressed` picks, so the width never changes. It is `position: absolute`
  with no positioned parent (placed against the page's top, so it scrolls away), `z-index: 2`,
  `min-height: var(--snow-button-h)` (40 px), on the panel color. Above 600 px it sits in the
  page's 48 px top padding; on a phone it sits level with the back link (whose row then gets the
  button's height), or, on a page without one, in 24 px of extra top padding.
- **The snow scripts (#99)** (`static/js/snow/`): `preference.js` is pure (the storage is passed
  in): `readSnow` is false only for a stored "off" and true for missing or throwing storage;
  `saveSnow` stores "on" or "off" and swallows a throw. `toggle.js` touches the page:
  `browserStorage` (null when even reaching `localStorage` throws), `applySnow` (the class and
  `aria-pressed`) and `setupSnowToggle` (apply, show the button, flip and save on click,
  re-apply on a `pageshow` from the back-forward cache). `static/js/site/main.js` only calls
  `setupSnowToggle`; `start/main.js` (inside its browser guard) and `hearing/main.js` call it too.
- **The renderer** (`static/js/hearing/`, ES modules, no build step). Five pure modules decide
  everything the page shows and touch no browser object: `state.js` (the starting state, from
  the page data), `handlers.js` (one handler per event type, all 13), `reducer.js` (`apply`, and
  `streamClosed` for a stream that ends before a final event), `view.js` (each card's view,
  the page's view and the announcements, every word from `labels.py`) and `filter.js` (the
  speaker filter, below). Three browser modules only
  carry out what those decide: `stream.js` opens the `EventSource` with one listener per event
  type and closes it after the final event; `render.js` writes the views with `textContent`
  (the model line word by word, so a line breaks between two models' names, B152),
  classes, `hidden` and `createElement`, appends new text as a tail and follows it unless the
  reader scrolled up; `main.js` wires them and holds no rules. What each event does to a card is
  the event-to-page contract in [`docs/design/hearing-page.md`](design/hearing-page.md).
- **The speaker filter** (#73). Four buttons in a `role="group"` (`partials/speaker_filter.html`),
  one per entry in the page data's `filters`: `everyone`, each seat from `case.py`, `judges`,
  each worded `filter_<key>` from `labels.py`. `filter.js` is pure: `filterView(pageData, choice)`
  gives the pressed flags and which side columns (`data-seat`) and sections (`data-part`) hide
  (an unknown choice is Everyone), and `placeOnShow` says where a text box goes when it is shown
  again. `main.js` holds the choice in one variable, outside the hearing state, and events never
  change it; `render.js` (`renderFilter`) sets `aria-pressed` and toggles `is-filtered-out` on
  the columns and sections only, never on a card (`writeCard` rewrites a card's whole class), so
  every card keeps being written while hidden. The CSS rule names the part too
  (`.side.is-filtered-out`), so it outweighs `.side { display: grid }` wherever it sits (B128).
  On a wide screen the second column is pinned to grid column 2 inside
  `@media (min-width: 761px)` only, so a side keeps its place when the other is hidden and a
  phone never gets a second column. A hidden box has no layout and reads as all zeros, so
  `writeText` neither reads nor sets its scroll while hidden, and when it is shown again it goes
  to the start (finished while hidden), the end (it was following, even if its speaker then
  stopped without finishing, B129) or where it was. The status
  line, banners, count and totals are outside the filter. The group carries `js-reveal`
  (visibility, keeps its space) until the script runs.
- **The group-chat layout** (#90). The two seat columns are the bubble lanes: `hearing.html`
  gives `.sides` the class `chat`, and the rest is CSS on the existing side classes. `.chat .card`
  keeps `--bubble-gutter` (its avatar, `--space-2` and `--tail-size`) free on its tail's side and
  `--bubble-lean` on the other (outside any query, so a phone keeps the lean). Its avatar is
  placed in that gutter, outside the bubble, by CSS only (`position: absolute`; the template and
  every hook are unchanged), and its tail is a `::before` square turned 45 degrees at the
  avatar's middle, pointing at it; `.chat .side-prosecution` mirrors all three. A phone only
  sets `--bubble-avatar` to `--avatar-size-phone`, and keeps two lines for a bubble's usage
  line (B150). The right lane's
  `padding-block-start: var(--lane-offset)` sits on the pinned rule inside
  `@media (min-width: 761px)`, so it holds when that lane is shown alone. The judges' cards are
  outside `.chat`: no tail, no lean. The filter, its pin and `is-filtered-out` are unchanged, and
  no script moves a card. "typing": each card has a hidden, `aria-hidden` span
  (`data-field="typing"`, worded `typing` in `labels.py`) in a `.text-area` grid with the text
  box, both in one cell, so showing it changes no size; `view.js`'s card view says
  `typing` while the card is speaking or retrying, its text is empty and the connection is not
  lost, and `render.js` only toggles `hidden`. Its three dots are a `::after` with a
  `@keyframes` animation; the one reduced-motion rule stops it, and the dots' own rule paints
  all three. The wrapper hides with the box (`:has(> .text-box[hidden])`), so a judge's card
  keeps its height once the full ruling shows (B149). New tokens: `--tail-size`,
  `--bubble-lean`, `--avatar-size-phone`, `--lane-offset`, `--typing-dot`, `--leading-snug`.
- **An advocate's argument in labeled parts** (#101). `argument_done` with `given` and an
  `answer` (section 5) makes `handlers.js` set the card's `sections` from `headings.argument`,
  through the pure helper `sectionsFrom`, which the judges' parts at `hearing_finished` use too;
  `hearing_finished` never touches an advocate, so live, reload, replay and a reopened hearing
  give the same page. The card's `text` stays in the state, hidden by `showText` (`sections ===
  null`), so "Show all" (`done` with text) needs no new rule. Without an `answer` (a hearing saved
  before #101) the card keeps its plain text. `view.js:cardView` puts in a page word
  `section_<key>` from `labels.py` where one exists: only `section_strongest_point_against`
  ("Strongest objection"); `headings.argument` stays equal to `outputs.py`, and the prompts and
  `PROMPT_VERSION` do not change. Every card now has `partials/ruling_sections.html`'s `<dl>`,
  in the same place; in a bubble it replaces the text area (hidden by B149's rule, so it adds no
  space) at the box's height. The advocates' differences are all under `.chat .sections`: the
  label in `--accent` with no gap above its text, a hairline with `--space-3` on each side
  between parts, a fixed `--box-height` with `overflow: hidden` and a `--fade-height` fade to the
  panel color, and `.is-open` (`height: auto`, no fade). The judges' list keeps its look.
  `render.js`'s "Show all" toggles `.is-open` on the list when it shows, else on the text box.
  The text boxes are a whole number of lines plus one padding (`--box-height` 7 lines,
  `--box-height-judge` 9), so a box that follows its newest line never cuts its top line.
- **The two start boxes (#109).** The real box has one line under its heading, with a text for each
  state. All the texts sit in one grid cell and only one is visible, so the line is always as tall
  as the longest one and nothing moves when the state changes. `real.js` is pure: the states, what
  is shown and disabled, and reading the reply of `GET /real-hearings` (anything but a 200 with a
  known state, or no answer in 10 s, counts as "can't check"). A closed box gets `is-closed`, which
  changes the colors of the choices and the button (the `--color-off-*` tokens, no opacity, so the
  line stays bright), and the controls are really disabled (`fieldset disabled`). With no key the
  server sends the box already closed and the script asks nothing. The offline box is its own form
  and never changes; its button is the outline `.button-outline`.
- **The start form** (`static/js/start/`, the same rules as the hearing page's scripts). Each
  form is `action="/" method="get"`, so without JavaScript Enter only reloads the home page, and
  the button is hidden by the `js-reveal` class (`visibility: hidden`, so it keeps its space)
  until the script removes it. The form and the button carry `autocomplete="off"`, and the script
  writes the idle view on load, so a disabled button a browser restores cannot stick (B119). `reply.js` is pure and decides the rest: one request at a time for both forms together
  (a token per start, so a late reply after Back or during a newer start changes nothing), the
  page URL check (`^/hearings/[0-9a-f]{32}$`), the `Retry-After` reading (a whole number from 1
  to 3600, else "in a moment"), the banner for each status (a 403 with a known reason closes the real
  box instead, and the focus goes to the reason), the reset on `pageshow` from the
  back-forward cache, and what the button, the `role="status"` region and the `role="alert"`
  banner show. A good reply stays in flight until the browser leaves the page. The alert region
  has no box of its own and is never `display: none`, so it is in the accessibility tree while
  empty (B120); a new try moves the old banner into an invisible, `aria-hidden` copy in the same
  grid cell, which keeps its space, so the page height and the button do not move (B122). `main.js`
  exports `startForms({doc, win, request, assign, timeout})` and only wires each form's `submit`,
  `fetch` (with a 60 s `AbortSignal.timeout`), `pageshow`, focus and
  `scrollIntoView({block: "nearest"})` to it; the Node tests pass it a stand-in page. Banner
  text comes only from `labels.py`, never from the server's `detail`.
- **Replay equals live.** Each event is applied once, by its index (the stream's event id): an
  index already applied changes nothing, an unknown event type changes nothing, and the state
  is plain data. So a reconnect, a replay of an ended hearing and a live hearing give the same
  page, and two speakers cancelled at the same moment give the same page in either order. The
  Node tests check this against the event fixtures (section 6).
- **Connection lost.** The browser reconnects by itself and sends the last index it saw. Only a
  stream the browser closes for good (a non-200 answer, for example a 404 after a restart) shows
  the connection-lost banner; the page cannot know why, so it says only that.
- **No layout jumps.** The text boxes have a fixed height (a whole number of lines, #101), and every part that appears while
  others are still writing (the usage line, "Show all", a judge's verdict and its note) keeps
  its space while hidden (`.keep-space`); the state label has a fixed width. The status line
  keeps its chips' room from the start (`--chip-row`; two chip rows on a phone, B148, #95). Up to
  760 px the status text takes its own row and the line keeps one chip row under it (#97): with
  the longest status text, mode chip and seed the three did not fit one row between about 601
  and 679 px, and the cards moved 40 px. An advocate's role line is two fixed lines at
  `--text-xs` (B155); between 761 and 1040 px a bubble's state label goes under the name, as a
  judge's above 900 px, since beside it a role line's part wrapped from 761 to 988 px. A
  paced hearing in Chrome moved no card at 1280 or 375 px (B111, and B148 since #95).
- **No framework, no build step:** plain HTML and CSS, served by FastAPI's static files.
- **Static files are checked on every visit (B125, #79).** `/static` is mounted with
  `verdikt.page.NoCacheStaticFiles`, a small `StaticFiles` subclass whose `file_response` adds
  `Cache-Control: no-cache` to every reply, the 200 and the 304 alike; `ETag` and
  `Last-Modified` stay as Starlette sets them. The browser keeps each file but asks the server
  before using it, and an unchanged file costs a 304 with no body. Without the header a browser
  guessed how long to keep the files, so after the PR #78 deploy a returning Safari got the new
  HTML (never stored, as it has no `ETag` or date) with the old `page.css`. File names stay
  unversioned because the page scripts import each other by relative URL (`./state.js`), so a
  version on the link would not reach the modules it imports. The HTML pages get no header, and
  nothing sends `no-store`, which would turn off the back-forward cache the start form's reset
  uses. Cloudflare in front of Render does not store these files (`cf-cache-status: DYNAMIC`),
  so the header is for the browser.
- **The site icon (#103).** `static/icons/` holds `icon.svg`, `favicon.ico` (one 32 px PNG) and
  `apple-touch-icon.png` (180 px, its corners filled, because iOS rounds them itself).
  `base.html` links the ICO, then the SVG, then the Apple icon; in this order Chrome fetches only
  the SVG. Browsers also ask for `/favicon.ico` and two `/apple-touch-icon` addresses by
  themselves, so one handler in `main.py` (`root_icon`) serves those through the same
  `NoCacheStaticFiles` object as `/static`: the same `ETag`, 304 and `no-cache`.

| Rule | Enforced by |
|---|---|
| The page files name no character, no case title and no speaker id (whole words); every file in `templates/` and `static/` is known text (and checked) or a known image or font type | `test_no_names_ids_or_banned_words_in_the_pages` and `test_every_page_file_is_known_text_or_a_known_binary_type` in [`tests/test_prompts.py`](../tests/test_prompts.py) |
| No `style=` in templates, no `.style` in JS | [`tests/test_page_style.py`](../tests/test_page_style.py) |
| No CSS or JS inside a template: no `<style>` element; a `<script>` only with `src` (and nothing inside) or `type="application/json"` (data for the page, #68), so every style and every line of code lives in `static/` and gets its checks | the same file |
| No color values or font families outside `tokens.css` (`.css`, `.html`, `.js`; `static/avatars/` excluded, as images) | the same file |
| No px, rem, em, vh or vw lengths outside `tokens.css`, except `1px` and `@media` conditions | the same file |
| Each declared text/background pair meets WCAG AA (4.5:1 text, 3:1 focus ring), and every text color `page.css` uses has a declared text pair | the same file |
| No code in a template's attributes: no event handler such as `onclick=` and no `javascript:` URL (B109) | `test_no_inline_styles_in_templates` and `test_the_inline_code_check_catches_bad_samples` in [`tests/test_page_style.py`](../tests/test_page_style.py) |
| No script writes HTML or runs a string as code: no `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `eval` or `new Function`, so model text enters the page only as text | `test_no_inline_styles_or_colors_in_js` and `test_the_unsafe_js_check_catches_bad_samples` in the same file |
| Exactly one `prefers-reduced-motion` rule, in `page.css`, turning off every animation, transition and smooth scroll, and keeping `.button`, `.filter-button`, `.mode` and `.snow-toggle` still (no universal transform reset), and hiding `.snow` and `.snow-toggle` (#99) | `test_one_reduced_motion_rule_turns_all_motion_off` and `test_the_motion_check_catches_bad_samples` in the same file |
| Button motion (#99): every hover lift inside `@media (hover: hover)`, a press on each, none while disabled or busy, the busy start button `transform: none`, no keyframes on them, transitions timed by `--motion-fast` | `test_buttons_move_calmly` and `test_the_motion_check_catches_bad_samples` in [`tests/test_snow.py`](../tests/test_snow.py) |
| Snow (#99): every page has one back and one front snow box outside `<main>`, `aria-hidden` with no text, and one snow button before `<main>` (`type="button"`, `aria-pressed`, `hidden`, named by the snow word, never a checkbox, never class `button` or a `data-field`) | `test_every_page_has_the_snow_and_its_button` and its bad-sample test in [`tests/test_snow.py`](../tests/test_snow.py) |
| Snow styles (#99): `.snow` hidden without `.snow-on`, fixed, clipped, no pointer events; the back at `z-index: -1`, the front at 1 and shown only by `--snow-blizzard`; the fade-in; the layers switched by `--snow-light` and `--snow-blizzard`; no filter, mask or background position; the snow keyframes change only `transform` and `opacity`. The themes: light snow alone on home and winter, the blizzard with gusts on storm | `test_the_snow_layers_follow_the_rules` and `test_each_theme_turns_on_its_snow`, each with its bad-sample test, in the same file |
| The tiles (#99): seven SVG files, every color in them `--color-snow`'s value, each file's size its tile tokens' | `test_the_tiles_have_one_color_and_their_tokens_size` and its bad-sample test in the same file |
| The snow button's styles (#99): `min-height: var(--snow-button-h)` of at least 40 px, absolute and above the front wind, no outline change, the two state words in one grid cell picked by `aria-pressed` | `test_the_snow_button_is_tall_above_the_wind_and_keeps_its_width` and its bad-sample test in the same file |
| The front wind (#99): every storm text pair (the mode tile pairs excepted: home only) keeps 3:1 with `--color-snow` mixed in at `--snow-wind-opacity` times the gust's peak | `test_the_front_wind_keeps_storm_text_readable` and `test_the_wind_check_catches_a_brighter_wind` in [`tests/test_page_style.py`](../tests/test_page_style.py) |
| The snow choice (#99): on for a new visitor, "off" only when stored, storage that throws means on and never escapes; the button flips, saves and re-applies after the back-forward cache; `preference.js` names no browser object | [`tests/js/snow/preference.test.js`](../tests/js/snow/preference.test.js) and [`tests/js/snow/toggle.test.js`](../tests/js/snow/toggle.test.js) |
| Gold means chosen (#99): a hovered unchosen mode tile's border is `--color-line-hover`, never the brass, and no hover rule changes a chosen tile's border | `test_a_hovered_unchosen_tile_is_not_gold` and its bad-sample test in [`tests/test_snow.py`](../tests/test_snow.py) |
| Readable over the snow (#99): the strip on the status line and the five small lines, no padding on them, the status line's heights unchanged, `--strip-color` transparent in `:root` and the panel in storm; the halo on the back link, the title and the section headings, `none` in `:root` and storm's background in storm | `test_small_text_on_a_hearings_page_sits_on_a_strip` (also the totals and the download line's shared strip) and `test_the_download_line_comes_right_after_the_totals` in [`tests/test_hearing_page.py`](../tests/test_hearing_page.py) and `test_larger_text_on_a_hearings_page_has_a_halo` in [`tests/test_page_style.py`](../tests/test_page_style.py), each with its bad-sample test |
| Every `/static` reply (CSS, scripts, avatars), 200 or 304, says `Cache-Control: no-cache` and keeps its `ETag` and `Last-Modified`; `main.py` mounts `NoCacheStaticFiles` (B125) | [`tests/test_static_files.py`](../tests/test_static_files.py) |
| The site icon (#103): every page links it three ways, the root addresses answer 200 and then 304 with `no-cache`, the SVG's colors are exactly the home theme's `--color-brass` and `--color-bg`, the ICO is 32 px and the Apple icon 180 px | [`tests/test_site_icon.py`](../tests/test_site_icon.py) |
| Every check reads files in subfolders (`static/js/hearing/`, `static/js/start/`, `templates/partials/`) | `test_every_check_reads_files_in_subfolders` and `test_the_js_checks_read_the_page_modules` in the same file |
| The speaker filter's CSS: the hiding rule names each part (`.side.is-filtered-out`, `.hearing-part.is-filtered-out`), so it outweighs the part's own `display` (B128); the right column's pin is inside `@media (min-width: 761px)` only; the filter row wraps, its buttons are `--tap-min` tall, and the pressed one is filled brass with dark text (a declared pair) | `test_the_filters_hiding_rule_outweighs_each_parts_display`, `test_the_right_column_is_pinned_only_on_a_wide_screen` and `test_the_filters_look`, each with a bad-sample test, in [`tests/test_hearing_page.py`](../tests/test_hearing_page.py) |
| The lanes (#90): the first seat's tail and avatar on the left and the second's on the right, the avatar outside its bubble (and moved nowhere outside `.chat`), on a phone the smaller avatar and a two-line usage line (B150), each seat's lean outside any query, the right lane's offset only on the pinned rule inside `@media (min-width: 761px)`, no tail outside `.chat`, `--bubble-lean` at least `--tail-size`, the judges three columns; `.sides` has the class `chat` and holds the two lanes, with the count, totals and download outside | `test_the_lanes_tails_lean_and_offset`, `test_the_lane_check_catches_bad_samples`, `test_a_phone_bubble_has_a_smaller_avatar_and_room_for_its_usage`, `test_the_phone_bubble_check_catches_bad_samples`, `test_the_seat_columns_are_the_chats_two_lanes` and `test_the_count_the_totals_and_the_download_are_outside_the_chat` in [`tests/test_hearing_page.py`](../tests/test_hearing_page.py) |
| "typing" moves nothing (#90): the box and the word share one grid cell, the box keeps a fixed height, the wrapper hides with the box (B149), the dots are a `@keyframes` animation, and with the animation off all three dots are painted | `test_typing_moves_nothing_and_its_dots_are_a_css_animation`, `test_with_the_animation_off_all_three_dots_show` and their bad-sample tests in the same file |
| The Characters page (#93): three columns outside any query, one inside the 760 px query, the width a token; the home card's portrait row wraps, its portraits round and `--portrait-size` | `test_three_columns_one_on_a_phone_and_a_token_width` and `test_the_layout_check_catches_bad_samples` in [`tests/test_characters_page.py`](../tests/test_characters_page.py); `test_the_portrait_row_wraps_and_uses_tokens` and `test_the_portrait_row_check_catches_bad_samples` in [`tests/test_start_form.py`](../tests/test_start_form.py) |
| The themes (#97): every text pair passes in `:root` and in each theme block read over it (as the browser resolves `var()`), text on the page's background also on its glow, the focus ring is the theme's brass, pair tokens are opaque hex, and every theme a template names has a block and the reverse; the glow scrolls with the page; every card and mode tile is lifted by one rule, on a solid background | `test_declared_pairs_meet_wcag_aa`, `test_text_on_the_page_background_also_reads_on_its_glow`, `test_the_focus_ring_is_brass`, `test_every_theme_a_template_names_has_a_block_and_the_reverse`, `test_the_page_has_a_glow_that_scrolls_with_it` and `test_every_card_is_lifted_and_solid`, with their bad-sample tests, in [`tests/test_page_style.py`](../tests/test_page_style.py) |
| The mode tiles (#97): stacked on a phone, two equal columns from 601 px, the same border width chosen or not, the chosen tile only a brass border and the tint, the radio clipped and never removed, keyboard focus rings the tile, no tile is a `.button` | `test_the_mode_tiles`, `test_the_tile_check_catches_bad_samples` and `test_no_tile_is_a_button` in [`tests/test_start_form.py`](../tests/test_start_form.py) |
| A role line in two fixed lines (#97, B155): the two parts as blocks and the separator in `.sr-only`, on the hearing page and the Characters page; `--text-xs`; two Characters columns between 761 and 880 px. Between 761 and 1040 px a bubble's state label wraps under the name. The status line keeps its chips' room up to 760 px | `test_each_role_line_shows_its_two_parts_and_keeps_its_whole_text` and `test_the_role_lines_parts_are_blocks_at_the_small_size` in [`tests/test_characters_page.py`](../tests/test_characters_page.py); `test_the_status_line_keeps_the_chips_room_from_the_start` and `test_a_bubbles_state_label_sits_under_the_name_where_the_lanes_are_narrow` in [`tests/test_hearing_page.py`](../tests/test_hearing_page.py) |
| An advocate's labeled parts (#101): each text box a whole number of lines plus one padding (7 and 9) and a `--fade-height`; the labeled list closed at `--box-height` with no scrolling and the fade, opened to its own height, labels in `--accent` with no gap above their text, a hairline between parts, the judges' list unchanged, `--accent` as text only inside `.chat`, and the hidden text area taking no space; every card has one hidden `<dl data-field="sections">` before its text | `test_each_text_box_holds_whole_lines`, `test_the_labeled_box_is_closed_faded_and_opens_to_its_own_height`, their bad-sample tests and `test_every_card_has_one_hidden_sections_list_before_its_text` in [`tests/test_hearing_page.py`](../tests/test_hearing_page.py) |
| The side colors as label text (#101): 4.5:1 on the storm panel and 3:1 under the front wind's peak, checked in storm only (the labels show only there) | `test_the_advocates_labels_meet_aa_on_the_storm_panel`, `test_the_advocates_labels_stay_readable_under_the_wind` and `test_the_storm_label_check_catches_a_darker_side_color` in [`tests/test_page_style.py`](../tests/test_page_style.py) |
| The modules that decide what the page shows (`state.js`, `handlers.js`, `reducer.js`, `view.js`, `filter.js`; `start/reply.js`) name no browser object | [`tests/js/hearing/pure.test.js`](../tests/js/hearing/pure.test.js), [`tests/js/start/reply.test.js`](../tests/js/start/reply.test.js) |

Each check runs on the real files and on a bad sample it must catch, like the rules in
section 1. The checks added with the hearing page (#68) also have a test that swaps the check for
one that finds nothing and expects the bad-sample test to fail, so a check that stops working
cannot pass unnoticed.

