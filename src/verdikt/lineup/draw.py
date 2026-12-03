"""Choose which model speaks for which entity in one hearing (the "lineup").

A hearing runs in one of two modes.

Multi-model: every entity in the case (each representative and each judge) gets its own model,
and no model is used twice. Judges are drawn from the judge pool, representatives from the
representative pool. Models left over in each pool are spares: if a model fails during a
hearing, a spare from the same pool takes over, and the swap is recorded. The draw is a shuffle
driven by a seed (a number). The same seed and pools always give the same lineup, so a hearing
can be reproduced.

Single-model: every entity gets the same model, chosen from the SINGLE_MODELS list. The rest of
the list, in order, are the spares: if the model fails for one entity, that entity alone moves
to the next model in the list, and the swap is recorded. A seed is still made and recorded.

This module never names a model or an entity: model ids come from settings and entities come
from the case.

Optionally, the pools are first checked against OpenRouter's live list of models, so a model
that has been retired is not drawn. If the list cannot be read, the pools are used as they are.
"""

import asyncio
import logging
import random
import secrets
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from enum import Enum

from verdikt.case import Case
from verdikt.config import HearingMode, Settings
from verdikt.llm import LLMError, fetch_model_ids

log = logging.getLogger(__name__)

# How many unused models each pool must keep, so a failed model can always be replaced.
MIN_SPARES = 1

# Single-model mode: the chosen model plus at least one spare.
MIN_SINGLE_MODELS = 1 + MIN_SPARES


class Pool(Enum):
    JUDGE = "judge"
    REPRESENTATIVE = "representative"


@dataclass(frozen=True)
class Assignment:
    entity_key: str  # a representative's or judge's key from the case
    pool: Pool
    model: str


@dataclass(frozen=True)
class Substitution:
    """A record that a failed model was replaced by a spare during a hearing."""

    entity_key: str
    old_model: str
    new_model: str
    reason: str


class LineupError(Exception):
    """The pools cannot give a valid lineup, or no spare is left. The message says why."""


def family(model: str) -> str:
    """The part of a model id before the "/", usually the company, e.g. "vendor" in "vendor/x"."""
    return model.split("/", 1)[0]


@dataclass
class Lineup:
    seed: int
    require_distinct_families: bool
    assignments: list[Assignment]
    spares: dict[Pool, tuple[str, ...]]  # in draw order; never part of the starting lineup
    substitutions: list[Substitution] = field(default_factory=list)
    mode: HearingMode = HearingMode.MULTI

    def __post_init__(self) -> None:
        # Always hold the enum, even when built with the text "single" (B70).
        self.mode = HearingMode(self.mode)

    def model_for(self, entity_key: str) -> str:
        return self._assignment(entity_key).model

    @property
    def single_model_with_substitution(self) -> bool:
        """True for a single-model lineup in which at least one entity moved to another model.

        Worked out from the mode and the swaps, never stored, so it cannot disagree with them.
        """
        return self.mode == HearingMode.SINGLE and bool(self.substitutions)

    def substitute(self, entity_key: str, reason: str) -> Substitution:
        """Give this entity the next usable spare, and record the swap.

        Multi-model mode: the next spare from the entity's own pool that is not in the lineup,
        has not failed before, and (when families must be distinct) does not share a family
        with any of the other entities' models.

        Single-model mode: the next model in the list that has not failed for this entity.
        The other entities keep their model, so the same model may be in use many times.
        """
        current = self._assignment(entity_key)
        if self.mode == HearingMode.SINGLE:
            model = self._next_single_spare(current)
        else:
            model = self._next_multi_spare(current)

        index = self.assignments.index(current)
        self.assignments[index] = Assignment(entity_key, current.pool, model)
        substitution = Substitution(entity_key, current.model, model, reason)
        self.substitutions.append(substitution)
        return substitution

    def _next_multi_spare(self, current: Assignment) -> str:
        in_use = {a.model for a in self.assignments}
        failed = {s.old_model for s in self.substitutions} | {current.model}
        other_families = {family(a.model) for a in self.assignments if a is not current}

        for model in self.spares[current.pool]:
            if model in in_use or model in failed:
                continue
            if self.require_distinct_families and family(model) in other_families:
                continue
            return model
        raise LineupError(
            f"No usable spare left in the {current.pool.value} pool to replace"
            f" {current.model} for {current.entity_key}."
        )

    def _next_single_spare(self, current: Assignment) -> str:
        # Only this entity's own failures count: a model that failed for another entity
        # (often a passing error) may still be tried here.
        own = [s for s in self.substitutions if s.entity_key == current.entity_key]
        failed = {s.old_model for s in own} | {current.model}
        for model in self.spares[current.pool]:
            if model not in failed:
                return model
        raise LineupError(
            f"No model left in SINGLE_MODELS to replace {current.model} for {current.entity_key}."
        )

    def _assignment(self, entity_key: str) -> Assignment:
        for assignment in self.assignments:
            if assignment.entity_key == entity_key:
                return assignment
        raise KeyError(entity_key)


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


# --- Live catalog --------------------------------------------------------------------------


class ModelCatalog:
    """Remembers OpenRouter's list of model ids for a while, so it is not fetched every hearing.

    The app creates one when it starts (main.py) and passes it to every lineup; there is no
    catalog shared at module level (B11).
    """

    def __init__(
        self,
        fetch: Callable[[], Awaitable[set[str]]] = fetch_model_ids,
        ttl_s: float = 3600.0,
        clock: Callable[[], float] = time.monotonic,  # tests pass a fake clock
    ):
        self._fetch = fetch
        self._ttl_s = ttl_s
        self._clock = clock
        self._ids: set[str] | None = None
        self._fetched_at = 0.0
        # Hearings that start together share one refresh: one caller fetches, the others wait
        # on the lock and then use what that fetch gave, even if it failed.
        self._lock = asyncio.Lock()
        self._fetches = 0  # how many fetches have ended

    async def model_ids(self) -> set[str] | None:
        """The listed model ids, or None if the list has never been read successfully.

        A fresh copy is fetched at most once per ttl_s, and only once for callers asking
        together. If a refresh fails, the last good copy is kept, and a later call tries again.
        """
        if self._fresh():
            return self._ids
        fetches_before = self._fetches
        async with self._lock:
            if self._fetches != fetches_before or self._fresh():
                return self._ids  # another caller fetched while this one waited
            try:
                self._ids = await self._fetch()
                self._fetched_at = self._clock()
            except LLMError as exc:
                log.warning("%s; using the last known list or the configured pools", exc)
            finally:
                # Counted when the fetch ends, so every caller that was waiting sees it.
                self._fetches += 1
        return self._ids

    def _fresh(self) -> bool:
        return self._ids is not None and self._clock() - self._fetched_at < self._ttl_s


async def lineup_from_settings(
    case: Case,
    settings: Settings,
    *,
    mode: HearingMode | str | None = None,
    model: str | None = None,
    seed: int | None = None,
    catalog: ModelCatalog | None = None,
) -> Lineup:
    """Draw a lineup from settings, checked against the live catalog if enabled.

    The mode is the one passed in (the enum or its text, such as "single"), or else
    settings.hearing_mode; unknown text raises LineupError. A model may be passed only in
    single-model mode; it must be in SINGLE_MODELS and, when the catalog is checked, listed
    there. Only the lists the mode uses are checked against the catalog. Raises LineupError,
    with the reason. With the catalog check on, the caller must pass its catalog: there is no
    shared default, so a missing one raises ValueError.
    """
    if settings.check_catalog and catalog is None:
        raise ValueError("The catalog check is on, but no catalog was passed.")
    mode = _as_mode(mode) if mode is not None else settings.hearing_mode
    if mode == HearingMode.SINGLE:
        return await _single_lineup_from_settings(case, settings, model, seed, catalog)
    if model is not None:
        raise LineupError(
            f"A model ({model}) can only be chosen in single-model mode, not in multi-model mode."
        )

    judge_pool = settings.judge_models
    representative_pool = settings.representative_models

    if settings.check_catalog:
        listed = await catalog.model_ids()
        if listed is None:
            log.warning("Model catalog unavailable; using the configured pools as they are")
        else:
            judge_pool = _only_listed("judge pool", judge_pool, listed)
            representative_pool = _only_listed("representative pool", representative_pool, listed)

    return draw_lineup(
        case,
        judge_pool,
        representative_pool,
        seed=seed,
        require_distinct_families=settings.require_distinct_families,
    )


async def _single_lineup_from_settings(
    case: Case,
    settings: Settings,
    model: str | None,
    seed: int | None,
    catalog: ModelCatalog | None,
) -> Lineup:
    single_models = settings.single_models
    if model is not None and model not in single_models:
        raise LineupError(f"{model} is not in SINGLE_MODELS, so it cannot be chosen.")

    if settings.check_catalog:
        listed = await catalog.model_ids()
        if listed is None:
            log.warning("Model catalog unavailable; using SINGLE_MODELS as it is")
        else:
            single_models = _only_listed("SINGLE_MODELS", single_models, listed)
            if model is not None and model not in single_models:
                raise LineupError(
                    f"{model} cannot be chosen: the model catalog does not list it any more."
                )

    # The size of the (checked) list is checked by the draw itself.
    return draw_single_lineup(case, single_models, model=model, seed=seed)


def _as_mode(mode: HearingMode | str) -> HearingMode:
    """The mode as the enum; plain text such as "single" is accepted (B70)."""
    try:
        return HearingMode(mode)
    except ValueError:
        allowed = ", ".join(m.value for m in HearingMode)
        raise LineupError(f"Unknown hearing mode {mode!r}; allowed: {allowed}.") from None


def _only_listed(name: str, models: list[str], listed: set[str]) -> list[str]:
    missing = [model for model in models if model not in listed]
    if missing:
        log.warning("Dropping %s models not in the catalog: %s", name, ", ".join(missing))
    return [model for model in models if model in listed]
