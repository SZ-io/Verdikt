# Proposal

## Why

The hearing engine (step 8, #26) has to decide what to do when a model call fails: try a spare model, or stop the hearing. Today `LLMError` carries only a message, so a refused key, a used-up credit, a rate limit and a cut-off reply all look the same (B45). Four smaller bugs hide failures or their cost: content-filter and error endings count as complete (B21), usage already reported is lost when a reply breaks midway (B22), a corrupt compressed reply escapes as the wrong error (B24), and a model that keeps sending keep-alives can hold a call open forever (B25). The fake client can never fail (the open half of B48), so none of the engine's failure paths could be tested offline. This change fixes all of that before the engine is written.

## What Changes

- `src/verdikt/llm.py`:
  - A `FailureKind` enum: `auth`, `credit`, `bad_request`, `incomplete`, `transient`, `provider`. `LLMError` gets `kind` and `status` (the HTTP status when the failure came from a non-200 response), next to the `usage` it already has.
  - One rule, in one place: `FailureKind.stops_hearing` is true for `auth` and `credit` and false for the rest, which allow a spare. This change only defines it; the engine (PR 3, #26) acts on it.
  - Every failure gets one kind: HTTP statuses (401, 402, 400/413/422, 403/404, 408/429/5xx); replies that end badly (no `[DONE]`, cut off at `length`, `content_filter` (B21), empty, no usage) are `incomplete`; an error inside the stream, `finish_reason: "error"` (B21), an unreadable chunk and `httpx.DecodingError` (B24) are `provider`; network errors, the overall time limit and a reply that broke off midway are `transient`.
  - B22: the last usage the stream reported is attached to every `LLMError` raised after it.
  - B25: each call has one overall deadline (`call_timeout_s`, default 120 s) covering connecting, every wait for data, and every retry and pause, not just a limit on each wait for data.
  - The model catalog fetch (`fetch_model_ids`) maps its HTTP errors through the same status table (401 `auth`, 402 `credit`, ...); network errors are `transient` and an unreadable list is `provider`.
  - The scripted fake client (finishes B48): `FakeClient(script={model: [steps]})` with the steps `Answer()`, `Reply(text)`, `Fail(kind, status=None, usage=None, after_text="")` and `Hold(event)`. When a model's steps run out it gives today's normal answer. A scripted client records every call as `(model, messages)`.
  - Without a script, the fake client behaves exactly as today.
- Docs: `docs/how-it-works.md` (what each kind of failure means), `docs/roadmap.md`, `docs/bug-report.md` (B21, B22, B24, B25, B45, B48), and the model-failures section of `docs/verification/step-8-hearing-engine.md`.
- Not in this change: acting on the kinds (retrying a spare, stopping the hearing, discarding text, counting cost): that is the hearing engine (PR 3, #26). No `hearing.py`, no lifespan (PR 4, #53). No prompt text changes, so `PROMPT_VERSION` stays.

## Capabilities

### New Capabilities
- `llm`: how a model call reports failure: the failure kinds and which ones stop a hearing, how each HTTP status and each bad ending maps to a kind, the overall time limit, keeping usage already reported, and the fake client, including scripted replies and failures for offline tests.

### Modified Capabilities
None. The `outputs` spec's fake-client requirement (answers in the requested format) still holds unchanged for an unscripted call.

## Impact

- Code: `src/verdikt/llm.py` only. `lineup.py` still catches `LLMError` from the catalog fetch unchanged.
- Not affected: `case.py`, `prompts.py`, `outputs.py`, `answers.py`, `lineup.py`, `config.py`, `main.py`, the home page, the demos.
- Tests: `tests/test_llm_openrouter.py` (kinds, statuses, B21, B22, B24, B25), `tests/test_llm_fake.py` (scripted steps, calls, unchanged default), `tests/test_catalog.py` if it checks the catalog error.
- No new dependencies (`asyncio.timeout_at` is in Python 3.11+). No model calls, no cost.
