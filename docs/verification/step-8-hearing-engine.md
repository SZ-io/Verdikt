# Step 8: Hearing engine

**What it delivers:** a full hearing run in order: the four advocates each write one argument,
then the three judges each read all four and write one ruling. Built in five pull requests, each
adding its section below: the prep PR, model failures, single-model mode, the engine itself, and
the hearing runner. A docs PR between the engine and the runner (pip install steps and stale
lines) has its own section too.

**Status: complete.** Step 8 was delivered in PRs [#54](https://github.com/SZ-io/Verdikt/pull/54),
[#55](https://github.com/SZ-io/Verdikt/pull/55), [#56](https://github.com/SZ-io/Verdikt/pull/56),
[#57](https://github.com/SZ-io/Verdikt/pull/57), [#59](https://github.com/SZ-io/Verdikt/pull/59) and
[#60](https://github.com/SZ-io/Verdikt/pull/60), each reviewed in a fresh session before merging.

Plan: issues [#51](https://github.com/SZ-io/Verdikt/issues/51) (prep),
[#52](https://github.com/SZ-io/Verdikt/issues/52) (model failures),
[#34](https://github.com/SZ-io/Verdikt/issues/34) (single-model mode),
[#26](https://github.com/SZ-io/Verdikt/issues/26) (hearing engine, core) and
[#53](https://github.com/SZ-io/Verdikt/issues/53) (hearing runner), plus
[#58](https://github.com/SZ-io/Verdikt/issues/58) (docs: pip steps and stale lines), all in the milestone
"Step 8: Hearing engine".

## Prep: spec wording and roadmap order

**What it delivered:** two spec lines fixed and the roadmap reordered. The outputs spec names the
checker as built (B65). The prompts spec says the version is the one recorded in `PROMPT_VERSION`
in prompts.py instead of naming "v6", so a version bump no longer needs a spec edit (B66). The
roadmap shows step 10 before step 9, and step 8 in progress.

### Planning
- Issue: [#51](https://github.com/SZ-io/Verdikt/issues/51), milestone "Step 8: Hearing engine".
- OpenSpec change: none (docs and spec wording only; no behavior changes).

### Branch, PR and merge
- Branch `docs/step-8-prep`, PR [#54](https://github.com/SZ-io/Verdikt/pull/54).
- Merge: see PR #54.

### Checks
- Tests: 468 passed (no test changed). ruff check and ruff format --check pass.
- CI at merge: see PR #54.

### Review
- The review of PR #54 confirmed B65 and B66; no new findings.

### Open items carried forward
- B11, B21, B22, B24, B25, B45, B46 and the scripted fake client from B48: later PRs of step 8
  (#52, #53).

## PR 1: Model failures

**What it delivered:** every failed model call now says what kind of failure it was (`auth`,
`credit`, `bad_request`, `incomplete`, `transient` or `provider`) and carries its HTTP status.
One rule, `FailureKind.stops_hearing`, says that only `auth` and `credit` stop a hearing; the
engine (PR 3) acts on it. Content-filter and error endings fail (B21), usage already reported
stays on every failure (B22), a corrupt compressed reply is a `provider` failure (B24), and each
call has one deadline covering retries and pauses (B25). The model catalog fetch uses the same
status table. The fake client can follow a script per model and record its calls (B48). All in
`src/verdikt/llm.py`; no prompt text changed (`PROMPT_VERSION` stays v6).

### Planning
- Issue: [#52](https://github.com/SZ-io/Verdikt/issues/52), milestone "Step 8: Hearing engine".
- OpenSpec change: `model-failures` (new `llm` capability, 10 requirements). Archived at the end
  of this PR, after the review.

### Branch, PR and merge
- Branch `feat/model-failures`, PR [#55](https://github.com/SZ-io/Verdikt/pull/55).
- Merge: see PR #55.

### Checks
- Tests: 468 before, 519 after (51 new test cases; no existing test removed or weakened). ruff
  check, ruff format --check and `openspec validate --all --strict` pass.
- New tests, by requirement:
  - Kind, status and the stop rule (`tests/test_llm_openrouter.py`):
    `test_only_auth_and_credit_stop_a_hearing`, `test_a_refused_key_has_kind_auth_and_status_401`,
    `test_no_status_when_the_response_was_200`.
  - Statuses: `test_statuses_that_are_not_retried_and_their_kinds` (401, 402, 400, 413, 422, 403,
    404, 418), `test_transient_statuses_are_retried_then_reported` (408, 429, 503),
    `test_a_408_is_retried_and_can_succeed`; catalog (`tests/test_catalog.py`):
    `test_the_catalog_fetch_uses_the_same_status_table`.
  - Bad endings (B21): `test_a_content_filter_ending_is_incomplete`,
    `test_an_error_finish_reason_is_a_provider_failure`, `test_other_bad_endings_are_incomplete`,
    `test_no_cost_is_incomplete`, `test_an_error_chunk_or_unreadable_piece_is_a_provider_failure`.
  - Usage kept (B22): `test_usage_reported_before_an_error_chunk_is_kept`,
    `test_usage_reported_before_the_connection_drops_is_kept`,
    `test_usage_reported_before_an_unreadable_piece_is_kept`,
    `test_no_usage_reported_means_no_usage_on_the_error`.
  - Network and decoding (B24): `test_a_corrupt_compressed_reply_is_a_provider_failure`,
    `test_a_drop_after_text_is_transient_and_not_retried`.
  - Deadline (B25): `test_keep_alives_cannot_hold_a_call_open`,
    `test_a_retry_does_not_get_a_fresh_deadline`, `test_no_pause_runs_past_the_deadline`,
    `test_a_deadline_during_the_pause_is_an_llm_error` (B67). Timing asserts use safe margins only.
  - Scripted fake client (B48, `tests/test_llm_fake.py`):
    `test_steps_are_used_in_order_then_the_normal_answer`, `test_answer_step_is_the_normal_answer`,
    `test_a_failure_after_some_text`, `test_a_hold_waits_for_its_event`,
    `test_a_hold_can_then_fail`, `test_scripts_are_kept_apart_per_model`,
    `test_the_callers_script_is_not_changed`, `test_a_scripted_client_records_every_call_in_order`,
    `test_an_empty_script_still_records_calls`, `test_an_unscripted_client_records_nothing`.
  - Unchanged without a script: `test_unscripted_fake_client_is_unchanged` and
    `test_a_scripted_client_without_steps_is_unchanged` compare against a fingerprint recorded
    before the change.
- CI at merge: see PR #55.

### Review
- The review of PR #55 found B67 (a deadline during the retry pause escaped as a bare
  `TimeoutError`), B68 (too little slack in the no-fresh-deadline test) and B69 (giving up before
  a pause dropped the HTTP status and usage). All three were fixed in PR #55 (commits `8f2c520`
  and `1d7649a`).
- The fresh-session re-check confirmed B67, B68 and B69, and the fixes for B21, B22, B24, B25 and
  the scripted fake client (B48), with no new findings: ready to merge.

### Open items carried forward
- B45 (the engine's plan for each kind): the kinds and the stop rule are built here; acting on
  them is PR 3 (#26).
- B11 and B46: PR 4 (#53).

## PR 2: Single-model mode

**What it delivered:** a hearing can now be planned in either of the two modes the lecturer
requires. The `HEARING_MODE` setting (`multi` or `single`, default `multi`) picks the mode, and
`SINGLE_MODELS` (an owner-set list, at least two entries, made-up demo ids by default) holds the
models for single-model mode. In single mode all seven speakers get the chosen model (the first
entry unless another entry is passed in), keep their judge or representative tag, and a speaker
whose model fails alone moves to the next model in the list; the switch is recorded and the
lineup reports "single-model with substitution" (worked out, never stored). One model per family
and "model already in use" apply only in multi mode. The catalog check covers the list of the
mode in use. Every lineup records its mode and seed. All in `src/verdikt/config.py` and
`src/verdikt/lineup.py`; no prompt text changed (`PROMPT_VERSION` stays v6). The cap of two
models per speaker is the engine's (PR 3).

### Planning
- Issue: [#34](https://github.com/SZ-io/Verdikt/issues/34), milestone "Step 8: Hearing engine".
- OpenSpec change: `single-model-mode` (new `lineup` capability, 9 requirements, one of them
  today's multi-model rules). Archived at the end of this PR, after the review.

### Branch, PR and merge
- Branch `feat/single-model-mode`, PR [#56](https://github.com/SZ-io/Verdikt/pull/56).
- Merge: see PR #56.

### Checks
- Tests: 519 before, 561 after (42 new test cases, 5 of them for B70; no existing test removed or weakened; the
  offline-settings test now also covers `HEARING_MODE` and `SINGLE_MODELS`). ruff check, ruff
  format --check and `openspec validate --all --strict` pass. The prompt fingerprint test passes
  unchanged.
- New tests, by requirement (`tests/test_lineup.py` unless noted):
  - Multi-model rules: `test_a_substitution_records_the_reason` (the rest were already covered by
    the existing lineup tests).
  - The mode setting, mode and seed recorded: `test_hearing_mode_is_multi_by_default`,
    `test_hearing_mode_can_be_set_from_the_environment`, `test_an_unknown_hearing_mode_is_refused`,
    `test_a_multi_mode_lineup_records_its_mode_and_seed`,
    `test_lineup_from_settings_is_multi_by_default`, `test_the_setting_chooses_single_mode`,
    `test_the_mode_argument_wins_over_the_setting`, `test_single_mode_makes_and_records_a_seed`.
  - Single-model draw: `test_single_mode_with_no_model_gives_everyone_the_first_entry`,
    `test_single_mode_with_a_model_gives_everyone_that_model`,
    `test_single_mode_spares_are_the_rest_of_the_list_in_order`,
    `test_a_model_from_settings_in_single_mode`.
  - Only a listed model, only in single mode: `test_single_mode_refuses_a_model_not_in_the_list`,
    `test_a_model_in_multi_mode_is_refused`.
  - At least two models: `test_an_empty_single_model_list_is_refused_by_settings`,
    `test_single_models_can_be_set_from_the_environment`,
    `test_default_single_models_are_fake_and_at_least_two`,
    `test_single_mode_needs_two_different_models`, `test_single_mode_draws_from_the_demo_defaults`,
    `test_the_single_list_is_not_needed_in_multi_mode`.
  - Family and in-use rules only in multi mode: `test_single_mode_ignores_the_family_rule`,
    `test_single_mode_a_switch_ignores_the_family_rule`.
  - A failed speaker alone moves on:
    `test_single_mode_a_failed_speaker_alone_moves_to_the_next_model`,
    `test_single_mode_the_chosen_model_is_skipped`,
    `test_single_mode_two_speakers_failing_on_the_chosen_model_both_move_to_the_next`,
    `test_single_mode_a_model_that_failed_for_one_speaker_stays_open_to_another`,
    `test_single_mode_no_model_left_gives_a_clear_error`.
  - "Single-model with substitution":
    `test_single_model_with_substitution_before_and_after_a_switch`,
    `test_multi_mode_never_reports_single_model_with_substitution`.
  - Catalog (`tests/test_catalog.py`): `test_a_retired_default_single_model_is_skipped`,
    `test_a_retired_chosen_single_model_gives_a_clear_error`,
    `test_a_chosen_model_not_in_the_list_is_named_before_the_catalog_is_read`,
    `test_too_few_listed_single_models_give_a_clear_error`,
    `test_unreachable_catalog_keeps_the_single_list_as_it_is`,
    `test_multi_mode_does_not_check_the_single_list`, `test_single_mode_does_not_check_the_pools`.
  - Demo (`tests/test_lineup_demo.py`): `test_demo_runs_offline` now also checks the single-model
    lineup and switch.
- CI at merge: see PR #56.

### Review
- The review of PR #56 found B70 (a mode given as plain text, such as "single", quietly gave a
  multi-model lineup). It was fixed in PR #56 (commit `b75d35a`), with
  `test_the_text_single_gives_a_single_model_lineup`, `test_the_text_single_with_a_listed_model`,
  `test_the_text_multi_gives_a_multi_model_lineup`, `test_an_unknown_mode_text_gives_a_clear_error`
  and `test_a_lineup_built_with_the_text_single_behaves_as_single_mode`.
- The fresh-session re-check confirmed B70, with no new findings: ready to merge. It also checked
  that multi mode matches main for seeds 0-199, with families on and off.

### Open items carried forward
- The cap of two models per speaker, the repair loop and the judges' argument order: PR 3 (#26).
- Choosing the mode or the single model for one hearing on the page: step 10 (#28).
- Real ids in `SINGLE_MODELS` and the pools: before the first real run (step 13).

## PR 3: Hearing engine

**What it delivered:** a full hearing runs, in the case pack's order. `run_hearing(client,
lineup, *, case, emit)` in `src/verdikt/hearing.py` takes the model client and a freshly drawn
lineup from its caller:
- the four advocates run in parallel, each from its own messages only;
- once all four arguments are valid, the three judges run in parallel. Each reads every
  argument, rebuilt from its checked sections, in its own order, set by the seed and the
  judge's key and recorded.
- each speaker's turn: call, check, one repair on the same model, then a spare that starts from
  the original messages, at most two models per speaker. A call error goes straight to a spare.
  `auth` and `credit` stop the hearing (the engine's half of B45).
- an advocate with no valid argument fails the hearing. A judge with no valid ruling counts as
  "not given". When the hearing stops, the speakers still running are cancelled and their
  streams closed (the engine's half of B46).

The engine returns a Pydantic record (attempts, answers checked and raw, switches, usage and cost
per attempt, speaker and hearing, the count). Progress goes to `emit` as Pydantic events that the
engine never waits on. `python -m verdikt.hearing_demo` runs a full hearing offline, and
`--failures` shows a repair and a switch. ADR 0009 records how a hearing handles failure. No
prompt template changed: `PROMPT_VERSION` stays v6 and the fingerprints are unchanged (design D3).

### Planning
- Issue: [#26](https://github.com/SZ-io/Verdikt/issues/26), milestone "Step 8: Hearing engine".
- OpenSpec change: `hearing-engine` (new `hearing` capability with 9 requirements, plus 1 added
  requirement in `prompts`: 10 in total). Archived at the end of this PR, after the review.
- Decisions taken at planning: the progress callback, the caller draws the lineup, judges read
  rebuilt arguments (option A: exactly what the checker kept; text it ignores stays in the raw
  reply and the warnings), cancel at once, `auth`/`credit` during the judges gives no count, live
  text tagged with the attempt number, no overall time or cost limit yet, Pydantic records.

### Branch, PR and merge
- Branch `feat/hearing-engine`, PR [#57](https://github.com/SZ-io/Verdikt/pull/57).
- Merge: see PR #57.

### Checks
- Tests: 561 before, 622 after (61 new test cases; no existing test removed or weakened). ruff
  check, ruff format --check and `openspec validate --all --strict` pass. The prompt fingerprint
  test passes unchanged, with `PROMPT_VERSION` still v6.
- Every failure path uses the scripted fake client; the suite still blocks the network.
- Two engine details added while building, both in design.md D5: a reply that ends without a
  usage record is an `incomplete` failure (`test_a_reply_without_usage_is_an_incomplete_failure`),
  and the engine measures each attempt's own time
  (`test_latency_is_measured_by_the_engine_for_each_attempt`, held for 0.2 s and checked against a
  floor of 0.15 s, with no upper bound).
- CI's first run of the `test` job failed while loading `tests/test_hearing.py`: one test drew its
  lineups at import time, before the offline settings applied (B72). Fixed in this PR; the suite
  also passes locally with CI's junk settings exported.
- New tests, by requirement (`tests/test_hearing.py` unless noted):
  - Advocates, then judges, each speaker isolated: `test_advocates_get_only_their_own_messages`,
    `test_judges_come_after_every_argument`, `test_advocates_run_at_the_same_time`,
    `test_judges_never_see_a_ruling`, `test_a_repaired_judge_sees_only_its_own_earlier_reply`,
    `test_two_hearings_share_nothing`,
    `test_a_lineup_without_every_speaker_is_refused`.
  - Each judge's seeded order: `test_same_seed_gives_the_same_orders`,
    `test_each_judge_reads_in_its_own_recorded_order`,
    `test_some_seed_gives_judges_different_orders`, `test_the_order_does_not_depend_on_the_mode`.
  - One repair, then a spare, at most two models: `test_the_cap_is_two_models`,
    `test_a_repair_on_the_same_model_succeeds`,
    `test_a_failed_repair_moves_to_a_spare_that_starts_afresh`,
    `test_a_call_error_goes_straight_to_a_spare`, `test_never_a_third_model`,
    `test_an_answer_with_only_warnings_needs_no_repair`.
  - The failure kind decides: `test_auth_or_credit_stops_the_hearing` (auth, credit),
    `test_every_other_kind_allows_a_spare` (transient, provider, incomplete, bad_request),
    `test_no_spare_left_counts_as_not_given`, `test_spares_used_up_by_others_fail_the_hearing`,
    `test_two_speakers_failing_at_once_get_different_spares`.
  - Stopping rules: `test_an_advocate_without_an_argument_fails_the_hearing`,
    `test_a_judge_without_a_ruling_is_not_given`,
    `test_auth_during_the_judges_keeps_finished_rulings_and_gives_no_count`.
  - Failed and cancelled attempts:
    `test_text_from_a_failed_call_is_discarded_and_its_cost_counted`,
    `test_a_failure_without_usage_has_unknown_usage`,
    `test_every_stream_is_closed_when_its_attempt_ends`, `test_a_cancelled_stream_is_closed`,
    `test_a_reply_without_usage_is_an_incomplete_failure`,
    `test_latency_is_measured_by_the_engine_for_each_attempt`,
    `test_running_speakers_are_cancelled_and_finished_answers_kept`.
  - The record: `test_a_record_round_trips_through_plain_data`, `test_a_finished_hearing_record`
    (multi and single), `test_switches_and_repairs_are_recorded_in_single_mode`,
    `test_a_real_record_round_trips`, `test_never_one_merged_verdict`,
    `test_a_failure_is_recorded_with_the_clients_message`, `test_no_model_id_reaches_any_model`.
  - Events: `test_an_event_is_read_back_by_its_type`, `test_the_order_of_events`,
    `test_text_of_a_failed_attempt_comes_before_its_failure`,
    `test_the_live_text_adds_up_to_the_raw_answer`,
    `test_a_broken_event_function_does_not_stop_the_hearing`.
  - The offline demo (`tests/test_hearing_demo.py`): `test_the_demo_runs_a_full_hearing_offline`,
    `test_the_demo_shows_a_repair_and_a_switch`.
  - Rebuilt arguments (`tests/test_prompts.py`): `test_every_section_reaches_the_judge_unchanged`,
    `test_rebuilt_argument_has_standard_labels_and_layout`,
    `test_a_clean_answer_is_rebuilt_unchanged` (3 model ids),
    `test_text_the_checker_ignores_is_not_shown`, `test_a_broken_answer_cannot_be_rebuilt`,
    `test_a_ruling_cannot_be_rebuilt_as_an_argument`.
- CI at merge: see PR #57.

### Review
- The independent fresh-session review confirmed B45 (the engine's plan for each kind) and B72,
  and found three more, all fixed in this PR:
  - B73: the scenario "Judges never see a ruling" said no "Verdict:" line, but every judge prompt
    has the format's instruction line. Reworded to what the test checks: no line that is only
    an actual verdict, and no other judge's ruling text.
  - B74: the two engine details added while building had no test. Added the two tests above,
    and both details are in design.md and in this file.
  - B75: tests/test_catalog.py read settings when the file loaded, so `HEARING_MODE=bogus` broke
    the whole suite. The settings are now built inside each test; with `HEARING_MODE=bogus` every
    test is collected and passes.
  - Also added `test_two_speakers_failing_at_once_get_different_spares`.
- The re-check confirmed B73, B74 and B75 and found B76: the reworded scenario was still false
  for a judge's repair call, which carries the judge's own earlier reply (a verdict line can be
  in it). The code was right; the scenario now says a judge never sees another judge's ruling
  or verdict, and that a repair call may carry the judge's own earlier reply. Added
  `test_a_repaired_judge_sees_only_its_own_earlier_reply`. Fixed in this PR.
- The second re-check confirmed B76 and logged B77: the judge isolation tests catch only a
  ruling copied whole, not part of one. It is a test gap, not an engine bug (the engine has no
  path for a leak); fix at PR 4 (#53). Result: ready to merge.

### Open items carried forward
- B11 and the lifespan half of B46 (settings, one client and one catalog created and closed with
  the app), the limit on hearings running at once and running a hearing as its own task: PR 4
  (#53).
- B45 (the engine's plan for each kind): fixed in this PR, confirmed by the review.
- B71 (British spelling in two prompt words and one helper name): the next PR that changes
  prompt text.
- B77 (judge isolation tests check whole rulings only): PR 4 (#53).
- An overall time or cost limit for a hearing: step 11 (`budget.py`).


## Docs: pip install steps and stale lines

**What it delivered:** the README's "Run it locally" and "Tests and quality" show pip first (a
virtual environment and `pip install -e . --group dev`), then uv; CLAUDE.md and CI stay on uv.
The "Try it yourself" parts of `docs/roadmap.md` and `docs/how-it-works.md` say "pip or uv"
briefly, and the roadmap lists `hearing_demo`. Lines made stale by PRs #55, #56 and #57 now say
what is built: single-model mode, the hearing engine, the repair run and the after-repair spare
(ADR 0009) in `docs/how-it-works.md` and `docs/intent.md`. The README no longer hard-codes a test
count, and its "What's built" table puts step 10 before step 9, as the roadmap does.
`pyproject.toml` needed no change: its `[build-system]` (`uv_build`) works with pip.

### Planning
- Issue: [#58](https://github.com/SZ-io/Verdikt/issues/58), milestone "Step 8: Hearing engine".
- OpenSpec change: none (docs only; no behavior changes).

### Branch, PR and merge
- Branch `docs/pip-and-refresh`, PR [#59](https://github.com/SZ-io/Verdikt/pull/59).
- Merge: see PR #59.

### Checks
- Tests: 622 passed (no code or test changed). ruff check and ruff format --check pass.
- pip proof, run on the branch before the PR opened. For each interpreter: a fresh `git clone`
  of the branch, a clean environment (`env -i`) with `PATH` set to a folder holding only
  `python3` plus `/usr/bin:/bin`, so `uv` was not found. Then the README's pip steps word for
  word (`python3 -m venv .venv`, `source .venv/bin/activate`, `python -m pip install --upgrade
  pip`, `pip install -e . --group dev`), then `pytest`, `ruff check . && ruff format --check .`,
  every demo the README lists, and `uvicorn verdikt.main:app --reload`, checked with curl.
  - Python 3.12.13 (pip 25.0.1 upgraded to 26.3): 622 passed; ruff clean; `hearing_demo`,
    `hearing_demo --failures`, `fake_demo`, `lineup_demo` and `prompts_demo` all exit 0;
    `/healthz` gives `{"status":"ok"}` with HTTP 200, and `/` gives HTTP 200.
  - Python 3.14.2 (pip upgraded to 26.3): the same results.
  - The one test warning (the known `httpx` with `starlette.testclient` deprecation) is the same
    as with uv.
  - The `python3` folder pointed at the Python 3.12 that uv had downloaded, because no other 3.12
    is installed on the test machine. It was run directly, with uv off the `PATH`.
  - Why the pip upgrade is in the steps: Python 3.12.13 comes with pip 25.0.1, and
    `--group dev` needs pip 25.1 or newer.
- CI at merge: see PR #59.

### Review
- The independent fresh-session review repeated the pip proof (fresh clone, uv off the `PATH`,
  Python 3.12.13 and 3.14.2: 622 passed, ruff clean, every demo plus `--failures`, `--seed 7`
  and `prompts_demo jon_snow`, `/` and `/healthz` with HTTP 200) and found three README gaps,
  all fixed in this PR:
  - B78: "Run it locally" never said how to get the project folder. It now starts with
    `git clone https://github.com/SZ-io/Verdikt.git` and `cd Verdikt`.
  - B79: two Unix-only instructions for Windows users. The version check now also shows
    `py --version`, and the note about a new terminal gives both activate commands
    (`source .venv/bin/activate`, or on Windows `.venv\Scripts\activate`).
  - B80: the README's Models table still marked each mode as built only up to its lineup. Both
    rows now say they are run by the hearing engine (PR #57), matching `docs/intent.md`.
- The re-check confirmed B78, B79 and B80, following the README word for word from an empty
  folder with uv off the `PATH` (622 passed, ruff clean, the demos ran, `/` and `/healthz` with
  HTTP 200), and found nothing new. Result: ready to merge.

### Open items carried forward
- B78, B79 and B80: fixed in this PR, confirmed by the re-check.
- B11, B46 (lifespan half) and B77: PR 4 (#53).


## PR 4: Hearing runner

**What it delivered:** the app runs hearings safely. `HearingRunner` in `src/verdikt/runner.py`:
- **Starts:** `start(mode, model, seed)` draws a fresh lineup and runs the engine as its own
  task, so a hearing runs to its end with or without readers. It returns a `uuid4().hex` id.
- **Readers:** each hearing keeps one shared event log, and each reader keeps its own position.
  A late reader gets every event from the start, or from a starting index. Nothing is dropped,
  and the engine's `emit` only appends.
- **The limit:** at most `MAX_RUNNING_HEARINGS` hearings run at once (a new setting, default 3,
  at least 1). A start over the limit is refused at once with an error that names the limit,
  with no queue. The slot is taken before the lineup is drawn.
- **Memory:** the last 20 hearings that ended stay in memory.
- **Crashes and shutdown:** a crash is logged and marked "crashed". Shutdown refuses new starts,
  cancels running hearings, waits at most about 5 s and marks them "stopped". Both end with a
  runner-level `hearing_stopped` event, so every reader ends.

A FastAPI lifespan in `src/verdikt/main.py` creates the settings, one model client, one model
catalog and the runner, and closes the runner, then the client (the lifespan half of B46). The
module-level catalog is gone: the caller passes its catalog in, and callers asking together share
one refresh (B11). The judge isolation tests now catch a partial leak of another judge's ruling
(B77). ADR 0010 records the in-memory runner and the single uvicorn process; the Dockerfile
points to it. No routes. `hearing.py` and `prompts.py` are unchanged, so `PROMPT_VERSION` stays
v6 and the fingerprints are unchanged.

### Planning
- Issue: [#53](https://github.com/SZ-io/Verdikt/issues/53), milestone "Step 8: Hearing engine".
- OpenSpec change: `hearing-runner`: a new `runner` capability with 6 requirements, 1 added
  requirement in `lineup` and 1 modified requirement in `hearing`, 8 in total. To be archived
  as the last commit of this PR, after the review.
- Decisions taken at planning (D1 to D11 of the survey):
  - `runner.py` with `HearingRunner` on `app.state`, and a `uuid4().hex` id;
  - one shared log per hearing, with a position per reader;
  - `MAX_RUNNING_HEARINGS` default 3, refused at once, with the slot taken before the lineup is
    drawn;
  - the last 20 ended hearings kept, as a constant;
  - shutdown and crash both end with a final event;
  - the catalog passed in, with a lock for one refresh;
  - no routes;
  - B77 checked with unique scripted rulings;
  - ADR 0010.

### Branch, PR and merge
- Branch `feat/hearing-runner`, PR [#60](https://github.com/SZ-io/Verdikt/pull/60).
- Merge: see PR #60.

### Checks
- Tests: 622 before, 665 at the first push, 667 after the review fixes. That is 43 new test
  cases at first (one of them the existing source check, now also run on `runner.py`), plus 2
  for B81. No existing test was removed or weakened, and the two judge isolation tests keep
  every earlier check and add one. ruff check, ruff format --check
  and `openspec validate --all --strict` pass. The prompt fingerprint test passes unchanged.
- The suite also passes with CI's junk settings exported plus `MAX_RUNNING_HEARINGS=bogus`:
  no test reads settings when its file loads. `tests/conftest.py` now also ignores
  `MAX_RUNNING_HEARINGS` from the terminal.
- Fake client only; the network stays blocked in every test, including the lifespan test with
  a key set. Timing checks use wide margins: "at once" is under 1 s, and the shutdown wait limit
  (0.2 s in the test) is checked with 2 s to spare. Hearings are held with the fake client's
  `Hold` step, not with sleeps.
- `uvicorn verdikt.main:app` started locally in demo mode: `/healthz` answered 200, and stopping
  it ran the shutdown with no error.
- B77 proof: a scratch mutation in `hearing.py` that adds the doubt line of another judge's
  ruling to a repair call makes `test_a_repaired_judge_sees_only_its_own_earlier_reply` fail on
  the new sentence check. It was reverted; `git diff src/verdikt/hearing.py` is empty.
- New tests, by requirement (`tests/test_runner.py` unless noted):
  - A hearing starts in the background and has an id: `test_start_returns_an_id_at_once`,
    `test_two_hearings_get_different_ids`, `test_no_reader_is_needed`,
    `test_a_reader_leaving_does_not_stop_the_hearing`,
    `test_a_lineup_error_goes_back_to_the_caller`, `test_every_event_parses_back_by_its_type`.
  - Readers get every event: `test_a_late_reader_gets_everything`,
    `test_a_reader_joining_midway`, `test_a_starting_index`,
    `test_several_readers_get_the_same_events`,
    `test_a_reader_that_never_reads_does_not_slow_the_hearing`, `test_an_unknown_id_is_named`.
  - The limit: `test_refused_at_the_limit`, `test_starts_made_together`,
    `test_a_finished_hearing_frees_its_slot`, `test_a_failed_hearing_frees_its_slot`,
    `test_a_lineup_error_frees_its_slot`; in `tests/test_offline_settings.py`,
    `test_max_running_hearings_defaults_to_3_and_is_at_least_1` and
    `test_max_running_hearings_set_to_0_in_the_environment_is_refused`.
  - Ended hearings in memory: `test_twenty_ended_hearings_are_kept`,
    `test_the_result_can_be_read_after_the_end`, `test_the_oldest_is_dropped`,
    `test_a_reader_of_a_dropped_hearing_finishes`.
  - Crash and shutdown: `test_a_crash`, `test_shutdown_stops_running_hearings`,
    `test_shutdown_does_not_wait_for_ever`, `test_no_start_during_shutdown`,
    `test_a_start_drawing_its_lineup_when_shutdown_begins_is_refused`,
    `test_finished_hearings_are_left_alone`.
  - The lifespan (`tests/test_app.py`, each with `with TestClient(app)`):
    `test_demo_mode_at_startup`, `test_a_key_at_startup_gives_the_real_client`,
    `test_shutdown_closes_the_runner_then_the_client`, `test_pages_still_work_with_the_lifespan`.
  - The catalog (`tests/test_catalog.py`): `test_catalog_check_on_needs_a_catalog` (both modes),
    `test_catalog_check_off_needs_no_catalog` (both modes),
    `test_there_is_no_catalog_shared_at_module_level`,
    `test_callers_asking_together_share_one_refresh`,
    `test_a_failed_refresh_is_shared_by_callers_asking_together`,
    `test_lineups_drawn_together_use_the_configured_pools_after_a_shared_failure`.
  - Judge isolation (`tests/test_hearing.py`): `test_judges_never_see_a_ruling` and
    `test_a_repaired_judge_sees_only_its_own_earlier_reply` (now with unique rulings),
    `test_unique_rulings_are_valid_and_share_no_sentence`.
- CI at merge: see PR #60.

### Review
- The independent fresh-session review confirmed B11, B46 and B77. B77 was checked with a
  scratch pytest plugin that leaks one sentence of another judge's ruling: both judge isolation
  tests fail on the new sentence check. It found two problems, both fixed in this PR:
  - B81: a hearing cancelled at shutdown before its task first ran never entered `_run`, so its
    slot was never given back and it was never listed as ended (`running` stayed 1). Each
    hearing's task now has a done-callback that ends it as "stopped" if needed and releases it.
    `_run`'s `finally` releases it too, and a `released` flag makes sure this happens only once.
    Two new tests: `test_a_hearing_cancelled_before_it_ever_runs_frees_its_slot` (start and
    shut down in the same step; it failed before the fix) and
    `test_a_hearing_that_ends_normally_is_released_once`. Tests: 667 after the fix.
  - B82: SECURITY.md's list of protections did not have the new limit. Its Cost section now
    lists `MAX_RUNNING_HEARINGS`, matching the README.
- The re-check confirmed B81 and B82 and found B83: the change's design.md still said only
  `_run`'s `finally` frees a slot, and that a cancelled task always ends itself. D5 now shows
  both release paths (`_run`'s `finally` on a normal ending, the task's done-callback
  `_task_done` when it is cancelled, even before it runs) going through a once-only `_release`.
  D7 says a task cancelled before it ran is ended by its done-callback. Fixed in this PR, with
  "defense" for "defence" in SECURITY.md. No code changed in that round.
- The second re-check confirmed B83 and found nothing new. Result: ready to merge.

### Open items carried forward
- B11, B46, B77, B81, B82 and B83: fixed in this PR, confirmed by the reviews.
- B71 (British spelling in two prompt words and one helper name): the next PR that changes
  prompt text.
- Routes, Server-Sent Events and the hearing page: step 10. Saving hearings: step 9. Per-visitor
  limits, a daily cap and a cost ceiling per hearing: step 11.
