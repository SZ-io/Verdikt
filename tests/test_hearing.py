"""The hearing engine (hearing.py): order, isolation, repairs, spares, stops, record, events.

Every model failure is scripted with the fake client; nothing here reaches the network.
"""

import asyncio
import copy
import dataclasses
import json
import re
from pathlib import Path

import pytest
from pydantic import TypeAdapter, ValidationError

# Shared with the prompt tests (tests/ is on the path): one argument block, and anything shaped
# like a model id.
from test_prompts import ARGUMENT_BLOCK, MODEL_ID

from verdikt.answers import COUNT_LABEL, count_verdicts, parse
from verdikt.case import CASE
from verdikt.config import HearingMode, Settings
from verdikt.hearing import (
    MAX_MODELS_PER_SPEAKER,
    UNREADABLE_AFTER_REPAIR,
    ArgumentDone,
    AttemptRecord,
    AttemptStarted,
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
    UsageRecord,
    run_hearing,
)
from verdikt.lineup import Pool, draw_lineup, draw_single_lineup
from verdikt.llm import (
    SIMULATED_MARKER,
    Answer,
    DemoVoice,
    Fail,
    FailureKind,
    FakeClient,
    Hold,
    Reply,
    Usage,
)
from verdikt.outputs import ADVOCATE_FORMAT, JUDGE_FORMAT
from verdikt.prompts import LIMITS, PROMPT_VERSION, Turn, advocate_messages, repair_messages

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


# The advocate's done event carries its accepted argument (#101, hearing spec).
ARGUMENT = """Position: The killing was not justified, because other ways were still open.
Argument:
1. She had won the war and was not attacking anyone at that moment.
2. Jon could have refused her, left, or asked others for help.
3. No court or council decided anything before he acted.
Strongest point against you: She burned a city that surrendered. That was past harm.
Doubt: Whether anyone could still have stopped her without killing her.
Closing: Jon acted alone and in secret. Judge the act by what he knew then."""
GOOD_ANSWER = parse(ADVOCATE_FORMAT, ARGUMENT).answer


def argument_done_json(**answer_changes):
    """An argument_done event's JSON, its answer changed (a key set to None is removed)."""
    data = ArgumentDone(speaker_key="x", given=True, answer=GOOD_ANSWER).model_dump(mode="json")
    for key, value in answer_changes.items():
        if value is None:
            del data["answer"][key]
        else:
            data["answer"][key] = value
    return json.dumps(data)


def test_an_argument_done_answer_survives_the_json_round_trip():
    assert GOOD_ANSWER is not None
    event = ArgumentDone(speaker_key="x", given=True, answer=GOOD_ANSWER)

    assert ArgumentDone.model_validate_json(event.model_dump_json()) == event
    assert TypeAdapter(HearingEvent).validate_json(event.model_dump_json()) == event


def test_an_argument_done_written_without_an_answer_still_reads_back():
    old = '{"type": "argument_done", "speaker_key": "x", "given": true}'

    assert ArgumentDone.model_validate_json(old).answer is None
    assert TypeAdapter(HearingEvent).validate_json(old).answer is None


@pytest.mark.parametrize(
    "changes",
    [
        {"argument": ["One point.", "Two points."]},
        {"doubt": None},
        {"verdict": "JUSTIFIED"},
    ],
    ids=["two-points", "missing-section", "unknown-section"],
)
def test_a_broken_argument_done_answer_is_refused_on_reading(changes):
    with pytest.raises(ValidationError):
        ArgumentDone.model_validate_json(argument_done_json(**changes))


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


# --- The demo voice (#103) ------------------------------------------------------------------


class VoiceRecorder:
    """Wraps a client and records the model, the format and the demo voice of every call."""

    def __init__(self, inner):
        self.inner = inner
        self.calls = []

    async def stream(self, model, messages, *, output_format=None, voice=None, **kwargs):
        self.calls.append((model, output_format, voice))
        kwargs |= {"output_format": output_format, "voice": voice}
        async for item in self.inner.stream(model, messages, **kwargs):
            yield item

    async def aclose(self):
        await self.inner.aclose()


def voice_of(key):
    """The voice one advocate should have: its side, and its place on that side in the case."""
    rep = next(r for r in CASE.representatives if r.key == key)
    same_side = [r.key for r in CASE.representatives if r.seat is rep.seat]
    return DemoVoice(side=rep.seat.value, place=same_side.index(key))


async def test_each_advocate_has_its_own_voice_and_the_judges_have_none():
    lineup = multi_lineup()
    client = VoiceRecorder(FakeClient())

    await hear(client, lineup)

    advocates = {model: voice for model, fmt, voice in client.calls if fmt is ADVOCATE_FORMAT}
    assert advocates == {lineup.model_for(key): voice_of(key) for key in ADVOCATES}
    assert set(advocates.values()) == {
        DemoVoice(side=side, place=place) for side in ("defense", "prosecution") for place in (0, 1)
    }
    assert [voice for _, fmt, voice in client.calls if fmt is JUDGE_FORMAT] == [None] * len(JUDGES)


async def test_a_repair_and_a_spare_keep_the_voice():
    for key in ADVOCATES:
        lineup = multi_lineup()
        model, spare = lineup.model_for(key), next_spare(lineup, key)
        steps = [Reply(BROKEN_ARGUMENT), Fail(FailureKind.PROVIDER)]
        client = VoiceRecorder(FakeClient({model: steps}))

        result, _ = await hear(client, lineup)

        assert result.status is HearingStatus.FINISHED
        calls = [(called, voice) for called, _, voice in client.calls if called in (model, spare)]
        assert calls == [(model, voice_of(key))] * 2 + [(spare, voice_of(key))]


@pytest.mark.parametrize("draw", [multi_lineup, single_lineup])
async def test_no_advocate_sentence_shows_twice_in_a_demo_hearing(draw):
    for seed in range(50):
        result, _ = await hear(FakeClient(), draw(seed))

        said = []
        for key in ADVOCATES:
            answer = result.speaker(key).result.answer
            for text in [answer.position, *answer.argument, answer.strongest_point_against]:
                said += re.split(r"(?<=[.!?]) ", text.removeprefix(f"{SIMULATED_MARKER} "))
            for text in [answer.doubt, answer.closing]:
                said += re.split(r"(?<=[.!?]) ", text)
        assert len(said) == 13 * len(ADVOCATES)
        assert len(set(said)) == len(said), seed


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


class UsageChanger:
    """Wraps the fake client and changes the usage record of every call to one model.

    drop=True streams the text but no usage at all; otherwise the usage's own latency is set to
    0, so it can be told apart from the time the engine measures.
    """

    def __init__(self, inner, model, *, drop):
        self.inner = inner
        self.model = model
        self.drop = drop

    async def stream(self, model, *args, **kwargs):
        async for item in self.inner.stream(model, *args, **kwargs):
            if isinstance(item, Usage) and model == self.model:
                if self.drop:
                    continue
                item = dataclasses.replace(item, latency_s=0.0)
            yield item

    async def aclose(self):
        await self.inner.aclose()


async def test_a_reply_without_usage_is_an_incomplete_failure():
    lineup = multi_lineup()
    judge = JUDGES[0]
    model, spare = lineup.model_for(judge), next_spare(lineup, judge)
    client = UsageChanger(FakeClient(), model, drop=True)

    result, events = await hear(client, lineup)

    record = result.speaker(judge)
    failed = record.attempts[0]
    assert failed.outcome is Outcome.CALL_FAILED
    assert failed.failure_kind is FailureKind.INCOMPLETE
    assert failed.usage is None
    assert failed.text is None  # the streamed text is discarded
    assert "without usage" in failed.error
    assert [(s.speaker_key, s.reason) for s in result.switches] == [(judge, "incomplete")]
    assert record.status is SpeakerStatus.GIVEN
    assert record.final_model == spare
    assert record.raw_text == record.attempts[1].text
    assert not result.cost_complete
    streamed = [e for e in events if e.type == "text" and e.speaker_key == judge and e.attempt == 1]
    assert streamed  # text did arrive before the failure
    assert result.status is HearingStatus.FINISHED


class Costs:
    """Wraps the fake client and reports a cost of 0.01 for every call, and an unknown one for
    the calls to one model."""

    def __init__(self, unknown_for: str):
        self.inner = FakeClient()
        self.unknown_for = unknown_for

    async def stream(self, model, *args, **kwargs):
        async for item in self.inner.stream(model, *args, **kwargs):
            if isinstance(item, Usage):
                cost = None if model == self.unknown_for else 0.01
                item = dataclasses.replace(item, cost_usd=cost)
            yield item


async def test_a_good_answer_with_an_unknown_cost_is_kept():
    # B23: the answer is already paid for, so only the cost is unknown.
    lineup = multi_lineup()
    advocate = ADVOCATES[0]

    result, events = await hear(Costs(lineup.model_for(advocate)), lineup)

    record = result.speaker(advocate)
    assert result.status is HearingStatus.FINISHED and result.switches == ()
    assert record.status is SpeakerStatus.GIVEN
    [attempt] = record.attempts
    assert attempt.outcome is Outcome.OK
    assert attempt.usage.cost_usd is None and attempt.usage.output_tokens > 0
    assert (record.cost_usd, record.cost_complete) == (0, False)
    assert result.total_cost_usd == pytest.approx(0.01 * (len(result.speakers) - 1))
    assert not result.cost_complete
    assert result.total_output_tokens == sum(
        r.attempts[0].usage.output_tokens for r in result.speakers
    )
    others = [r for r in result.speakers if r.key != advocate]
    assert all(r.cost_complete for r in others)
    [finished] = [e for e in events if e.type == "attempt_finished" and e.speaker_key == advocate]
    assert finished.usage.cost_usd is None
    # Plain data and back.
    text = result.model_dump_json()
    assert HearingResult.model_validate_json(text) == result
    assert '"cost_usd":null' in text


HOLD_S = 0.2  # how long one model is held before it answers
LATENCY_FLOOR_S = 0.15  # a safe margin below HOLD_S; no upper bound, so a slow runner passes


async def test_latency_is_measured_by_the_engine_for_each_attempt():
    lineup = multi_lineup()
    judge = JUDGES[1]
    model = lineup.model_for(judge)
    release = asyncio.Event()
    client = UsageChanger(FakeClient({model: [Hold(release)]}), model, drop=False)

    def emit(event):
        if isinstance(event, AttemptStarted) and event.speaker_key == judge:
            asyncio.get_running_loop().call_later(HOLD_S, release.set)

    async with asyncio.timeout(HANG_GUARD_S):
        result = await run_hearing(client, lineup, emit=emit)

    (attempt,) = result.speaker(judge).attempts
    assert attempt.latency_s >= LATENCY_FLOOR_S
    assert attempt.usage.latency_s == 0.0  # the client's own figure, recorded apart
    assert all(a.latency_s >= 0 for record in result.speakers for a in record.attempts)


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


# --- Token ceilings and real answers on one line (#111) -------------------------------------


class BudgetRecorder:
    """Wraps a client and records the model, the ceiling and the thinking budget of every call."""

    def __init__(self, inner):
        self.inner = inner
        self.calls = []

    async def stream(self, model, messages, *, max_tokens, max_reasoning_tokens, **kwargs):
        self.calls.append((model, max_tokens, max_reasoning_tokens))
        kwargs |= {"max_tokens": max_tokens, "max_reasoning_tokens": max_reasoning_tokens}
        async for item in self.inner.stream(model, messages, **kwargs):
            yield item

    async def aclose(self):
        await self.inner.aclose()


async def test_each_call_carries_its_turns_ceiling_and_thinking_budget():
    lineup = multi_lineup()
    client = BudgetRecorder(FakeClient())

    await hear(client, lineup)

    expected = [(lineup.model_for(key), 3216, 2000) for key in ADVOCATES]
    expected += [(lineup.model_for(key), 3431, 2000) for key in JUDGES]
    assert sorted(client.calls) == sorted(expected)


def argument_with(label, words):
    """The valid ARGUMENT with one section's text replaced by this many words."""
    text = re.sub(rf"(?m)^{label}: .*$", f"{label}: " + " ".join(["word"] * words), ARGUMENT)
    assert text != ARGUMENT
    return text


async def test_a_long_doubt_within_the_ceiling_is_accepted_with_a_warning():
    lineup = multi_lineup()
    rep = ADVOCATES[0]
    guide = next(s.max_words for s in ADVOCATE_FORMAT.sections if s.key == "doubt")
    client = FakeClient({lineup.model_for(rep): [Reply(argument_with("Doubt", guide + 30))]})

    result, events = await hear(client, lineup)

    record = result.speaker(rep)
    assert record.status is SpeakerStatus.GIVEN
    assert [a.outcome for a in record.attempts] == [Outcome.OK]
    assert [(p.section, p.code) for p in record.result.warnings] == [("doubt", "over_word_guide")]
    assert not [e for e in events if isinstance(e, RepairRequested)]


async def test_a_closing_over_its_hard_limit_gets_a_repair_whatever_the_ceiling():
    lineup = multi_lineup()
    rep = ADVOCATES[0]
    closing = argument_with("Closing", 121)
    assert len(closing.split()) < LIMITS[Turn.ARGUMENT].max_tokens / 2  # far from the ceiling
    client = FakeClient({lineup.model_for(rep): [Reply(closing), Reply(ARGUMENT)]})

    result, events = await hear(client, lineup)

    assert [a.purpose for a in result.speaker(rep).attempts] == [Purpose.FIRST, Purpose.REPAIR]
    assert [e.speaker_key for e in events if isinstance(e, RepairRequested)] == [rep]


# A real model's answer, its three points on one line (its source: tests/test_answers.py).
REAL_INLINE_LIST = Path(__file__).parent / "data" / "real-answers" / "nova-pro-inline-list.txt"


async def test_lists_on_one_line_need_no_repair_in_a_full_hearing():
    lineup = multi_lineup()
    rep, judge = "grey_worm", JUDGES[0]
    inline_ruling = re.sub(r"\n(\d\. )", r" \1", RULING)
    assert "Reasons: 1. There was no trial. 2. She was not attacking." in inline_ruling
    client = FakeClient(
        {
            lineup.model_for(rep): [Reply(REAL_INLINE_LIST.read_text(encoding="utf-8"))],
            lineup.model_for(judge): [Reply(inline_ruling)],
        }
    )

    result, events = await hear(client, lineup)

    assert result.status is HearingStatus.FINISHED
    for key in (rep, judge):
        assert [a.outcome for a in result.speaker(key).attempts] == [Outcome.OK]
    assert len(result.speaker(rep).result.data["argument"]) == 3
    assert result.speaker(judge).result.data["reasons"] == (
        "There was no trial.",
        "She was not attacking.",
    )
    assert not [e for e in events if isinstance(e, RepairRequested)]
    assert result.count.not_given == 0 and sum(result.count.counts.values()) == len(JUDGES)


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


async def test_two_speakers_failing_at_once_get_different_spares():
    lineup = multi_lineup()
    first, second = ADVOCATES[0], ADVOCATES[1]
    starting = {a.model for a in lineup.assignments}
    client = FakeClient(
        {
            lineup.model_for(first): [Fail(FailureKind.PROVIDER)],
            lineup.model_for(second): [Fail(FailureKind.PROVIDER)],
        }
    )

    result, _ = await hear(client, lineup)

    new_models = {s.speaker_key: s.new_model for s in result.switches}
    assert set(new_models) == {first, second}
    assert new_models[first] != new_models[second]
    assert not set(new_models.values()) & starting
    assert result.speaker(first).status is result.speaker(second).status is SpeakerStatus.GIVEN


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


# --- The hearing: order and isolation ------------------------------------------------------


def text_of(messages):
    return "\n".join(m["content"] for m in messages)


async def test_advocates_get_only_their_own_messages():
    lineup = multi_lineup()
    client = FakeClient({})

    await hear(client, lineup)

    for rep in CASE.representatives:
        calls = calls_to(client, lineup.model_for(rep.key))
        assert calls[0] == advocate_messages(rep)
        assert all("<argument" not in text_of(messages) for messages in calls)


async def test_judges_come_after_every_argument():
    lineup = multi_lineup()
    client = FakeClient({})

    await hear(client, lineup)

    rep_models = {lineup.model_for(key) for key in ADVOCATES}
    judge_models = {lineup.model_for(key) for key in JUDGES}
    order = [model for model, _ in client.calls]
    last_advocate = max(i for i, model in enumerate(order) if model in rep_models)
    first_judge = min(i for i, model in enumerate(order) if model in judge_models)
    assert last_advocate < first_judge
    for model in judge_models:
        (messages,) = calls_to(client, model)
        assert len(ARGUMENT_BLOCK.findall(text_of(messages))) == len(ADVOCATES)


async def test_advocates_run_at_the_same_time():
    lineup = multi_lineup()
    rep_models = {lineup.model_for(key) for key in ADVOCATES}
    gate = asyncio.Event()
    client = FakeClient({model: [Hold(gate)] for model in rep_models})

    async def open_when_all_four_have_called():
        while sum(model in rep_models for model, _ in client.calls) < len(ADVOCATES):
            await asyncio.sleep(0)
        gate.set()

    opener = asyncio.create_task(open_when_all_four_have_called())
    result, _ = await hear(client, lineup)
    await opener

    assert result.status is HearingStatus.FINISHED


RULING_LINE = re.compile(r"^Verdict: (?:JUSTIFIED|NOT JUSTIFIED)$", re.MULTILINE)

# One word per judge, found nowhere else in a hearing, so any sentence of a judge's ruling that
# reaches another judge can be spotted (B77). The fake client's own rulings share sentences from
# a small pool, so they can't be used for this.
UNIQUE_WORDS = ("Kestrel", "Heron", "Osprey")


def unique_ruling(word: str, verdict: str = "NOT JUSTIFIED") -> tuple[str, list[str]]:
    """A valid ruling whose every free-text section holds sentences carrying `word`.

    Returns the ruling and its sentences. Every sentence is different, and none appears in
    the case file, the prompts or another judge's ruling.
    """
    principle = f"The {word} ruling rests on one stated principle."
    reasons = [
        f"The {word} ruling gives its first reason here.",
        f"The {word} ruling gives its second reason here.",
    ]
    objection = f"The {word} ruling weighs the strongest objection fairly."
    doubt = f"The {word} ruling still has one honest doubt."
    text = (
        f"Verdict: {verdict}\n"
        f"Main principle: {principle}\n"
        f"Reasons:\n1. {reasons[0]}\n2. {reasons[1]}\n"
        f"Strongest objection: {objection}\n"
        f"Doubt: {doubt}"
    )
    return text, [principle, *reasons, objection, doubt]


def test_unique_rulings_are_valid_and_share_no_sentence():
    rulings = [unique_ruling(word) for word in UNIQUE_WORDS]

    for text, sentences in rulings:
        result = parse(JUDGE_FORMAT, text)
        assert result.ok and not result.warnings
        assert all(sentence in text for sentence in sentences)
    every_sentence = [sentence for _, sentences in rulings for sentence in sentences]
    assert len(set(every_sentence)) == len(every_sentence)


def scripted_rulings(lineup, first_steps=None):
    """A client that gives each judge its own unique ruling, after any steps given for it.

    Returns the client and, per judge, its ruling text and sentences.
    """
    first_steps = first_steps or {}
    rulings = {key: unique_ruling(word) for key, word in zip(JUDGES, UNIQUE_WORDS, strict=True)}
    script = {
        lineup.model_for(key): [*first_steps.get(key, []), Reply(rulings[key][0])] for key in JUDGES
    }
    return FakeClient(script), rulings


def assert_no_sentence_of_another_judge(client, lineup, rulings):
    for key in JUDGES:
        for messages in calls_to(client, lineup.model_for(key)):
            text = text_of(messages)
            for other, (_, sentences) in rulings.items():
                if other != key:
                    assert not any(sentence in text for sentence in sentences), (key, other)


async def test_judges_never_see_a_ruling():
    lineup = multi_lineup()
    client, scripted = scripted_rulings(lineup)

    result, _ = await hear(client, lineup)

    assert result.status is HearingStatus.FINISHED
    rulings = [result.speaker(key).raw_text for key in JUDGES]
    assert rulings == [scripted[key][0] for key in JUDGES]
    for key in JUDGES:
        text = text_of(calls_to(client, lineup.model_for(key))[0])
        assert not RULING_LINE.search(text)
        assert not any(ruling in text for ruling in rulings)
    assert_no_sentence_of_another_judge(client, lineup, scripted)


async def test_a_repaired_judge_sees_only_its_own_earlier_reply():
    lineup = multi_lineup()
    judge = JUDGES[0]
    model = lineup.model_for(judge)
    broken = "Verdict: JUSTIFIED\nMain principle: Only two sections here."
    client, scripted = scripted_rulings(lineup, {judge: [Reply(broken)]})

    result, _ = await hear(client, lineup)

    assert result.status is HearingStatus.FINISHED
    record = result.speaker(judge)
    assert [a.purpose for a in record.attempts] == [Purpose.FIRST, Purpose.REPAIR]
    first, repair = calls_to(client, model)
    assert not RULING_LINE.search(text_of(first))
    assert {"role": "assistant", "content": broken} in repair
    own_lines = set(RULING_LINE.findall(broken))
    assert set(RULING_LINE.findall(text_of(repair))) <= own_lines
    others = [result.speaker(key).raw_text for key in JUDGES if key != judge]
    for messages in (first, repair):
        assert not any(ruling in text_of(messages) for ruling in others)
    assert_no_sentence_of_another_judge(client, lineup, scripted)


def answers_of(result):
    return {record.key: record.raw_text for record in result.speakers}


async def test_two_hearings_share_nothing():
    client = FakeClient({})
    first, _ = await hear(client, multi_lineup(seed=5))
    first_calls = list(client.calls)
    client.calls.clear()

    second, _ = await hear(client, multi_lineup(seed=5))

    assert answers_of(first) == answers_of(second)
    key = lambda call: json.dumps(call)  # noqa: E731
    assert sorted(client.calls, key=key) == sorted(first_calls, key=key)


async def test_a_lineup_without_every_speaker_is_refused():
    lineup = multi_lineup()
    lineup.assignments.pop()

    with pytest.raises(ValueError):
        await run_hearing(FakeClient(), lineup)


# --- The judges' argument order ------------------------------------------------------------


def orders(result):
    return {key: result.speaker(key).argument_order for key in JUDGES}


async def test_same_seed_gives_the_same_orders():
    first, _ = await hear(FakeClient(), multi_lineup(seed=11))
    second, _ = await hear(FakeClient(), multi_lineup(seed=11))

    assert orders(first) == orders(second)
    assert all(order is not None for order in orders(first).values())


async def test_each_judge_reads_in_its_own_recorded_order():
    lineup = multi_lineup(seed=3)
    client = FakeClient({})
    keys_by_name = {rep.name: rep.key for rep in CASE.representatives}

    result, _ = await hear(client, lineup)

    for key in JUDGES:
        order = result.speaker(key).argument_order
        assert sorted(order) == sorted(ADVOCATES)
        (messages,) = calls_to(client, lineup.model_for(key))
        blocks = ARGUMENT_BLOCK.findall(text_of(messages))
        assert tuple(keys_by_name[name] for name, _, _ in blocks) == order


async def test_some_seed_gives_judges_different_orders():
    for seed in range(20):
        result, _ = await hear(FakeClient(), multi_lineup(seed=seed))
        if len(set(orders(result).values())) > 1:
            return
    pytest.fail("Twenty seeds gave every judge the same order.")


async def test_the_order_does_not_depend_on_the_mode():
    multi, _ = await hear(FakeClient(), multi_lineup(seed=21))
    single, _ = await hear(FakeClient(), single_lineup(seed=21))

    assert orders(multi) == orders(single)


# --- Stopping ------------------------------------------------------------------------------


async def test_an_advocate_without_an_argument_fails_the_hearing():
    lineup = multi_lineup()
    rep = ADVOCATES[1]
    model, spare = lineup.model_for(rep), next_spare(lineup, rep)
    broken = [Reply(BROKEN_ARGUMENT), Reply(BROKEN_ARGUMENT)]
    client = FakeClient({model: broken, spare: list(broken)})

    result, events = await hear(client, lineup)

    assert result.status is HearingStatus.FAILED
    assert result.failure.reason is FailureReason.ADVOCATE_WITHOUT_ARGUMENT
    assert result.failure.speaker_key == rep
    assert rep in result.failure.message
    judge_models = {lineup.model_for(key) for key in JUDGES}
    assert not any(model in judge_models for model, _ in client.calls)
    assert all(result.speaker(key).status is SpeakerStatus.NOT_RUN for key in JUDGES)
    assert result.count is None
    assert events[-1].type == "hearing_failed"
    assert not [e for e in events if e.type == "count"]
    [done] = [e for e in events if e.type == "argument_done" and e.speaker_key == rep]
    assert done.given is False
    assert done.answer is None


async def test_each_given_argument_done_carries_the_records_checked_argument():
    result, events = await hear(FakeClient(), multi_lineup())

    done = {e.speaker_key: e for e in events if e.type == "argument_done"}
    assert set(done) == set(ADVOCATES)
    for key in ADVOCATES:
        answer = done[key].answer
        assert done[key].given is True
        assert answer == result.speaker(key).result.answer
        assert len(answer.argument) == 3
        assert all(answer.model_dump().values())


async def test_a_judge_without_a_ruling_is_not_given():
    lineup = multi_lineup()
    judge = JUDGES[1]
    client = FakeClient(
        {
            lineup.model_for(judge): [Fail(FailureKind.PROVIDER)],
            next_spare(lineup, judge): [Fail(FailureKind.INCOMPLETE)],
        }
    )

    result, events = await hear(client, lineup)

    assert result.status is HearingStatus.FINISHED
    assert result.speaker(judge).status is SpeakerStatus.NOT_GIVEN
    assert result.speaker(judge).result is None
    assert result.count.not_given == 1
    assert sum(result.count.counts.values()) == len(JUDGES) - 1
    done = [e for e in events if e.type == "ruling_done" and e.speaker_key == judge]
    assert done[0].verdict is None


async def test_auth_during_the_judges_keeps_finished_rulings_and_gives_no_count():
    lineup = multi_lineup()
    finished, stopped = JUDGES[0], JUDGES[1]
    first_ruling_done = asyncio.Event()
    client = FakeClient(
        {lineup.model_for(stopped): [Hold(first_ruling_done, then=Fail(FailureKind.AUTH))]}
    )

    def emit(event):
        if event.type == "ruling_done" and event.speaker_key == finished:
            first_ruling_done.set()

    async with asyncio.timeout(HANG_GUARD_S):
        result = await run_hearing(client, lineup, emit=emit)

    assert result.status is HearingStatus.FAILED
    assert result.failure.reason is FailureReason.AUTH
    assert result.failure.speaker_key == stopped
    assert result.speaker(finished).status is SpeakerStatus.GIVEN
    assert result.speaker(finished).result.ok
    assert result.count is None


async def test_spares_used_up_by_others_fail_the_hearing():
    lineup = multi_lineup()
    spares = len(lineup.spares[Pool.REPRESENTATIVE])
    assert spares < len(ADVOCATES)
    client = FakeClient({lineup.model_for(key): [Fail(FailureKind.PROVIDER)] for key in ADVOCATES})

    result, _ = await hear(client, lineup)

    assert result.status is HearingStatus.FAILED
    assert result.failure.reason is FailureReason.ADVOCATE_WITHOUT_ARGUMENT
    left_out = result.speaker(result.failure.speaker_key)
    assert left_out.status is SpeakerStatus.NOT_GIVEN
    assert "No usable spare" in left_out.gave_up_reason


async def test_running_speakers_are_cancelled_and_finished_answers_kept():
    lineup = multi_lineup()
    held, failing = ADVOCATES[0], ADVOCATES[-1]
    never = asyncio.Event()  # the held advocate would wait forever
    client = FakeClient(
        {
            lineup.model_for(held): [Hold(never)],
            lineup.model_for(failing): [Fail(FailureKind.PROVIDER)],
            next_spare(lineup, failing): [Fail(FailureKind.PROVIDER)],
        }
    )

    result, events = await hear(client, lineup)  # returns: it does not wait for the held one

    assert result.status is HearingStatus.FAILED
    record = result.speaker(held)
    assert record.status is SpeakerStatus.CANCELLED
    assert record.attempts[-1].outcome is Outcome.CANCELLED
    assert record.attempts[-1].usage is None
    assert not result.cost_complete
    for key in ADVOCATES[1:-1]:
        assert result.speaker(key).status is SpeakerStatus.GIVEN
        assert result.speaker(key).result.ok
    cancelled = [e for e in events if e.type == "attempt_failed" and e.speaker_key == held]
    assert cancelled[-1].outcome is Outcome.CANCELLED


# --- The record ----------------------------------------------------------------------------


# Built inside the test, not at import: the fixture that clears model settings (conftest.py)
# runs only once the test starts.
@pytest.mark.parametrize("mode", [HearingMode.MULTI, HearingMode.SINGLE])
async def test_a_finished_hearing_record(mode):
    lineup = multi_lineup(seed=4) if mode == HearingMode.MULTI else single_lineup(seed=4)

    result, _ = await hear(FakeClient(), lineup)

    assert result.status is HearingStatus.FINISHED
    assert result.failure is None
    assert (result.mode, result.seed) == (lineup.mode, 4)
    assert result.prompt_version == PROMPT_VERSION
    assert result.case_id == CASE.charge_sheet.case_id
    assert [r.key for r in result.speakers] == ADVOCATES + JUDGES
    assert all(len(r.attempts) == 1 and r.status is SpeakerStatus.GIVEN for r in result.speakers)
    assert all(r.result.ok and r.raw_text for r in result.speakers)
    assert [r.role for r in result.speakers] == [Role.ADVOCATE] * 4 + [Role.JUDGE] * 3
    assert all(
        r.starting_model == r.final_model == lineup.model_for(r.key) for r in result.speakers
    )
    assert result.count.label == COUNT_LABEL == "Count of rulings (not the court's verdict)"
    assert sum(result.count.counts.values()) + result.count.not_given == len(JUDGES)
    assert not result.switches and not result.single_model_with_substitution
    assert result.cost_complete
    assert result.total_input_tokens == sum(r.input_tokens for r in result.speakers) > 0


async def test_switches_and_repairs_are_recorded_in_single_mode():
    lineup = single_lineup()
    first, second = "fake/single-model-1", "fake/single-model-2"
    # The first advocate's call fails (a switch); the second's answer is broken (a repair).
    client = FakeClient({first: [Fail(FailureKind.TRANSIENT), Reply(BROKEN_ARGUMENT)]})

    result, _ = await hear(client, lineup)

    assert result.status is HearingStatus.FINISHED
    assert [(s.speaker_key, s.old_model, s.new_model, s.reason) for s in result.switches] == [
        (ADVOCATES[0], first, second, "transient")
    ]
    assert result.speaker(ADVOCATES[0]).final_model == second
    assert [a.purpose for a in result.speaker(ADVOCATES[1]).attempts] == [
        Purpose.FIRST,
        Purpose.REPAIR,
    ]
    assert result.single_model_with_substitution


async def test_a_real_record_round_trips():
    lineup = multi_lineup()
    client = FakeClient({lineup.model_for(JUDGES[0]): [Fail(FailureKind.PROVIDER)]})
    result, _ = await hear(client, lineup)

    assert HearingResult.model_validate(result.model_dump()) == result
    assert HearingResult.model_validate_json(result.model_dump_json()) == result


async def test_usage_records_the_clients_attempts():
    result, events = await hear(FakeClient(), multi_lineup())

    record_usages = [a.usage for r in result.speakers for a in r.attempts]
    event_usages = [e.usage for e in events if e.type == "attempt_finished"]
    assert len(record_usages) == len(event_usages) == 7
    assert all(u.client_attempts == 1 for u in record_usages + event_usages)


def test_usage_saved_without_client_attempts_still_reads_back():
    # Data written before client_attempts existed (B12): the field has a default.
    old = {
        "model": "fake/m",
        "input_tokens": 1,
        "output_tokens": 2,
        "cost_usd": 0.0,
        "latency_s": 0.1,
        "simulated": True,
    }

    assert UsageRecord.model_validate(old).client_attempts == 1
    assert (
        UsageRecord.of(Usage("fake/m", 1, 2, 0.0, 0.1, True, client_attempts=3)).client_attempts
        == 3
    )


async def test_never_one_merged_verdict():
    result, _ = await hear(FakeClient(), multi_lineup())

    fields = set(HearingResult.model_fields)
    assert not fields & {"verdict", "winner", "majority", "outcome", "decision"}
    verdicts = [result.speaker(key).result.data["verdict"] for key in JUDGES]
    assert len(verdicts) == len(JUDGES)


# --- Events --------------------------------------------------------------------------------


async def test_the_order_of_events():
    result, events = await hear(FakeClient(), multi_lineup())

    assert events[0].type == "hearing_started"
    assert events[0].models == {r.key: r.starting_model for r in result.speakers}
    assert events[-1].type == "hearing_finished"
    assert events[-1].result == result
    assert events[-2].type == "count"
    for key in ADVOCATES + JUDGES:
        mine = [e for e in events if getattr(e, "speaker_key", None) == key]
        kinds = [e.type for e in mine]
        assert kinds[0] == "attempt_started"
        assert kinds[-2:] == [
            "attempt_finished",
            "argument_done" if key in ADVOCATES else "ruling_done",
        ]
        assert set(kinds[1:-2]) == {"text"}
    adapter = TypeAdapter(HearingEvent)
    assert all(adapter.validate_python(e.model_dump()) == e for e in events)


async def test_text_of_a_failed_attempt_comes_before_its_failure():
    lineup = multi_lineup()
    rep = ADVOCATES[0]
    client = FakeClient(
        {lineup.model_for(rep): [Fail(FailureKind.PROVIDER, after_text="Half a speech")]}
    )

    _, events = await hear(client, lineup)

    mine = [e for e in events if getattr(e, "speaker_key", None) == rep]
    failed = next(e for e in mine if e.type == "attempt_failed")
    assert failed.attempt == 1
    before = mine[: mine.index(failed)]
    after = mine[mine.index(failed) + 1 :]
    assert all(e.attempt == 1 for e in before if e.type == "text")
    assert any(e.type == "text" for e in before)
    assert {e.attempt for e in after if e.type == "text"} == {2}


async def test_the_live_text_adds_up_to_the_raw_answer():
    lineup = multi_lineup()
    client = FakeClient({lineup.model_for(ADVOCATES[2]): [Reply(BROKEN_ARGUMENT)]})

    result, events = await hear(client, lineup)

    for record in result.speakers:
        accepted = next(a for a in record.attempts if a.outcome is Outcome.OK)
        pieces = [
            e.text
            for e in events
            if e.type == "text" and e.speaker_key == record.key and e.attempt == accepted.number
        ]
        assert "".join(pieces) == record.raw_text


def without_timing(data):
    """The record as plain data, with the measured times (which vary per run) removed."""
    if isinstance(data, dict):
        return {k: without_timing(v) for k, v in data.items() if k != "latency_s"}
    if isinstance(data, list | tuple):
        return [without_timing(v) for v in data]
    return data


async def test_a_broken_event_function_does_not_stop_the_hearing(caplog):
    def broken(event):
        raise RuntimeError("the reader broke")

    calm, _ = await hear(FakeClient(), multi_lineup(seed=9))
    async with asyncio.timeout(HANG_GUARD_S):
        result = await run_hearing(FakeClient(), multi_lineup(seed=9), emit=broken)

    assert without_timing(result.model_dump()) == without_timing(calm.model_dump())
    assert sum("event function raised" in r.message for r in caplog.records) == 1


# --- What reaches the models and the record ------------------------------------------------


async def test_no_model_id_reaches_any_model():
    lineup = multi_lineup()
    client = FakeClient(
        {
            lineup.model_for(ADVOCATES[0]): [Reply(BROKEN_ARGUMENT)],
            lineup.model_for(ADVOCATES[1]): [Fail(FailureKind.PROVIDER)],
            lineup.model_for(JUDGES[0]): [Fail(FailureKind.TRANSIENT)],
        }
    )

    result, _ = await hear(client, lineup)

    assert result.switches and result.status is HearingStatus.FINISHED
    models = {a.model for r in result.speakers for a in r.attempts}
    for _, messages in client.calls:
        text = text_of(messages)
        assert not any(model in text for model in models)
        assert not MODEL_ID.search(text), MODEL_ID.search(text)


async def test_a_failure_is_recorded_with_the_clients_message():
    lineup = multi_lineup()
    model = lineup.model_for(JUDGES[2])
    client = FakeClient({model: [Fail(FailureKind.BAD_REQUEST, status=413)]})

    result, events = await hear(client, lineup)

    attempt = result.speaker(JUDGES[2]).attempts[0]
    assert attempt.error == f"{model}: scripted bad_request failure"
    assert attempt.failure_kind is FailureKind.BAD_REQUEST
    failed = next(e for e in events if e.type == "attempt_failed")
    assert failed.failure_kind is FailureKind.BAD_REQUEST
