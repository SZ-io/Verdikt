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
- [x] **B21. A reply that ends because of a content filter or a provider error counts as complete.**
  Found: review of PR #16. Fixed in: PR #55.
  Fix: treat finish_reason "content_filter" and "error" as failed replies, with a reason.
  Note: confirmed by the re-check of PR #55 (`_bad_ending` fails `finish_reason` "content_filter" as `incomplete` and "error" as `provider`, with a reason; tests for both endings pass).
- [x] **B22. A provider error or a connection broken midway loses usage that was already reported.**
  Found: review of PR #16. Fixed in: PR #55.
  Fix: attach any usage already reported to the LLMError, so the cost is still counted.
  Note: confirmed by the re-check of PR #55 (every LLMError raised after a usage report carries it, including a dropped connection, an error inside the stream and the deadline; tests for an in-stream error and a drop after usage pass).
- [x] **B24. A corrupt compressed reply raises httpx.DecodingError instead of LLMError.**
  Found: review of PR #16. Fixed in: PR #55.
  Fix: catch decoding errors and report them as a model error.
  Note: confirmed by the re-check of PR #55 (`httpx.DecodingError` becomes an LLMError of kind `provider`, not retried; the bad-gzip test passes).
- [x] **B25. A stuck model that keeps sending keep-alive messages can hold a call open forever.**
  Found: review of PR #16. Fixed in: PR #55.
  Fix: put a time limit on the whole call, not just on each wait for data.
  Note: confirmed by the re-check of PR #55 (one deadline per call, set before the first attempt and applied to every await, the pause included; keep-alives cannot hold a call open; with B67 and B68 fixed, the deadline tests pass 16 of 16 runs, 8 of them under full CPU load).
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
- [x] **B34. Sub-bullets under a numbered point are read as separate points.**
  Found: review of PR #41. Fixed in: PR #41.
  Problem: `_items` in `src/verdikt/answers.py` treated every line that starts with "-", "*" or "•" as a new item, even an indented one under "2.", so three points with two sub-bullets read as 5 items (`wrong_count`), and in Reasons one reason was silently split into three.
  Fix: the reference indentation is the smallest indentation among markers that start their own line; the first marker always starts an item (even on the label line); markers at that indentation or less start new items, deeper ones stay inside the current item. Answers spec and design D3 describe the rule; tests cover sub-bullets, (a) label-line "1." with indented "2."/"3.", (b) indented "1." with "2."/"3." at the margin, label-line "1." then a sub-bullet, and top-level "-" items.
  Note: confirmed by the second re-review of PR #41 (all five layouts read as 3 points; tabs, bold numbers, "1)" with "*" sub-bullets and lead text also pass). One layout that passed before the first B34 fix is now refused with `wrong_count`: a staircase where each number is indented further than the last ("1." at 0, "2." at 2, "3." at 4), which the rule reads as one point with two sub-items. It cannot be told apart from a numbered sub-list by indentation, nothing is lost, and the repair request covers it; left as is.
- [x] **B38. Stored data with an unknown format loads without error when the answer failed.**
  Found: re-review of PR #41. Fixed in: PR #41.
  Problem: the load check in `ParseResult._rebuild_answer` only ran when `answer` was a dict, so a failed result naming an unknown format loaded quietly.
  Fix: a `format_name` field validator refuses an unknown name on every load and construction, with or without an answer; tested with a failed result.
  Note: confirmed by the second re-review of PR #41 (refused from both a dict and JSON; a failed result with a known name still loads).
- [x] **B39. The README and roadmap describe the fake demo wrongly.**
  Found: review of PR #45. Fixed in: PR #45.
  Problem: both say `verdikt.fake_demo` shows "two simulated speeches and a simulated ruling". It prints one argument and three rulings, each read back against its format, then the count of rulings. The roadmap line was already out of date, and the README copied it.
  Fix: describe what the demo prints, in both files.
  Note: confirmed by the re-review of PR #45 (`fake_demo` prints one argument, three rulings each read back, then the count; README and roadmap now say so).
- [x] **B40. "Run it locally" suggests a hearing runs locally in demo mode.**
  Found: review of PR #45. Fixed in: PR #45.
  Problem: the section says no key is needed because the app is in demo mode, then says to open http://localhost:8000. A grader expects a simulated hearing there, but locally the page shows only the case file, the same as the live site. Demo mode only matters to the terminal demos (and to the engine, from step 8).
  Fix: say the local page shows the case file for now, and point to the offline demos for simulated answers.
  Note: confirmed by the re-review of PR #45 (the local site is said to show the case page, like the live site). The new wording adds B43.
- [x] **B41. The README is missing parts that CLAUDE.md requires: a screenshot and the cost and safety limits.**
  Found: review of PR #45. Fixed in: PR #45.
  Problem: there is no screenshot and no section on limits. Readers get only a link to SECURITY.md, and the per-answer `max_tokens` and reasoning caps that already exist are not mentioned. Neither gap is marked as planned.
  Fix: add a short limits section (what exists now: the key stays on the server and each answer has a token cap; step 11: cost ceiling, per-visitor limit, daily cap; step 13: credit limit on the key). Add a screenshot of the case page, or mark it planned for step 13.
  Note: confirmed by the re-review of PR #45. Every call requires `max_tokens` and `max_reasoning_tokens` (`llm.py`, sent as `reasoning.max_tokens`); prompts.py sets 0 for arguments and 1000 for rulings. Screenshot marked planned for step 10, when the hearing page arrives (intended).
- [x] **B42. The README says the advocates write in parallel, which nothing agreed yet says.**
  Found: review of PR #45. Fixed in: PR #45.
  Problem: CLAUDE.md and the case pack say each advocate writes "separately". Only the judges are said to rule in parallel. Running advocates in parallel is a choice for step 8, but the README states it as how the flow works.
  Fix: say "separately", or mark it as the step 8 plan.
  Note: confirmed by the re-review of PR #45 (advocates argue "separately"; timing left to step 8; judges still in parallel).
- [x] **B43. "Run it locally" says hearings run in the terminal demos, but no demo runs a hearing.**
  Found: re-review of PR #45. Fixed in: PR #45.
  Problem: the B40 fix says "Hearings run only in the terminal demos below". `fake_demo` writes one argument and three rulings on placeholder messages, `lineup_demo` draws models, `prompts_demo` prints prompts. Nothing runs four arguments into three rulings until the hearing engine (step 8).
  Fix: say the demos show simulated answers (one argument, three rulings, the count), and that a full hearing runs from step 8, with the hearing page in step 10.
  Note: confirmed by the re-review of PR #45 (all three demos run offline with no key; only `fake_demo` shows simulated answers; the sentence no longer claims a hearing runs; steps 8 and 10 match the roadmap).
- [x] **B44. CLAUDE.md says every speaker uses a different model, but single-model mode is a lecturer requirement.**
  Found: pre-step-8 audit. Fixed in: PR #47.
  Problem: CLAUDE.md says the seven entities are each backed by a different model, and its Models section has no single-model mode. Issue #34 plans one (all seven on one model from SINGLE_MODELS).
  Fix: describe both modes in CLAUDE.md: multi-model (one model per speaker, one per family when REQUIRE_DISTINCT_FAMILIES is on) and single-model (planned, #34).
  Note: confirmed by the review of PR #47 (CLAUDE.md describes multi-model, built and the default, and single-model, planned in #34, with SINGLE_MODELS, the fallback to the next model and the recorded substitution; the spares rule is limited to multi-model mode).
- [x] **B48. The fake client can never fail, and tests could reach the internet.**
  Found: pre-step-8 audit. Network block fixed in: PR #47 (confirmed by the review of PR #47). Scripted fake client fixed in: PR #55.
  Problem: there is no way to make the fake client fail on cue, so failure paths cannot be tested offline. Nothing stops a test from opening a real network connection by mistake.
  Fix: make any test that opens a network connection fail (PR #47); give the fake client scripted failures for the engine's tests (step 8).
  Note: the network block is confirmed by the review of PR #47 (DNS lookups, TCP over IPv4 and IPv6, httpx, urllib, asyncio and socket.create_connection all fail with NetworkBlocked; asyncio still runs). Plain UDP sendto is not blocked; nothing in the project uses it. Stays open for the scripted fake client (step 8).
  Note: the scripted fake client is confirmed by the re-check of PR #55 (scripted answers, exact replies, failures with kind, status, usage and text before them, holds, per-model scripts and a call record; an unscripted client is unchanged and records nothing; `tests/test_llm_fake.py` passes).
- [x] **B49. "No." at the start of a Position gets around the one-sentence rule.**
  Found: pre-step-8 audit. Fixed in: PR #47.
  Problem: "No." is always read as the abbreviation for "number", so "No. Jon murdered his queen. ..." counts as one sentence.
  Fix: treat "No." as an abbreviation only when a digit follows ("No. 5").
  Note: confirmed by the review of PR #47 ("No. Jon murdered his queen. ..." now counts as two sentences and "No. 5 on the list ..." as one; the new test fails on main and passes here). This also closes the gap noted under B35.
- [x] **B51. Five behaviors the specs promise have no test.**
  Found: pre-step-8 audit. Fixed in: PR #47.
  Problem: untested: a list item over its word guide (a warning), an empty list item (an error), the "between X and Y" count message, pools with too few different models, and Lineup.model_for with an unknown entity.
  Fix: one test for each.
  Note: confirmed by the review of PR #47 (one test each for a long list item, an empty list item, the "between 3 and 4" message, pools with too few different models and model_for with an unknown entity; they pass on main too, as tests of existing behavior should).
- [x] **B52. Old-flow words remain: "opinion" in the judge prompt, and "transcript", "opening statement" and "round" elsewhere.**
  Found: pre-step-8 audit. Fixed in: PR #47.
  Problem: the judge prompt says the other judges write "opinions", while the case pack and the formats say "ruling". case.py, tests and docs (how-it-works, roadmap, CLAUDE.md) still use words from the old flow.
  Fix: say "ruling" in the judge prompt (PROMPT_VERSION v6, new fingerprints for the judge prompts only) and replace the old-flow words in code, tests and docs. Tests that check a word is absent keep it.
  Note: confirmed by the review of PR #47. Every prompt was rendered before and after for all three rosters: the only changes are the judges' opening line, the judges' "other judges' rulings" line and the advocates' line about the judges; the v5 fingerprints still reproduce from main. The prompts spec went from v5 to v6 without an OpenSpec change (accepted for this bug fix); no other spec changed. Old-flow words remain only in tests that check they are absent and in the version history.
- [x] **B53. Two doc lines are untrue.**
  Found: pre-step-8 audit. Fixed in: PR #47.
  Problem: how-it-works says the speakers are run by different companies, but that holds only once real model ids are used and REQUIRE_DISTINCT_FAMILIES is on. main.py says /healthz is used by Docker and the hosting platform, but only CI calls it; the image has no HEALTHCHECK.
  Fix: correct both lines.
  Note: confirmed by the review of PR #47 (how-it-works says the seven come from different companies only once real ids are used; the /healthz docstring says only CI calls it).
- [x] **B54. A pull request can merge without being up to date with main.**
  Found: pre-step-8 audit. Fixed in: owner setting (main ruleset).
  Problem: the main ruleset does not require branches to be up to date, so two PRs that pass CI alone can break main together.
  Fix: turn on "Require branches to be up to date before merging" in the main ruleset (owner).
  Note: confirmed by the review of PR #47: the main ruleset has `strict_required_status_checks_policy: true` (checked with `gh api repos/SZ-io/Verdikt/rulesets`).
- [x] **B55. The intent doc's requirements table pairs two steps with the wrong pull request.**
  Found: review of PR #48. Fixed in: PR #48.
  Problem: the prompts row says "step 6, PR #36", but step 6 is PR #12 and #36 is the case pack adoption of the prompts (roadmap). The facts row says "step 3, case pack PRs #33, #37" and leaves out step 3's own PR #5 and the case pack PR #36.
  Fix: prompts row "step 6, PR #12; case pack PR #36"; facts row "step 3, PR #5; case pack PRs #33, #36, #37".
  Note: confirmed by the re-review of PR #48 (every PR and issue number in the table matches what it changed: #5 case.py, #7 llm.py, #9 lineup.py, #12 prompts.py, #33 case data and evidence rules and judge profiles in the prompts, #36 outputs.py and the flow, #37 order tests, #41 answers.py and count_verdicts, #3 is step 2 in the roadmap; issues #26, #27, #28, #29, #31 and #34 are the steps named).
- [x] **B56. The intent doc assumes one repair request always fixes a broken answer.**
  Found: review of PR #48. Fixed in: PR #48.
  Problem: Assumptions says "one repair request covers the rest". Issue #26 leaves open what happens when an answer still fails after the repair (switch to a spare or not), so the doc states as settled something step 8 has not decided.
  Fix: say the repair is expected to fix most broken answers, and that what happens if it still fails is decided in step 8 (#26).
  Note: confirmed by the re-review of PR #48 (Assumptions now says the repair is expected to fix most broken answers and that the after-repair case is decided in step 8, matching the open question in #26).
- [x] **B57. ADR 0008 says the review of PR #47 confirmed B49–B54, but B50 is still open.**
  Found: review of PR #49. Fixed in: PR #49.
  Problem: the second Good consequence cites "B44 and B49–B54, confirmed by the review of PR #47". B50 (contradictory ParseResult states) was not fixed in PR #47. It is open, with "Fix at: before step 9".
  Fix: "B44, B49 and B51–B54".
  Note: confirmed by the re-review of PR #49 (0008 now cites "B44, B49 and B51–B54"; B50 is still open with "Fix at: before step 9", and the other six are ticked with notes from the review of PR #47).
- [x] **B58. ADR 0008 credits PR #32 with the whole decision, but most of it came from other PRs.**
  Found: review of PR #49. Fixed in: PR #49.
  Problem: PR #32 wrote "Each piece of work is an OpenSpec change". Limiting OpenSpec to changes in behavior, so that docs-only work, tooling and bug fixes skip it, came in PR #40 (commit a64c2c2, B31). The fresh-session review and the archive-as-last-commit rule came in PR #41 (commit 297ffd1, definition of done for each PR). The rule that a bug is ticked only after an independent review came in PR #14 (commit f96bb69, 2026-10-21). The record shows only one source, "2026-12-01 (PR #32)".
  Fix: in the Date line, name each part's source: OpenSpec, PR #32; scope limited to behavior, PR #40; fresh-session review and archive last, PR #41; bug ticks, PR #14 (2026-10-21).
  Note: confirmed by the re-review of PR #49 (0008's Date line names each source, and each was checked: commit f96bb69 merged in PR #14 on 2026-10-21; OpenSpec scaffold in PR #32; commit a64c2c2 (B31) in PR #40; commit 297ffd1 in PR #41; all on 2026-12-01 except PR #14). The index row now shows 2026-10-21; 2026-12-01.
- [x] **B59. ADR 0001 says the skeleton was deployed in PR #2.**
  Found: review of PR #49. Fixed in: PR #49.
  Problem: "The skeleton (one page, `/healthz`, Docker, CI) was deployed first, in PR #2." The body of PR #2 says "Render deploy follows in a separate step after this merges". The roadmap gives step 2 (Deploy) as PR #3, and ADR 0002 also dates the hosting to PR #3.
  Fix: "was built first, in PR #2, and deployed on Render in step 2 (PR #3)".
  Note: confirmed by the re-review of PR #49 (0001 says built in PR #2 and deployed on Render in step 2, PR #3, which matches the body of PR #2, the body of PR #3 and the roadmap row for step 2).
- [x] **B60. ADR 0004 attributes a later quote to the first CLAUDE.md.**
  Found: review of PR #49. Fixed in: PR #49.
  Problem: the record says the first CLAUDE.md "kept it as an open decision ('Build nothing beyond the count until this is decided')". The first CLAUDE.md (commit 417caba) said "UNRESOLVED: the lecturer may expect a majority verdict." The quoted words came a day later, in commit c5446bf (PR #10, 2026-10-20).
  Fix: say the open decision and the quote were added in PR #10, or quote the first version's "UNRESOLVED" line.
  Note: confirmed by the re-review of PR #49 (0004 quotes the first CLAUDE.md's "UNRESOLVED: the lecturer may expect a majority verdict." word for word from commit 417caba, and dates "Build nothing beyond the count until this is decided" to commit c5446bf, merged in PR #10).
- [x] **B61. The ADR index does not match the records.**
  Found: review of PR #49. Fixed in: PR #49.
  Problem: (1) the index row for 0003 shows only 2026-10-19, but the record has two dates on purpose (OpenRouter on 2026-10-19, the two modes on 2026-12-02). (2) The index says every line is based on CLAUDE.md, the issues and PRs, and the archived `design.md` files. The records also cite OpenSpec proposals (0004, 0006), git commits (0003 `c5446bf`), the intent doc (0005) and the old decision note (0001, 0002, 0005).
  Fix: give 0003 both dates in the index (`2026-10-19; 2026-12-02`), and add the proposals, git history, `docs/intent.md` and the retired decision notes to the list of sources.
  Note: confirmed by the re-review of PR #49 (the index shows both dates for 0003 and 0008, matching the records; the source list adds the proposals, git history, git commits, docs/intent.md and the retired decision note; every link resolves).
- [x] **B62. B48 still says its network block is "awaiting review", though the review confirmed it.**
  Found: writing the verification files (PR #50). Fixed in: PR #50.
  Problem: B48's Found line says "Network block fixed in: PR #47 (awaiting review)", while its own note says the review of PR #47 confirmed the network block.
  Fix: "Network block fixed in: PR #47".
  Note: confirmed by the review of PR #50 (B48's Found line says "Network block fixed in: PR #47 (confirmed by the review of PR #47). Scripted fake client: Fix at: step 8."; B48 stays open under "Open" for the scripted fake client; the move of B48's other lines was checked line by line).
- [x] **B63. Ticked bugs B55–B61 sit under the "Open" heading.**
  Found: writing the verification files (PR #50). Fixed in: PR #50.
  Problem: B55–B61 are fixed and confirmed, but they were added after the open entries, so a reader scanning "Open" sees them as open.
  Fix: move them to the "Fixed" section.
  Note: confirmed by the review of PR #50 (B55–B61 sit under "Fixed", after B54; every line removed from "Open" reappears unchanged under "Fixed"; "Open" now holds only unticked entries).
- [x] **B64. A verification file cannot hold its own merge commit, and PR #50 has no entry.**
  Found: review of PR #50. Fixed in: PR #50.
  Problem: the definition of done for each PR (CLAUDE.md, the PR template) asks for a `docs/verification/` file in the PR, and the format in `docs/verification/README.md` asks for the merge commit and date, which do not exist until the PR merges. PR #50 adds the rule but is itself in no file: `docs-foundation.md` and the index list only #45, #48 and #49.
  Fix: a new verification file links its own PR and writes "Merge: see PR #N" (and "CI at merge: see PR #N") instead of a commit hash, since `main` accepts only PRs and the PR records the merge commit and date; backfilled files keep their merge commits. Stated in `docs/verification/README.md` ("When a file is written"), the CLAUDE.md definition of done and the PR template. PR #50 (issue #44) added to `docs-foundation.md` and the index on that basis.
  Note: confirmed by the re-review of PR #50 (the fix commits since the review touch only those five files; README format, CLAUDE.md and the PR template agree; `docs-foundation.md` lists #50 in every table, with "Merge: see PR #50"; the index row lists #50; CI green).
- [x] **B65. The outputs spec's Purpose still says "and later the checker".**
  Found: step 8 survey. Fixed in: PR #54.
  Problem: `openspec/specs/outputs/spec.md` says the prompts, the token ceilings, the fake client "and later the checker" work from the same sections. The checker (`answers.py`) has been built since PR #41.
  Fix: name the checker alongside the others, without "later".
  Note: confirmed by the review of PR #54 (the Purpose now reads "the fake client and the checker (answers.py)"; no "later the checker" left in `openspec/specs/`).
- [x] **B66. The prompts spec names the prompt version number.**
  Found: step 8 survey. Fixed in: PR #54.
  Problem: the requirement "Prompt text changes need a new prompt version" says the version SHALL be "v6", and its scenario checks for "v6". Every PROMPT_VERSION bump then needs a spec edit, which B52 had to make outside an OpenSpec change.
  Fix: say the prompt version is the version recorded in `PROMPT_VERSION` in prompts.py; the recorded fingerprints still pin the text of each version.
  Note: confirmed by the review of PR #54 (the requirement and its "Current version" scenario both say "the version recorded in `PROMPT_VERSION` in prompts.py"; no version number left in `openspec/specs/`; only these two spec lines and the outputs Purpose changed there; 468 tests pass).
- [x] **B67. A pause before a retry can end the call with a bare TimeoutError instead of an LLMError.**
  Found: review of PR #55. Fixed in: PR #55.
  Problem: in `OpenRouterClient.stream` (`src/verdikt/llm.py:539-540`) the pause `async with asyncio.timeout_at(deadline): await self._sleep(delay)` runs inside the `except (_Retryable, httpx.TransportError)` handler. The sibling `except TimeoutError` (line 496) cannot catch an error raised inside another handler of the same `try`, so if the deadline fires during the pause, Python's own `TimeoutError` leaves the stream instead of an `LLMError` with kind `transient`. The check at line 534 only compares the planned delay with the deadline. If the event loop is busy (seven calls in one hearing, plus the web server), the sleep's timer and the deadline's timer can both be due in the same loop pass, and the deadline cancels the sleep. Reproduced: a 429 with `Retry-After: 0.05`, `call_timeout_s=0.1`, `base_delay_s=0`, and another task that blocks the loop for 0.2 s raises `TimeoutError()`, not `LLMError`. The engine (PR 3) catches `LLMError`, so this would crash the speaker's task. No test covers it.
  Fix: turn a `TimeoutError` from the pause into `LLMError(out_of_time, kind=TRANSIENT)`, for example by wrapping the sleep in its own `try`, and add a test with a sleep that runs past the deadline.
  Note: confirmed by the re-check of PR #55 (the pause now runs after the `except` handlers in its own `try`, so a deadline during it raises `LLMError` kind `transient`; the reproduction raised a bare `TimeoutError` on the code before 8f2c520 three times out of three and `LLMError(transient, status 429)` after it three out of three; `test_a_deadline_during_the_pause_is_an_llm_error` fails on the old `llm.py` and passes on the new one, and the call reaches its pause without yielding to the event loop, so the blocking task cannot run first).
- [x] **B68. The "no fresh deadline on retry" test has only 20 to 50 ms of slack and could fail on a slow CI runner.**
  Found: review of PR #55. Fixed in: PR #55.
  Problem: `test_a_retry_does_not_get_a_fresh_deadline` (`tests/test_llm_openrouter.py:654-675`) uses a 0.1 s deadline, a first attempt that drops at 0.07 s, and `elapsed < 0.15`. A stall of about 30 ms before the drop lets the deadline end the first attempt, so `len(calls) == 2` (line 672) fails. A stall of about 50 ms at the deadline breaks `elapsed < 0.15` (line 675). The test can only tell the right answer from a fresh deadline by 20 ms (0.15 s against about 0.17 s). Task 4.2 says timing asserts use "safe margins only ... so a slow CI runner cannot fail them". It passed 15 out of 15 runs on a loaded 16-core Mac, but a shared 2-vCPU GitHub runner pauses for that long now and then.
  Fix: scale the numbers up, for example `call_timeout_s=0.5`, a first drop at 0.3 s, and assert `0.5 <= elapsed < 0.65`, where a fresh deadline would end at about 0.8 s. The suite stays under a second.
  Note: confirmed by the re-check of PR #55 (`call_timeout_s=1.0`, first drop at about 0.5 s, `1.0 <= elapsed < 1.25` against about 1.5 s for a fresh deadline: 0.5 s of slack before the first attempt could time out and 0.25 s at the end; 16 of 16 runs pass, 8 under full CPU load; tasks.md 4.2 matches the test).
- [x] **B69. A retry pause that would pass the deadline drops the HTTP status (and any usage) from the error.**
  Found: review of PR #55. Fixed in: PR #55.
  Problem: when a 429, 408 or 5xx asks for a pause longer than the time left, `src/verdikt/llm.py:534-538` raises `LLMError(..., kind=TRANSIENT)` with no `status` and no `usage`. The spec's first requirement says the error SHALL carry the HTTP status when the failure came from a response other than 200. The path for the last attempt (lines 516-523) keeps both. So a rate limit with a long `Retry-After` is stored with status None, and nothing in the record shows it was a 429. `test_no_pause_runs_past_the_deadline` does not check the status.
  Fix: pass `status=exc.status if isinstance(exc, _Retryable) else None` and `usage=state.usage(model, start)` on that path, and assert `status == 429` in the test.
  Note: confirmed by the re-check of PR #55 (giving up before or during the pause keeps the last status and usage, `test_no_pause_runs_past_the_deadline` and the B67 test assert `status == 429`; the spec's first requirement and design.md D7 agree with the code).

- [x] **B70. A mode given as plain text ("single") silently gives a multi-model lineup.**
  Found: review of PR #56. Fixed in: PR #56.
  Problem: `lineup_from_settings` (src/verdikt/lineup.py:363) and `Lineup.substitute` / `single_model_with_substitution` (lineup.py:93, 106) test the mode with `is HearingMode.SINGLE`. `HearingMode` is a `StrEnum`, so the text "single" equals `HearingMode.SINGLE` but is not the same object: `lineup_from_settings(..., mode="single")` draws a multi-model lineup with no error, and with a model also given it raises the misleading "can only be chosen in single-model mode". Any other text ("both") is also taken as multi. Step 10 will pass a visitor's choice, which arrives as text.
  Fix: turn the argument into the enum at the top (`mode = HearingMode(mode) if mode else settings.hearing_mode`, which refuses unknown text), compare with `==`, and add a test passing the plain text "single".
  Note: confirmed by the re-check of PR #56 (`lineup_from_settings` turns the mode into `HearingMode` first and unknown text such as "both" raises `LineupError` "Unknown hearing mode 'both'; allowed: multi, single."; `Lineup.__post_init__` turns the text "single" into the enum, so `substitute` and `single_model_with_substitution` act as single mode; no `is` comparison of modes is left in src. Four of the five new tests fail on the code before b75d35a and all pass after it; the fifth ("multi" as text) passes on both, as multi was already the fallback. Multi mode matches main for seeds 0-199, families on and off: same assignments, spares, chains of switches and error messages. 561 tests pass; ruff and `openspec validate --all --strict` pass.)
- [x] **B45. A failed model call does not say what kind of failure it was, and there is no plan for each kind.**
  Found: pre-step-8 audit. Failure kinds and the stop rule fixed in: PR #55 (confirmed by the re-check of PR #55). Engine's plan for each kind fixed in: PR #57.
  Problem: LLMError carries only a message. The engine cannot tell a rate limit from a refused key or a cut reply, so it cannot choose between retrying, switching to a spare or stopping.
  Fix: give LLMError a failure kind, and write the engine's plan for each kind.
  Note: confirmed by the review of PR #57 (`Hearing._try_model` in src/verdikt/hearing.py stops the hearing when `exc.kind.stops_hearing` (`auth`, `credit`), in both phases, with no switch; every other kind moves the speaker to a spare with the kind as the switch reason; an unreadable answer gets one repair first. `test_auth_or_credit_stops_the_hearing` covers auth and credit, `test_every_other_kind_allows_a_spare` the other four kinds, and `test_auth_during_the_judges_keeps_finished_rulings_and_gives_no_count` the judges' phase; ADR 0009 matches the code.)
- [x] **B72. A hearing test drew its lineups when the test file was loaded, before the offline settings applied.**
  Found: CI on PR #57 (the first run of the `test` job). Fixed in: PR #57.
  Problem: `test_a_finished_hearing_record` in tests/test_hearing.py built its two lineups inside `@pytest.mark.parametrize`, which runs when pytest loads the file. The fixture in tests/conftest.py that clears model settings only runs once a test starts, so CI's deliberate junk settings (`JUDGE_MODELS='["junk/judge"]'`) reached the draw and the whole file failed to load with "The judge pool has 1 models". Locally, with no such settings, it passed.
  Fix: parametrize on the mode and draw the lineup inside the test; checked by running the suite with CI's environment variables set.
  Note: confirmed by the review of PR #57 (`test_a_finished_hearing_record` is parametrized on the mode and draws inside the test; tests/test_hearing.py has no module-level settings read or draw; all 618 tests pass with CI's junk `OPENROUTER_API_KEY`, `JUDGE_MODELS`, `REPRESENTATIVE_MODELS`, `REQUIRE_DISTINCT_FAMILIES` and `CHECK_CATALOG` exported. One older module-level `Settings(...)` remains in tests/test_catalog.py: logged as B75.)
- [x] **B73. The spec says a judge's messages contain no "Verdict:" line, but the judge prompt itself has one, and the test checks something narrower.**
  Found: review of PR #57. Fixed in: PR #57.
  Problem: the scenario "Judges never see a ruling" (openspec/changes/hearing-engine/specs/hearing/spec.md:26) says no judge's messages contain "a \"Verdict:\" line". Every judge prompt contains the format instruction line `Verdict: JUSTIFIED or NOT JUSTIFIED, and nothing else. Write exactly one of: JUSTIFIED, NOT JUSTIFIED.`, so the scenario as written is false for every hearing. `test_judges_never_see_a_ruling` (tests/test_hearing.py:468-481) passes only because `RULING_LINE` matches a whole line that is exactly `Verdict: JUSTIFIED` or `Verdict: NOT JUSTIFIED`. Spec and test say different things, and the spec will be archived into openspec/specs/hearing as a requirement no hearing can meet.
  Fix: reword the scenario to what the test checks, for example "no other judge's ruling text, and no line that is exactly `Verdict: JUSTIFIED` or `Verdict: NOT JUSTIFIED`".
  Note: confirmed by the re-check of PR #57 (the scenario at openspec/changes/hearing-engine/specs/hearing/spec.md:26 now says no other judge's ruling text and no line that is only `Verdict: JUSTIFIED` or `Verdict: NOT JUSTIFIED`, with the format's instruction line allowed, which is what `RULING_LINE` and `test_judges_never_see_a_ruling` check on each judge's first call. A remaining gap in the wording for a judge's repair call is logged as B76.)
- [x] **B74. The two engine behaviors added beyond the design have no test.**
  Found: review of PR #57. Fixed in: PR #57.
  Problem: (1) `Hearing._attempt` (src/verdikt/hearing.py:602-605) turns a stream that ends without a Usage record into an `incomplete` failure. This agrees with the llm spec ("reports no token counts and cost" is `incomplete`, openspec/specs/llm/spec.md:43), but no test streams a reply without usage: the fake client always ends with one, and no wrapper drops it, so deleting the check (which would accept the answer with usage unknown) fails no test. (2) `AttemptRecord.latency_s` (hearing.py:142, 581) is measured by the engine, separately from the client's `Usage.latency_s`, but no test checks its value: tests only set it in a hand-built record or strip it (`without_timing`), so a constant 0 would pass. Neither addition is named in design.md or in the verification file's test list.
  Fix: add a test with a client whose stream yields text and no Usage (expect an `incomplete` attempt, a switch with reason `incomplete`, and the spare's answer accepted), and one with a held stream asserting `latency_s` is at least the hold time and that it differs from the client's usage latency when they differ. Mention both behaviors in design.md and the verification file.
  Note: confirmed by the re-check of PR #57 (`test_a_reply_without_usage_is_an_incomplete_failure` and `test_latency_is_measured_by_the_engine_for_each_attempt` added; both details are in design.md D5 and the verification file. Checked by removing each check in a copy: with the no-usage check off the first test fails (the attempt is `ok`); with `latency_s` set to 0, or to the client's `Usage.latency_s` when known, the second test fails. The 0.2 s hold against a 0.15 s floor starts after `AttemptStarted`, so the margin is safe and there is no upper bound.)
- [x] **B75. tests/test_catalog.py reads settings when the file is loaded, so a bad HEARING_MODE breaks the whole suite.**
  Found: review of PR #57 (older than PR #57; the same class of bug as B72). Fixed in: PR #57.
  Problem: `CHECKED = Settings(_env_file=None, ...)` at tests/test_catalog.py:19 runs at import, before the `offline_settings` fixture in tests/conftest.py clears the environment. It sets the two pools explicitly, so CI's junk pools do not reach it, but the other settings (`OPENROUTER_API_KEY`, `HEARING_MODE`, `SINGLE_MODELS`) still come from the environment. Reproduced: `HEARING_MODE=bogus uv run pytest -q` stops with "1 error during collection" in tests/test_catalog.py and runs no test at all. tests/conftest.py lists `HEARING_MODE` and `SINGLE_MODELS` as settings the tests must ignore, so this breaks that promise.
  Fix: build `CHECKED` in a function or fixture called inside the tests, as B72 did for tests/test_hearing.py.
  Note: confirmed by the re-check of PR #57 (tests/test_catalog.py builds `checked_settings()` inside each test and has no module-level `Settings(...)`; `HEARING_MODE=bogus uv run pytest -q` collects and passes all 621 tests, as does a run with CI's junk settings plus `HEARING_MODE=bogus` and `SINGLE_MODELS` exported.)
- [x] **B76. The reworded "Judges never see a ruling" scenario is still false when a judge's answer is repaired.**
  Found: re-check of PR #57. Fixed in: PR #57.
  Problem: the scenario (openspec/changes/hearing-engine/specs/hearing/spec.md:26) says no judge's messages contain "a line that is only an actual verdict", for any finished hearing. But a repair call carries the judge's own broken reply (`repair_messages`, src/verdikt/prompts.py:427-431), and a broken ruling can have a valid verdict line. Reproduced offline: a judge scripted `[Reply("Verdict: JUSTIFIED"), Answer()]` finishes as given, and its second call matches `RULING_LINE`. `test_judges_never_see_a_ruling` passes only because it checks the first call (`calls_to(...)[0]`) of a hearing with no repairs. The scenario will be archived into openspec/specs/hearing as a promise the engine does not keep.
  Fix: limit the verdict-line clause to what the judge did not write itself, for example "no judge's messages contain another judge's ruling text or verdict; a repair call may carry the judge's own earlier reply". Or keep the wording and limit it to each judge's first call. Either way, make the scenario match what the test checks.
  Note: confirmed by the second re-check of PR #57 (the scenario at openspec/changes/hearing-engine/specs/hearing/spec.md:24-26 now limits the verdict-line clause to a judge's first call and says no judge's call contains another judge's ruling text; a new scenario at lines 28-30 allows a repair call to carry the judge's own earlier reply. Both are true in the code: `_prepare_judges` builds each judge's messages from the case file and the arguments only, before any judge runs, a spare's first call reuses those messages, and `repair_messages` adds only that judge's own reply (src/verdikt/hearing.py:457-466, 526-548). A rebuilt argument cannot hold a line that is only a verdict, because the checker joins continuation lines into the section. `test_a_repaired_judge_sees_only_its_own_earlier_reply` passes, and fails when a scratch mutation adds another judge's full ruling, or an extra `Verdict: NOT JUSTIFIED` line, to the repair call. No file under src/ changed since the previous re-check. 622 tests pass; ruff check, ruff format --check and `openspec validate --all --strict` pass. A remaining gap in how much of a leak the test can see is logged as B77.)
- [x] **B78. The README's "Run it locally" never says how to get the project folder.**
  Found: review of PR #59. Fixed in: PR #59.
  Problem: README.md:135 says "With pip, from the project folder:" and starts at `python3 -m venv .venv`, but no step gets the folder (no `git clone https://github.com/SZ-io/Verdikt.git` and `cd Verdikt`). The uv and Docker blocks (README.md:150-162) assume it too. This PR set out to make the steps complete for a newcomer; someone arriving from the live site has no folder to be in. The steps themselves work: in a fresh clone with uv off the `PATH`, Python 3.12.13 and 3.14.2 both installed, passed 622 tests and ruff, ran all four demos (plus `--failures`, `--seed 7`, `prompts_demo jon_snow`) and served `/` and `/healthz` with HTTP 200.
  Fix: open "Run it locally" with the clone and `cd` commands, before the pip block.
  Note: confirmed by the re-check of PR #59 (README.md:133-138 now opens "Run it locally" with `git clone https://github.com/SZ-io/Verdikt.git` and `cd Verdikt`, matching the origin remote. Followed word for word from an empty folder (a clone of this branch, since the GitHub URL serves main until merge) with uv fully off the `PATH` and `python3` 3.14.2: install OK, 622 passed, ruff check and format clean, all four demos plus `--failures --seed 7` ran, `/` and `/healthz` answered HTTP 200.)
- [x] **B79. The README's pip steps give Windows users two Unix-only instructions.**
  Found: review of PR #59. Fixed in: PR #59.
  Problem: README.md:133 says "check with `python3 --version`", but the Windows line two rows down uses `py` (README.md:138), and on Windows `python3` is often missing or opens the Microsoft Store stub. README.md:146-147 says "in a new terminal, run the `source` line again"; Windows has no `source` line, only `.venv\Scripts\activate`.
  Fix: "check with `python3 --version` (Windows: `py --version`)" and "run the activate line again (`source .venv/bin/activate`, or on Windows `.venv\Scripts\activate`)".
  Note: confirmed by the re-check of PR #59 (README.md:140 adds "(Windows: `py --version`)", matching the `py -m venv` line; README.md:154-155 gives both `source .venv/bin/activate` and `.venv\Scripts\activate`, the same Windows form as the activate line in the pip block.)
- [x] **B80. The README's Models table still marks each mode as built only up to its lineup.**
  Found: review of PR #59. Fixed in: PR #59.
  Problem: README.md:88 says multi-model is "Built (the draw, step 5)" and README.md:89 says single-model is "Built (the lineup, step 8, #34)". Since PR #57 the hearing engine runs a whole hearing in either mode (src/verdikt/hearing.py, `hearing_demo`), and this PR updated the same claims in docs/intent.md:74-75 to "Built ... run by the hearing engine (PR #57)". The README table was missed, so the two documents now describe the same thing differently.
  Fix: "Built (the draw, step 5; run by the hearing engine, step 8, PR #57)" and "Built (step 8: the lineup, PR #56; run by the hearing engine, PR #57)", or similar.
  Note: confirmed by the re-check of PR #59 (README.md:88-89 now say both modes are run by the hearing engine, PR #57, with the lineup at step 5 and PR #56 (#34), matching docs/intent.md:74-75 and git history (PR #56 single-model mode, PR #57 hearing engine). The code agrees: `hearing_demo.draw` (src/verdikt/hearing_demo.py:40-46) draws either lineup and the engine runs it.)
- [x] **B11. A shared global cache could cause problems when several hearings run at once.**
  Found: health check. Fixed in: PR #60.
  Fix: create the cache once when the app starts.
  Note: the module-level catalog in src/verdikt/lineup.py is gone. The app's lifespan (src/verdikt/main.py) creates one `ModelCatalog` and passes it to every lineup through the runner. `lineup_from_settings` raises `ValueError` when the catalog check is on and no catalog is passed. A lock and a fetch counter in `ModelCatalog.model_ids()` make callers asking together share one fetch, and also its failure (tests/test_catalog.py).
  Note: confirmed by the review of PR #60 (no `ModelCatalog` is left at module level in src/verdikt/lineup.py, and a test checks it; the lifespan in src/verdikt/main.py:22-37 makes one catalog per app and the runner passes it to every lineup. With the catalog check on and no catalog, `lineup_from_settings` raises `ValueError` in both modes before anything is fetched; with the check off none is needed. The lock and fetch counter in `ModelCatalog.model_ids()` give one fetch for callers asking together, success or failure, and a later call fetches again (tests/test_catalog.py). 665 tests pass, also with `MAX_RUNNING_HEARINGS=bogus` exported.)
- [x] **B46. An abandoned model stream keeps running, and the app has no startup or shutdown setup.**
  Found: pre-step-8 audit. Fixed in: PR #57 (engine streams) and PR #60 (lifespan).
  Problem: if the caller stops reading a stream, nothing closes the connection. Shared resources (the catalog cache, B11) have no place to be created and closed with the app.
  Fix: close abandoned streams; create and close shared resources in the app's startup and shutdown (lifespan), which also fixes B11.
  Note: engine streams closed in PR #57: the hearing engine reads every model stream inside `contextlib.aclosing`, and the streams of speakers cancelled when a hearing stops are closed. Lifespan half fixed in: PR #60. A FastAPI lifespan (src/verdikt/main.py) loads settings, creates one model client, one catalog and the runner. On shutdown the runner cancels running hearings, so their streams are closed, and ends every reader; then the client is closed. A reader leaving never stops a hearing: each hearing is its own task (src/verdikt/runner.py; tests/test_runner.py, tests/test_app.py).
  Note: confirmed by the review of PR #60, both halves. Engine streams (PR #57): every model stream is read inside `contextlib.aclosing` and cancelled speakers' streams are closed (src/verdikt/hearing.py:590-630). Lifespan (PR #60): src/verdikt/main.py reads settings, makes one client, one catalog and the runner at startup, with no network call even with a key set (tests/test_app.py, network blocked by conftest.py); at shutdown `runner.aclose()` cancels running hearings, marks them stopped, ends every reader, then the client is closed, in that order (tested). A reader leaving does not stop a hearing. `/` and `/healthz` answer 200 inside `with TestClient(app)`. One edge case found in this review is logged as B81.)
- [x] **B77. The judge isolation tests catch only a leaked ruling copied whole, not part of one.**
  Found: re-check of PR #57 (minor; the engine has no path for a leak today). Fixed in: PR #60.
  Problem: the scenarios say no judge's call contains "another judge's ruling text" (openspec/changes/hearing-engine/specs/hearing/spec.md:26, 30), but `test_judges_never_see_a_ruling` (tests/test_hearing.py:576) and `test_a_repaired_judge_sees_only_its_own_earlier_reply` (tests/test_hearing.py:597-598, the check on line 598) check only `ruling in text`, the whole raw reply as one substring. Shown with a scratch mutation that adds another judge's ruling without its verdict line (or any one section of it) to the repair call: the new test still passes. A full leaked ruling, or an extra verdict line that differs from the judge's own, is caught.
  Fix: also check that no section value of another judge's parsed ruling (for example its main principle and each reason, from `result.speaker(key).result.data`) appears in the judge's calls. The fake rulings share sentences from one small pool, so check section values, not single sentences.
  Note: fixed in PR #60, in a different way from the fix above. The fake client builds each section of a ruling from one or two sentences out of a pool of six, so two judges can share a whole section value by chance, and checking section values could give a false alarm. Instead, both tests give each judge a scripted ruling whose every sentence carries a word unique to that judge (`unique_ruling`, tests/test_hearing.py). They then check that no judge's calls contain any sentence of another judge's ruling. The whole-ruling and verdict-line checks stay. A scratch mutation in hearing.py that adds one section (the doubt) of another judge's ruling to a repair call makes the repaired-judge test fail; it was reverted.
  Note: confirmed by the review of PR #60. Both tests use `unique_ruling` rulings and keep the whole-ruling and verdict-line checks. A scratch pytest plugin (no repo file changed) that appends one sentence of another judge's ruling (its doubt) to every judge's first-call messages makes both `test_judges_never_see_a_ruling` and `test_a_repaired_judge_sees_only_its_own_earlier_reply` fail on the new sentence check; without it both pass.)
- [x] **B81. A hearing cancelled at shutdown before its task first runs keeps its slot and is never listed as ended.**
  Found: review of PR #60. Fixed in: PR #60.
  Problem: the slot is given back and the hearing is added to the ended list in the `finally` of `_run` (src/verdikt/runner.py:194-196). If `aclose()` cancels a task that has not yet run its first step (src/verdikt/runner.py:177, 251), asyncio never enters `_run`, so the `finally` never runs. Shown with a scratch script: `await runner.start(seed=1)` and then `await runner.aclose()` straight away leaves the hearing "stopped" (correct, from `aclose`), but `runner.running` stays 1 and `_ended` stays empty. The spec says a slot "SHALL be freed when the hearing ends for any reason" (openspec/changes/hearing-runner/specs/runner/spec.md, "Only a limited number of hearings run at once"). It only happens during shutdown, when no new start is allowed, so nothing visible breaks today; `running` reports a wrong number.
  Fix: give the slot back and remember the hearing in a `task.add_done_callback` set in `start` (it runs however the task ends, even before its first step), or do it in `aclose` for tasks that never started; add a test that starts and shuts down in the same step.
  Note: fixed in PR #60, awaiting re-check. `start` adds a done-callback to each hearing's task (`_task_done`, src/verdikt/runner.py). For a cancelled task, it ends the hearing as "stopped" with the final event if nothing has yet; then it calls `_release`. `_run`'s `finally` calls `_release` too, so a normal ending frees the slot at once. `_release` gives back the slot and lists the hearing as ended only the first time (a `released` flag), so there is never a double free. `test_a_hearing_cancelled_before_it_ever_runs_frees_its_slot` starts a hearing and shuts down in the same step: `running` is 0, the hearing is listed as ended once and marked "stopped", and a reader gets the final event. It failed before the fix (`running` stayed 1). `test_a_hearing_that_ends_normally_is_released_once` checks that a normal ending is released once.
  Note: confirmed by the re-check of PR #60. `start` sets a done-callback on each task (src/verdikt/runner.py:181); `_task_done` (runner.py:201-205) ends a cancelled hearing as "stopped" (a no-op if it has ended) and calls `_release`, which `_run`'s `finally` (runner.py:199) also calls; the `released` flag (runner.py:210-214) makes the release happen once. `test_a_hearing_cancelled_before_it_ever_runs_frees_its_slot` fails on the runner before the fix (1587ef4^, run in a scratch copy: `assert 1 == 0` on `running`) and passes now. A scratch script (no repo file changed) counted releases in every ending: finished, failed, crashed, stopped mid-run, cancelled before running (one and two at once), and a hearing that ignores its cancellation past the shutdown wait. Each was released exactly once, listed as ended once, with the right state, and `running` never went below 0. The stubborn hearing keeps its slot until its task really ends, then gives it back once, which is correct. A reader of the never-run hearing gets exactly the shutdown `HearingStopped` event. 667 tests pass, also with `MAX_RUNNING_HEARINGS=bogus`.
- [x] **B82. SECURITY.md does not list the new limit on hearings running at once.**
  Found: review of PR #60. Fixed in: PR #60.
  Problem: SECURITY.md:13 says it "lists only what exists today", and its Cost section (SECURITY.md:28-35) lists the protections that exist. This PR adds `MAX_RUNNING_HEARINGS` to the README's "Cost and safety limits" table as Built (README.md:205), but SECURITY.md was not updated, so the two lists of protections now differ.
  Fix: add one line to SECURITY.md's Cost section: at most `MAX_RUNNING_HEARINGS` hearings (default 3) run at once, and a start over the limit is refused at once (src/verdikt/runner.py).
  Note: fixed in PR #60, awaiting re-check. SECURITY.md's Cost section now lists the limit: at most `MAX_RUNNING_HEARINGS` hearings, 3 by default, a start over the limit refused at once with no queue (`src/verdikt/runner.py`), matching the README's "Cost and safety limits" row.
  Note: confirmed by the re-check of PR #60. SECURITY.md:33-34 lists the limit among the current protections in the Cost section (`MAX_RUNNING_HEARINGS`, 3 by default, refused at once with no queue, `src/verdikt/runner.py`), matching README.md:205 and the code (`Settings.max_running_hearings` default 3, `RunnerBusy` in `HearingRunner.start`, runner.py:158-163).
- [x] **B88. docs/architecture.md overstates what CI's junk settings prove.**
  Found: review of PR #65 (minor, docs only). Fixed in: PR #65.
  Problem: docs/architecture.md:281-283 says CI "sets junk values for those settings", meaning every model setting the conftest fixture clears, "so the suite fails if the fixture ever stops clearing them". tests/conftest.py:9-18 clears eight settings, but .github/workflows/ci.yml (Test step, `env:`) sets only five: OPENROUTER_API_KEY, JUDGE_MODELS, REPRESENTATIVE_MODELS, REQUIRE_DISTINCT_FAMILIES, CHECK_CATALOG. HEARING_MODE, SINGLE_MODELS and MAX_RUNNING_HEARINGS get no junk value, so CI would not notice the fixture missing them.
  Fix: say CI sets junk values for five of them (name them), or add junk values for the other three to ci.yml.
  Re-check (PR #65): confirmed. Fixed in PR #65 (7ee8aad). tests/conftest.py:9-18 clears eight settings, and the Test step of .github/workflows/ci.yml now sets a junk value for each of the same eight. The three new ones (`HEARING_MODE: junk-mode`, `SINGLE_MODELS: junk`, `MAX_RUNNING_HEARINGS: junk`) each make `Settings(_env_file=None)` fail (ValidationError, SettingsError, ValidationError); the other five are valid values that would point the tests at a key and other pools. docs/architecture.md:284-286 now says "all eight" and "three of them invalid", which matches. In a scratch copy of the repo (no repo file changed), removing one name at a time from the fixture, with CI's eight values exported and `test_terminal_settings_never_reach_the_tests` deselected, fails the suite for every one of the eight (2 to 119 failures), so the claim holds for each. 701 tests pass with the eight values exported.
- [x] **B89. The failure flowchart in docs/architecture.md leaves out a failed repair call.**
  Found: review of PR #65 (minor, docs only). Fixed in: PR #65.
  Problem: the diagram at docs/architecture.md:155-171, introduced as "One speaker's turn (`_turn` and `_try_model`)", has only the first call branch on a failure kind; the repair step (line 164-165) goes straight to "Readable now?". In src/verdikt/hearing/engine.py:300-331 the repair call is inside the same `try`, so a repair call that fails with `auth` or `credit` stops the hearing, and any other kind moves the speaker to a spare. A reader of the diagram would think a repair call cannot fail, or that its failure only means "not readable".
  Fix: route the repair call through the same check (for example "Call worked?" after R, or a note under the diagram that the repair call fails the same way as the first).
  Re-check (PR #65): confirmed. Fixed in PR #65 (12a6813). The diagram at docs/architecture.md:155-173 now sends the repair call through "Repair call worked?": `auth` or `credit` goes to "Stop the hearing", any other kind to the spare check, success to "Readable now?". This matches src/verdikt/hearing/engine.py:300-331, where both calls are inside one `try` and `stops_hearing` raises `_StopHearing`, otherwise the kind is returned and `_turn` tries a spare. The Mermaid uses only nodes that exist (STOP, SP) and no new syntax.
- [x] **B90. The roadmap row and how-it-works speak of "two new tests"; PR #65 adds seven.**
  Found: review of PR #65 (minor, docs only). Fixed in: PR #65.
  Problem: docs/roadmap.md:44 ("with two new tests that keep it that way") and docs/how-it-works.md:863 ("Two automatic tests keep this layout tidy") give a count of two, while tests/test_architecture.py has seven test functions, as docs/verification/docs-foundation.md and docs/status.md:35 say ("7 new"). There are two rules, checked by three tests on the real source and four on bad examples.
  Fix: say "two rules" (or "tests for two rules") instead of "two tests".
  Re-check (PR #65): confirmed. Fixed in PR #65 (a230f69). docs/roadmap.md:44 says "two rules that keep it that way, checked by seven new tests", docs/how-it-works.md:863 "Two rules, checked by seven automatic tests", docs/architecture.md:79 "The tests for these two rules" and docs/verification/docs-foundation.md:7 "seven new tests for the two import rules". tests/test_architecture.py has seven test functions. No doc still says "two tests" or "two new tests" about this PR (the hits left are in step-8-hearing-engine.md, about B74 and B81, and the quotes in this file).
- [x] **B86. Five decision records name single-file modules that the package refactor removed.**
  Found: survey of #39 (minor, docs only). Fixed in: PR #65.
  Problem: the refactor PRs (#63, #64) split llm.py, lineup.py, hearing.py and answers.py into packages, but the ADRs still name the old files: docs/adr/0003-openrouter-gateway-and-two-modes.md:8, 20 and 23 (`lineup.py`, `llm.py`), 0004-rulings-never-merged.md:19 (`answers.py`), 0005-fake-client-first.md:16 (`llm.py`), 0007-labeled-sections-not-json.md:19 (`answers.py`) and 0009-how-a-hearing-handles-failure.md:23 (`MAX_MODELS_PER_SPEAKER` in `hearing.py`). docs/architecture.md links ADR 0009, so a reader would look for a file that is gone.
  Fix: change only the file paths (to `llm/`, `lineup/`, `answers/count.py`, `answers/`, `hearing/engine.py`) and add one line at the end of each record: "Note: file paths updated after the package refactor (PRs #63, #64); the decision is unchanged."
  Note: fixed in PR #65, awaiting review. 0003 now names `lineup/` (twice) and `llm/`, 0004 `answers/count.py`, 0005 `llm/`, 0007 `answers/` and 0009 `hearing/engine.py`; each record ends with the note line. No decision text changed.
  Note: Confirmed by the review of PR #65 (ADR edits clean, no ADR names an old single-file module) and by the re-check.
- [x] **B92. The event-to-page contract leaves the speaker who hit a refused key or used-up credit stuck in "Retrying".**
  Found: review of PR #69 (medium, design contract for #68). Fixed in: PR #69.
  Problem: for an `auth` or `credit` failure the engine emits `attempt_failed` (outcome `call_failed`) for that speaker (src/verdikt/hearing/engine.py:380-396), then `_run_speaker` sets the status to `not_given` and re-raises without any `argument_done` or `ruling_done` (engine.py:252-255), and the hearing ends with `hearing_failed`. docs/design/hearing-page.md:96 maps that `attempt_failed` to "Retrying", and :103 (and docs/design/hearing-page.html:286) only turns speakers marked `cancelled` or `not_run` into "Stopped". Nothing in the contract moves the speaker named in `failure.speaker_key` (status `not_given`) out of "Retrying", so a page built to this contract shows it retrying forever. The speaker-states table (:72-75) has no source for this case either.
  Fix: in the `hearing_failed` row (md and html) and the states table, say that the speaker in `failure.speaker_key` (its `result` status `not_given`) shows "Failed".
  Re-check (PR #69): confirmed. Fixed in PR #69 (42c02d5). The `hearing_failed` row in docs/design/hearing-page.md:108 and docs/design/hearing-page.html:286 and the "failed" row of the states table (hearing-page.md:73) now say the speaker in `failure.speaker_key` (status `not_given`) shows "Failed", and that no card is left "Speaking" or "Retrying". Checked against src/verdikt/hearing/engine.py: `AttemptStarted` is emitted before the first await of each attempt, a cancel inside an attempt always emits `AttemptFailed(cancelled)` (engine.py:398-402), `_run_speaker` emits `argument_done`/`ruling_done` with no await after `_turn`, and a task cancelled before it starts stays `not_run`; so after `hearing_failed` every speaker is Done, Failed, Not given or Stopped, and `hearing_stopped` stops every other card.
- [x] **B93. The design doc says a cancelled speaker gets "stopped" only from the end, but the engine sends `attempt_failed` with outcome `cancelled` first.**
  Found: review of PR #69 (minor, docs only). Fixed in: PR #69.
  Problem: docs/design/hearing-page.md:77-80 says a speaker "cancelled mid-turn" gets its "stopped" state "only from the final result ... or from `hearing_stopped`", and docs/design/hearing-page.html:286 says cancelled speakers "get no event of their own". But the engine emits `AttemptFailed(outcome=cancelled)` for a speaker cancelled mid-attempt (src/verdikt/hearing/engine.py:398-402), and the same doc's own table maps that event to "Stopped" (hearing-page.md:75, :96; html:279). Only a speaker that never started (`not_run`) depends on the end alone.
  Fix: limit the "only from the end" sentence and the html row to speakers that never started, and note that one cancelled mid-turn already got `attempt_failed` with `cancelled`.
  Re-check (PR #69): confirmed. Fixed in PR #69 (42c02d5). docs/design/hearing-page.md:75-80 and docs/design/hearing-page.html:286 now say a speaker cancelled mid-turn gets `attempt_failed` with outcome `cancelled`, and only a speaker that never started depends on the end (`not_run` or `hearing_stopped`). No "only from the final result" or "no event of their own" wording is left for cancelled speakers.
- [x] **B94. The "Ruling not given" sample says four calls were made but its usage line counts two.**
  Found: review of PR #69 (minor, mockup sample). Fixed in: PR #69.
  Problem: docs/design/hearing-page.html:317 gives Judge C the note "No readable ruling from model-g or the spare model-h, each after one repair", which is four attempts (two models, each a first try and a repair: MAX_MODELS_PER_SPEAKER = 2, src/verdikt/hearing/engine.py:79 and :293-310), but sets `calls:2`, so the card's usage line says "2 calls" and the hearing total counts two calls. The mockup is the reference for #68, so its sample numbers should agree with the engine.
  Fix: set `calls:4` there, or change the note so two calls are right (for example both calls failed outright, with no repair).
  Re-check (PR #69): confirmed. Fixed in PR #69 (d850a5b). Judge C's "Ruling not given" sample sets `calls:4` (two models, each a first try and a repair), and the rendered card reads "4 calls". The same commit makes Grey Worm's "Hearing failed" note match its `calls:2` (both calls failed outright, which is how `_turn` gives up after two models, engine.py:272-298). The seven sample texts still parse with `parse()` against `FORMATS`.
- [x] **B95. Jon's sample argument states a prediction as certain, against the case pack.**
  Found: review of PR #69 (minor, mockup sample). Fixed in: PR #69.
  Problem: docs/design/hearing-page.html:214, Jon's "Strongest point against you", ends "waiting meant the next city". That is a guess about what Daenerys would do, stated as fact and not labeled. The pack forbids it in two places: Jon's profile "Must not: ... Do not claim to know for sure what Daenerys would have done" (docs/case-pack.md:129), and evidence rule 2, "If you make a prediction, say so" (docs/case-pack.md:99). The other samples label their guesses.
  Fix: label it as a guess and give the facts behind it, for example "my guess, from her speech, was that waiting meant the next city".
  Re-check (PR #69): confirmed. Fixed in PR #69 (d850a5b). docs/design/hearing-page.html:214 now reads "My guess, from her speech, was that waiting meant the next city.", labeled as a guess (case-pack.md:99, :129); no other copy of the old sentence is left. The section is within its 100-word guide and Jon's sample still parses.
- [x] **B83. The runner change's design still says only `_run`'s `finally` frees a slot, and that a cancelled task always ends itself.**
  Found: re-check of PR #60 (minor, docs only). Fixed in: PR #60.
  Problem: the B81 fix moved the release into `_release`, called from both `_run`'s `finally` and a task done-callback (src/verdikt/runner.py:181, 199, 201-214). openspec/changes/hearing-runner/design.md:95 (D5) still gives the task body's `finally: running -= 1; ... remember as ended` as the only release, and D7 (design.md:111) says "A task that ends by cancellation has already called `end` itself (D5)", which is false for exactly the B81 case: a task cancelled before its first step never enters `_run`, and it is `_task_done` that ends it. The design is archived as the record of how the runner works, so it would describe the pre-fix code.
  Fix: in D5 add the done-callback (`_task_done`: end as stopped if cancelled, then release) and show both callers going through a once-only `_release`; in D7 say a task cancelled before it ran is ended by its done-callback (B81).
  Note: fixed in PR #60, awaiting re-check. design.md D5 now shows the done-callback added in `start`, `_run`'s `finally` and `_task_done` both calling `_release`, and the `released` flag that makes the release happen once. Its text says `_run`'s `finally` frees the slot on a normal ending, and `_task_done` frees it when the task is cancelled, including before it ever runs. D7 says a task cancelled while running ends itself in `_run`, and one cancelled before it ran is ended by its done-callback.
  Re-check (PR #60): confirmed. design.md D5 matches src/verdikt/runner.py: `start` adds the done-callback (runner.py:181), `_run`'s `finally` and `_task_done` both call `_release` (runner.py:199, 201-205), and the `released` flag makes it happen once (runner.py:207-214); a task cancelled before it runs is ended and released by `_task_done`. D7 matches `_stop`'s once-only guard. Commit 73feaa0 changed only design.md, SECURITY.md ("defense") and this file; no code or test changed since 1587ef4. openspec validate --all --strict: 8 passed; pytest: 667 passed.
- [x] **B84. The Refactor 2 verification file says the blame count covers nine files; it covers ten.**
  Found: review of PR #64 (minor, docs only). Fix at: PR #64.
  Problem: docs/verification/refactor-2-packages.md:66 says `git blame -C -C` credits "909 of the 983 lines in the nine non-`__init__` files of prompts and answers". prompts has six such files (turns, shared, advocate, arguments, judge, repair) and answers four (text, results, parser, count): ten. The 909 and 983 are the sums over all ten (re-run: 61/62, 73/77, 89/101, 70/80, 77/91, 27/33, 36/40, 168/176, 277/284, 31/39), so the numbers are right and only the file count is wrong.
  Fix: say "ten" instead of "nine".
  Note: fixed in PR #64, awaiting re-check. docs/verification/refactor-2-packages.md now says "the ten non-`__init__` files of prompts and answers"; the 909 and 983 are unchanged.
  Re-check (PR #64): confirmed. docs/verification/refactor-2-packages.md:66 says "ten non-`__init__` files"; there are six in prompts and four in answers, and their line counts sum to 983 as stated. Commit 936532e changed only that line and this file; pytest: 694 passed.
- [x] **B85. The open bug B71 points at src/verdikt/prompts.py, which this PR removes.**
  Found: review of PR #64 (minor, docs only). Fix at: PR #64, or the PR that fixes B71.
  Problem: B71 (docs/bug-report.md, Open) says the British spellings are in "src/verdikt/prompts.py". After the split that file no longer exists: "recognisably" is in src/verdikt/prompts/advocate.py:77, "favours" in src/verdikt/prompts/judge.py:55, and `_neutralise` in src/verdikt/prompts/arguments.py:78. B71 is still open, so whoever fixes it is sent to a file that is gone. (Fixed entries are history and rightly stay as written; this one is a live pointer.)
  Fix: in B71's Problem, name the three new files instead of src/verdikt/prompts.py.
  Note: fixed in PR #64, awaiting re-check. B71's Problem now names src/verdikt/prompts/advocate.py ("recognisably"), src/verdikt/prompts/judge.py ("favours") and src/verdikt/prompts/arguments.py (`_neutralise`). B71 stays open.
  Re-check (PR #64): confirmed. B71 (still open) names src/verdikt/prompts/advocate.py, judge.py and arguments.py; "recognisably" is at advocate.py:77, "favours" at judge.py:55 and `_neutralise` at arguments.py:72 and 78. Commits ce853d5 and 936532e changed only docs/bug-report.md and docs/verification/refactor-2-packages.md; no code or test changed. pytest: 694 passed.
- [x] **B12. Measured response time includes waiting between retries.**
  Found: health check. Fix at: #67.
  Fix: measure only the successful attempt and record how many attempts it took.
  Note: fixed in this PR (#67, OpenSpec change hearing-stream), awaiting review. `OpenRouterClient` measures each attempt from its own start (src/verdikt/llm/openrouter.py, `_AttemptState`), so `Usage.latency_s` leaves out the waits between retries, and `Usage.client_attempts` (default 1) says which attempt answered. `UsageRecord` carries `client_attempts` too (default 1, so older data reads back). The engine's `AttemptRecord.latency_s` still measures the whole call. The client takes an injected `clock`; tests in tests/test_llm_openrouter.py drive it with a fake clock moved by a fake sleep (a 503 with `Retry-After: 5`, then a good reply: `client_attempts` 2, latency under 5 s; and a failure after a retry). tests/test_llm_fake.py and tests/test_hearing.py check `client_attempts` 1 and the default.
  Re-check (PR #70): confirmed by the review of PR #70. Fixed: PR #70.
- [x] **B87. A SINGLE_MODELS setting with one model is accepted at startup, but a hearing needs two.**
  Found: survey of #39 (minor). Fix at: step 10 (#28).
  Problem: src/verdikt/config.py:44-46 declares `single_models` with `min_length=1`, while src/verdikt/lineup/types.py:15 sets `MIN_SINGLE_MODELS = 2` and src/verdikt/lineup/draw.py:36 refuses fewer, as CLAUDE.md and the lineup spec ("The single-model list needs at least two models") require. So a bad setting starts the app without complaint and is only caught when a single-model hearing is started.
  Fix: make the setting itself require at least `MIN_SINGLE_MODELS` entries (or check it in the app's lifespan), so the app refuses a bad value at startup, with a test.
  Review (PR #65): description confirmed against src/verdikt/config.py:44-46, src/verdikt/lineup/types.py:12-15 (`MIN_SINGLE_MODELS = 1 + MIN_SPARES` = 2) and src/verdikt/lineup/draw.py:35-36. Addition for the fix: draw_single_lineup drops repeated ids before counting (draw.py:35), so a check on the setting must count distinct ids; `["a", "a"]` would pass a plain `min_length=2`.
  Note: fixed in this PR (#67, OpenSpec change hearing-stream), awaiting review. src/verdikt/config.py now defines `MIN_SINGLE_MODELS = 2` and a validator on `single_models` that counts different ids, so `["a"]` and `["a", "a"]` fail when settings load and the app does not start. lineup imports the constant from config (config may not import lineup). Tests: `test_one_different_single_model_is_refused_by_settings`, `test_the_single_model_minimum_is_one_model_plus_the_spares` (tests/test_lineup.py) and `test_the_app_does_not_start_with_one_single_model` (tests/test_app.py). `test_the_single_list_is_not_needed_in_multi_mode` now uses two ids in neither pool. The lineup's own check stays, for a list the catalog check shortens.
  Re-check (PR #70): confirmed by the review of PR #70. Fixed: PR #70.
- [x] **B91. Three ticked bugs, B83 to B85, are still listed under "Open".**
  Found: re-check of PR #65 (minor, docs only; from PR #60 and PR #64). Fix at: PR #65 (#39), or the next PR that touches this file.
  Problem: the key at the top of this file says [x] means fixed and confirmed, and confirmed bugs are kept under "Fixed" (B63 was this same problem). B83 (PR #60), B84 and B85 (PR #64) are ticked and confirmed by re-checks, but sit under "## Open" between B71 and B86, so a reader counting open bugs counts three that are closed.
  Fix: move the three entries, unchanged, to the end of "## Fixed".
  Note: fixed in this PR (#67, OpenSpec change hearing-stream), awaiting review. B83, B84 and B85 are moved, unchanged, to the end of "## Fixed"; "## Open" lists none of them.
  Re-check (PR #70): confirmed by the review of PR #70. Fixed: PR #70.
- [x] **B96. A Last-Event-ID of more than 4300 digits gives 500 and a traceback, not 400.**
  Found: review of PR #70 (medium). Fix at: PR #70.
  Problem: src/verdikt/main.py:168-170 accepts any run of digits (`_WHOLE_NUMBER = re.compile(r"[0-9]+")`, main.py:71) and then calls `int(last_event_id)`. Python 3.12 refuses to turn a string of more than 4300 digits into an int (`ValueError`, the int max-digits limit), and nothing catches it. A visitor's header, even `"0" * 5000`, then gives 500 Internal Server Error and an "Exception in ASGI application" traceback in the log. The same happens for an unknown id, so the 500 comes before the 404. Reproduced with TestClient: 4300 nines gives 204 on an ended hearing, 4301 nines and 5000 zeros give 500, and an unknown id with 4301 nines gives 500. The stream spec says the header is checked first and that only 400, 404 or 204 come before the stream.
  Fix: bound the header before `int()`, for example `[0-9]{1,18}` (anything longer gets 400), or catch `ValueError` around `int()` and answer 400. Add `"9" * 5000` to the bad values in `test_a_bad_last_event_id_opens_no_reader`.
  Note: fixed in this PR (#70), awaiting re-check. src/verdikt/main.py now checks the header with `[0-9]{1,18}` (`_WHOLE_NUMBER`), so a longer value gets 400 before `int()` runs and before the hearing is looked up. tests/test_stream.py: `1` * 19 and `9` * 5000 join the bad values of `test_a_bad_last_event_id_opens_no_reader` (no reader opened); `test_a_too_long_last_event_id_is_400_before_404` gives 400 for an unknown id; `test_an_18_digit_last_event_id_is_accepted` gives 204 on an ended hearing. The three new failing cases fail on the old regex. The stream spec (a new scenario), design D3, docs/how-it-works.md and docs/architecture.md say "at most 18 digits".
  Re-check (PR #70): confirmed. Fixed: PR #70 (b4b64bf). src/verdikt/main.py:73 is `[0-9]{1,18}` with `fullmatch` (main.py:170), checked before `int()` and before `runner.follow`. With TestClient, 19 digits, 5000 nines, 4301 zeros, an empty value, `+1`, `-0`, `0x1`, `1_0`, inner and trailing spaces, a tab and a trailing newline give 400; under real uvicorn (raw socket), 19 and 5000 digits, an empty value, trailing spaces, `\xb2`, Arabic-Indic and full-width digits give 400; each for both a known and an unknown id; 18 nines gives 204 on an ended hearing and 404 on an unknown one; no traceback in the log. Leading spaces are stripped by the server, so ` 7` reads as 7 (a valid number, not a bypass). With the old `[0-9]+` restored, three tests fail (19 digits, 5000 digits, 400 before 404); reverted.
- [x] **B97. docs/architecture.md links to the change's spec, which the archive commit moves, and says the hearing page already shows the usage.**
  Found: review of PR #70 (minor, docs only). Fix at: PR #70.
  Problem: docs/architecture.md:218 links to `../openspec/changes/hearing-stream/specs/stream/spec.md`. This PR's last commit archives the change, which moves that folder under `openspec/changes/archive/` and creates `openspec/specs/stream/spec.md`, so the link breaks at merge. The other spec links in the file point at `openspec/specs/` (for example the runner spec in section 4). Separately, docs/architecture.md:260 says "The hearing page shows the usage's." The page is #68 and not built yet (section 7 says so).
  Fix: link to `../openspec/specs/stream/spec.md`. Change line 260 to say the page will show the usage's latency (#68).
  Note: fixed in this PR (#70), awaiting re-check. docs/architecture.md section 4 links to `../openspec/specs/stream/spec.md`, the path after the archive; section 5 says the hearing page, planned for #68, will show the usage's latency.
  Re-check (PR #70): confirmed. Fixed: PR #70 (b4b64bf). docs/architecture.md:218 links to `../openspec/specs/stream/spec.md`; :260 says the page, planned for #68, will show the usage's latency. No other doc links to `openspec/changes/hearing-stream`.
- [x] **B98. The README says a hearing cannot be run on the live site; after this PR one can.**
  Found: review of PR #70 (minor, docs only). Fix at: PR #70.
  Problem: README.md:11-12 says "You cannot run a hearing there yet: the hearing page is planned for step 10." After merge the live site is in demo mode (no key on Render, per docs/verification/step-10-hearing-page.md), so `POST /hearings` starts a hearing and `GET /hearings/<id>/events` streams it. The hearing page is still to come, but the sentence is no longer true.
  Fix: say there is no hearing page yet, and that a hearing can already be started and followed from the command line (`curl`), with a link to "Starting and following a hearing from the web" in docs/how-it-works.md.
  Note: fixed in this PR (#70), awaiting re-check. README.md's "In progress" note says the live site has no hearing page yet (#68), but a hearing can be started and followed over the API in demo mode, for example with `curl`, and links to "Starting and following a hearing from the web" in docs/how-it-works.md.
  Re-check (PR #70): confirmed. Fixed: PR #70 (b4b64bf). README.md:11-14 is accurate after merge (no key on Render, so demo mode and `POST /hearings` is allowed), and its anchor matches the heading at docs/how-it-works.md:857.
- [x] **B99. No test covers /docs.**
  Found: review of PR #70 (minor, tests). Fix at: PR #70.
  Problem: `test_the_api_description_still_builds` (tests/test_stream.py:663) checks only `/openapi.json`. Its comment and the design say the custom response class once broke "/openapi.json (and so /docs)", and the review checklist for this PR asks for a test of both. `/docs` answers 200 today (checked by hand), but if the route were turned off or moved, no test would fail.
  Fix: in the same test, also `GET /docs` and check for 200 and an HTML content type.
  Note: fixed in this PR (#70), awaiting re-check. `test_the_api_docs_page_answers` (tests/test_stream.py) gets `/docs` and checks 200 and an HTML content type, next to the `/openapi.json` test.
  Re-check (PR #70): confirmed. Fixed: PR #70 (b4b64bf). `test_the_api_docs_page_answers` (tests/test_stream.py:700) checks 200 and `text/html`.
- [x] **B100. The change's proposal still gives 400 only for a value that is not a whole number, without the 18-digit cap.**
  Found: re-check of PR #70 (minor, docs only). Fix at: PR #70, before the archive commit.
  Problem: openspec/changes/hearing-stream/proposal.md:12 says "`400` for a `Last-Event-ID` that is not a whole number of 0 or more". The B96 fix (b4b64bf) added "in at most 18 digits" to the stream spec delta, design D3, docs/how-it-works.md, docs/architecture.md, the error message and the PR description, but not to the proposal. The archive keeps the proposal as the record of what the change delivers, so it would disagree with the spec next to it.
  Fix: say "not a whole number of 0 or more in at most 18 digits" in proposal.md:12.
  Note: fixed in this PR (#70), awaiting re-check. openspec/changes/hearing-stream/proposal.md:12 now says "`400` for a `Last-Event-ID` that is not a whole number of 0 or more in at most 18 digits, checked before the id is looked up", as the stream spec and design D3 do.
  Re-check (PR #70): confirmed. Fixed: PR #70 (14a4615). proposal.md:12 now says "`400` for a `Last-Event-ID` that is not a whole number of 0 or more in at most 18 digits, checked before the id is looked up", as the stream spec delta (spec.md:78) and design D3 (design.md:63) do. Commits 74e5960, 14a4615 and 896ffdb change only docs/bug-report.md, proposal.md and docs/verification/step-10-hearing-page.md; `git diff b4b64bf HEAD -- src tests` is empty. pytest: 754 passed; ruff check, ruff format --check and openspec validate hearing-stream --strict pass.
- [x] **B102. The roadmap's step 10 row does not link PR #74, and B101 names issue #71 as the PR.**
  Found: review of PR #74. Fix at: PR #74 (before merge).
  Problem: docs/roadmap.md:45 lists the demo pace as "demo pace (#71, in progress, OpenSpec change `demo-pace`)". Every other in-progress or done entry in that column leads with its PR as a link and then the issue, e.g. "[#70](https://github.com/SZ-io/Verdikt/pull/70) (routes and live stream, #67, done)", and step 8's row while in progress read "[#60](...) (hearing runner, #53, in progress)". After merge the row will not lead to PR #74 at all. Likewise B101 (docs/bug-report.md:462) says "Found: build of the demo-pace PR (#71)": #71 is the issue; the PR is #74, and other entries say "build of PR #57".
  Fix: change the roadmap entry to "[#74](https://github.com/SZ-io/Verdikt/pull/74) (demo pace, #71, in progress)" (done at merge), and B101's Found line to "build of PR #74 (#71)".
  Re-check (PR #74): confirmed. Fixed: PR #74 (8b359a3). docs/roadmap.md:45 now reads "[#74](https://github.com/SZ-io/Verdikt/pull/74) (demo pace, #71, in progress)", the same link format as #69 and #70 in that row. The words "OpenSpec change `demo-pace`" were dropped; no other row names its OpenSpec change (step 8's #57 and #60 rows don't, though both had one), so the row now matches the rest, and the change stays in openspec/changes/demo-pace. B101's Found line (docs/bug-report.md:462) reads "build of PR #74 (#71)", and nothing else in B101 changed. The diff 902b5b0..8b359a3 touches only these lines and the B102 entry.
- [x] **B103. The README and the verification index still show step 10 as of the mockup or the demo pace in progress.**
  Found: build of PR #75 (#72). Fix at: PR #75.
  Problem: README.md's "What's built and what's next" row for step 10 says "demo pace in progress", though PR #74 merged on 6 Dec. docs/verification/README.md's step 10 row lists only PR #69 (the mockup), though PRs #70 and #74 also belong to step 10.
  Fix: the README row says the demo pace is done; the verification index row lists #69, #70, #74 and #75.
  Re-check (PR #75): confirmed. Fixed: PR #75. README.md's step 10 row reads "design mockup, routes and live stream, demo pace done; page foundations in progress", and docs/verification/README.md's step 10 row lists #69, #70, #74 and #75, each linked, with "merges: see each PR".
- [x] **B104. The length check lets negative lengths through.**
  Found: review of PR #75. Fix at: PR #75.
  Problem: `LENGTH` in tests/test_page_style.py:125 has `-` in its lookbehind (`(?<![\w.#-])`, there so `--space-1` is not read as a length), so `margin: -12px`, `-0.5rem` or `-1px` in page.css pass `literal_lengths()` (checked on a sample: `[]`). The rule in the docstring (line 7), docs/architecture.md and the verification file says no literal px/rem/em/vh/vw lengths outside tokens.css; negative ones escape it. `11px`, `21px`, `.5rem` and `calc(100% - 12px)` are caught.
  Fix: allow a `-` before the number when it is not part of a name (for example a lookbehind that refuses `[\w.#]` and `--`, or match an optional sign after a non-name character), and add `-12px` and `-0.5rem` to the bad sample in `test_length_check_catches_bad_samples`.
  Re-check (PR #75): confirmed. Fixed: PR #75 (652d06f). tests/test_page_style.py:129 takes an optional `-` in `LENGTH`, and `literal_lengths` removes custom property names first (:136), so `-12px`, `-0.5rem`, `-1px`, `-.5em`, `translate(-4px,-2px)` and `--g:-12px` (the value) are caught, while `--x-1px`, `calc(-1 * var(--space-2))` and a class name like `.mt-12px` are not. Only a positive `1px` passes. `test_length_check_catches_negative_lengths` fails with the old regex and without the name removal (tried in a scratch worktree); the old samples still pass.
- [x] **B105. A `<style>` or `<script>` block in a template escapes the length, named-color and `.style` checks.**
  Found: review of PR #75. Fix at: PR #75.
  Problem: templates are checked only by `inline_styles_in_html` (`style=` attributes), `colors_in_html` (hex, color functions, named colors in `fill=`/`stroke=`-type attributes) and `font_families_in_html` (tests/test_page_style.py:96-137). A template with `<style>p { color: red; padding: 12px }</style><script>el.style.color = x</script>` passes all three (checked: `[] [] []`), so CSS in a template bypasses the "look stays in tokens.css" rule and JS in a template bypasses the `.style` rule.
  Fix: refuse `<style` elements in templates (with a bad sample), and run `inline_styles_in_js` over `<script>` contents in templates, or refuse inline `<script>` bodies so all JS lives in static/.
  Re-check (PR #75): confirmed for `<style>` and `<script>` elements. Fixed: PR #75 (91dd679). `style_and_script_blocks_in_html` (tests/test_page_style.py:155) refuses any `<style`, and a `<script>` unless it has `type="application/json"` or a `src` with an empty body; it also runs the `.style` check over a refused script's body. The bad samples fail and the JSON and `src` samples pass; with the check stubbed out, `test_template_block_check_catches_bad_samples` fails. docs/architecture.md section 8 states the rule. Inline event-handler attributes are a separate gap, logged as B109.
- [x] **B106. Step 10's verification for PR #75 says no bugs were found during the build, and one live-check number measures the wrong end.**
  Found: review of PR #75. Fix at: PR #75.
  Problem: docs/verification/step-10-hearing-page.md, "Page foundations" ends "Bugs: none found during the build", but B103 is logged as "Found: build of PR #75 (#72)". In the PR #74 live-check table, "First to last 12.95 s" is the first event to the stream's close (the last stamped line in ~/verdikt-scratch/pr74-live-check/events_stamped.txt); the last event (`hearing_finished`) arrived at +12.92 s, the same as "Last ruling". Every other number (475 events, ids 0-474, largest gap 0.183 s, arguments done +5.80 to +6.40 s, events per second) matches the files.
  Fix: say B103 was found and fixed during the build; give 12.92 s, or label 12.95 s as "to the end of the stream".
  Re-check (PR #75): confirmed. Fixed: PR #75 (abc935f). Recomputed from ~/verdikt-scratch/pr74-live-check/events_stamped.txt: 475 events (ids 0-474), event 474's `id:` line at +12.922 s, its `data:` line at +12.95 s, largest gap 0.183 s, `argument_done` at +5.80, +6.11, +6.30 and +6.40 s, the last `ruling_done` at +12.92 s, events per second 61, 44, 40, 40, 40, 37, 38, 30, 30, 30, 30, 30, 25. The table says 12.92 s and the note under it explains 12.95 s correctly. "Bugs" now says B103 was found during the build and fixed in this PR.
- [x] **B107. The "after" phone screenshot is cut off, and the doc does not record enough to reproduce the phone shots.**
  Found: review of PR #75. Fix at: PR #75.
  Problem: docs/verification/screenshots/home-after-phone.png is 375 x 2000 and ends mid-sentence in the Question panel; the end of the question and the "Hearings are not available yet." line are not in it (the "before" phone shots, 2300 px tall, show the whole page). So the PR shows no phone evidence for the bottom of the new page. The method in the verification file (iframe wrapper, then "crop to exactly 375 px") gives neither the window size nor the crop command, so #68 cannot reuse it as written, and the window height is what cut this shot.
  Fix: retake the phone shot tall enough for the whole page, and write down the wrapper HTML (or its one-line shape), the Chrome window size and flags, and the crop command.
  Re-check (PR #75): confirmed. Fixed: PR #75 (37b3e53, abc935f). home-after-phone.png is 375 x 2200 and shows the whole page down to "Hearings are not available yet.", with background below it. Running the written commands as given (app on 127.0.0.1:8765, demo mode, scheme 0, H=2200, 501 px window, 63 px padding, `sips -c $H 375`) gave a phone PNG byte-identical to the committed one, and the desktop command gave 1280 x 1680.
- [x] **B108. Any file without a known suffix in templates/ or static/, such as macOS's `.DS_Store`, fails the page name test locally.**
  Found: review of PR #75. Fix at: PR #75.
  Problem: `test_every_page_file_is_known_text_or_a_known_binary_type` (tests/test_prompts.py:643) lists every file under templates/ and static/; `.DS_Store` has suffix `""`, so opening src/verdikt/static in Finder makes `uv run pytest` fail on a Mac. CI never sees it (`.DS_Store` is in .gitignore), so it shows up only on the developer's machine.
  Fix: skip files ignored by git (or at least `.DS_Store`) when listing page files, with a comment saying why.
  Re-check (PR #75): confirmed. Fixed: PR #75 (31bb8fc). `OS_JUNK_FILES` (tests/test_prompts.py:622) skips only `.DS_Store` and `Thumbs.db` by name; `test_os_junk_files_are_skipped_but_unknown_types_still_fail` checks that `.hidden` and `notes.md` still fail, and it fails with the skip removed.

## Open

- [ ] **B13. Nothing forces "one model per company" once real models are used.**
  Found: health check. Fix at: step 13.
  Fix: warn at startup if real model ids are set but the rule is off.
- [ ] **B23. The cost field accepts text, true and negative numbers.**
  Found: review of PR #16. Fix at: step 11.
  Fix: accept only a real number of zero or more as the cost.
- [ ] **B47. The caps on hidden reasoning ("thinking") tokens are not checked with real providers.**
  Found: pre-step-8 audit. Fix at: step 13.
  Problem: every call sends a reasoning cap, but only the fake client and a mocked network have seen it. A provider may ignore it or reject it.
  Fix: check the cap and the reported usage on each real model before the first real hearing.
- [ ] **B50. A ParseResult can hold contradictory states.**
  Found: pre-step-8 audit. Fix at: before step 9.
  Problem: nothing stops a result that has errors and also an answer, or no errors and no answer. Stored hearings (step 9) would load such a result without complaint.
  Fix: validate that a result with errors has no answer and one without errors has an answer.
- [ ] **B109. Code in an inline event-handler attribute in a template escapes the template script and `.style` checks.**
  Found: re-check of PR #75 (minor, tests). Fix at: #68 (the hearing page, the first PR with JS).
  Problem: docs/architecture.md section 8 says no JS is written inside a template, "so every style and every line of code lives in `static/` and gets its checks". `style_and_script_blocks_in_html` (tests/test_page_style.py:155) looks only at `<script>` elements, and `inline_styles_in_html` only at ` style=`. A template with `<button onclick="this.style.color='red'">` or `<a href="javascript:go()">` passes both (checked: `[] []`). No template has one today.
  Fix: refuse `on*=` attributes and `javascript:` URLs in templates, with bad samples in `test_template_block_check_catches_bad_samples`.
  Fixed in PR #77 (#68), awaiting review. `inline_code_in_html` (tests/test_page_style.py) finds an `on<letters>=` attribute inside a tag and a `javascript:` URL in `href`, `src`, `action`, `formaction` or `xlink:href`, in any case and with spaces around `=`. `test_no_inline_styles_in_templates` runs it on every template, subfolders included (`test_every_check_reads_files_in_subfolders`). The bad samples sit in their own test, `test_the_inline_code_check_catches_bad_samples` (`onclick="go()"`, `ONLOAD = 'x'`, `href="javascript:go()"`, `href=" JavaScript:go()"`; `data-on`, `class="online"` and `/hearings/1` pass), not in `test_template_block_check_catches_bad_samples` as first suggested: it is a separate check. `test_a_removed_inline_code_check_fails_the_test` fails if the check finds nothing. The re-check reviewer moves it to "Fixed".
- [ ] **B110. A part the page's script hides could still show: `display: grid` beat the `hidden` attribute.**
  Found: build of PR #77 (#68). Fix at: PR #77 (#68).
  Problem: `.discarded` and `.sections` set `display: grid`, and an author `display` rule overrides the browser's own `[hidden] { display: none }`, so a judge's empty sections list and an empty discarded-attempts box would take space and show their borders while hidden.
  Fix: one `[hidden] { display: none !important; }` rule in static/page.css.
  Fixed in PR #77 (#68), awaiting review.
- [ ] **B111. Cards moved while other speakers were still writing.**
  Found: build of PR #77 (#68), the browser checks (task 9.4). Fix at: PR #77 (#68).
  Problem: the plan held that fixed-height text boxes keep the layout still. Reading every card's position four times a second through a paced hearing in Chrome showed otherwise: when an advocate finished, its usage line and "Show all" appeared (+69 px), and a state label wider than "Waiting" rewrapped the role line beside it, so the cards below it and the whole judges row moved while others were writing. On a phone, where the judges are stacked, a judge's verdict pushed the next judge down.
  Fix: those parts keep their space while hidden (`.keep-space`: `visibility: hidden`, one line's height); a judge's verdict and its note are reserved while the verdict can still arrive (`reserveVerdict` in view.js, tested in Node); the state label has a fixed width (`--pill-width`), and on a phone it sits under the name. Rechecked: 0 cards moved or resized at 1280 px and at 375 px.
  Fixed in PR #77 (#68), awaiting review.
- [ ] **B112. A finished ruling showed its verdict twice.**
  Found: build of PR #77 (#68), the screenshots (task 9.2). Fix at: PR #77 (#68).
  Problem: the large verdict line stayed above the five sections, whose first one is the verdict again.
  Fix: the verdict line shows from `ruling_done` until the full ruling arrives; then the ruling's own Verdict section carries it, in the verdict's style.
  Fixed in PR #77 (#68), awaiting review.
- [ ] **B113. Stale words after a speaker or the hearing ended.**
  Found: build of PR #77 (#68), the screenshots (task 9.2). Fix at: PR #77 (#68).
  Problem: a ruling not given kept the note "Asking the same model again"; after a stopped or failed hearing, a judge's verdict still promised "The full ruling appears when the hearing ends"; after a lost connection, the caret kept blinking as if text were still arriving.
  Fix: the note is cleared when a ruling is not given; the promise shows only while the hearing runs; the caret stops when the connection is lost (the label keeps the last state known). Each has a Node test.
  Fixed in PR #77 (#68), awaiting review.
- [ ] **B114. No test checks that a card still Waiting turns Stopped when the hearing ends.**
  Found: review of PR #77 (minor, tests). Fix at: PR #77 (#68).
  Problem: the spec scenario "The hearing is stopped" says every card that was not Done, Failed or Not given shows Stopped, and design D3 says `hearing_failed` turns any card still waiting into Stopped. `stopTheRest` (src/verdikt/static/js/hearing/handlers.js:43-50) does this, but no test reaches the waiting case: in the `stopped` fixture every card has started, and in `advocate-failed` the judges are stopped by the result's `not_run` records. tests/js/hearing/handlers.test.js:136-143 only asserts that `some` card is Stopped, and the test at :145-153 only checks Speaking and Retrying. In a scratch copy, changing `stopTheRest` to stop only Speaking and Retrying cards keeps all 55 Node tests green; a shutdown during the arguments would then leave the three judges "Waiting" forever. (The `isTerminal` guards in `attempt_started` and `attempt_failed` are also untested: removing either keeps the suite green.)
  Fix: a test that applies `hearing_stopped` (and `hearing_failed` without `not_run` records) while some cards are still waiting, and asserts every card that was not Done, Failed or Not given is Stopped; make the `stopped` scenario test assert that for every card.
  Fixed in PR #77 (#68), awaiting review. tests/js/hearing/handlers.test.js: four tests end a hearing during the arguments (one advocate done, one speaking, five cards waiting) with `hearing_stopped` and with `hearing_failed` for each reason (`advocate_without_argument`, `auth`, `credit`), its result holding no speaker records, and assert every card but the done one is Stopped; the `stopped` fixture test now checks every card against its state before the final event; two tests apply `attempt_started` and `attempt_failed` (each outcome) to a Done card and assert it is unchanged. With `stopTheRest` stopping only Speaking and Retrying cards, the four early-ending tests fail; without the guard in `attempt_started`, or in `attempt_failed`, its test fails.
- [ ] **B115. The spec says models come only from `hearing_started` and `substitution`; the page also takes them from `attempt_started`.**
  Found: review of PR #77 (minor, spec). Fix at: PR #77 (#68).
  Problem: the requirement "Models, seed and usage come from the events" (openspec/changes/hearing-page/specs/page/spec.md) says models SHALL come only from `hearing_started` and `substitution`. `attempt_started` sets `card.model = event.model` (src/verdikt/static/js/hearing/handlers.js:72), as design D3's table says, so the spec and the design disagree. The engine emits `substitution` before the new model's first attempt, so the value is the same today and nothing shows wrong; but deleting the line keeps all 55 Node tests green, so it is untested and unneeded, and if an `attempt_started` ever carried another model the card would switch without the "switched" note or the old model.
  Fix: drop the assignment (and the D3 table entry), or change the spec to name `attempt_started` too; either way, a test for the rule as written.
  Fixed in PR #77 (#68), awaiting review. The assignment is gone, so the code matches the spec. First checked that it is safe: a speaker's model changes only in `Lineup.substitute` (src/verdikt/lineup/types.py:89), which touches that one speaker; the engine's only call to it (src/verdikt/hearing/engine.py:286) is followed by the `substitution` event (:290-297) before the turn loop reads the model again (:275), and the first try and the repair share that model (:305, :317); in single-model mode `_next_single_spare` moves only the failing speaker, so judges who start after a fallback keep the model `hearing_started` announced for them. `test_every_attempt_uses_the_model_announced_for_its_speaker` (tests/test_event_fixtures.py) checks every `attempt_started` and every substitution's old model against the model announced for that speaker, over the six fixtures and two extra hearings (single-model: an advocate falls back on the very first call and needs a repair on the new model, and the judges start after; multi-model: a judge falls back to a spare and needs a repair); with the engine reading the model once per turn instead of once per model, it fails. `test_the_announced_model_check_catches_bad_samples` gives it bad samples. Design D3 and the contract table in docs/design/hearing-page.md say the same. The Node test "attempt_started never changes a card's model" fails with the line put back.
- [ ] **B116. Docs still say the page that shows the count and the usage is planned.**
  Found: review of PR #77 (minor, docs). Fix at: PR #77 (#68).
  Problem: this PR built the hearing page, which shows the plain count and each call's tokens, cost and latency plus the totals. docs/intent.md:71 still says "Count built; page planned", docs/intent.md:76 says tokens, cost and latency are shown "in the UI: step 10" with status "Per call built; UI planned", and docs/how-it-works.md:48 says "Later this lets the website show an argument appearing live."
  Fix: mark both intent.md rows as built on the hearing page (PR #77), and say in how-it-works.md:48 that the hearing page shows it live.
  Fixed in PR #77 (#68), awaiting review. docs/intent.md:71 (the count) and :76 (tokens, cost and latency in the UI) now say built on the hearing page (PR #77); docs/how-it-works.md:48 says the streaming is what lets the hearing page show an argument appearing live. A search of every doc (README, CLAUDE.md, SECURITY.md, docs/, docs/design/, docs/adr/) for "planned", "later", "will", "not yet", "to come" and "next" near the page, the stream, the UI, the count or the usage found one more: docs/intent.md:79 said "hearing planned"; it now says the hearing page is built (PR #77) and the start form is planned (#76). The other hits are about later steps (limits, saving, real models) or name #76 and #73 as next, which is right.
- [ ] **B101. The mockup's "Too busy" state says "about 60 seconds"; the app sends `Retry-After: 30`.**
  Found: build of PR #74 (#71). Fix at: #76 (the start form, where a refused start is shown; it moved out of #68 when the page was split).
  Problem: docs/design/hearing-page.html (the "busy" state) hard-codes "Try again in about 60 seconds", while `RETRY_AFTER_S` in src/verdikt/main.py is 30. The contract in docs/design/hearing-page.md already says the wait comes from `Retry-After`, so only the static mockup is wrong; copied as is, the page would tell visitors the wrong wait.
  Fix: the page shows the wait from the `Retry-After` header, never a fixed number; correct or note the mockup text in the same PR.
- [ ] **B71. Some prompt text and code names use British spelling.**
  Found: build of PR #57. Fix at: the next PR that changes prompt text (it needs a `PROMPT_VERSION` bump).
  Problem: the advocate prompt says "recognisably yourself" (src/verdikt/prompts/advocate.py) and the judge prompt says "favours either" (src/verdikt/prompts/judge.py); the helper that makes tag-like text harmless is named `_neutralise` (src/verdikt/prompts/arguments.py), and docs/how-it-works.md quotes "recognisably". The project uses American spelling. Changing the prompt words changes the prompt fingerprints, so it cannot be done in a PR that must keep v6.
  Fix: "recognizably", "favors" and `_neutralize`, with a new prompt version and fingerprints, and the quote in docs/how-it-works.md.
