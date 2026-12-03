"""Drawing a lineup: a seeded shuffle of the pools (multi-model) or one model for all (single)."""

import random
import secrets

from verdikt.case import Case
from verdikt.config import HearingMode
from verdikt.lineup.types import (
    MIN_SINGLE_MODELS,
    MIN_SPARES,
    Assignment,
    Lineup,
    LineupError,
    Pool,
    family,
)


def draw_single_lineup(
    case: Case,
    single_models: list[str],
    *,
    model: str | None = None,
    seed: int | None = None,
) -> Lineup:
    """Give every judge and representative in the case the same model (single-model mode).

    The model is the one passed in, which must be in the list, or else the list's first entry.
    The spares are the rest of the list, in order. With no seed, a random one is made; it is
    stored in the lineup either way. Raises LineupError, with the reason, when the list has
    fewer than MIN_SINGLE_MODELS different models or the model passed in is not in it.
    """
    if seed is None:
        seed = secrets.randbelow(2**32)
    single_models = list(dict.fromkeys(single_models))  # drop repeated ids, keep the order
    if len(single_models) < MIN_SINGLE_MODELS:
        count = f"{len(single_models)} model" + ("" if len(single_models) == 1 else "s")
        raise LineupError(
            f"SINGLE_MODELS has {count}; it needs at least {MIN_SINGLE_MODELS}"
            f" (1 for the hearing + {MIN_SPARES} spare)."
        )
    if model is None:
        model = single_models[0]
    elif model not in single_models:
        raise LineupError(f"{model} is not in SINGLE_MODELS, so it cannot be chosen.")

    assignments = [Assignment(judge.key, Pool.JUDGE, model) for judge in case.judges] + [
        Assignment(rep.key, Pool.REPRESENTATIVE, model) for rep in case.representatives
    ]
    spares = tuple(m for m in single_models if m != model)
    return Lineup(
        seed=seed,
        require_distinct_families=False,  # the family rule is for multi-model mode only
        assignments=assignments,
        # Every entity draws from the same list; both keys keep the record's shape.
        spares={Pool.JUDGE: spares, Pool.REPRESENTATIVE: spares},
        mode=HearingMode.SINGLE,
    )


def draw_lineup(
    case: Case,
    judge_pool: list[str],
    representative_pool: list[str],
    *,
    seed: int | None = None,
    require_distinct_families: bool = False,
) -> Lineup:
    """Pair every judge and representative in the case with a different model.

    With no seed, a random one is made. Either way it is stored in the lineup.
    Raises LineupError, with the reason, when the pools are too small.
    """
    if seed is None:
        seed = secrets.randbelow(2**32)
    judge_pool = list(dict.fromkeys(judge_pool))  # drop repeated ids, keep the order
    representative_pool = list(dict.fromkeys(representative_pool))
    judges_needed = len(case.judges)
    representatives_needed = len(case.representatives)

    _check_pool("judge", judge_pool, judges_needed, require_distinct_families)
    _check_pool(
        "representative", representative_pool, representatives_needed, require_distinct_families
    )
    if len(set(judge_pool) | set(representative_pool)) < judges_needed + representatives_needed:
        raise LineupError("The two pools together have too few different models.")

    rng = random.Random(seed)
    judge_order = rng.sample(judge_pool, len(judge_pool))
    representative_order = rng.sample(representative_pool, len(representative_pool))

    chosen = _choose(
        [(judge_order, judges_needed), (representative_order, representatives_needed)],
        require_distinct_families,
    )
    if chosen is None:
        rule = " from different families" if require_distinct_families else ""
        raise LineupError(
            f"The pools cannot give {judges_needed + representatives_needed} different models"
            f"{rule} while keeping at least {MIN_SPARES} spare in each pool."
        )

    judge_models, representative_models = chosen[:judges_needed], chosen[judges_needed:]
    assignments = [
        Assignment(judge.key, Pool.JUDGE, model)
        for judge, model in zip(case.judges, judge_models, strict=True)
    ] + [
        Assignment(rep.key, Pool.REPRESENTATIVE, model)
        for rep, model in zip(case.representatives, representative_models, strict=True)
    ]
    return Lineup(
        seed=seed,
        require_distinct_families=require_distinct_families,
        assignments=assignments,
        spares={
            Pool.JUDGE: tuple(m for m in judge_order if m not in chosen),
            Pool.REPRESENTATIVE: tuple(m for m in representative_order if m not in chosen),
        },
        mode=HearingMode.MULTI,
    )


def _check_pool(name: str, pool: list[str], needed: int, require_distinct_families: bool) -> None:
    """Fail early, with a clear message, when a pool cannot possibly be enough."""
    if len(pool) < needed + MIN_SPARES:
        raise LineupError(
            f"The {name} pool has {len(pool)} models; it needs at least {needed + MIN_SPARES}"
            f" ({needed} for the hearing + {MIN_SPARES} spare)."
        )
    families = {family(model) for model in pool}
    if require_distinct_families and len(families) < needed:
        raise LineupError(
            f"The {name} pool covers {len(families)} families; it needs at least {needed}"
            " because models must come from different families."
        )


def _choose(groups: list[tuple[list[str], int]], distinct_families: bool) -> list[str] | None:
    """Pick models for every group, in each group's shuffled order, or None if impossible.

    Each group is (shuffled pool, how many to take). The first combination found that keeps
    every model different (and every family different, if asked) and leaves at least MIN_SPARES
    spare in each pool wins. Because the pools are shuffled by the seed, that first combination is
    the seeded draw. When the first choices would make the later ones impossible (for example a
    judge taking the only model of a family the representatives need), it steps back and tries
    the next option, so a valid lineup is found whenever one exists.
    """
    chosen: list[str] = []

    def fill(group: int, start: int, still_needed: int) -> bool:
        if still_needed == 0:
            if group + 1 < len(groups):
                return fill(group + 1, 0, groups[group + 1][1])
            return _every_pool_keeps_a_spare(groups, chosen)
        pool = groups[group][0]
        for i in range(start, len(pool)):
            model = pool[i]
            if model in chosen:
                continue
            if distinct_families and family(model) in {family(m) for m in chosen}:
                continue
            chosen.append(model)
            if fill(group, i + 1, still_needed - 1):
                return True
            chosen.pop()
        return False

    return chosen if fill(0, 0, groups[0][1]) else None


def _every_pool_keeps_a_spare(groups: list[tuple[list[str], int]], chosen: list[str]) -> bool:
    """True when every pool still has at least MIN_SPARES models that were not chosen."""
    return all(sum(model not in chosen for model in pool) >= MIN_SPARES for pool, _ in groups)
