"""The hearing engine: run one hearing of the case, from a drawn lineup to the count.

The case pack's sequence: each advocate writes one argument on their own, from the case file
only; then each judge reads the case file and every argument and writes one ruling, never
seeing another ruling. Advocates run in parallel, then judges run in parallel.

Each speaker's turn is: call the model, check the answer; an answer that cannot be read gets one
repair request on the same model and is checked again; if it still fails, or the call fails,
the speaker moves to a spare model, starting again from the original messages. A speaker uses
at most MAX_MODELS_PER_SPEAKER models. A refused key or used-up credit stops the hearing, since
every model shares the key.

An advocate with no valid argument fails the hearing (each judge needs all four). A judge with no
valid ruling counts as "not given" and the hearing finishes. The rulings are never merged: the
record holds each one and a plain count.

The caller passes in the model client and a freshly drawn lineup, and gets back a record of
everything that happened. Progress is reported as it happens through a plain function, `emit`,
which the engine calls and never waits on. Nothing is kept between hearings.
"""

import logging
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from verdikt.answers import ParseResult, Problem, VerdictCount
from verdikt.config import HearingMode
from verdikt.llm import FailureKind, Usage

log = logging.getLogger(__name__)

# The most models one speaker may use in a hearing: the first, then one spare.
MAX_MODELS_PER_SPEAKER = 2

# The reason recorded when an answer still cannot be read after its repair.
UNREADABLE_AFTER_REPAIR = "unreadable answer after repair"


# --- Records -------------------------------------------------------------------------------


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True)


class Role(StrEnum):
    ADVOCATE = "advocate"
    JUDGE = "judge"


class Purpose(StrEnum):
    FIRST = "first"  # the speaker's own messages
    REPAIR = "repair"  # the same messages, the broken reply and a repair request


class Outcome(StrEnum):
    OK = "ok"  # the answer was read back without errors
    CALL_FAILED = "call_failed"  # the model call failed (an LLMError)
    UNREADABLE = "unreadable"  # the call worked but the answer has errors
    CANCELLED = "cancelled"  # the hearing stopped while this attempt was running


class SpeakerStatus(StrEnum):
    GIVEN = "given"  # a valid argument or ruling
    NOT_GIVEN = "not_given"  # every allowed model failed
    CANCELLED = "cancelled"  # the hearing stopped while this speaker was running
    NOT_RUN = "not_run"  # the hearing stopped before this speaker started


class HearingStatus(StrEnum):
    FINISHED = "finished"
    FAILED = "failed"


class FailureReason(StrEnum):
    ADVOCATE_WITHOUT_ARGUMENT = "advocate_without_argument"
    AUTH = "auth"
    CREDIT = "credit"


class UsageRecord(_Frozen):
    """What one model call used, as the client reported it."""

    model: str
    input_tokens: int
    output_tokens: int
    cost_usd: float
    latency_s: float
    simulated: bool

    @classmethod
    def of(cls, usage: Usage | None) -> "UsageRecord | None":
        if usage is None:
            return None
        return cls(
            model=usage.model,
            input_tokens=usage.input_tokens,
            output_tokens=usage.output_tokens,
            cost_usd=usage.cost_usd,
            latency_s=usage.latency_s,
            simulated=usage.simulated,
        )


class AttemptRecord(_Frozen):
    """One call to a model for one speaker. Usage None means unknown (never reported)."""

    number: int  # counted per speaker from 1, across models
    model: str
    purpose: Purpose
    outcome: Outcome
    failure_kind: FailureKind | None = None
    error: str | None = None  # the client's message for a failed call (never holds the key)
    problems: tuple[Problem, ...] = ()  # the errors of an unreadable answer
    text: str | None = None  # the full reply, when one arrived (ok or unreadable)
    usage: UsageRecord | None = None
    latency_s: float  # measured by the engine, from the call to its end


class SwitchRecord(_Frozen):
    """A speaker moved from a failed model to a spare."""

    speaker_key: str
    old_model: str
    new_model: str
    reason: str


class SpeakerRecord(_Frozen):
    key: str
    role: Role
    starting_model: str
    final_model: str
    status: SpeakerStatus
    attempts: tuple[AttemptRecord, ...] = ()
    raw_text: str | None = None  # the accepted reply, exactly as the model wrote it
    result: ParseResult | None = None  # the accepted reply, checked
    argument_order: tuple[str, ...] | None = None  # judges: the advocates' keys, in reading order
    gave_up_reason: str | None = None
    input_tokens: int = 0  # known usage only
    output_tokens: int = 0
    cost_usd: float = 0.0
    cost_complete: bool = True  # False when any attempt's usage is unknown


class HearingFailure(_Frozen):
    reason: FailureReason
    speaker_key: str
    message: str


class HearingResult(_Frozen):
    """Everything one hearing did. It converts to plain data and back (for saving, step 9).

    There is no overall verdict: each judge's ruling stays in its own speaker record, and the
    count is a plain descriptive count, only for a finished hearing.
    """

    status: HearingStatus
    failure: HearingFailure | None = None
    case_id: str
    mode: HearingMode
    seed: int
    prompt_version: str
    switches: tuple[SwitchRecord, ...] = ()
    single_model_with_substitution: bool
    speakers: tuple[SpeakerRecord, ...]
    count: VerdictCount | None = None
    total_input_tokens: int
    total_output_tokens: int
    total_cost_usd: float
    cost_complete: bool

    def speaker(self, key: str) -> SpeakerRecord:
        for record in self.speakers:
            if record.key == key:
                return record
        raise KeyError(key)


# --- Events --------------------------------------------------------------------------------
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
