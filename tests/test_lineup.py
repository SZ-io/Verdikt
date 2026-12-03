import pytest
from pydantic import ValidationError

from verdikt.case import CASE
from verdikt.config import HearingMode, Settings
from verdikt.lineup import (
    MIN_SINGLE_MODELS,
    MIN_SPARES,
    Lineup,
    LineupError,
    Pool,
    draw_lineup,
    draw_single_lineup,
    family,
    lineup_from_settings,
)

# The default (fake) pools. Read from the class, not from Settings(), because module-level code
# runs before the conftest fixture clears the terminal's settings.
JUDGES = Settings.model_fields["judge_models"].default
REPRESENTATIVES = Settings.model_fields["representative_models"].default
SEEDS = range(50)  # fixed seeds, so every run checks the same lineups


def models(lineup: Lineup) -> list[str]:
    return [a.model for a in lineup.assignments]


def test_default_pools_are_fake_and_big_enough():
    assert all(model.startswith("fake/") for model in JUDGES + REPRESENTATIVES)
    assert len(JUDGES) == 5
    assert len(REPRESENTATIVES) == 7


def test_pools_can_be_set_from_the_environment(monkeypatch):
    monkeypatch.setenv("JUDGE_MODELS", '["a/x", "b/y", "c/z", "d/w"]')
    monkeypatch.setenv("REQUIRE_DISTINCT_FAMILIES", "true")

    settings = Settings(_env_file=None)

    assert settings.judge_models == ["a/x", "b/y", "c/z", "d/w"]
    assert settings.require_distinct_families


def test_hearing_mode_is_multi_by_default():
    assert Settings(_env_file=None).hearing_mode is HearingMode.MULTI


def test_hearing_mode_can_be_set_from_the_environment(monkeypatch):
    monkeypatch.setenv("HEARING_MODE", "single")

    assert Settings(_env_file=None).hearing_mode is HearingMode.SINGLE


def test_an_unknown_hearing_mode_is_refused(monkeypatch):
    monkeypatch.setenv("HEARING_MODE", "both")

    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_an_empty_single_model_list_is_refused_by_settings(monkeypatch):
    monkeypatch.setenv("SINGLE_MODELS", "[]")

    with pytest.raises(ValidationError):
        Settings(_env_file=None)


@pytest.mark.parametrize("value", ['["a/x"]', '["a/x", "a/x"]'])
def test_one_different_single_model_is_refused_by_settings(monkeypatch, value):
    # B87: the app refuses a short list at startup, not only when a single-mode hearing starts.
    monkeypatch.setenv("SINGLE_MODELS", value)

    with pytest.raises(ValidationError, match="needs at least 2 different models"):
        Settings(_env_file=None)


def test_the_single_model_minimum_is_one_model_plus_the_spares():
    assert MIN_SINGLE_MODELS == 1 + MIN_SPARES == 2


def test_single_models_can_be_set_from_the_environment(monkeypatch):
    monkeypatch.setenv("SINGLE_MODELS", '["a/x", "b/y"]')

    assert Settings(_env_file=None).single_models == ["a/x", "b/y"]


def test_default_single_models_are_fake_and_at_least_two():
    defaults = Settings.model_fields["single_models"].default

    assert len(defaults) >= 2
    assert all(model.startswith("fake/") for model in defaults)


def test_every_entity_gets_a_different_model():
    for seed in SEEDS:
        lineup = draw_lineup(CASE, JUDGES, REPRESENTATIVES, seed=seed)

        assert len(models(lineup)) == len(CASE.judges) + len(CASE.representatives)
        assert len(set(models(lineup))) == len(models(lineup))


def test_judges_and_representatives_come_from_their_own_pools():
    lineup = draw_lineup(CASE, JUDGES, REPRESENTATIVES, seed=1)

    assert [a.entity_key for a in lineup.assignments] == [j.key for j in CASE.judges] + [
        r.key for r in CASE.representatives
    ]
    for assignment in lineup.assignments:
        pool = JUDGES if assignment.pool is Pool.JUDGE else REPRESENTATIVES
        assert assignment.model in pool


def test_models_stay_distinct_when_the_pools_overlap():
    # Judge models 1-4 are also representative models; eight different models in total.
    shared = [f"x/model-{i}" for i in range(1, 6)]

    for seed in SEEDS:
        lineup = draw_lineup(
            CASE, shared[:4], shared + ["x/model-6", "x/model-7", "x/model-8"], seed=seed
        )

        assert len(set(models(lineup))) == 7
        assert lineup.spares[Pool.JUDGE] and lineup.spares[Pool.REPRESENTATIVE]


def test_overlapping_pools_without_room_for_spares_give_a_clear_error():
    # Seven different models in total: enough for the hearing, but no spare would be left.
    shared = [f"x/model-{i}" for i in range(1, 8)]

    with pytest.raises(LineupError, match=f"keeping at least {MIN_SPARES} spare in each pool"):
        draw_lineup(CASE, shared[:4], shared, seed=1)


def test_pools_with_too_few_different_models_give_a_clear_error():
    # Each pool is big enough alone, but together they hold only five different models.
    judges = [f"x/model-{i}" for i in range(1, 5)]

    with pytest.raises(LineupError, match="too few different models"):
        draw_lineup(CASE, judges, [*judges, "x/model-5"], seed=1)


def test_same_seed_gives_same_lineup():
    first = draw_lineup(CASE, JUDGES, REPRESENTATIVES, seed=1234)
    second = draw_lineup(CASE, JUDGES, REPRESENTATIVES, seed=1234)

    assert first == second


def test_different_seeds_give_different_lineups():
    # Seeds 1 and 2 were checked by hand to give different lineups with the default pools.
    first = draw_lineup(CASE, JUDGES, REPRESENTATIVES, seed=1)
    second = draw_lineup(CASE, JUDGES, REPRESENTATIVES, seed=2)

    assert models(first) != models(second)


def test_a_multi_mode_lineup_records_its_mode_and_seed():
    lineup = draw_lineup(CASE, JUDGES, REPRESENTATIVES, seed=7)

    assert lineup.mode is HearingMode.MULTI
    assert lineup.seed == 7


def test_seed_is_made_and_recorded_when_not_given():
    lineup = draw_lineup(CASE, JUDGES, REPRESENTATIVES)

    again = draw_lineup(CASE, JUDGES, REPRESENTATIVES, seed=lineup.seed)
    assert models(again) == models(lineup)


def test_spares_are_never_in_the_lineup():
    for seed in SEEDS:
        lineup = draw_lineup(CASE, JUDGES, REPRESENTATIVES, seed=seed)

        assert len(lineup.spares[Pool.JUDGE]) == len(JUDGES) - len(CASE.judges)
        assert len(lineup.spares[Pool.REPRESENTATIVE]) == len(REPRESENTATIVES) - len(
            CASE.representatives
        )
        for spares in lineup.spares.values():
            assert not set(spares) & set(models(lineup))


def test_a_spare_from_the_same_pool_replaces_a_failed_model():
    lineup = draw_lineup(CASE, JUDGES, REPRESENTATIVES, seed=1)
    for entity, spares in [
        (CASE.judges[0].key, lineup.spares[Pool.JUDGE]),
        (CASE.representatives[0].key, lineup.spares[Pool.REPRESENTATIVE]),
    ]:
        old = lineup.model_for(entity)

        substitution = lineup.substitute(entity, "timed out")

        assert substitution.old_model == old
        assert substitution.new_model == spares[0]
        assert lineup.model_for(entity) == spares[0]
        assert substitution in lineup.substitutions
        assert len(set(models(lineup))) == 7


def test_a_substitution_records_the_reason():
    lineup = draw_lineup(CASE, JUDGES, REPRESENTATIVES, seed=1)
    judge = CASE.judges[0].key

    substitution = lineup.substitute(judge, "timed out")

    assert substitution.entity_key == judge
    assert substitution.reason == "timed out"
    assert lineup.substitutions == [substitution]


def test_a_failed_model_is_never_used_again():
    lineup = draw_lineup(CASE, JUDGES, REPRESENTATIVES, seed=1)
    judge = CASE.judges[0].key
    first_model = lineup.model_for(judge)

    lineup.substitute(judge, "error")
    lineup.substitute(judge, "error again")  # 5 judge models: 3 used + 2 spares

    assert lineup.model_for(judge) != first_model
    with pytest.raises(LineupError, match="No usable spare left in the judge pool"):
        lineup.substitute(judge, "error a third time")


def test_too_small_judge_pool_gives_a_clear_error():
    with pytest.raises(LineupError, match=r"judge pool has 3 models; it needs at least 4"):
        draw_lineup(CASE, JUDGES[:3], REPRESENTATIVES, seed=1)


def test_too_small_representative_pool_gives_a_clear_error():
    with pytest.raises(LineupError, match=r"representative pool has 4 models; it needs at least 5"):
        draw_lineup(CASE, JUDGES, REPRESENTATIVES[:4], seed=1)


def test_repeated_ids_do_not_count_twice():
    with pytest.raises(LineupError, match="judge pool has 3 models"):
        draw_lineup(CASE, JUDGES[:3] + JUDGES[:1], REPRESENTATIVES, seed=1)


# --- One model per family ------------------------------------------------------------------

REAL_LOOKING_JUDGES = ["a/x", "b/y", "c/z", "d/w"]
REAL_LOOKING_REPRESENTATIVES = ["e/1", "f/2", "g/3", "h/4", "i/5"]


def test_family_is_the_part_before_the_slash():
    assert family("vendor/model-name") == "vendor"
    assert family("vendor/model:free") == "vendor"


def test_distinct_families_gives_seven_families():
    for seed in SEEDS:
        lineup = draw_lineup(
            CASE,
            REAL_LOOKING_JUDGES,
            REAL_LOOKING_REPRESENTATIVES,
            seed=seed,
            require_distinct_families=True,
        )

        assert len({family(m) for m in models(lineup)}) == 7


def test_distinct_families_steps_back_when_a_first_choice_blocks_the_rest():
    # If the judges took a, b and c, the representatives would be left with only e, f and g.
    # The only valid lineups give d/1 to a judge.
    judges = ["a/1", "b/1", "c/1", "d/1"]
    representatives = ["a/2", "b/2", "c/2", "e/1", "f/1", "g/1"]

    for seed in SEEDS:
        lineup = draw_lineup(
            CASE, judges, representatives, seed=seed, require_distinct_families=True
        )

        assert len({family(m) for m in models(lineup)}) == 7
        assert "d/1" in models(lineup)[: len(CASE.judges)]


def test_same_seed_gives_same_lineup_with_distinct_families():
    # Plain real-looking pools, and pools where the draw must step back. With seed 1 the judge
    # shuffle is b/1, c/1, a/1, d/1: taking the first three would leave the representatives
    # short of families, so the draw has to drop a/1 and take d/1 instead (checked by hand).
    for judges, representatives in [
        (REAL_LOOKING_JUDGES, REAL_LOOKING_REPRESENTATIVES),
        (["a/1", "b/1", "c/1", "d/1"], ["a/2", "b/2", "c/2", "e/1", "f/1", "g/1"]),
    ]:
        first = draw_lineup(CASE, judges, representatives, seed=1, require_distinct_families=True)
        second = draw_lineup(CASE, judges, representatives, seed=1, require_distinct_families=True)

        assert first == second

    assert models(first)[: len(CASE.judges)] == ["b/1", "c/1", "d/1"]
    assert first.spares[Pool.JUDGE] == ("a/1",)


def test_distinct_families_fails_clearly_when_the_pools_cannot_satisfy_it():
    judges = ["a/1", "b/1", "c/1", "d/1"]
    representatives = ["a/2", "b/2", "c/2", "d/2", "e/1"]  # only five families in total

    with pytest.raises(LineupError, match="different models from different families"):
        draw_lineup(CASE, judges, representatives, seed=1, require_distinct_families=True)

    # The same pools are fine when families may repeat.
    draw_lineup(CASE, judges, representatives, seed=1)


def test_distinct_families_fails_clearly_when_one_pool_has_too_few_families():
    judges = ["a/1", "a/2", "b/1", "b/2"]

    with pytest.raises(LineupError, match="judge pool covers 2 families; it needs at least 3"):
        draw_lineup(
            CASE, judges, REAL_LOOKING_REPRESENTATIVES, seed=1, require_distinct_families=True
        )


def test_a_spare_must_keep_the_families_distinct():
    # Three of the four judge models are drawn, one from each of a, b and c.
    # The only spare is the other "a" model.
    judges = ["a/1", "b/1", "c/1", "a/2"]

    for seed in SEEDS:
        lineup = draw_lineup(
            CASE, judges, REAL_LOOKING_REPRESENTATIVES, seed=seed, require_distinct_families=True
        )
        judge_models = {family(lineup.model_for(j.key)): j.key for j in CASE.judges}

        # Replacing the "b" judge with the "a" spare would repeat family a: refused.
        with pytest.raises(LineupError, match="No usable spare"):
            lineup.substitute(judge_models["b"], "error")

        # Replacing the "a" judge frees family a, so the "a" spare may take over.
        substitution = lineup.substitute(judge_models["a"], "error")
        assert family(substitution.new_model) == "a"
        assert len({family(m) for m in models(lineup)}) == 7


def test_model_for_an_unknown_entity_raises():
    lineup = draw_lineup(CASE, JUDGES, REPRESENTATIVES, seed=1)

    with pytest.raises(KeyError, match="nobody"):
        lineup.model_for("nobody")


# --- Single-model mode ---------------------------------------------------------------------

SINGLE = Settings.model_fields["single_models"].default
ABC = ["x/a", "x/b", "x/c"]


def test_single_mode_with_no_model_gives_everyone_the_first_entry():
    lineup = draw_single_lineup(CASE, ABC, seed=1)

    assert lineup.mode is HearingMode.SINGLE
    assert models(lineup) == ["x/a"] * (len(CASE.judges) + len(CASE.representatives))
    assert [a.entity_key for a in lineup.assignments] == [j.key for j in CASE.judges] + [
        r.key for r in CASE.representatives
    ]
    for assignment in lineup.assignments:
        is_judge = assignment.entity_key in {j.key for j in CASE.judges}
        assert assignment.pool is (Pool.JUDGE if is_judge else Pool.REPRESENTATIVE)


def test_single_mode_with_a_model_gives_everyone_that_model():
    lineup = draw_single_lineup(CASE, ABC, model="x/b", seed=1)

    assert set(models(lineup)) == {"x/b"}
    assert len(models(lineup)) == 7


def test_single_mode_spares_are_the_rest_of_the_list_in_order():
    lineup = draw_single_lineup(CASE, ABC, model="x/b", seed=1)

    assert lineup.spares[Pool.JUDGE] == ("x/a", "x/c")
    assert lineup.spares[Pool.REPRESENTATIVE] == ("x/a", "x/c")


def test_single_mode_refuses_a_model_not_in_the_list():
    with pytest.raises(LineupError, match=r"other/x is not in SINGLE_MODELS"):
        draw_single_lineup(CASE, ["x/a", "x/b"], model="other/x", seed=1)


def test_single_mode_needs_two_different_models():
    assert MIN_SINGLE_MODELS == 2
    with pytest.raises(LineupError, match=r"SINGLE_MODELS has 1 model; it needs at least 2"):
        draw_single_lineup(CASE, ["x/a", "x/a"], seed=1)
    with pytest.raises(LineupError, match=r"SINGLE_MODELS has 1 model; it needs at least 2"):
        draw_single_lineup(CASE, ["x/a"], seed=1)


def test_single_mode_makes_and_records_a_seed():
    assert isinstance(draw_single_lineup(CASE, ABC).seed, int)
    assert draw_single_lineup(CASE, ABC, seed=7).seed == 7


def test_single_mode_draws_from_the_demo_defaults():
    lineup = draw_single_lineup(CASE, SINGLE, seed=1)

    assert set(models(lineup)) == {SINGLE[0]}


async def test_single_mode_ignores_the_family_rule():
    settings = Settings(
        _env_file=None,
        hearing_mode=HearingMode.SINGLE,
        single_models=["vendor/a", "vendor/b"],
        require_distinct_families=True,
    )

    lineup = await lineup_from_settings(CASE, settings, seed=1)

    assert set(models(lineup)) == {"vendor/a"}
    assert not lineup.require_distinct_families


async def test_lineup_from_settings_is_multi_by_default():
    lineup = await lineup_from_settings(CASE, Settings(_env_file=None), seed=1)

    assert lineup.mode is HearingMode.MULTI
    assert lineup == draw_lineup(CASE, JUDGES, REPRESENTATIVES, seed=1)


async def test_the_setting_chooses_single_mode():
    settings = Settings(_env_file=None, hearing_mode=HearingMode.SINGLE)

    lineup = await lineup_from_settings(CASE, settings, seed=1)

    assert lineup.mode is HearingMode.SINGLE
    assert set(models(lineup)) == {SINGLE[0]}


async def test_the_mode_argument_wins_over_the_setting():
    settings = Settings(_env_file=None, hearing_mode=HearingMode.SINGLE)

    lineup = await lineup_from_settings(CASE, settings, mode=HearingMode.MULTI, seed=1)

    assert lineup.mode is HearingMode.MULTI


async def test_a_model_from_settings_in_single_mode():
    settings = Settings(_env_file=None, single_models=ABC)

    lineup = await lineup_from_settings(CASE, settings, mode=HearingMode.SINGLE, model="x/c")

    assert set(models(lineup)) == {"x/c"}


async def test_a_model_in_multi_mode_is_refused():
    with pytest.raises(LineupError, match="can only be chosen in single-model mode"):
        await lineup_from_settings(CASE, Settings(_env_file=None), model=JUDGES[0], seed=1)


async def test_the_single_list_is_not_needed_in_multi_mode():
    unused = ["other/single-1", "other/single-2"]  # in neither pool
    settings = Settings(_env_file=None, single_models=unused)

    lineup = await lineup_from_settings(CASE, settings, seed=1)

    assert lineup.mode is HearingMode.MULTI
    assert len(set(models(lineup))) == 7
    assert not set(unused) & set(models(lineup))


def test_single_mode_a_failed_speaker_alone_moves_to_the_next_model():
    lineup = draw_single_lineup(CASE, ABC, seed=1)
    advocate = CASE.representatives[0].key

    substitution = lineup.substitute(advocate, "timed out")

    assert lineup.model_for(advocate) == "x/b"
    others = [a.model for a in lineup.assignments if a.entity_key != advocate]
    assert others == ["x/a"] * 6
    assert lineup.substitutions == [substitution]
    assert (substitution.entity_key, substitution.old_model, substitution.new_model) == (
        advocate,
        "x/a",
        "x/b",
    )
    assert substitution.reason == "timed out"


def test_single_mode_the_chosen_model_is_skipped():
    lineup = draw_single_lineup(CASE, ABC, model="x/b", seed=1)
    judge = CASE.judges[0].key

    lineup.substitute(judge, "error")

    assert lineup.model_for(judge) == "x/a"


def test_single_mode_two_speakers_failing_on_the_chosen_model_both_move_to_the_next():
    lineup = draw_single_lineup(CASE, ABC, seed=1)
    judge, advocate = CASE.judges[0].key, CASE.representatives[0].key

    lineup.substitute(judge, "error")
    lineup.substitute(advocate, "error")

    assert lineup.model_for(judge) == "x/b"
    assert lineup.model_for(advocate) == "x/b"


def test_single_mode_a_model_that_failed_for_one_speaker_stays_open_to_another():
    lineup = draw_single_lineup(CASE, ABC, seed=1)
    first, second = CASE.representatives[0].key, CASE.representatives[1].key
    lineup.substitute(first, "error")  # a -> b
    lineup.substitute(first, "error again")  # b -> c: b failed for the first speaker only

    lineup.substitute(second, "error")

    assert lineup.model_for(first) == "x/c"
    assert lineup.model_for(second) == "x/b"


def test_single_mode_no_model_left_gives_a_clear_error():
    lineup = draw_single_lineup(CASE, ["x/a", "x/b"], seed=1)
    advocate = CASE.representatives[0].key
    lineup.substitute(advocate, "error")

    with pytest.raises(LineupError, match=f"No model left in SINGLE_MODELS.*for {advocate}"):
        lineup.substitute(advocate, "error again")


async def test_single_mode_a_switch_ignores_the_family_rule():
    settings = Settings(
        _env_file=None,
        hearing_mode=HearingMode.SINGLE,
        single_models=["vendor/a", "vendor/b"],
        require_distinct_families=True,
    )
    lineup = await lineup_from_settings(CASE, settings, seed=1)
    judge = CASE.judges[0].key

    lineup.substitute(judge, "error")

    assert lineup.model_for(judge) == "vendor/b"


def test_single_model_with_substitution_before_and_after_a_switch():
    lineup = draw_single_lineup(CASE, ABC, seed=1)
    assert not lineup.single_model_with_substitution

    lineup.substitute(CASE.judges[0].key, "error")

    assert lineup.single_model_with_substitution


def test_multi_mode_never_reports_single_model_with_substitution():
    lineup = draw_lineup(CASE, JUDGES, REPRESENTATIVES, seed=1)

    lineup.substitute(CASE.judges[0].key, "error")

    assert lineup.substitutions
    assert not lineup.single_model_with_substitution


# --- B70: a mode given as plain text -------------------------------------------------------


async def test_the_text_single_gives_a_single_model_lineup():
    lineup = await lineup_from_settings(CASE, Settings(_env_file=None), mode="single", seed=1)

    assert lineup.mode is HearingMode.SINGLE
    assert set(models(lineup)) == {SINGLE[0]}


async def test_the_text_single_with_a_listed_model():
    settings = Settings(_env_file=None, single_models=ABC)

    lineup = await lineup_from_settings(CASE, settings, mode="single", model="x/b", seed=1)

    assert lineup.mode is HearingMode.SINGLE
    assert set(models(lineup)) == {"x/b"}


async def test_the_text_multi_gives_a_multi_model_lineup():
    settings = Settings(_env_file=None, hearing_mode=HearingMode.SINGLE)

    lineup = await lineup_from_settings(CASE, settings, mode="multi", seed=1)

    assert lineup.mode is HearingMode.MULTI
    assert len(set(models(lineup))) == 7


async def test_an_unknown_mode_text_gives_a_clear_error():
    with pytest.raises(LineupError, match=r"Unknown hearing mode 'both'; allowed: multi, single"):
        await lineup_from_settings(CASE, Settings(_env_file=None), mode="both", seed=1)


def test_a_lineup_built_with_the_text_single_behaves_as_single_mode():
    drawn = draw_single_lineup(CASE, ABC, seed=1)
    lineup = Lineup(
        seed=drawn.seed,
        require_distinct_families=False,
        assignments=list(drawn.assignments),
        spares=drawn.spares,
        mode="single",
    )
    judge = CASE.judges[0].key

    assert lineup.mode is HearingMode.SINGLE
    lineup.substitute(judge, "error")
    assert lineup.model_for(judge) == "x/b"
    assert models(lineup).count("x/a") == 6  # the in-use rule did not apply
    assert lineup.single_model_with_substitution
