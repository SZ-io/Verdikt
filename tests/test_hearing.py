"""The hearing engine (hearing.py): order, isolation, repairs, spares, stops, record, events.

Every model failure is scripted with the fake client; nothing here reaches the network.
"""

import asyncio
import copy

import pytest
from pydantic import TypeAdapter

from verdikt.answers import count_verdicts, parse
from verdikt.case import CASE
from verdikt.config import HearingMode, Settings
from verdikt.hearing import (
    MAX_MODELS_PER_SPEAKER,
    UNREADABLE_AFTER_REPAIR,
    AttemptRecord,
    FailureReason,
    HearingEvent,
    HearingResult,
    HearingStatus,
    Outcome,
    Purpose,
    RepairRequested,
    Role,
    SpeakerRecord,
    SpeakerStatus,
    SwitchRecord,
    TextPiece,
    run_hearing,
)
from verdikt.lineup import draw_lineup, draw_single_lineup
from verdikt.llm import Answer, Fail, FailureKind, FakeClient, Hold, Reply, Usage
from verdikt.outputs import ADVOCATE_FORMAT, JUDGE_FORMAT
from verdikt.prompts import advocate_messages, repair_messages

# Generous: a fake hearing takes milliseconds. Only stops a test that would otherwise hang.
HANG_GUARD_S = 10

ADVOCATES = [rep.key for rep in CASE.representatives]
JUDGES = [judge.key for judge in CASE.judges]
BROKEN_ARGUMENT = "Position: This answer has only one section."

RULING = """Verdict: NOT JUSTIFIED
Main principle: No private person may execute another.
Reasons:
1. There was no trial.
2. She was not attacking.
Strongest objection: The danger was great. It was not immediate.
Doubt: Whether any lawful authority was left."""

# --- Records and events --------------------------------------------------------------------


def test_the_cap_is_two_models():
    assert MAX_MODELS_PER_SPEAKER == 2


def sample_result() -> HearingResult:
    ruling = parse(JUDGE_FORMAT, RULING)
    judge = CASE.judges[0].key
    return HearingResult(
        status=HearingStatus.FINISHED,
        case_id=CASE.charge_sheet.case_id,
        mode=HearingMode.SINGLE,
        seed=7,
        prompt_version="v6",
        switches=(SwitchRecord(speaker_key=judge, old_model="a/1", new_model="b/2", reason="x"),),
        single_model_with_substitution=True,
        speakers=(
            SpeakerRecord(
                key=judge,
                role=Role.JUDGE,
                starting_model="a/1",
                final_model="b/2",
                status=SpeakerStatus.GIVEN,
                attempts=(
                    AttemptRecord(
                        number=1,
                        model="a/1",
                        purpose=Purpose.FIRST,
                        outcome=Outcome.CALL_FAILED,
                        failure_kind=FailureKind.PROVIDER,
                        error="a/1: failed",
                        usage=None,
                        latency_s=0.5,
                    ),
                    AttemptRecord(
                        number=2,
                        model="b/2",
                        purpose=Purpose.FIRST,
                        outcome=Outcome.OK,
                        text=RULING,
                        latency_s=0.5,
                    ),
                ),
                raw_text=RULING,
                result=ruling,
                argument_order=tuple(rep.key for rep in CASE.representatives),
                cost_complete=False,
            ),
        ),
        count=count_verdicts([ruling, None]),
        total_input_tokens=0,
        total_output_tokens=0,
        total_cost_usd=0.0,
        cost_complete=False,
    )


def test_a_record_round_trips_through_plain_data():
    result = sample_result()

    assert HearingResult.model_validate(result.model_dump()) == result
    assert HearingResult.model_validate_json(result.model_dump_json()) == result


def test_an_event_is_read_back_by_its_type():
    adapter = TypeAdapter(HearingEvent)
    event = TextPiece(speaker_key="x", attempt=2, text="Hello")

    assert adapter.validate_python(event.model_dump()) == event


# --- Helpers -------------------------------------------------------------------------------


def multi_lineup(seed=1):
    settings = Settings(_env_file=None)
    return draw_lineup(CASE, settings.judge_models, settings.representative_models, seed=seed)


def single_lineup(seed=1, models=("fake/single-model-1", "fake/single-model-2")):
    return draw_single_lineup(CASE, list(models), seed=seed)


def next_spare(lineup, key):
    """The model this speaker would switch to, without changing the lineup."""
    return copy.deepcopy(lineup).substitute(key, "peek").new_model


async def hear(client, lineup, **kwargs):
    events = []
    async with asyncio.timeout(HANG_GUARD_S):
        result = await run_hearing(client, lineup, emit=events.append, **kwargs)
    return result, events


def calls_to(client, model):
    return [messages for called, messages in client.calls if called == model]


def usage(cost=0.01, input_tokens=100, output_tokens=20):
    return Usage(
        model="x/y",
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        cost_usd=cost,
        latency_s=0.1,
        simulated=True,
    )


class ClosingWatcher:
    """Wraps a client and counts the streams opened and closed (closed: the generator ended)."""

    def __init__(self, inner):
        self.inner = inner
        self.opened = 0
        self.closed = 0

    async def stream(self, *args, **kwargs):
        self.opened += 1
        try:
            async for item in self.inner.stream(*args, **kwargs):
                yield item
        finally:
            self.closed += 1

    async def aclose(self):
        await self.inner.aclose()


# --- One attempt ---------------------------------------------------------------------------


async def test_text_from_a_failed_call_is_discarded_and_its_cost_counted():
    lineup = multi_lineup()
    judge = JUDGES[0]
    failing = lineup.model_for(judge)
    client = FakeClient(
        {failing: [Fail(FailureKind.PROVIDER, usage=usage(), after_text="LEAKED PIECE")]}
    )

    result, events = await hear(client, lineup)

    record = result.speaker(judge)
    assert record.status is SpeakerStatus.GIVEN
    assert "LEAKED" not in record.raw_text
    assert record.attempts[0].outcome is Outcome.CALL_FAILED
    assert record.attempts[0].text is None
    assert record.attempts[0].usage.cost_usd == pytest.approx(0.01)
    assert record.cost_usd == pytest.approx(0.01)
    assert record.input_tokens >= 100
    assert result.total_cost_usd == pytest.approx(0.01)
    assert result.cost_complete
    # The live text arrived, then the attempt failed: a reader can drop it.
    pieces = [e for e in events if e.type == "text" and e.speaker_key == judge and e.attempt == 1]
    failed = [e for e in events if e.type == "attempt_failed" and e.speaker_key == judge]
    assert "".join(p.text for p in pieces) == "LEAKED PIECE"
    assert events.index(failed[0]) > events.index(pieces[-1])


async def test_a_failure_without_usage_has_unknown_usage():
    lineup = multi_lineup()
    judge = JUDGES[1]
    client = FakeClient({lineup.model_for(judge): [Fail(FailureKind.TRANSIENT)]})

    result, _ = await hear(client, lineup)

    record = result.speaker(judge)
    assert record.attempts[0].usage is None
    assert not record.cost_complete
    assert not result.cost_complete
    assert result.status is HearingStatus.FINISHED


async def test_every_stream_is_closed_when_its_attempt_ends():
    lineup = multi_lineup()
    failing = lineup.model_for(ADVOCATES[0])
    watcher = ClosingWatcher(FakeClient({failing: [Fail(FailureKind.PROVIDER, after_text="x")]}))

    result, _ = await hear(watcher, lineup)

    assert result.status is HearingStatus.FINISHED
    assert watcher.opened == 8  # seven speakers, one of them twice
    assert watcher.closed == watcher.opened


async def test_a_cancelled_stream_is_closed():
    lineup = multi_lineup()
    held, failing = ADVOCATES[0], ADVOCATES[-1]
    never = asyncio.Event()
    script = {
        lineup.model_for(held): [Hold(never)],
        lineup.model_for(failing): [Fail(FailureKind.PROVIDER)],
        next_spare(lineup, failing): [Fail(FailureKind.PROVIDER)],
    }
    watcher = ClosingWatcher(FakeClient(script))

    result, _ = await hear(watcher, lineup)

    assert result.status is HearingStatus.FAILED
    assert result.speaker(held).attempts[-1].outcome is Outcome.CANCELLED
    assert watcher.closed == watcher.opened


# --- One speaker's turn --------------------------------------------------------------------


async def test_a_repair_on_the_same_model_succeeds():
    lineup = multi_lineup()
    rep = CASE.representatives[0]
    model = lineup.model_for(rep.key)
    client = FakeClient({model: [Reply(BROKEN_ARGUMENT), Answer()]})

    result, events = await hear(client, lineup)

    original = advocate_messages(rep)
    broken = parse(ADVOCATE_FORMAT, BROKEN_ARGUMENT)
    first, second = calls_to(client, model)
    assert first == original
    assert second == repair_messages(original, BROKEN_ARGUMENT, broken, ADVOCATE_FORMAT)
    record = result.speaker(rep.key)
    assert [a.purpose for a in record.attempts] == [Purpose.FIRST, Purpose.REPAIR]
    assert [a.outcome for a in record.attempts] == [Outcome.UNREADABLE, Outcome.OK]
    assert record.attempts[0].text == BROKEN_ARGUMENT
    assert record.attempts[0].problems == broken.errors
    assert record.raw_text == record.attempts[1].text
    assert record.status is SpeakerStatus.GIVEN
    assert not result.switches
    repairs = [e for e in events if isinstance(e, RepairRequested)]
    assert [(e.speaker_key, e.attempt) for e in repairs] == [(rep.key, 2)]


async def test_a_failed_repair_moves_to_a_spare_that_starts_afresh():
    lineup = multi_lineup()
    rep = CASE.representatives[1]
    model, spare = lineup.model_for(rep.key), next_spare(lineup, rep.key)
    client = FakeClient({model: [Reply(BROKEN_ARGUMENT), Reply(BROKEN_ARGUMENT)]})

    result, _ = await hear(client, lineup)

    assert [(s.speaker_key, s.old_model, s.new_model, s.reason) for s in result.switches] == [
        (rep.key, model, spare, UNREADABLE_AFTER_REPAIR)
    ]
    assert calls_to(client, spare) == [advocate_messages(rep)]
    record = result.speaker(rep.key)
    assert record.status is SpeakerStatus.GIVEN
    assert (record.starting_model, record.final_model) == (model, spare)
    assert len(record.attempts) == 3


async def test_a_call_error_goes_straight_to_a_spare():
    lineup = multi_lineup()
    judge = JUDGES[0]
    model, spare = lineup.model_for(judge), next_spare(lineup, judge)
    client = FakeClient({model: [Fail(FailureKind.PROVIDER, status=404)]})

    result, events = await hear(client, lineup)

    assert len(calls_to(client, model)) == 1
    assert not [e for e in events if isinstance(e, RepairRequested)]
    assert [(s.speaker_key, s.reason) for s in result.switches] == [(judge, "provider")]
    record = result.speaker(judge)
    assert record.status is SpeakerStatus.GIVEN
    assert record.final_model == spare
    assert record.attempts[0].failure_kind is FailureKind.PROVIDER
    assert record.attempts[0].error == f"{model}: scripted provider failure"


async def test_never_a_third_model():
    lineup = multi_lineup()
    rep = ADVOCATES[0]
    model, spare = lineup.model_for(rep), next_spare(lineup, rep)
    client = FakeClient(
        {
            model: [Fail(FailureKind.PROVIDER)],
            spare: [Reply(BROKEN_ARGUMENT), Reply(BROKEN_ARGUMENT)],
        }
    )

    result, _ = await hear(client, lineup)

    record = result.speaker(rep)
    assert record.status is SpeakerStatus.NOT_GIVEN
    assert len(record.attempts) <= 2 * MAX_MODELS_PER_SPEAKER
    assert len({a.model for a in record.attempts}) == 2
    assert [s.speaker_key for s in result.switches] == [rep]
    assert "limit of 2 models" in record.gave_up_reason


async def test_an_answer_with_only_warnings_needs_no_repair():
    lineup = multi_lineup()
    judge = JUDGES[2]
    client = FakeClient({lineup.model_for(judge): [Reply("A word first.\n" + RULING)]})

    result, events = await hear(client, lineup)

    record = result.speaker(judge)
    assert record.status is SpeakerStatus.GIVEN
    assert len(record.attempts) == 1
    assert record.result.warnings
    assert not [e for e in events if isinstance(e, RepairRequested)]


@pytest.mark.parametrize(("kind", "status"), [(FailureKind.AUTH, 401), (FailureKind.CREDIT, 402)])
async def test_auth_or_credit_stops_the_hearing(kind, status):
    lineup = multi_lineup()
    rep = ADVOCATES[0]
    client = FakeClient({lineup.model_for(rep): [Fail(kind, status=status)]})

    result, _ = await hear(client, lineup)

    assert result.status is HearingStatus.FAILED
    assert result.failure.reason == FailureReason(kind.value)
    assert result.failure.speaker_key == rep
    assert not [s for s in result.switches if s.speaker_key == rep]
    assert not any(called in {lineup.model_for(j) for j in JUDGES} for called, _ in client.calls)
    assert result.count is None


@pytest.mark.parametrize(
    "kind",
    [FailureKind.TRANSIENT, FailureKind.PROVIDER, FailureKind.INCOMPLETE, FailureKind.BAD_REQUEST],
)
async def test_every_other_kind_allows_a_spare(kind):
    lineup = multi_lineup()
    rep = ADVOCATES[2]
    client = FakeClient({lineup.model_for(rep): [Fail(kind)]})

    result, _ = await hear(client, lineup)

    assert [(s.speaker_key, s.reason) for s in result.switches] == [(rep, kind.value)]
    assert result.speaker(rep).status is SpeakerStatus.GIVEN
    assert result.status is HearingStatus.FINISHED


async def test_no_spare_left_counts_as_not_given():
    lineup = single_lineup()
    first, second = "fake/single-model-1", "fake/single-model-2"
    # The four advocates call first; then the first judge's call fails on both models.
    client = FakeClient(
        {
            first: [Answer()] * len(ADVOCATES) + [Fail(FailureKind.PROVIDER)],
            second: [Fail(FailureKind.PROVIDER)],
        }
    )

    result, _ = await hear(client, lineup)

    assert result.status is HearingStatus.FINISHED
    assert result.speaker(JUDGES[0]).status is SpeakerStatus.NOT_GIVEN
    assert result.count.not_given == 1
