# Tasks

## 1. Failure kinds and the stop rule

- [x] 1.1 Before changing `llm.py`, record a fingerprint (sha256) of the unscripted fake client's text and usage for a fixed set of inputs (both formats, plain speech, three model names) in `tests/test_llm_fake.py`, and verify it passes on the current code
- [x] 1.2 In `src/verdikt/llm.py`, add `FailureKind` (a `StrEnum`) with `stops_hearing` (design D1), and give `LLMError` a required keyword `kind` and an optional `status` (design D2); give every existing `raise LLMError` a kind, including `fetch_model_ids` (`transient` for now; task 2.3 maps its statuses); verify the existing tests still pass
- [x] 1.3 Add tests for the "Only auth and credit failures stop a hearing" scenario and for the kind, status and key-free message of an HTTP 401; verify `uv run pytest tests/test_llm_openrouter.py tests/test_llm_fake.py tests/test_catalog.py` passes

## 2. Statuses and bad endings (B21)

- [x] 2.1 Add the status table and `_kind_for` (design D3): 408 joins the retried statuses; every other non-200 raises at once with its kind and status
- [x] 2.2 Replace `_why_incomplete` with `_bad_ending` returning a kind and a reason, in the order of design D4, so `content_filter` is `incomplete` and `finish_reason` "error" is `provider` (B21); an error chunk and an unreadable chunk are `provider`
- [x] 2.3 Map the catalog fetch's non-200 statuses through `_kind_for`, with the status on the error, and add a test in `tests/test_catalog.py` for "The catalog fetch uses the same table" (401, 402, 503, a network error, an unreadable list; one try each); verify it passes
- [x] 2.4 Add tests for the "Each HTTP status maps to one kind" and "A reply that ends badly is a failure with a kind" scenarios: 401, 402, 400, 413, 422, 403, 404 and 418 are not retried and carry their kind and status; 408, 429 and 503 use every attempt then raise `transient` with the last status; content_filter, error, no `[DONE]`, length, empty, no cost, an error chunk and an unreadable piece each give their kind; verify the tests pass

## 3. Usage, network and decoding errors (B22, B24)

- [x] 3.1 Add `_AttemptState` and attach the last reported usage to every `LLMError` raised after it, in `_one_attempt` and in `stream`'s exception handler (design D5) (B22)
- [x] 3.2 Catch `httpx.DecodingError` in `stream` and raise `provider` without a retry; a `TransportError` after text stays `transient` "broke off midway" (design D6) (B24)
- [x] 3.3 Add tests: usage before an error chunk (kind `provider`, usage kept); usage before a dropped connection (kind `transient`, usage kept); no usage reported gives no usage; a body with `content-encoding: gzip` that is not gzip raises `provider`, not `httpx.DecodingError`; a drop after the first piece raises `transient` at once with "broke off midway"; verify the tests pass

## 4. One deadline per call (B25)

- [x] 4.1 Add `call_timeout_s` (default 120.0) to `OpenRouterClient`; `stream` sets one deadline before the first attempt and every await of the call (connecting and headers, each next SSE event, an error body, the pause between retries) runs inside `asyncio.timeout_at(deadline)`; a pause that would end at or after the deadline raises at once; a `TimeoutError` becomes `transient` with no status and is not retried (design D7)
- [x] 4.2 Add tests: (a) a streamed body that sends only keep-alive comments every 10 ms, `call_timeout_s=0.1` and a much longer wait-for-data limit raises `transient` within a second, after one attempt; (b) with `call_timeout_s=1.0` (widened from 0.1 s by B68), a first attempt that sends keep-alives for about 0.5 s and then drops the connection, followed by an attempt that only sends keep-alives, with the retry backoff set to zero (`base_delay_s=0`, so the pause and its jitter fit before the deadline and a second attempt really starts; otherwise the pause rule ends the call at about 0.5 s and the test checks (c) instead), makes exactly two attempts and raises `transient` before 1.25 s from the start of the call (not at about 1.5 s, as a fresh deadline would), and not before 1.0 s; timing asserts use safe margins only, never exact values, so a slow CI runner cannot fail them; (c) a 429 with a `Retry-After` longer than the time left raises `transient` without calling `sleep`; verify the tests pass and the suite stays fast

## 5. Scripted fake client (B48)

- [x] 5.1 Add the steps `Answer`, `Reply`, `Fail` and `Hold` and `FakeClient(script=None)` with per-model queues and the `calls` record, kept only when a script is given (design D8); an unscripted call takes today's code path unchanged
- [x] 5.2 Add tests for every scenario of "The fake client follows a script per model", "A scripted fake client records every call" and "Without a script, the fake client is unchanged": steps in order then the normal answer; a failure after text with kind, status and usage; a hold that hands out nothing until its event is set (and `Hold(event, then=Fail(...))`); scripts kept apart per model; the caller's script lists unchanged; calls recorded in order with copies of the messages; an unscripted client records nothing; the fingerprint from 1.1 still matches; verify `uv run pytest tests/test_llm_fake.py` passes

## 6. Docs

- [x] 6.1 Update `docs/how-it-works.md` in plain language: in the model-connection section, what each kind of failure means and which two stop a hearing; the overall time limit; that the cost of a failed reply is kept; the scripted fake client in the testing part; verify by reading the section
- [x] 6.2 Update `docs/roadmap.md` (step 8 row: model failures in this PR) and `docs/bug-report.md` (B21, B22, B24, B25, B45 and B48 to "Fixed in: PR #<n> (awaiting review)"; B48's network block stays as recorded)
- [x] 6.3 Add the "Model failures" section to `docs/verification/step-8-hearing-engine.md` (issue #52, OpenSpec change `model-failures`, branch `feat/model-failures`, "Merge: see PR #<n>", test count, review pending) and the PR to its index row; verify both link the PR

## 7. Integration check

- [x] 7.1 Run `uv run ruff check . && uv run ruff format --check . && uv run pytest` unpiped; all pass, offline
- [x] 7.2 Run `openspec validate model-failures --strict`; it passes
- [x] 7.3 Check that no prompt text changed: `tests/test_prompts.py` fingerprints pass with `PROMPT_VERSION` still "v6"

## Workflow follow-up

- Commit in small commits on `feat/model-failures`, push, and open a PR that closes #52 (label `step`, milestone "Step 8: Hearing engine"). Never commit to main directly.
- After the independent review passes: record it in `docs/bug-report.md` (each bug ticked with its review note) and in the verification file, then run `openspec archive model-failures` on this branch as the last commit, and push.
- The owner merges. After merge: update the personal `docs/status.md`.
