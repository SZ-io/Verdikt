# Tasks

## 1. Rebuilt arguments (prompts)

- [x] 1.1 Add `argument_from(speaker_key, result) -> Argument` to `src/verdikt/prompts.py` (design D3); verify with tests in `tests/test_prompts.py` for "Every section's content reaches the judge", "Standard labels and layout", "A clean answer is unchanged", "Ignored text is not shown" and "A broken answer cannot be rebuilt", and that `test_prompt_text_changes_need_a_new_version` passes with `PROMPT_VERSION` still v6 and no new fingerprints

## 2. Records and events

- [x] 2.1 In a new `src/verdikt/hearing.py`, define the Pydantic records and events (design D8), with `MAX_MODELS_PER_SPEAKER = 2`; verify with a test in `tests/test_hearing.py` that a sample `HearingResult` (with a `ParseResult`, a `VerdictCount`, a usage of `None` and a switch) round-trips through `model_dump` / `model_validate`, and that an event union parses by its `type`

## 3. One speaker's turn

- [x] 3.1 Implement one attempt (design D5): stream inside `contextlib.aclosing`, emit `attempt_started`, `text` (tagged with the attempt number), then `attempt_finished` or `attempt_failed`; discard a failed call's text and keep its usage, or `None`; record a cancelled attempt and re-raise; verify with tests for "Text from a failed call is discarded", "No usage reported", and that a test client's stream is closed when its attempt fails and when it is cancelled
- [x] 3.2 Implement the speaker loop (design D4): one repair on the same model, then a spare from the original messages, at most two models, `LineupError` treated as the cap, `auth`/`credit` raise a stop; verify with tests (scripted `FakeClient`) for "Repair succeeds", "Repair fails, the spare succeeds", "A call error goes straight to a spare", "Never a third model", "Warnings need no repair", "Auth or credit stops the hearing", "Every other kind allows a spare" (each of the four kinds) and "No spare left"

## 4. The hearing

- [x] 4.1 Implement `run_hearing` (design D1, D6, D7): check the lineup covers the case; the advocates in a `TaskGroup`; the judges in a `TaskGroup` once all four arguments are valid, each judge given the rebuilt arguments (task 1.1) in its seeded order; stopping rules and cancellation; the count only for a finished hearing; verify with tests for every scenario of "Advocates, then judges, each speaker isolated", "Each judge reads the arguments in a seeded order", "An advocate without an argument fails the hearing; a judge without a ruling is not given", "Spares used up by others", "Running speakers are cancelled" and "Finished answers are kept"
- [x] 4.2 Build the record and the events (design D2, D8): totals per speaker and per hearing with `cost_complete`, `single_model_with_substitution`, `hearing_started` first and `hearing_finished`/`hearing_failed` last carrying the record, `emit` errors logged and ignored; verify with tests for every scenario of "The hearing record" and "Progress is reported through events that never wait", in both modes
- [x] 4.3 Check what reaches the models and the record: verify with tests that no recorded call in a full hearing (with a repair and a switch) contains a model id (the model-id pattern from `tests/test_prompts.py`), and that a failure's error in the record is the `LLMError` message as the client gave it (the client already removes the key)

## 5. Demo

- [ ] 5.1 Add `src/verdikt/hearing_demo.py` (design D9) and `tests/test_hearing_demo.py`; verify with tests for "The demo runs" (no network: the existing `test_no_network.py` guard) and "The demo shows failures", and that `uv run python -m verdikt.hearing_demo` and `uv run python -m verdikt.hearing_demo --failures` run offline

## 6. Docs

- [ ] 6.1 Write `docs/adr/0009-how-a-hearing-handles-failure.md` in the ADR format (context: the six kinds and the pack's "all four arguments"; decision: the loop, the cap, the stop rules, cancellation, discarded text and counted cost; alternatives: a retry on the same model, more repairs, unlimited spares, going on with three arguments, advocates one after another, an async generator; consequences, including the worst case of 4 calls of up to 120 s per speaker and no overall limit yet) and add it to the index in `docs/adr/README.md`; verify the index row links the file
- [ ] 6.2 Add the hearing section to `docs/how-it-works.md` in plain language (order, isolation, argument order, repair and spare, stopping, what is recorded, the live text and the demo command); update the CLAUDE.md layout (`hearing.py` built, `hearing_demo.py` listed); verify by reading the section and running the command it gives
- [ ] 6.3 Update `docs/roadmap.md` (step 8 row: hearing engine in this PR), `docs/bug-report.md` (B45: "Fixed in PR #<n>, awaiting review", left unticked until a review confirms it; B46: only a partial note, "engine streams closed in PR #<n>; the lifespan half is PR 4", left open; any new bug found), and add the "PR 3: Hearing engine" section to `docs/verification/step-8-hearing-engine.md` (issue #26, OpenSpec change `hearing-engine`, branch `feat/hearing-engine`, "Merge: see PR #<n>", test counts, tests per requirement, `PROMPT_VERSION` v6 unchanged, review pending, open items for PR 4: B11 and the lifespan); verify both link the PR

- [ ] 6.4 Update the README's "Run it locally" section to point to `uv run python -m verdikt.hearing_demo` (a full hearing now runs offline in the terminal), with a row for it in the demo table next to `fake_demo`, `lineup_demo` and `prompts_demo`; verify the command runs exactly as written there

## 7. Integration check

- [ ] 7.1 Run `uv run ruff check . && uv run ruff format --check . && uv run pytest` unpiped, and `openspec validate hearing-engine --strict`; all pass, offline, with the prompt fingerprint test unchanged

## Workflow follow-up

- Independent fresh-session review of the PR; fix what it finds and record it in the verification file.
- Archive the change: the user runs /openspec-archive-change as the last commit, after the review passes.
