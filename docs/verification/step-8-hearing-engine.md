# Step 8: Hearing engine

**What it delivers:** a full hearing run in order: the four advocates each write one argument,
then the three judges each read all four and write one ruling. Built in five pull requests, each
adding its section below: the prep PR, model failures, single-model mode, the engine itself, and
the hearing runner.

Plan: issues [#51](https://github.com/SZ-io/Verdikt/issues/51) (prep),
[#52](https://github.com/SZ-io/Verdikt/issues/52) (model failures),
[#34](https://github.com/SZ-io/Verdikt/issues/34) (single-model mode),
[#26](https://github.com/SZ-io/Verdikt/issues/26) (hearing engine, core) and
[#53](https://github.com/SZ-io/Verdikt/issues/53) (hearing runner), all in the milestone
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
