"""The events a hearing reports as it runs, one per step, in the order they happened."""

from typing import Annotated, Literal

from pydantic import Field

from verdikt.answers import ARGUMENT_MODEL, Problem, VerdictCount
from verdikt.config import HearingMode
from verdikt.hearing.records import (
    HearingFailure,
    HearingResult,
    Outcome,
    Purpose,
    UsageRecord,
    _Frozen,
)
from verdikt.llm import FailureKind

# One event per step, in the order it happened. A reader shows "text" live, tagged with its
# attempt, and drops that attempt's text when "attempt_failed" arrives for it.


class HearingStarted(_Frozen):
    type: Literal["hearing_started"] = "hearing_started"
    mode: HearingMode
    seed: int
    prompt_version: str
    models: dict[str, str]  # each speaker's starting model


class AttemptStarted(_Frozen):
    type: Literal["attempt_started"] = "attempt_started"
    speaker_key: str
    attempt: int
    model: str
    purpose: Purpose


class TextPiece(_Frozen):
    type: Literal["text"] = "text"
    speaker_key: str
    attempt: int
    text: str


class AttemptFinished(_Frozen):
    type: Literal["attempt_finished"] = "attempt_finished"
    speaker_key: str
    attempt: int
    usage: UsageRecord | None


class AttemptFailed(_Frozen):
    type: Literal["attempt_failed"] = "attempt_failed"
    speaker_key: str
    attempt: int
    outcome: Outcome
    failure_kind: FailureKind | None = None
    problems: tuple[Problem, ...] = ()
    usage: UsageRecord | None = None


class RepairRequested(_Frozen):
    type: Literal["repair_requested"] = "repair_requested"
    speaker_key: str
    attempt: int  # the repair's own attempt number
    problems: tuple[Problem, ...]


class Switched(_Frozen):
    type: Literal["substitution"] = "substitution"
    speaker_key: str
    old_model: str
    new_model: str
    reason: str


class ArgumentDone(_Frozen):
    type: Literal["argument_done"] = "argument_done"
    speaker_key: str
    given: bool
    # The accepted, checked argument when given (#101), checked again on every load; None when
    # not given, and in events written before the field existed.
    answer: ARGUMENT_MODEL | None = None


class RulingDone(_Frozen):
    type: Literal["ruling_done"] = "ruling_done"
    speaker_key: str
    verdict: str | None  # None: not given


class CountReady(_Frozen):
    type: Literal["count"] = "count"
    count: VerdictCount


class HearingFinished(_Frozen):
    type: Literal["hearing_finished"] = "hearing_finished"
    result: HearingResult


class HearingFailed(_Frozen):
    type: Literal["hearing_failed"] = "hearing_failed"
    failure: HearingFailure
    result: HearingResult


HearingEvent = Annotated[
    HearingStarted
    | AttemptStarted
    | TextPiece
    | AttemptFinished
    | AttemptFailed
    | RepairRequested
    | Switched
    | ArgumentDone
    | RulingDone
    | CountReady
    | HearingFinished
    | HearingFailed,
    Field(discriminator="type"),
]
