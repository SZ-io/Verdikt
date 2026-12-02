# Design

## Context

See proposal.md (Why). Current state of `src/verdikt/llm.py`:

- `LLMError(message, *, usage=None)`. `OpenRouterClient.stream` runs up to `max_attempts` attempts. `_one_attempt` raises `_Retryable` for 429 and 5xx; `httpx.TransportError` (which includes httpx's own timeouts) is also retried. Retries happen only before any text has been handed out; after that, a failure is "the reply broke off midway".
- Any other non-200 status raises `LLMError` at once. An error chunk raises `LLMError` with no usage. `_why_incomplete` turns no `[DONE]`, `length`, empty text and missing usage into `LLMError(..., usage=usage)`. `content_filter` and `error` finish reasons pass as success (B21).
- `httpx.DecodingError` is a `RequestError` but not a `TransportError`, so it escapes uncaught (B24).
- `httpx.Timeout(60.0, connect=10.0)` limits each wait for data. OpenRouter's keep-alive comments reset that wait, so an attempt has no overall limit (B25).
- `FakeClient.stream` picks text from a seed of `(model, messages)` and never fails. It is used in demo mode and in every test; the hearing engine (PR 3) needs it to fail on cue.
- `fetch_model_ids` raises `LLMError` for catalog problems; `lineup.ModelCatalog` catches `LLMError`.

## Goals / Non-Goals

**Goals:**
- Every `LLMError` has a kind, so the engine never has to read message text.
- Every cent a failed call reports is still on the error.
- The engine's failure paths (retry, spare, stop, repair, cut-off reply, a hearing waiting on a slow model) can each be produced offline with a short script.

**Non-Goals:**
- No retries or spares across models: that is the engine (PR 3).
- No change to which statuses are retried today, apart from adding 408.
- No change to the request body, the key handling or the SSE reading.
- No change to `LLMClient` (the protocol): `stream` and `aclose` keep their signatures.

## Decisions

### D1. `FailureKind` is a `StrEnum` with the stop rule on it
```python
class FailureKind(StrEnum):
    AUTH = "auth"
    CREDIT = "credit"
    BAD_REQUEST = "bad_request"
    INCOMPLETE = "incomplete"
    TRANSIENT = "transient"
    PROVIDER = "provider"

    @property
    def stops_hearing(self) -> bool:
        return self in (FailureKind.AUTH, FailureKind.CREDIT)
```
`StrEnum` so the kind serializes as plain text in events and the stored record (steps 9–10).
*Why on the enum:* the issue asks for the rule in one place the engine reads. Keeping it next to the kinds means a new kind cannot be added without deciding its rule.
*Alternative:* a `STOPS_HEARING` set in `hearing.py`. Rejected: `hearing.py` does not exist yet, and a separate set can drift from the enum.

### D2. `LLMError(message, *, kind, status=None, usage=None)`
`kind` is a required keyword, so no failure can be raised unclassified. `status` is set only from a non-200 response.
The catalog fetch (`fetch_model_ids`) maps a non-200 status through the same table as model calls (D3: 401 `auth`, 402 `credit`, and so on), with the status on the error. A network error stays `transient` and a list it cannot read (not JSON, no `data`, an entry with no `id`) stays `provider`. It still makes one try: `lineup.ModelCatalog` already falls back to the last good list or the configured pools, so a retry would only delay the hearing.
*Alternative:* `transient` for every HTTP error of the catalog. Rejected: one table for every OpenRouter response is simpler to read and test, and a 401 or 402 from OpenRouter then means the same thing everywhere.

### D3. One table maps statuses to kinds
```python
_STATUS_KINDS = {
    401: AUTH,
    402: CREDIT,
    400: BAD_REQUEST,
    413: BAD_REQUEST,
    422: BAD_REQUEST,
    403: PROVIDER,
    404: PROVIDER,
    408: TRANSIENT,
    429: TRANSIENT,
}


def _kind_for(status):
    return TRANSIENT if status >= 500 else _STATUS_KINDS.get(status, PROVIDER)
```
`transient` statuses raise `_Retryable` (as 429 and 5xx do today, now with 408); everything else raises `LLMError` at once with the status. An unknown status is `provider`, which allows a spare: it is safer to try another model than to stop a visitor's hearing on a status we did not expect.
OpenRouter uses 403 when moderation flags the input and 404 when no provider serves the model; both depend on the model, so both are `provider`.

### D4. Bad endings
`_why_incomplete` becomes `_bad_ending(...) -> tuple[FailureKind, str] | None`, checked in this order: no `[DONE]` → `incomplete`; `finish_reason == "error"` → `provider`; `length` → `incomplete`; `content_filter` → `incomplete`; no text → `incomplete`; no usage → `incomplete`. "error" comes before the others because it says why the reply ended.
`content_filter` is `incomplete`, not `provider`: the reply was cut by a filter, the same shape as a cut-off at `length`, and another model may answer.

### D5. The attempt keeps its own state (B22)
A small private dataclass, `_AttemptState(reported: dict | None, text_sent: bool)`, is created by `stream` for each attempt and filled in by `_one_attempt` as chunks arrive. Every `LLMError` built after the first usage report gets `usage=_usage_from(model, state.reported, start)`: the error chunk, the unreadable chunk, the bad endings, and, in `stream`'s exception handler, a broken connection, a decoding error and the time limit. The deadline is per call (D7); the state is per attempt, because a retried attempt starts its reply from scratch.
*Alternative:* return usage through the exception from inside `_one_attempt` only. Rejected: a `TransportError` is raised by httpx, not by our code, so only the caller's handler can attach the usage, and it needs the state.
OpenRouter normally reports usage in the last chunk, so in practice most mid-stream failures still have none; the rule matters for the few that do.

### D6. Network and decoding errors
In `stream`, `httpx.TransportError` stays retryable before any text and becomes `transient` "broke off midway" after text, as today. `httpx.DecodingError` is caught next to it and raised at once as `provider`, without a retry: a corrupt body is a fault of the provider's answer, and the engine's spare is the better remedy.

### D7. One deadline for the whole call, checked at each wait, not across the yields (B25)
`OpenRouterClient(..., call_timeout_s: float = 120.0)`. `stream` computes `deadline = loop.time() + call_timeout_s` once, before the first attempt, and passes it to every attempt. Every await of the call runs inside `asyncio.timeout_at(deadline)`: opening the connection and reading the response headers, each next SSE event, reading an error body, and the pause between retries.
Retries share that deadline: a retry never gets a fresh one. Before a pause, if the delay would end at or after the deadline, the call raises `transient` at once instead of sleeping (this also covers the injected `sleep` in tests, which does not advance the clock).
The pause runs after the `except` handlers, not inside one, with its own `try`: a `TimeoutError` raised inside an `except` handler cannot be caught by a sibling handler of the same `try`, so a deadline that fires during the pause (a busy event loop can make the pause's timer and the deadline due in the same pass) would otherwise leave the call as a bare `TimeoutError` (B67).
*Why not one `asyncio.timeout(...)` block around the call:* `stream` is an async generator that yields to its caller between pieces. A timeout block that stays open across a `yield` cancels whatever the caller's task is doing when it fires, outside the generator, which is wrong and hard to debug. Timing each await against one shared deadline gives the same overall limit without that.
The waits between our yields include time the caller spends on each piece; for the engine that is only forwarding the piece, so the deadline is effectively wall-clock time for the call.
When the deadline passes during an attempt, `TimeoutError` becomes `transient` ("no complete reply within N s"), with no status, because no response other than 200 caused it, and is **not retried**: the call is over, and the engine moves the speaker to a spare instead. When the call gives up before or during the pause after a failed attempt, the error is also `transient`, but it carries that attempt's HTTP status (for example 429) and any usage reported, the same as the error after the last attempt (B69); its message names the last failure.
120 s: the longest turn (a ruling) allows about 2,100 tokens with thinking; at a slow 20 tokens a second that is about 105 s.

### D8. The scripted fake client lives in `llm.py`
```python
@dataclass(frozen=True) class Answer: pass
@dataclass(frozen=True) class Reply: text: str
@dataclass(frozen=True) class Fail:
    kind: FailureKind; status: int | None = None; usage: Usage | None = None; after_text: str = ""
@dataclass(frozen=True) class Hold:
    event: asyncio.Event; then: "Answer | Reply | Fail" = Answer()
Step = Answer | Reply | Fail | Hold

class FakeClient:
    def __init__(self, script: Mapping[str, Sequence[Step]] | None = None): ...
    calls: list[tuple[str, list[Message]]]
```
- Each model's steps are copied into a `deque` at construction, so the caller's lists are never changed, and each call takes the next one (`popleft`), or `Answer()` when none is left.
- `Answer()` is today's code path, unchanged: same seed, same text, same usage.
- `Reply(text)` streams that text in the same small pieces, then a simulated usage record worked out the same way as for an answer.
- `Fail` streams `after_text` (if any), then raises `LLMError(f"{model}: scripted {kind} failure", kind=..., status=..., usage=...)`.
- `Hold(event, then)` awaits `event.wait()` before streaming anything, then runs `then`. `then` is an addition to the issue's `Hold(event)`; its default keeps `Hold(event)` meaning "wait, then the normal answer", and it lets a test hold a call that will then fail.
- `calls` records `(model, deep copy of messages)` at the start of every call, but only when a script was given (even an empty one). An unscripted client in demo mode serves every visitor for the life of the app; recording there would grow memory without limit.
- It stays in `llm.py`, not in `tests/`, because `hearing_demo` (PR 3) uses it to show a repair and a substitution offline.

*Alternative:* a separate `ScriptedClient` class. Rejected: the issue names `FakeClient(script=...)`, and one class means an unscripted call can never drift from a scripted `Answer()`.

## Risks / Trade-offs

- [A provider sends an unexpected status, e.g. 409] → `provider`, which allows a spare; the status is on the error, so it shows in the record and can be re-mapped later.
- [120 s may be too short for a slow model in step 13, now that retries and pauses count against it] → it is a constructor argument; B47's step-13 check of real models covers it. A call that spends its time on retries ends at the deadline, and the engine tries a spare.
- [A content filter on the case's violent facts could fire for every model] → each is recorded as `incomplete`; the engine's two-models-per-speaker cap bounds the cost. Seen only with real models (step 13).
- [Not retrying a timed-out attempt drops a model that was only slow once] → recorded as a substitution; better than a visitor waiting six minutes.
- [`asyncio.timeout_at` tests use real time] → the test limit is a fraction of a second, so the suite stays fast.

## Migration Plan

None: nothing is stored yet, and the only caller of `LLMError` outside `llm.py` (`lineup.ModelCatalog`) only catches it.
