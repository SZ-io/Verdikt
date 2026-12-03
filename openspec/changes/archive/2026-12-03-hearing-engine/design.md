# Design

## Context

See proposal.md (Why). What the engine builds on, unchanged:

- `prompts.py`: `advocate_messages(rep, case)`, `judge_messages(judge, arguments, case)` (any order; exactly one `Argument` per advocate), `repair_messages(messages, bad_reply, result, fmt)`, `FORMATS[Turn]`, `LIMITS[Turn]` (`max_tokens`, `max_reasoning_tokens`), `PROMPT_VERSION`.
- `llm.py`: `LLMClient.stream(...)` yields text pieces, then exactly one `Usage`. `LLMError` carries `kind`, `status` and `usage`; `FailureKind.stops_hearing` is true for `auth` and `credit`. The real client already retries transient failures within one 120 s deadline per call. `FakeClient(script)` can `Answer`, `Reply`, `Fail` (with usage and text before the failure) or `Hold` per model, and records `calls`.
- `lineup.py`: `Lineup.model_for`, `Lineup.substitute(entity_key, reason)` (synchronous; raises `LineupError` when nothing is left), `seed`, `mode`, `substitutions`, `single_model_with_substitution`.
- `answers.py`: `parse(fmt, text)` never raises and returns a `ParseResult` (`ok`, `errors`, `warnings`, `data`). `count_verdicts` takes `None` for a ruling not given.

## Goals / Non-Goals

**Goals:**
- One small async function that runs a whole hearing and always returns a record. Model failures never escape as exceptions.
- Every rule in the specs can be tested offline with the scripted fake client.

**Non-Goals:**
- No task management beyond one hearing: no queue, no subscribers, no limit on hearings running at once (PR 4).
- No retry on the same model after a call error: the client has already retried what was worth retrying.
- No changes to `llm.py`, `lineup.py` or `answers.py`.

## Decisions

### D1. The entry point
```python
async def run_hearing(
    client: LLMClient,
    lineup: Lineup,
    *,
    case: Case = CASE,
    emit: Callable[[HearingEvent], None] = _ignore,
) -> HearingResult
```
The caller draws the lineup, as the user decided. The engine changes the lineup it is given, because `substitute` records the switches there, so each hearing needs a freshly drawn lineup. A lineup that does not cover every speaker of the case raises `ValueError` before any call: that is a bug in the caller, not a model failure.

*Alternative:* an async generator of events. Rejected: a generator stops when its reader stops reading, which is the B46 problem. With a callback the hearing runs to the end whatever the reader does, as PR 4 needs.

### D2. `emit` is synchronous and never awaited
`emit(event)` is a plain function call. The runner (PR 4) will put events on queues with `put_nowait`. If `emit` raises, the engine logs it once per hearing at warning level and carries on: a broken reader must not break a hearing or change its record.

### D3. Rebuilt arguments for judges, and why PROMPT_VERSION stays v6
A new helper in `prompts.py`, `argument_from(speaker_key, result) -> Argument`, rebuilds the text from `result.data` in the format's order:
- a plain section is written `Label: text`;
- a list section is written `Label:` and then `1. item` on each following line;
- sections are joined with single newlines;
- paragraph breaks inside a section's text (kept by the checker as blank lines) stay as they are.

It raises `ValueError` for a result with errors. Section values are copied exactly as the checker gives them, so no content is dropped or reworded.

The checker already joins the lines of one paragraph with spaces, removes bold or heading marks around labels and list markers, and ignores, with a warning, text before the first label and text before a list's first item. Those changes are layout. The text it ignores is not section content, and it stays in the raw reply in the record.

**PROMPT_VERSION:** `judge_messages` and every prompt template are unchanged. The fingerprint test renders judge prompts from fixed `Argument` texts, so its values do not change: **v6 stays, and no new fingerprints are recorded.** As a check, the rebuilt text of a fake advocate answer equals the raw reply: 12 of 12 answers matched, for 4 advocates × 3 model ids, during planning. A test keeps that true. What changes is only which `Argument` text the engine passes in. For a real model whose layout differs, the judge sees the standard layout instead of the model's own.

*Alternative:* pass the raw text. Rejected by the user's decision 3: rebuilt text removes formatting noise and stray text outside the sections, and every advocate's argument looks alike to the judges whichever model wrote it.

### D4. One speaker's turn
```
models_used = 0
while models_used < MAX_MODELS_PER_SPEAKER (2):
    models_used += 1
    messages = original messages
    try: reply = attempt(model, messages, purpose="first")
    except LLMError as e:
        if e.kind.stops_hearing: raise StopHearing(e.kind)
        reason = e.kind; -> next model
    result = parse(fmt, reply)
    if result.ok: done
    messages = repair_messages(original, reply, result, fmt)
    try: reply = attempt(model, messages, purpose="repair")
    except LLMError: (same handling)
    result = parse(fmt, reply)
    if result.ok: done
    reason = "unreadable answer after repair"
    if models_used < 2: lineup.substitute(key, reason)  # LineupError -> give up
give up: no valid answer
```
- The spare always starts from the original messages, never the first model's broken reply.
- `LineupError` from `substitute` ends the speaker's turn exactly like the cap. The reason is recorded on the speaker.
- The switch reason is the failure kind's value, for example `provider`, or `unreadable answer after repair`.
- Attempts are numbered per speaker from 1, across models: at most 4.

### D5. One attempt, and closing streams
```python
async with contextlib.aclosing(client.stream(model, messages, max_tokens=..., max_reasoning_tokens=..., output_format=fmt)) as stream:
    async for item in stream:
        text pieces -> buffer + emit(TextEvent(speaker, attempt, piece))
        Usage -> keep
```
Two details added while building (B74):
- **A reply that ends without a usage record is an `incomplete` failure.** The client promises one Usage record after the text, and the llm spec already calls a reply that reports no token counts and cost `incomplete`. So the engine raises that `LLMError` itself, and the speaker moves on as for any other `incomplete` failure: the text is discarded, the usage is unknown, and a spare is tried.
- **The engine measures each attempt's own time** (`AttemptRecord.latency_s`, from the call to its end, including any wait for the first text). It is recorded beside the client's `Usage.latency_s`, so an attempt has a time even when its usage is unknown: failed, cancelled, or without usage.

On an `LLMError` the buffer is discarded, `e.usage` (possibly `None`) is recorded, and `attempt_failed` is emitted. On `CancelledError` the attempt is recorded as `cancelled` with usage `None`, `attempt_failed` (cancelled) is emitted and the error is re-raised. `aclosing` closes the generator in both cases, and that runs the real client's `finally: await resp.aclose()`.

Only the engine reads streams, so this closes every stream it opens (the engine's half of B46). The lifespan half is PR 4.

### D6. Parallel phases and stopping
- **Advocates:** one `asyncio.TaskGroup`. A speaker task that ends with no valid answer raises `_AdvocateFailed(key)`. An `auth` or `credit` failure raises `_StopHearing(kind)`. Either one makes the TaskGroup cancel its other tasks at once. The engine catches them with `except*`, records the failure reason, and returns a failed record.
- **Judges:** one `TaskGroup`. A judge with no valid ruling simply returns "not given": that cancels nothing. Only `_StopHearing` cancels the others.
- **Record kept on cancel:** each speaker task writes its attempts into its own record object as it goes, created before the task starts. So a cancelled speaker's earlier attempts and its cancelled one survive. Finished answers are already in the record.
- **No race on spares:** `Lineup.substitute` has no `await`, so two speakers switching at the same moment cannot take the same spare.

### D7. Each judge's argument order
```python
order = random.Random(f"{lineup.seed}:judge-order:{judge.key}").sample(
    advocate_keys, len(advocate_keys)
)
```
A text seed gives the same sequence on every run and Python version (it is hashed with SHA-512, not `hash()`). The order depends only on the seed and the judge's key: not on the lineup's own draw, the mode, or how many judges there are. Recorded as `argument_order` on the judge's record.

### D8. Records and events are Pydantic
- `HearingResult`, `SpeakerRecord`, `AttemptRecord`, `HearingFailure`, `UsageRecord`, and the events all use `model_config = ConfigDict(frozen=True)`, except where the engine fills a record as it goes (D6). Those are built as plain mutable objects internally and frozen into the result at the end.
- **Usage:** `Usage` from `llm.py` is a frozen dataclass. The record copies its fields into a `UsageRecord` model, so `llm.py` is unchanged.
- **Embedded results:** `ParseResult` (already Pydantic, with a round trip) and `VerdictCount` are embedded as they are.
- `AttemptRecord`:
  - fields: `number`, `model`, `purpose` (`first`/`repair`), `outcome` (`ok`/`call_failed`/`unreadable`/`cancelled`), `failure_kind`, `error` (the client's message, already free of the key), `problems` (the errors, for an unreadable answer), `usage: UsageRecord | None`;
  - an unreadable reply's text is kept, because it is a complete reply and the repair quotes it. A failed call's partial text is not kept.
- `SpeakerRecord`: `key`, `role` (`advocate`/`judge`), `starting_model`, `final_model`, `attempts`, `status` (`given`, `not_given`, `cancelled`, `not_run`), `raw_text`, `result: ParseResult | None`, `argument_order` (judges), `gave_up_reason`, and totals.
- `HearingResult`:
  - `status` (`finished`/`failed`);
  - `failure` (`reason`: `advocate_without_argument`, `auth` or `credit`, plus `speaker_key` and `message`);
  - `case_id`, `mode`, `seed`, `prompt_version`, `substitutions`, `single_model_with_substitution`, `speakers`;
  - `count: VerdictCount | None`;
  - `total_input_tokens`, `total_output_tokens`, `total_cost_usd` (the known costs) and `cost_complete` (false when any attempt's usage is unknown).
- **Events:** each has a `type` literal and the union is discriminated on it:
  - `hearing_started` (mode, seed, prompt version, starting model per speaker);
  - `attempt_started` (speaker, attempt, model, purpose);
  - `text` (speaker, attempt, text);
  - `attempt_finished` (speaker, attempt, usage);
  - `attempt_failed` (speaker, attempt, outcome, failure kind, problems, usage);
  - `repair_requested` (speaker, attempt, problems);
  - `substitution` (speaker, old, new, reason);
  - `argument_done` (speaker, given);
  - `ruling_done` (speaker, verdict or none);
  - `count` (the `VerdictCount`);
  - `hearing_finished` and `hearing_failed`, each with the full record.
- Every attempt ends with exactly one `attempt_finished` (the answer reads) or `attempt_failed`. A reader shows `text` live and drops an attempt's text on its `attempt_failed`.
- No event and no record field ever holds the API key: errors come from `LLMError`, which is already scrubbed.

### D9. The demo
`python -m verdikt.hearing_demo [--seed N] [--failures]`:
- draws a lineup from `Settings(_env_file=None)` defaults in the configured mode, and always uses an unscripted `FakeClient`, even if a key is set: it is free by design;
- prints the plan, each argument and ruling (rebuilt text), the switches and the count with its label;
- with `--failures`, scripts one advocate's first model to give a broken answer (a repair that works) and one judge's first model to fail with `provider` (a switch).

It follows `fake_demo.py` and `lineup_demo.py`.

## Risks / Trade-offs

- [One stubborn advocate wastes the spend of the others] → Accepted. The pack gives each judge all four arguments. Cancelling the others at once limits the waste.
- [Worst case: a speaker makes 4 calls of up to 120 s each, about 8 minutes per phase, and the judges' phase comes after the advocates'] → No overall time or cost limit in this PR, by the user's decision. ADR 0009 states the worst case. The cost ceiling (`budget.py`) and any hearing deadline come later.
- [A cancelled real stream may still be billed, with usage unknown] → Recorded as unknown, and `cost_complete` is false, so totals never claim to be exact.
- [`bad_request` (for example a prompt too long) will probably fail on the spare too] → A spare is cheap to try, and the cap stops it at two models.
- [Rebuilt text hides a model's own layout from the judges] → The raw reply is kept in the record for the page and the review. Section content is never changed.
- [An event function that is slow, not broken, would slow the hearing] → The spec says `emit` must return at once. PR 4's queue makes it so.

## Migration Plan

New modules only, with nothing calling them from the app yet, so there is no migration. Rollback is reverting the PR. `PROMPT_VERSION` stays v6.
