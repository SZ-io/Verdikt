# Bug report

Bugs we found and how we fixed them.
[ ] = open. [x] = fixed and confirmed by an independent review.

## Fixed

- [x] **B1. A speech could fake another speaker's turn in the transcript.**
  Found: review of step 6. Fixed in: PR #12.
  Fix: each speech sits in its own block written by the code, and any "<" inside a speech is made harmless.
- [x] **B2. Some safety rules were only checked indirectly by tests.**
  Found: review of step 6. Fixed in: PR #12.
  Fix: direct tests for the injection warning, model ids in prompts, and short names like "Jon".
- [x] **B3. Two code comments disagreed about the max_tokens limit.**
  Found: review of step 6. Fixed in: PR #12.
  Fix: both now describe the same rule.
- [x] **B4. A speech record could be created in an impossible state (e.g. a reply with no round).**
  Found: review of step 6. Fixed in: PR #12.
  Fix: invalid records are refused when created.
- [x] **B5. Prompt sections were in a different order than the case dossier.**
  Found: review of step 6. Fixed in: PR #12.
  Fix: prompts follow the dossier's order and title.
- [x] **B6. A judge's hidden thinking could use up the room meant for its answer.**
  Found: reading the step 6 prompts. Fixed in: PR #12.
  Fix: the thinking allowance is added on top of the answer's room.
- [x] **B7. A new kind of turn would silently get the closing-statement instructions.**
  Found: health check. Fixed in: PR #14.
  Fix: one lookup table of instructions per turn, so a missing entry fails loudly.
- [x] **B8. The "including the deceased" line is shown even if the deceased isn't a speaker.**
  Found: health check. Fixed in: PR #14.
  Fix: show it only when the deceased is one of the representatives.
- [x] **B9. Tests fail if model settings are set in the terminal.**
  Found: health check. Fixed in: PR #14.
  Fix: tests clear those settings, so they always run offline with fake models.
- [x] **B14. Nothing checked that requests ask OpenRouter to report usage and cost.**
  Found: review of PR #14. Fixed in: PR #14.
  Fix: a test checks the request asks for usage, so cost tracking can't silently break.
- [x] **B15. Nothing proved the tests clear a real API key from the terminal (no test depended on the key, so a leak wouldn't be noticed).**
  Found: re-check of PR #14. Fixed in: PR #14.
  Fix: a test checks the settings stay in demo mode with fake pools even when a key is set.
- [x] **B16. Tests would read a real key from a .env file.**
  Found: independent audit. Fixed in: PR #16.
  Fix: the test setup also switches off the .env file, and a test proves a .env with a key changes nothing.
- [x] **B17. Some malformed replies from OpenRouter crashed the client with the wrong kind of error.**
  Found: independent audit. Fixed in: PR #16.
  Fix: every reply is checked, and anything the client can't read becomes a clear model error.
- [x] **B18. A cut-off, empty or unfinished reply, or one with no cost, counted as a success.**
  Found: independent audit. Fixed in: PR #16.
  Fix: each of these is reported as a failure with a reason, carrying any known cost.
- [x] **B19. Fake replies included the model's id, which then reached later prompts.**
  Found: independent audit. Fixed in: PR #16.
  Fix: fake text no longer names the model, and a test checks that no model id reaches a prompt.
- [x] **B20. The prompt-version fingerprint only covered this case's roster.**
  Found: independent audit. Fixed in: PR #16.
  Fix: the fingerprint also covers a roster without the deceased and one with a single judge.
- [x] **B26. CLAUDE.md and openspec/config.yaml describe different hearing flows.**
  Found: review of PR #32. Fixed in: PR #33.
  Fix: update CLAUDE.md to the case pack flow.
- [x] **B27. The judge prompt does not say the profile draws on three books, as the prompts spec requires.**
  Found: review of PR #33. Fixed in: PR #33.
  Fix: the judge prompt says "three books", the test checks it, and the v3 fingerprints are re-recorded.

## Open

- [ ] **B10. The judge's answer format is defined in more than one place.**
  Found: health check. Fix at: step 7.
  Fix: one definition that the prompt, the fake client and the checker all follow.
  Note: the single definition was created in #23 (`src/verdikt/outputs.py`); the prompts and the fake client follow it. The checker follows in step 7.
- [ ] **B11. A shared global cache could cause problems when several hearings run at once.**
  Found: health check. Fix at: step 8.
  Fix: create the cache once when the app starts.
- [ ] **B12. Measured response time includes waiting between retries.**
  Found: health check. Fix at: step 10.
  Fix: measure only the successful attempt and record how many attempts it took.
- [ ] **B13. Nothing forces "one model per company" once real models are used.**
  Found: health check. Fix at: step 13.
  Fix: warn at startup if real model ids are set but the rule is off.
- [ ] **B21. A reply that ends because of a content filter or a provider error counts as complete.**
  Found: review of PR #16. Fix at: step 8.
  Fix: treat finish_reason "content_filter" and "error" as failed replies, with a reason.
- [ ] **B22. A provider error or a connection broken midway loses usage that was already reported.**
  Found: review of PR #16. Fix at: step 11.
  Fix: attach any usage already reported to the LLMError, so the cost is still counted.
- [ ] **B23. The cost field accepts text, true and negative numbers.**
  Found: review of PR #16. Fix at: step 11.
  Fix: accept only a real number of zero or more as the cost.
- [ ] **B24. A corrupt compressed reply raises httpx.DecodingError instead of LLMError.**
  Found: review of PR #16. Fix at: step 8.
  Fix: catch decoding errors and report them as a model error.
- [ ] **B25. A stuck model that keeps sending keep-alive messages can hold a call open forever.**
  Found: review of PR #16. Fix at: step 8.
  Fix: put a time limit on the whole call, not just on each wait for data.
- [ ] **B28. The fidelity tests would not catch case texts that are reordered or put in the wrong field.**
  Found: review of PR #33. Fix at: issue #35.
  `tests/test_case.py:53` only checks that each text appears somewhere in the pack, and `tests/test_case.py:91` checks only the first and last fact. Swapping two middle facts, or two parts of an advocate's profile (for example `tone` and `values`), would still pass, even though the case spec says facts are never reordered. The data is correct today: the reviewer checked every field against its own section of the pack.
  Fix: add a test that matches each fact, open question, evidence rule and profile part to its own place in the pack, in order.
- [ ] **B29. Some text still describes the old flow (opening statements, a transcript).**
  Found: review of PR #36. Fixed in: PR #36 (awaiting review).
  `src/verdikt/llm.py:102` says speech sentences never refer to an earlier speaker "because an opening statement has none". The `FakeClient` docstring at `src/verdikt/llm.py:128-130` says a speech quotes the last message "so it is easy to see that each speaker really receives the transcript so far". The glossary in `docs/how-it-works.md:501` still defines the user message as "the transcript so far and the task", which contradicts the prompts section of the same file (lines 272-273). Task 4.3 is ticked, but the glossary was not updated.
  Fix: reword the two comments for the argument and ruling flow, and define the user message as "the task and the answer format; for a judge, also the arguments".
- [ ] **B30. A spec scenario asks for something that neither the code nor the tests do: a word limit on the Verdict line.**
  Found: review of PR #36. Fixed in: PR #36 (awaiting review).
  `openspec/changes/case-pack-prompts-v4/specs/prompts/spec.md`, scenario "Judge format in the prompt", says the judge prompt contains "the word limit of each section". `format_instructions` (`src/verdikt/prompts.py:173-174`) gives the Verdict line its allowed values instead of a word limit, as design D2 intends, and `tests/test_prompts.py:302-305` skips the limit check for that section. The behaviour is right, but archiving would put the wrong wording into `openspec/specs/prompts`.
  Fix: change the scenario to "the word limit of each section, or its allowed values when it has them".
