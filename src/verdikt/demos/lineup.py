"""Print sample lineups: which model would speak for whom. Offline and free.

Run with: uv run python -m verdikt.demos.lineup

It uses the default (fake) pools and single-model list, and never reads the live catalog, so it
needs no internet. It shows both modes: multi-model and single-model.
"""

from verdikt.case import CASE
from verdikt.config import Settings
from verdikt.lineup import Lineup, Pool, draw_lineup, draw_single_lineup

LABELS = {rep.key: f"{rep.name} ({rep.seat.value})" for rep in CASE.representatives} | {
    judge.key: judge.label for judge in CASE.judges
}


def show(lineup: Lineup) -> None:
    print(f"Mode {lineup.mode.value}, seed {lineup.seed}")
    for assignment in lineup.assignments:
        print(f"  {LABELS[assignment.entity_key]:<40} {assignment.model}")
    for pool in Pool:
        print(f"  Spare {pool.value} models: {', '.join(lineup.spares[pool])}")
    print()


def main() -> None:
    settings = Settings(_env_file=None)
    judges, representatives = settings.judge_models, settings.representative_models
    print(f"Judge pool: {len(judges)} models. Representative pool: {len(representatives)}.\n")

    print("== The same seed always gives the same lineup ==")
    lineup = draw_lineup(CASE, judges, representatives, seed=1)
    show(lineup)

    print("== A different seed gives a different lineup ==")
    show(draw_lineup(CASE, judges, representatives, seed=2))

    print("== A model fails during the hearing; a spare from the same pool takes over ==")
    first_judge = CASE.judges[0].key
    swap = lineup.substitute(first_judge, "no answer after 3 attempts")
    print(f"  {LABELS[first_judge]}: {swap.old_model} -> {swap.new_model}")
    print(f"  Reason recorded: {swap.reason}\n")

    print("== One model per family (made-up ids, the family is the part before '/') ==")
    show(
        draw_lineup(
            CASE,
            ["a/x", "b/y", "c/z", "d/w"],
            ["e/1", "f/2", "g/3", "h/4", "i/5"],
            seed=1,
            require_distinct_families=True,
        )
    )

    single_models = settings.single_models
    print(f"== Single-model mode: every speaker uses the first of {len(single_models)} models ==")
    single = draw_single_lineup(CASE, single_models, seed=1)
    show(single)

    print("== Single-model mode: a model fails; that speaker alone moves to the next one ==")
    first_advocate = CASE.representatives[0].key
    swap = single.substitute(first_advocate, "no answer after 3 attempts")
    print(f"  {LABELS[first_advocate]}: {swap.old_model} -> {swap.new_model}")
    print(f"  The other speakers keep {swap.old_model}.")
    print(f"  Single-model with substitution: {single.single_model_with_substitution}\n")


if __name__ == "__main__":
    main()
