"""What a lineup is: who speaks with which model, the spares, and the record of every swap.

A Lineup also knows how to give an entity its next spare (substitute), in either mode.
"""

from dataclasses import dataclass, field
from enum import Enum

from verdikt.config import HearingMode

# How many unused models each pool must keep, so a failed model can always be replaced.
# Single-model mode needs the chosen model plus this many spares: MIN_SINGLE_MODELS, defined in
# config.py so settings can refuse a short SINGLE_MODELS at startup (B87).
MIN_SPARES = 1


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
