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
- [x] **B10. The judge's answer format is defined in more than one place.**
  Found: health check. Fixed in: PR #41.
  Fix: one definition that the prompt, the fake client and the checker all follow.
  Note: the single definition was created in #23 (`src/verdikt/outputs.py`); the prompts and the fake client follow it. The checker (`src/verdikt/answers.py`) builds its models from the same sections with `create_model`. Confirmed by the review of PR #41: no other hand-written definition of either format exists in `src/`.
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
- [x] **B28. The fidelity tests would not catch case texts that are reordered or put in the wrong field.**
  Found: review of PR #33. Fixed in: PR #37.
  Fix: tests in `tests/test_case.py` match every fact, open question and evidence rule to its number in its own pack section, every advocate part to its own label in its own profile, and every judge part (books, questions, focus, limits, ruling) to its own profile, in order. Confirmed by the review: swapping two middle facts, two open questions, two judge questions, `tone` and `values`, or `must_admit` and `blind_spots` each fails the new tests.
- [x] **B29. Some text still describes the old flow (opening statements, a transcript).**
  Found: review of PR #36. Fixed in: PR #36.
  Fix: the llm.py comment and FakeClient docstring describe the argument and ruling flow, and the glossary defines the user message as the task and answer format, plus the arguments for a judge.
- [x] **B30. A spec scenario asks for something that neither the code nor the tests do: a word limit on the Verdict line.**
  Found: review of PR #36. Fixed in: PR #36.
  Fix: the "Judge format in the prompt" scenario exempts the Verdict line, which states its allowed values instead.
- [x] **B31. The docs issue template adds an OpenSpec exemption that the workflow does not have.**
  Found: review of PR #40. Fixed in: PR #40.
  Fix: CLAUDE.md and the OpenSpec part of how-it-works now say a change is needed only when the app's behavior changes; docs-only work, tooling and bug fixes that keep agreed behavior need none, matching the docs issue template.
- [x] **B32. SECURITY.md and how-it-works say every push is scanned for secrets, but CI scans only pushes to main and pull requests.**
  Found: review of PR #40. Fixed in: PR #40.
  Fix: both now say "every pull request and every push to main", which matches the CI triggers.
- [x] **B33. SECURITY.md says step 13 adds the OpenRouter credit limit, but the roadmap row for step 13 does not mention it.**
  Found: review of PR #40. Fixed in: PR #40.
  Fix: the step 13 roadmap row lists the hard credit limit on the OpenRouter key.
- [x] **B35. A two-sentence Position passes when the first sentence ends in "no." or "st.".**
  Found: review of PR #41. Fixed in: PR #41.
  Fix: the abbreviations are matched case-sensitively, so "no." and "st." at a sentence end still end it; both examples are in the sentence tests.
  Note: confirmed by the re-review of PR #41. "No." is not limited to "before a digit", so a capitalised "...the answer was No. She..." still counts as one sentence; rare, and left as is.
- [x] **B36. The design note describes a different ParseResult from the code.**
  Found: review of PR #41. Fixed in: PR #41.
  Fix: design D8 now describes the stored typed `answer`, the `data` property and the load validator; stored data with an unknown `format_name` and an answer is refused with a validation error naming it, with a test.
  Note: confirmed by the re-review of PR #41. A related gap is logged as B38.
- [x] **B37. The roadmap says a broken answer already gets a repair request.**
  Found: review of PR #41. Fixed in: PR #41.
  Fix: the step 7 row says step 7 builds the repair request and step 8 runs it.

## Open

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
- [ ] **B34. Sub-bullets under a numbered point are read as separate points.**
  Found: review of PR #41. Fix at: step 7 (PR #41). Fixed in: PR #41 (awaiting review).
  Problem: `_items` in `src/verdikt/answers.py` (line 279) treats every line that starts with "-", "*" or "•" as a new item, even an indented one under "2.". An argument with three numbered points where point 2 has two sub-bullets reads as 5 items and is rejected with `wrong_count` (a pack-rule error, so a repair call, and a failed advocate if the model does it again). In Reasons the same layout passes but silently splits one reason into three ("First reason, with facts:", "fact one", "fact two").
  Fix: once a list section has numbered items, treat bullet lines (at least indented ones) as part of the current numbered item; add tests for both formats.
  Re-review of PR #41: not fixed yet. The reported layout now reads correctly, but the new rule ("only a marker at the first item's indentation starts an item") rejects two layouts that passed before, both with `wrong_count`: (a) the first item on the label line ("Argument: 1. ...") with the next items indented ("  2. ...", "  3. ..."), because label-line content has indentation 0; (b) a first item indented ("  1. ...") with later items at the margin ("2. ..."). Better rule: a marker starts a new item when its indentation is at most the first item's, and an item on the label line does not set the indentation (the first marker on its own line does). Add tests for (a) and (b).
- [ ] **B38. Stored data with an unknown format loads without error when the answer failed.**
  Found: re-review of PR #41. Fix at: step 7 (PR #41) or step 9. Fixed in: PR #41 (awaiting review).
  Problem: the load check in `ParseResult._rebuild_answer` (`src/verdikt/answers.py`) only runs when `answer` is a dict. A failed result (`answer` None) with `format_name: "speech"` loads quietly, but the answers spec scenario "Unknown format on load" says any stored result naming an unknown format is refused.
  Fix: check `format_name` against the known formats on every load (a field validator), and test it with a failed result too.
