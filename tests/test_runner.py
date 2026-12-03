"""The hearing runner (runner.py): background hearings, readers, the limit, memory, shutdown.

Fake client only; nothing here reaches the network. Hearings are held with the fake client's
Hold step instead of sleeps, and every time limit in a check has a wide margin.
"""

import asyncio
import logging
import re
import time

import pytest
from pydantic import TypeAdapter

from verdikt.case import CASE
from verdikt.config import HearingMode, Settings
from verdikt.hearing import AttemptFailed, AttemptStarted, Outcome, run_hearing
from verdikt.lineup import LineupError, ModelCatalog, lineup_from_settings
from verdikt.llm import Fail, FailureKind, FakeClient, Hold
from verdikt.runner import (
    CRASHED_MESSAGE,
    KEEP_FINISHED_HEARINGS,
    SHUTDOWN_MESSAGE,
    HearingRunner,
    HearingStopped,
    RunnerBusy,
    RunnerClosed,
    RunnerEvent,
    RunState,
    UnknownHearing,
)

# Generous: a fake hearing takes milliseconds. Only stops a test that would otherwise hang.
HANG_GUARD_S = 10
# "At once": far longer than a start takes, far shorter than a hang.
AT_ONCE_S = 1.0

ID = re.compile(r"[0-9a-f]{32}")
JUDGES = [judge.key for judge in CASE.judges]


def settings(**values) -> Settings:
    return Settings(_env_file=None, **values)


def every_model(s: Settings) -> list[str]:
    return [*s.judge_models, *s.representative_models, *s.single_models]


def held(models: list[str], event: asyncio.Event, times: int = 1) -> FakeClient:
    """A fake client whose calls to these models wait until the event is set."""
    return FakeClient({model: [Hold(event)] * times for model in models})


def make_runner(client=None, s: Settings | None = None, catalog=None, **kwargs) -> HearingRunner:
    return HearingRunner(
        client if client is not None else FakeClient(),
        s if s is not None else settings(),
        catalog if catalog is not None else ModelCatalog(),
        **kwargs,
    )


async def events_of(runner: HearingRunner, hearing_id: str, start: int = 0) -> list:
    async with asyncio.timeout(HANG_GUARD_S):
        return [event async for event in runner.follow(hearing_id, start=start)]


async def wait_until(condition) -> None:
    async with asyncio.timeout(HANG_GUARD_S):
        while not condition():
            await asyncio.sleep(0.001)


def without_latency(data):
    """Plain data with every measured time removed, so two runs can be compared."""
    if isinstance(data, dict):
        return {k: without_latency(v) for k, v in data.items() if k != "latency_s"}
    if isinstance(data, list):
        return [without_latency(v) for v in data]
    return data


@pytest.fixture
async def runners():
    """Runners made in a test are shut down after it, so no task outlives the test."""
    made: list[HearingRunner] = []

    def make(*args, **kwargs) -> HearingRunner:
        runner = make_runner(*args, **kwargs)
        made.append(runner)
        return runner

    yield make
    for runner in made:
        await runner.aclose()


# --- A hearing starts in the background and has an id --------------------------------------


async def test_start_returns_an_id_at_once(runners):
    release = asyncio.Event()
    s = settings()
    runner = runners(held(every_model(s), release), s)

    began = time.monotonic()
    hearing_id = await runner.start(seed=1)

    assert time.monotonic() - began < AT_ONCE_S
    assert ID.fullmatch(hearing_id)
    assert runner.status(hearing_id) is RunState.RUNNING
    assert runner.running == 1
    release.set()
    await events_of(runner, hearing_id)
    assert runner.status(hearing_id) is RunState.FINISHED


async def test_two_hearings_get_different_ids(runners):
    runner = runners()

    first = await runner.start(seed=1)
    second = await runner.start(seed=1)

    assert first != second
    assert ID.fullmatch(first) and ID.fullmatch(second)


async def test_no_reader_is_needed():
    s = settings()
    runner = make_runner(FakeClient(), s)

    hearing_id = await runner.start(seed=7)
    await wait_until(lambda: runner.status(hearing_id) is not RunState.RUNNING)

    lineup = await lineup_from_settings(CASE, s, seed=7)
    direct = await run_hearing(FakeClient(), lineup)
    assert runner.status(hearing_id) is RunState.FINISHED
    got = runner.result(hearing_id)
    assert without_latency(got.model_dump(mode="json")) == without_latency(
        direct.model_dump(mode="json")
    )
    await runner.aclose()


async def test_a_reader_leaving_does_not_stop_the_hearing(runners):
    release = asyncio.Event()
    s = settings()
    runner = runners(held(every_model(s), release), s)
    hearing_id = await runner.start(seed=1)

    reader = runner.follow(hearing_id)
    first = await anext(reader)
    await reader.aclose()  # the reader leaves
    release.set()
    await wait_until(lambda: runner.status(hearing_id) is not RunState.RUNNING)

    assert first.type == "hearing_started"
    assert runner.status(hearing_id) is RunState.FINISHED
    assert (await events_of(runner, hearing_id))[-1].type == "hearing_finished"


async def test_a_lineup_error_goes_back_to_the_caller(runners):
    runner = runners(s=settings(hearing_mode=HearingMode.SINGLE))

    with pytest.raises(LineupError, match="other/x"):
        await runner.start(model="other/x", seed=1)

    assert runner.running == 0
    assert runner._runs == {}  # no hearing was created


def test_every_event_parses_back_by_its_type():
    adapter = TypeAdapter(RunnerEvent)
    stopped = HearingStopped(reason="shutdown", message="x")

    assert adapter.validate_python(stopped.model_dump()) == stopped
    started = AttemptStarted(speaker_key="k", attempt=1, model="m", purpose="first")
    assert adapter.validate_python(started.model_dump()) == started


# --- Readers get every event from the start, then new ones ---------------------------------


async def test_a_late_reader_gets_everything(runners):
    runner = runners()
    hearing_id = await runner.start(seed=3)
    await wait_until(lambda: runner.status(hearing_id) is not RunState.RUNNING)

    events = await events_of(runner, hearing_id)

    assert events[0].type == "hearing_started"
    assert events[-1].type == "hearing_finished"
    assert events[-1].result == runner.result(hearing_id)
    assert len(events) > 20


async def test_a_reader_joining_midway(runners):
    release = asyncio.Event()
    s = settings()
    runner = runners(held(s.judge_models, release), s)
    hearing_id = await runner.start(seed=1)
    run = runner._runs[hearing_id]
    await wait_until(
        lambda: any(isinstance(e, AttemptStarted) and e.speaker_key in JUDGES for e in run.events)
    )

    reader = asyncio.create_task(events_of(runner, hearing_id))
    await asyncio.sleep(0.01)  # the reader catches up and waits
    release.set()
    seen = await reader

    assert seen == await events_of(runner, hearing_id)
    assert seen[0].type == "hearing_started"
    assert seen[-1].type == "hearing_finished"
    assert len({id(e) for e in seen}) == len(seen)  # none repeated


async def test_a_starting_index(runners):
    runner = runners()
    hearing_id = await runner.start(seed=3)
    everything = await events_of(runner, hearing_id)

    assert await events_of(runner, hearing_id, start=5) == everything[5:]


async def test_several_readers_get_the_same_events(runners):
    release = asyncio.Event()
    s = settings()
    runner = runners(held(every_model(s), release), s)
    hearing_id = await runner.start(seed=1)

    readers = [asyncio.create_task(events_of(runner, hearing_id)) for _ in range(3)]
    await asyncio.sleep(0.01)
    release.set()
    first, second, third = await asyncio.gather(*readers)

    assert first == second == third
    assert first[-1].type == "hearing_finished"


async def test_a_reader_that_never_reads_does_not_slow_the_hearing(runners):
    runner = runners()
    hearing_id = await runner.start(seed=1)
    idle = runner.follow(hearing_id)  # never asked for an event

    await wait_until(lambda: runner.status(hearing_id) is not RunState.RUNNING)

    assert runner.status(hearing_id) is RunState.FINISHED
    assert (await events_of(runner, hearing_id))[-1].type == "hearing_finished"
    await idle.aclose()


def test_an_unknown_id_is_named():
    runner = make_runner()

    with pytest.raises(UnknownHearing, match="nope"):
        runner.follow("nope")
    with pytest.raises(UnknownHearing, match="nope"):
        runner.status("nope")
    with pytest.raises(UnknownHearing, match="nope"):
        runner.result("nope")


# --- Only a limited number of hearings run at once -----------------------------------------


async def test_refused_at_the_limit(runners):
    release = asyncio.Event()
    s = settings(max_running_hearings=2)
    runner = runners(held(every_model(s), release, times=2), s)
    first = await runner.start(seed=1)
    second = await runner.start(seed=2)

    began = time.monotonic()
    with pytest.raises(RunnerBusy, match="limit 2"):
        await runner.start(seed=3)

    assert time.monotonic() - began < AT_ONCE_S
    assert runner.status(first) is RunState.RUNNING
    assert runner.status(second) is RunState.RUNNING
    assert runner.running == 2
    release.set()


class HeldFetch:
    """A catalog fetch that waits until released."""

    def __init__(self, ids: set[str]):
        self.ids = ids
        self.calls = 0
        self.release = asyncio.Event()

    async def __call__(self) -> set[str]:
        self.calls += 1
        await self.release.wait()
        return self.ids


async def test_starts_made_together(runners):
    s = settings(max_running_hearings=2, check_catalog=True)  # the fake pools
    fetch = HeldFetch(set(every_model(s)))
    runner = runners(s=s, catalog=ModelCatalog(fetch=fetch))

    starts = [asyncio.create_task(runner.start(seed=n)) for n in range(5)]
    await wait_until(lambda: fetch.calls == 1)
    await asyncio.sleep(0.01)
    fetch.release.set()
    outcomes = await asyncio.gather(*starts, return_exceptions=True)

    ids = [o for o in outcomes if isinstance(o, str)]
    refused = [o for o in outcomes if isinstance(o, RunnerBusy)]
    assert len(ids) == 2
    assert len(refused) == 3


async def test_a_finished_hearing_frees_its_slot(runners):
    runner = runners(s=settings(max_running_hearings=1))
    first = await runner.start(seed=1)
    await events_of(runner, first)

    second = await runner.start(seed=2)

    assert runner.status(first) is RunState.FINISHED
    assert ID.fullmatch(second)


async def test_a_failed_hearing_frees_its_slot(runners):
    s = settings(max_running_hearings=1)
    auth = Fail(FailureKind.AUTH, status=401)
    runner = runners(FakeClient({m: [auth] for m in s.representative_models}), s)
    first = await runner.start(seed=1)
    events = await events_of(runner, first)

    second = await runner.start(seed=2)

    assert events[-1].type == "hearing_failed"
    assert runner.status(first) is RunState.FAILED
    assert ID.fullmatch(second)


async def test_a_lineup_error_frees_its_slot(runners):
    runner = runners(s=settings(max_running_hearings=1, hearing_mode=HearingMode.SINGLE))
    with pytest.raises(LineupError):
        await runner.start(model="other/x", seed=1)

    assert ID.fullmatch(await runner.start(seed=1))


# --- Finished hearings stay in memory, up to a fixed number --------------------------------


def test_twenty_ended_hearings_are_kept():
    assert KEEP_FINISHED_HEARINGS == 20


async def test_the_result_can_be_read_after_the_end(runners):
    runner = runners()
    hearing_id = await runner.start(seed=1)
    await events_of(runner, hearing_id)

    assert runner.status(hearing_id) is RunState.FINISHED
    assert runner.result(hearing_id).count is not None


async def test_the_oldest_is_dropped(runners):
    runner = runners()
    ids = []
    for n in range(KEEP_FINISHED_HEARINGS + 1):
        ids.append(await runner.start(seed=n))
        await events_of(runner, ids[-1])

    with pytest.raises(UnknownHearing):
        runner.status(ids[0])
    for hearing_id in ids[1:]:
        assert runner.status(hearing_id) is RunState.FINISHED


async def test_a_reader_of_a_dropped_hearing_finishes(runners):
    release = asyncio.Event()
    s = settings()
    runner = runners(held(every_model(s), release), s)
    first = await runner.start(seed=0)
    reader = runner.follow(first)
    assert (await anext(reader)).type == "hearing_started"

    release.set()
    await wait_until(lambda: runner.status(first) is not RunState.RUNNING)
    for n in range(1, KEEP_FINISHED_HEARINGS + 1):
        await events_of(runner, await runner.start(seed=n))
    with pytest.raises(UnknownHearing):
        runner.status(first)

    async with asyncio.timeout(HANG_GUARD_S):
        rest = [event async for event in reader]
    assert rest[-1].type == "hearing_finished"
    assert rest[0].type != "hearing_started"


# --- A crash or a shutdown ends every hearing with a final event ---------------------------


class CrashingClient:
    """A model client with a bug: every call raises an error that is not a model error."""

    async def stream(self, model, messages, **kwargs):
        raise RuntimeError("a bug in the client")
        yield  # makes this an async generator

    async def aclose(self) -> None:
        pass


async def test_a_crash(runners, caplog):
    caplog.set_level(logging.ERROR)
    runner = runners(CrashingClient(), settings(max_running_hearings=1))
    hearing_id = await runner.start(seed=1)

    events = await events_of(runner, hearing_id)

    assert runner.status(hearing_id) is RunState.CRASHED
    assert events[-1] == HearingStopped(reason="crashed", message=CRASHED_MESSAGE)
    assert "a bug in the client" not in events[-1].message
    assert "crashed" in caplog.text and "a bug in the client" in caplog.text
    assert runner.result(hearing_id) is None
    assert runner.running == 0
    assert ID.fullmatch(await runner.start(seed=2))  # its slot is free


async def test_shutdown_stops_running_hearings():
    release = asyncio.Event()
    s = settings()
    runner = make_runner(held(every_model(s), release, times=2), s)
    ids = [await runner.start(seed=1), await runner.start(seed=2)]
    readers = [asyncio.create_task(events_of(runner, i)) for i in ids]
    await asyncio.sleep(0.01)

    began = time.monotonic()
    await runner.aclose()
    seen = await asyncio.gather(*readers)

    assert time.monotonic() - began < AT_ONCE_S  # cancelled hearings end at once
    for hearing_id, events in zip(ids, seen, strict=True):
        assert runner.status(hearing_id) is RunState.STOPPED
        assert events[-1] == HearingStopped(reason="shutdown", message=events[-1].message)
        cancelled = [
            e for e in events if isinstance(e, AttemptFailed) and e.outcome is Outcome.CANCELLED
        ]
        assert cancelled  # the held attempts were recorded as cancelled
    assert runner.running == 0


class PausedSleep:
    """A pace's sleep that never returns until cancelled: a hearing stuck mid-pause, no timing."""

    def __init__(self):
        self.entered = 0

    async def __call__(self, seconds: float) -> None:
        self.entered += 1
        await asyncio.Event().wait()


@pytest.mark.parametrize("mode", [HearingMode.MULTI, HearingMode.SINGLE])
async def test_shutdown_during_a_pause(mode):
    sleep = PausedSleep()
    # A wait limit far beyond the hang guard: returning inside the guard proves shutdown did not
    # wait it out, without measuring any time.
    runner = make_runner(FakeClient(pace_s=0.1, sleep=sleep), shutdown_wait_s=3600)
    hearing_id = await runner.start(mode=mode, seed=1)
    reader = asyncio.create_task(events_of(runner, hearing_id))
    advocates = len(CASE.representatives)
    await wait_until(lambda: sleep.entered == advocates)  # every advocate is mid-pause

    async with asyncio.timeout(HANG_GUARD_S):
        await runner.aclose()
    events = await reader

    assert runner.status(hearing_id) is RunState.STOPPED
    assert events[-1] == HearingStopped(reason="shutdown", message=SHUTDOWN_MESSAGE)
    started = [e for e in events if isinstance(e, AttemptStarted)]
    cancelled = [
        e for e in events if isinstance(e, AttemptFailed) and e.outcome is Outcome.CANCELLED
    ]
    assert len(started) == len(cancelled) == advocates  # every running attempt, cancelled
    assert runner.running == 0
    assert runner._runs[hearing_id].task.done()  # no task left running


class StubbornClient:
    """A model client that holds on to its cancellation until the test lets it go."""

    def __init__(self):
        self.let_go = asyncio.Event()

    async def stream(self, model, messages, **kwargs):
        try:
            await asyncio.Event().wait()  # never answers
        except asyncio.CancelledError:
            await self.let_go.wait()  # ignores the cancellation for now
            raise
        yield ""  # makes this an async generator

    async def aclose(self) -> None:
        pass


async def test_shutdown_does_not_wait_for_ever():
    client = StubbornClient()
    runner = make_runner(client, shutdown_wait_s=0.2)
    hearing_id = await runner.start(seed=1)
    task = runner._runs[hearing_id].task
    await asyncio.sleep(0.01)

    began = time.monotonic()
    await runner.aclose()
    took = time.monotonic() - began

    assert took < 0.2 + 2
    assert runner.status(hearing_id) is RunState.STOPPED
    events = await events_of(runner, hearing_id)
    assert events[-1].type == "hearing_stopped"
    assert events[-1].reason == "shutdown"
    # Clean up: let the stray hearing go, and check it changed nothing.
    client.let_go.set()
    with pytest.raises(asyncio.CancelledError):
        async with asyncio.timeout(HANG_GUARD_S):
            await task
    assert runner.status(hearing_id) is RunState.STOPPED
    assert (await events_of(runner, hearing_id)) == events


async def test_no_start_during_shutdown():
    runner = make_runner()
    await runner.aclose()

    with pytest.raises(RunnerClosed, match="shutting down"):
        await runner.start(seed=1)


async def test_a_start_drawing_its_lineup_when_shutdown_begins_is_refused():
    s = settings(check_catalog=True)
    fetch = HeldFetch(set(every_model(s)))
    runner = make_runner(s=s, catalog=ModelCatalog(fetch=fetch))

    start = asyncio.create_task(runner.start(seed=1))
    await wait_until(lambda: fetch.calls == 1)
    await runner.aclose()
    fetch.release.set()

    with pytest.raises(RunnerClosed):
        await start
    assert runner.running == 0


async def test_finished_hearings_are_left_alone():
    runner = make_runner()
    hearing_id = await runner.start(seed=1)
    before = await events_of(runner, hearing_id)

    await runner.aclose()

    assert runner.status(hearing_id) is RunState.FINISHED
    after = await events_of(runner, hearing_id)
    assert after == before
    assert not any(e.type == "hearing_stopped" for e in after)


async def test_a_hearing_cancelled_before_it_ever_runs_frees_its_slot():
    # B81: shutdown in the same step as the start, so the hearing's task never takes a step.
    runner = make_runner()
    hearing_id = await runner.start(seed=1)
    await runner.aclose()

    assert runner.running == 0
    assert list(runner._ended).count(hearing_id) == 1
    assert runner.status(hearing_id) is RunState.STOPPED
    events = await events_of(runner, hearing_id)
    assert events == [HearingStopped(reason="shutdown", message=SHUTDOWN_MESSAGE)]


async def test_a_hearing_that_ends_normally_is_released_once():
    runner = make_runner()
    hearing_id = await runner.start(seed=1)
    await events_of(runner, hearing_id)
    await asyncio.sleep(0)  # let the task's done-callback run as well

    assert runner.running == 0
    assert list(runner._ended).count(hearing_id) == 1
    await runner.aclose()
    assert runner.running == 0
