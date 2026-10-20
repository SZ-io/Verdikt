"""Print sample lineups: which model would speak for whom. Offline and free.

Run with: uv run python -m verdikt.lineup_demo

It uses the default (fake) pools and never reads the live catalog, so it needs no internet.
"""

from verdikt.case import CASE
from verdikt.config import Settings
from verdikt.lineup import Lineup, Pool, draw_lineup

LABELS = {rep.key: f"{rep.name} ({rep.seat.value})" for rep in CASE.representatives} | {
    judge.key: f"Judge, method of {judge.name}" for judge in CASE.judges
}


def show(lineup: Lineup) -> None:
    print(f"Seed {lineup.seed}")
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


if __name__ == "__main__":
    main()
