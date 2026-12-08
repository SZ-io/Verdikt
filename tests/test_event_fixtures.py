"""The event fixtures: the contract between the runner and the hearing page (#68).

tests/make_event_fixtures.py runs real offline hearings and saves their events in
tests/data/events/; the page's Node tests replay those files. These tests make sure the files
are still what the runner produces today, so the page is never tested against stale events.
"""

import json

from make_event_fixtures import (
    FIXTURES_DIR,
    LATENCY_S,
    SCENARIOS,
    fix_latencies,
    make_fixtures,
)
from pydantic import TypeAdapter
from test_runner import without_latency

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

    assert sorted(fresh) == sorted([*EVENT_FILES, "page-data.json"])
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
