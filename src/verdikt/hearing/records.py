"""The record of one hearing: every speaker, every attempt, every switch and the plain count.

All records are frozen Pydantic models, so a finished hearing converts to plain data and back.
"""

from enum import StrEnum

from pydantic import BaseModel, ConfigDict

from verdikt.answers import ParseResult, Problem, VerdictCount
from verdikt.config import HearingMode
from verdikt.llm import FailureKind, Usage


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
    """What one model call used, as the client reported it.

    latency_s is the client's, for the attempt that answered (retry waits left out); the
    engine's own measure of the whole call is AttemptRecord.latency_s.
    """

    model: str
    input_tokens: int
    output_tokens: int
    cost_usd: float | None  # None: unknown (B23); it is left out of every total
    latency_s: float
    simulated: bool
    # How many times the client sent the request for this call, its own retries included.
    # Added after step 8, so it has a default: data saved without it reads back with 1.
    # Named client_attempts so it is not confused with the engine's own attempts (AttemptRecord).
    client_attempts: int = 1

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
            client_attempts=usage.client_attempts,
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
    # Measured by the engine, from the call to its end, the client's retry waits included.
    # The client's own latency, for the attempt that answered, is usage.latency_s (B12).
    latency_s: float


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
    cost_complete: bool = True  # False when any attempt's usage or cost is unknown


class HearingFailure(_Frozen):
    reason: FailureReason
    speaker_key: str
    message: str


class HearingResult(_Frozen):
    """Everything one hearing did. It converts to plain data and back (saved by storage/).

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
