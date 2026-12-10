"""The event fixtures: the contract between the runner and the hearing page (#68).

tests/make_event_fixtures.py runs real offline hearings and saves their events in
tests/data/events/; the page's Node tests replay those files. These tests make sure the files
are still what the runner produces today, so the page is never tested against stale events.
"""

import json

from make_event_fixtures import (
    ADVOCATES,
    FIXTURES_DIR,
    JUDGES,
    LATENCY_S,
    SCENARIOS,
    UNREADABLE,
    fix_latencies,
    fixed_settings,
    lineup_models,
    make_fixtures,
    run_one,
)
from pydantic import TypeAdapter
from test_runner import without_latency

from verdikt.config import HearingMode
from verdikt.lineup import Pool
from verdikt.llm import FailureKind
from verdikt.llm.fake import Fail
from verdikt.runner import RunnerEvent

EVENTS = TypeAdapter(RunnerEvent)
EVENT_FILES = sorted(f"{name}.json" for name in SCENARIOS)
FINAL = {"hearing_finished", "hearing_failed", "hearing_stopped"}


def runner_event_types() -> set[str]:
    """Every type in the runner's event union, read from its schema (as test_event_fields.py
    does), so a new event type shows up here by itself."""
    return set(EVENTS.json_schema()["discriminator"]["mapping"])


def committed(name: str) -> str:
    return (FIXTURES_DIR / name).read_text()


def events_in(name: str) -> list[dict]:
    return json.loads(committed(name))


async def test_the_committed_fixtures_are_what_the_runner_makes_today():
    # If this fails, an event changed: run `uv run python tests/make_event_fixtures.py` and
    # review the diff of tests/data/events/ in the pull request.
    fresh = await make_fixtures()

    assert sorted(fresh) == sorted([*EVENT_FILES, "page-data.json", "start-data.json"])
    for name, text in fresh.items():
        assert text == committed(name), f"{name} is out of date"


def test_every_event_is_a_runner_event():
    for name in EVENT_FILES:
        for event in events_in(name):
            EVENTS.validate_python(event)


def test_the_fixtures_cover_every_event_type():
    used = {event["type"] for name in EVENT_FILES for event in events_in(name)}

    assert len(runner_event_types()) == 13
    assert used == runner_event_types()


def test_each_fixture_ends_as_its_name_says():
    expected = {
        "finished-multi.json": "hearing_finished",
        "finished-single-repair.json": "hearing_finished",
        "ruling-not-given.json": "hearing_finished",
        "advocate-failed.json": "hearing_failed",
        "auth-failed.json": "hearing_failed",
        "stopped.json": "hearing_stopped",
        "reopened-finished-multi.json": "hearing_finished",
    }
    assert sorted(expected) == EVENT_FILES
    for name, last in expected.items():
        events = events_in(name)
        assert events[0]["type"] == "hearing_started"
        assert events[-1]["type"] == last
        assert [e["type"] for e in events[:-1] if e["type"] in FINAL] == []


def test_the_failure_fixtures_hold_what_they_are_for():
    failed = events_in("advocate-failed.json")[-1]
    assert failed["failure"]["reason"] == "advocate_without_argument"
    assert {"cancelled", "not_run"} <= {s["status"] for s in failed["result"]["speakers"]}
    assert events_in("auth-failed.json")[-1]["failure"]["reason"] == "auth"
    assert events_in("stopped.json")[-1]["reason"] == "shutdown"
    single = events_in("finished-single-repair.json")
    assert single[0]["mode"] == "single"
    assert {"repair_requested", "substitution"} <= {e["type"] for e in single}
    not_given = events_in("ruling-not-given.json")
    assert [e["verdict"] for e in not_given if e["type"] == "ruling_done"].count(None) == 1


def test_fix_latencies_changes_only_latencies():
    for name in EVENT_FILES:
        events = events_in(name)
        bumped = [_with_latency(event, 9.75) for event in events]

        assert fix_latencies(bumped) == events  # every latency goes back to LATENCY_S
        assert without_latency(fix_latencies(bumped)) == without_latency(bumped)  # nothing else


def test_fix_latencies_reaches_every_depth():
    data = {"latency_s": 3, "a": [{"latency_s": 2, "b": {"latency_s": 1, "c": 0}}]}

    assert fix_latencies(data) == {
        "latency_s": LATENCY_S,
        "a": [{"latency_s": LATENCY_S, "b": {"latency_s": LATENCY_S, "c": 0}}],
    }


def _with_latency(data, value):
    if isinstance(data, dict):
        return {k: value if k == "latency_s" else _with_latency(v, value) for k, v in data.items()}
    if isinstance(data, list):
        return [_with_latency(v, value) for v in data]
    return data


# --- Every attempt uses the model announced for its speaker (B115) --------------------------
# The page takes a speaker's model only from hearing_started and substitution. That is enough
# because the engine reads the model from the lineup at the start of each turn, uses it for the
# first try and the repair, and changes it only through Lineup.substitute, which touches that
# one speaker and is followed by the substitution event before the next attempt.


def unannounced_models(events: list[dict]) -> list[str]:
    """Each attempt_started, and each substitution's old model, whose model is not the one
    announced for that speaker so far."""
    announced: dict[str, str] = {}
    problems = []
    for i, event in enumerate(events):
        if event["type"] == "hearing_started":
            announced = dict(event["models"])
        elif event["type"] == "substitution":
            key = event["speaker_key"]
            if announced.get(key) != event["old_model"]:
                problems.append(f"{i}: {key} switched from {event['old_model']}")
            announced[key] = event["new_model"]
        elif event["type"] == "attempt_started":
            key = event["speaker_key"]
            if announced.get(key) != event["model"]:
                problems.append(f"{i}: {key} attempt {event['attempt']} on {event['model']}")
    return problems


async def single_model_advocate_falls_back_first() -> list[dict]:
    """Single-model mode: the very first call fails, so that advocate moves to the second model
    before anyone else has spoken, and its first answer there needs a repair. Every other
    speaker, the judges included, starts after the switch and must keep the first model."""
    first, second = fixed_settings().single_models[:2]
    script = {first: [Fail(FailureKind.PROVIDER, status=404)], second: [UNREADABLE]}
    return await run_one(HearingMode.SINGLE, 7, script)


async def multi_model_judge_falls_back_with_a_repair() -> list[dict]:
    """Multi-model mode: a judge's model fails, and its spare's first answer needs a repair."""
    models, spares = await lineup_models(HearingMode.MULTI, 8)
    judge = models[JUDGES[0]]
    spare = spares[Pool.JUDGE][0]
    return await run_one(
        HearingMode.MULTI, 8, {judge: [Fail(FailureKind.PROVIDER, status=404)], spare: [UNREADABLE]}
    )


async def test_every_attempt_uses_the_model_announced_for_its_speaker():
    single = await single_model_advocate_falls_back_first()
    multi = await multi_model_judge_falls_back_with_a_repair()
    hearings = {name: events_in(name) for name in EVENT_FILES}
    hearings |= {"single fallback first": single, "multi judge fallback": multi}

    for name, events in hearings.items():
        assert unannounced_models(events) == [], name

    # The extra hearings hold what they are for.
    swaps = [e for e in single if e["type"] == "substitution"]
    assert len(swaps) == 1 and swaps[0]["speaker_key"] in ADVOCATES
    first_judge = next(
        i
        for i, e in enumerate(single)
        if e["type"] == "attempt_started" and e["speaker_key"] in JUDGES
    )
    assert single.index(swaps[0]) < first_judge  # the judges start after the fallback
    for events, key in ((single, swaps[0]["speaker_key"]), (multi, JUDGES[0])):
        repairs = [
            e
            for e in events
            if e["type"] == "attempt_started"
            and e["speaker_key"] == key
            and e["purpose"] == "repair"
        ]
        assert repairs, "a repair on the substituted model"


def test_the_announced_model_check_catches_bad_samples():
    started = {"type": "hearing_started", "models": {"a": "m/1", "b": "m/1"}}
    attempt = {"type": "attempt_started", "speaker_key": "a", "attempt": 1}

    assert unannounced_models([started, {**attempt, "model": "m/1"}]) == []
    # An attempt on a model never announced for that speaker, even if another speaker has it.
    assert unannounced_models([started, {**attempt, "model": "m/2"}]) == ["1: a attempt 1 on m/2"]
    swap = {"type": "substitution", "speaker_key": "b", "old_model": "m/1", "new_model": "m/2"}
    assert unannounced_models([started, swap, {**attempt, "model": "m/2"}]) == [
        "2: a attempt 1 on m/2"
    ]
    # A switch that names the wrong old model.
    assert unannounced_models([started, {**swap, "old_model": "m/9"}]) == ["1: b switched from m/9"]


def test_a_reopened_hearing_streams_the_same_events_as_the_live_one():
    # finished-multi's hearing, saved and read back after a "restart" (#84): byte-equal.
    assert committed("reopened-finished-multi.json") == committed("finished-multi.json")
