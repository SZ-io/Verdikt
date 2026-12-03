"""Counting the rulings per verdict: a plain count, never a merged or majority verdict."""

from collections.abc import Iterable

from pydantic import BaseModel, ConfigDict

from verdikt.answers.results import ParseResult
from verdikt.outputs import JUDGE_FORMAT

COUNT_LABEL = "Count of rulings (not the court's verdict)"


class VerdictCount(BaseModel):
    """How many rulings gave each verdict. A plain count: never a merged or majority verdict."""

    model_config = ConfigDict(frozen=True)

    counts: dict[str, int]  # every allowed verdict, in the case's order, zeros included
    not_given: int  # rulings that failed to read, or never came
    label: str = COUNT_LABEL

    def __str__(self) -> str:
        parts = [f"{number} {choice.lower()}" for choice, number in self.counts.items()]
        return ", ".join([*parts, f"{self.not_given} not given"])


def count_verdicts(results: Iterable[ParseResult | None]) -> VerdictCount:
    """Count rulings per allowed verdict. A failed or missing (None) ruling is not given."""
    choice_section = next(section for section in JUDGE_FORMAT.sections if section.choices)
    counts = dict.fromkeys(choice_section.choices, 0)
    not_given = 0
    for result in results:
        if result is not None and result.format_name != JUDGE_FORMAT.name:
            raise ValueError(f"Only rulings can be counted, not {result.format_name!r}.")
        if result is None or result.answer is None:
            not_given += 1
        else:
            counts[getattr(result.answer, choice_section.key)] += 1
    return VerdictCount(counts=counts, not_given=not_given)
