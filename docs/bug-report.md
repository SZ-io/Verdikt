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

## Open

- [ ] **B10. The judge's answer format is defined in more than one place.**
  Found: health check. Fix at: step 7.
  Fix: one definition that the prompt, the fake client and the checker all follow.
- [ ] **B11. A shared global cache could cause problems when several hearings run at once.**
  Found: health check. Fix at: step 8.
  Fix: create the cache once when the app starts.
- [ ] **B12. Measured response time includes waiting between retries.**
  Found: health check. Fix at: step 10.
  Fix: measure only the successful attempt and record how many attempts it took.
- [ ] **B13. Nothing forces "one model per company" once real models are used.**
  Found: health check. Fix at: step 13.
  Fix: warn at startup if real model ids are set but the rule is off.
- [ ] **B16. Tests would read a real key from a .env file.**
  Found: independent audit. Fix at: now.
  Fix: the test setup also switches off the .env file, and a test proves a .env with a key changes nothing.
- [ ] **B17. Some malformed replies from OpenRouter crashed the client with the wrong kind of error.**
  Found: independent audit. Fix at: now.
  Fix: every reply is checked, and anything the client can't read becomes a clear model error.
- [ ] **B18. A cut-off, empty or unfinished reply, or one with no cost, counted as a success.**
  Found: independent audit. Fix at: now.
  Fix: each of these is reported as a failure with a reason, carrying any known cost.
- [ ] **B19. Fake replies included the model's id, which then reached later prompts.**
  Found: independent audit. Fix at: now.
  Fix: fake text no longer names the model, and a test checks that no model id reaches a prompt.
- [ ] **B20. The prompt-version fingerprint only covered this case's roster.**
  Found: independent audit. Fix at: now.
  Fix: the fingerprint also covers a roster without the deceased and one with a single judge.
