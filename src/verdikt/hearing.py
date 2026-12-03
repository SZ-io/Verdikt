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

import asyncio
import contextlib
import logging
import random
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from verdikt.answers import ParseResult, Problem, VerdictCount, count_verdicts, parse
from verdikt.case import CASE, Case
from verdikt.config import HearingMode
from verdikt.lineup import Lineup, LineupError
from verdikt.llm import FailureKind, LLMClient, LLMError, Message, Usage
from verdikt.outputs import OutputFormat
from verdikt.prompts import (
    FORMATS,
    LIMITS,
    PROMPT_VERSION,
    Argument,
    Turn,
    advocate_messages,
    argument_from,
    judge_messages,
    repair_messages,
)

log = logging.getLogger(__name__)

# The most models one speaker may use in a hearing: the first, then one spare.
MAX_MODELS_PER_SPEAKER = 2

# The ruling section that holds the verdict: the one with fixed choices.
_VERDICT_KEY = next(section.key for section in FORMATS[Turn.RULING].sections if section.choices)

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


# --- The engine ----------------------------------------------------------------------------


def _ignore(event: HearingEvent) -> None:
    pass


async def run_hearing(
    client: LLMClient,
    lineup: Lineup,
    *,
    case: Case = CASE,
    emit: Callable[[HearingEvent], None] = _ignore,
) -> HearingResult:
    """Run one hearing and return its record. Model failures never escape as exceptions.

    The lineup must be freshly drawn for this hearing: switches to spares are recorded in it.
    emit is called for every event, one at a time, and must return at once; the engine never
    waits on it, and an error it raises is logged and ignored. A lineup that does not cover
    every speaker of the case raises ValueError before any call.
    """
    return await _Hearing(client, lineup, case, emit).run()


@dataclass
class _Speaker:
    """One speaker's record while the hearing runs; frozen into a SpeakerRecord at the end."""

    key: str
    role: Role
    turn: Turn
    starting_model: str
    messages: list[Message] = field(default_factory=list)  # the original messages
    attempts: list[AttemptRecord] = field(default_factory=list)
    status: SpeakerStatus = SpeakerStatus.NOT_RUN
    raw_text: str | None = None
    result: ParseResult | None = None
    argument_order: tuple[str, ...] | None = None
    gave_up_reason: str | None = None

    @property
    def fmt(self) -> OutputFormat:
        return FORMATS[self.turn]

    def freeze(self, final_model: str) -> SpeakerRecord:
        known = [a.usage for a in self.attempts if a.usage is not None]
        return SpeakerRecord(
            key=self.key,
            role=self.role,
            starting_model=self.starting_model,
            final_model=final_model,
            status=self.status,
            attempts=tuple(self.attempts),
            raw_text=self.raw_text,
            result=self.result,
            argument_order=self.argument_order,
            gave_up_reason=self.gave_up_reason,
            input_tokens=sum(u.input_tokens for u in known),
            output_tokens=sum(u.output_tokens for u in known),
            cost_usd=sum(u.cost_usd for u in known),
            cost_complete=len(known) == len(self.attempts),
        )


class _StopHearing(Exception):
    """A refused key or used-up credit: no model can help, so the hearing stops."""

    def __init__(self, failure: HearingFailure):
        super().__init__(failure.message)
        self.failure = failure


class _AdvocateFailed(Exception):
    """An advocate has no valid argument, so the judges cannot be given all of them."""

    def __init__(self, failure: HearingFailure):
        super().__init__(failure.message)
        self.failure = failure


class _Hearing:
    def __init__(
        self,
        client: LLMClient,
        lineup: Lineup,
        case: Case,
        emit: Callable[[HearingEvent], None],
    ):
        self._client = client
        self._lineup = lineup
        self._case = case
        self._raw_emit = emit
        self._emit_failed = False
        self._switches_before = len(lineup.substitutions)
        try:
            self._advocates = [
                _Speaker(rep.key, Role.ADVOCATE, Turn.ARGUMENT, lineup.model_for(rep.key))
                for rep in case.representatives
            ]
            self._judges = [
                _Speaker(judge.key, Role.JUDGE, Turn.RULING, lineup.model_for(judge.key))
                for judge in case.judges
            ]
        except KeyError as exc:
            raise ValueError(f"The lineup has no model for speaker {exc}.") from None

    # --- The two phases ----------------------------------------------------------------

    async def run(self) -> HearingResult:
        speakers = self._advocates + self._judges
        self._emit(
            HearingStarted(
                mode=self._lineup.mode,
                seed=self._lineup.seed,
                prompt_version=PROMPT_VERSION,
                models={s.key: s.starting_model for s in speakers},
            )
        )
        failure = await self._phase(self._advocates)
        if failure is None:
            self._prepare_judges()
            failure = await self._phase(self._judges)

        if failure is not None:
            result = self._result(HearingStatus.FAILED, failure, count=None)
            self._emit(HearingFailed(failure=failure, result=result))
            return result
        count = count_verdicts(judge.result for judge in self._judges)
        self._emit(CountReady(count=count))
        result = self._result(HearingStatus.FINISHED, None, count)
        self._emit(HearingFinished(result=result))
        return result

    async def _phase(self, speakers: list[_Speaker]) -> HearingFailure | None:
        """Run the speakers in parallel; the first stop cancels the others at once."""
        failure: HearingFailure | None = None
        try:
            async with asyncio.TaskGroup() as group:
                for speaker in speakers:
                    group.create_task(self._run_speaker(speaker))
        except* _StopHearing as stops:
            failure = stops.exceptions[0].failure  # a stop outranks a failed advocate
        except* _AdvocateFailed as failed:
            failure = failure or failed.exceptions[0].failure
        return failure

    def _prepare_judges(self) -> None:
        """Give each judge every argument, rebuilt, in that judge's own seeded order."""
        arguments = {a.key: argument_from(a.key, a.result) for a in self._advocates}
        judges = {judge.key: judge for judge in self._case.judges}
        for speaker in self._judges:
            order = judge_argument_order(self._lineup.seed, speaker.key, list(arguments))
            speaker.argument_order = tuple(order)
            ordered: list[Argument] = [arguments[key] for key in order]
            speaker.messages = judge_messages(judges[speaker.key], ordered, self._case)

    # --- One speaker -------------------------------------------------------------------

    async def _run_speaker(self, speaker: _Speaker) -> None:
        if speaker.role is Role.ADVOCATE:
            rep = next(r for r in self._case.representatives if r.key == speaker.key)
            speaker.messages = advocate_messages(rep, self._case)
        try:
            await self._turn(speaker)
        except asyncio.CancelledError:
            speaker.status = SpeakerStatus.CANCELLED
            raise
        except _StopHearing as stop:
            speaker.status = SpeakerStatus.NOT_GIVEN
            speaker.gave_up_reason = stop.failure.reason.value
            raise

        given = speaker.status is SpeakerStatus.GIVEN
        if speaker.role is Role.JUDGE:
            verdict = speaker.result.data[_VERDICT_KEY] if given else None
            self._emit(RulingDone(speaker_key=speaker.key, verdict=verdict))
            return
        self._emit(ArgumentDone(speaker_key=speaker.key, given=given))
        if not given:
            raise _AdvocateFailed(
                HearingFailure(
                    reason=FailureReason.ADVOCATE_WITHOUT_ARGUMENT,
                    speaker_key=speaker.key,
                    message=f"{speaker.key} has no valid argument: {speaker.gave_up_reason}",
                )
            )

    async def _turn(self, speaker: _Speaker) -> None:
        """Up to MAX_MODELS_PER_SPEAKER models, each with one repair; sets the status."""
        for models_used in range(1, MAX_MODELS_PER_SPEAKER + 1):
            model = self._lineup.model_for(speaker.key)
            reason = await self._try_model(speaker, model)
            if reason is None:
                speaker.status = SpeakerStatus.GIVEN
                return
            if models_used == MAX_MODELS_PER_SPEAKER:
                speaker.gave_up_reason = (
                    f"{reason}; the limit of {MAX_MODELS_PER_SPEAKER} models was reached"
                )
                break
            try:
                switch = self._lineup.substitute(speaker.key, reason)
            except LineupError as exc:  # no spare left: the same as reaching the limit
                speaker.gave_up_reason = f"{reason}; {exc}"
                break
            self._emit(
                Switched(
                    speaker_key=speaker.key,
                    old_model=switch.old_model,
                    new_model=switch.new_model,
                    reason=switch.reason,
                )
            )
        speaker.status = SpeakerStatus.NOT_GIVEN

    async def _try_model(self, speaker: _Speaker, model: str) -> str | None:
        """One model: the first try, then one repair. None when the answer is valid,
        otherwise the reason to move on. A refused key or used-up credit stops the hearing.
        """
        try:
            text, result = await self._attempt(speaker, model, speaker.messages, Purpose.FIRST)
            if result.ok:
                speaker.raw_text, speaker.result = text, result
                return None
            repair = repair_messages(speaker.messages, text, result, speaker.fmt)
            self._emit(
                RepairRequested(
                    speaker_key=speaker.key,
                    attempt=len(speaker.attempts) + 1,
                    problems=result.errors,
                )
            )
            text, result = await self._attempt(speaker, model, repair, Purpose.REPAIR)
            if result.ok:
                speaker.raw_text, speaker.result = text, result
                return None
            return UNREADABLE_AFTER_REPAIR
        except LLMError as exc:
            if exc.kind.stops_hearing:
                raise _StopHearing(
                    HearingFailure(
                        reason=FailureReason(exc.kind.value),
                        speaker_key=speaker.key,
                        message=str(exc),
                    )
                ) from None
            return exc.kind.value

    async def _attempt(
        self, speaker: _Speaker, model: str, messages: list[Message], purpose: Purpose
    ) -> tuple[str, ParseResult]:
        """One call: stream the reply live, then check it. Raises the call's LLMError.

        The stream is read inside aclosing, so it is closed however the attempt ends.
        """
        number = len(speaker.attempts) + 1
        limits = LIMITS[speaker.turn]
        self._emit(
            AttemptStarted(speaker_key=speaker.key, attempt=number, model=model, purpose=purpose)
        )
        start = time.monotonic()
        pieces: list[str] = []
        usage: Usage | None = None

        def record(outcome: Outcome, **details) -> AttemptRecord:
            attempt = AttemptRecord(
                number=number,
                model=model,
                purpose=purpose,
                outcome=outcome,
                latency_s=time.monotonic() - start,
                **details,
            )
            speaker.attempts.append(attempt)
            return attempt

        try:
            stream = self._client.stream(
                model,
                messages,
                max_tokens=limits.max_tokens,
                max_reasoning_tokens=limits.max_reasoning_tokens,
                output_format=speaker.fmt,
            )
            async with contextlib.aclosing(stream) as items:
                async for item in items:
                    if isinstance(item, Usage):
                        usage = item
                    else:
                        pieces.append(item)
                        self._emit(TextPiece(speaker_key=speaker.key, attempt=number, text=item))
            if usage is None:  # the client promises a usage record; treat its absence as a cut
                raise LLMError(
                    f"{model}: the reply ended without usage", kind=FailureKind.INCOMPLETE
                )
        except LLMError as exc:
            # The text that arrived is discarded; the cost, if reported, is counted.
            attempt = record(
                Outcome.CALL_FAILED,
                failure_kind=exc.kind,
                error=str(exc),
                usage=UsageRecord.of(exc.usage),
            )
            self._emit(
                AttemptFailed(
                    speaker_key=speaker.key,
                    attempt=number,
                    outcome=attempt.outcome,
                    failure_kind=exc.kind,
                    usage=attempt.usage,
                )
            )
            raise
        except asyncio.CancelledError:
            record(Outcome.CANCELLED)
            self._emit(
                AttemptFailed(speaker_key=speaker.key, attempt=number, outcome=Outcome.CANCELLED)
            )
            raise

        text = "".join(pieces)
        result = parse(speaker.fmt, text)
        if result.ok:
            attempt = record(Outcome.OK, text=text, usage=UsageRecord.of(usage))
            self._emit(
                AttemptFinished(speaker_key=speaker.key, attempt=number, usage=attempt.usage)
            )
        else:
            attempt = record(
                Outcome.UNREADABLE,
                problems=result.errors,
                text=text,
                usage=UsageRecord.of(usage),
            )
            self._emit(
                AttemptFailed(
                    speaker_key=speaker.key,
                    attempt=number,
                    outcome=attempt.outcome,
                    problems=result.errors,
                    usage=attempt.usage,
                )
            )
        return text, result

    # --- The record --------------------------------------------------------------------

    def _result(
        self, status: HearingStatus, failure: HearingFailure | None, count: VerdictCount | None
    ) -> HearingResult:
        speakers = [s.freeze(self._lineup.model_for(s.key)) for s in self._advocates + self._judges]
        switches = self._lineup.substitutions[self._switches_before :]
        return HearingResult(
            status=status,
            failure=failure,
            case_id=self._case.charge_sheet.case_id,
            mode=self._lineup.mode,
            seed=self._lineup.seed,
            prompt_version=PROMPT_VERSION,
            switches=tuple(
                SwitchRecord(
                    speaker_key=s.entity_key,
                    old_model=s.old_model,
                    new_model=s.new_model,
                    reason=s.reason,
                )
                for s in switches
            ),
            single_model_with_substitution=self._lineup.single_model_with_substitution,
            speakers=tuple(speakers),
            count=count,
            total_input_tokens=sum(s.input_tokens for s in speakers),
            total_output_tokens=sum(s.output_tokens for s in speakers),
            total_cost_usd=sum(s.cost_usd for s in speakers),
            cost_complete=all(s.cost_complete for s in speakers),
        )

    def _emit(self, event: HearingEvent) -> None:
        """Hand one event to the caller. A reader's error must never break the hearing."""
        try:
            self._raw_emit(event)
        except Exception:
            if not self._emit_failed:
                self._emit_failed = True
                log.warning("The hearing's event function raised; ignoring it", exc_info=True)


def judge_argument_order(seed: int, judge_key: str, advocate_keys: list[str]) -> list[str]:
    """The order one judge reads the arguments in: set only by the seed and the judge's key.

    A text seed gives the same order on every run and Python version (it is hashed with
    SHA-512, not hash()), and does not depend on the lineup's own draw or the mode.
    """
    rng = random.Random(f"{seed}:judge-order:{judge_key}")
    return rng.sample(advocate_keys, len(advocate_keys))
