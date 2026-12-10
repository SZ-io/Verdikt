"""Finding a hearing in memory or in the store, and its export (verdikt.reopen, issue #84).

A real runner and a real store on a SQLite file in tmp_path. "Only in the store" is a second,
empty runner on the same store: what a restarted app sees.
"""

import asyncio
import uuid

import pytest

from verdikt.config import Settings
from verdikt.lineup import ModelCatalog
from verdikt.llm import FakeClient, Hold
from verdikt.reopen import HearingExport, HearingNotFound, find_hearing
from verdikt.runner import HearingRunner
from verdikt.storage import (
    HearingStore,
    StorageState,
    StorageUnavailable,
    UnreadableHearing,
    open_store,
)

HANG_GUARD_S = 10


def settings(**values) -> Settings:
    return Settings(_env_file=None, **values)


@pytest.fixture
async def store(tmp_path):
    opened, state = await open_store(settings(database_url=f"sqlite:///{tmp_path}/v.db"))
    assert state is StorageState.ON
    yield opened
    opened.close()


@pytest.fixture
async def runners():
    made: list[HearingRunner] = []

    def make(client=None, saver=None) -> HearingRunner:
        runner = HearingRunner(client or FakeClient(), settings(), ModelCatalog(), saver=saver)
        made.append(runner)
        return runner

    yield make
    for runner in made:
        await runner.aclose()


async def read_all(events) -> list:
    async with asyncio.timeout(HANG_GUARD_S):
        return [event async for event in events]


async def finished_and_saved(runners, store) -> tuple[HearingRunner, str]:
    """A hearing run to its end and saved; the runner returned still holds it."""
    runner = runners(saver=store)
    hearing_id = await runner.start(seed=1)
    await read_all(runner.follow(hearing_id))
    async with asyncio.timeout(HANG_GUARD_S):
        while runner._saves:
            await asyncio.wait(list(runner._saves))
    return runner, hearing_id


async def test_a_hearing_in_memory_is_found_without_reading_the_store(runners, store, monkeypatch):
    runner, hearing_id = await finished_and_saved(runners, store)
    reads = []
    monkeypatch.setattr(HearingStore, "find", lambda self, i: reads.append(i))

    found = await find_hearing(runner, store, hearing_id)

    assert found.runner is runner and found.saved is None
    assert reads == []


async def test_a_hearing_only_in_the_store_is_found_and_ended(runners, store):
    first, hearing_id = await finished_and_saved(runners, store)
    expected = await read_all(first.follow(hearing_id))

    found = await find_hearing(runners(), store, hearing_id)

    assert found.saved is not None and found.runner is None
    assert found.running is False
    assert await read_all(found.follow(0)) == expected
    assert await read_all(found.follow(len(expected) - 2)) == expected[-2:]


async def test_following_a_saved_hearing_past_its_end_gives_nothing(runners, store):
    first, hearing_id = await finished_and_saved(runners, store)
    count = len(await read_all(first.follow(hearing_id)))
    found = await find_hearing(runners(), store, hearing_id)

    assert await read_all(found.follow(count)) == []
    assert await read_all(found.follow(count + 5)) == []


async def test_an_unknown_id_is_not_found_with_or_without_a_store(runners, store):
    with pytest.raises(HearingNotFound):
        await find_hearing(runners(), store, uuid.uuid4().hex)
    with pytest.raises(HearingNotFound):
        await find_hearing(runners(), None, uuid.uuid4().hex)


async def test_without_a_store_a_dropped_hearing_is_not_found(runners, store):
    _, hearing_id = await finished_and_saved(runners, store)

    with pytest.raises(HearingNotFound):
        await find_hearing(runners(), None, hearing_id)


@pytest.mark.parametrize("error", [UnreadableHearing, StorageUnavailable])
async def test_the_stores_errors_pass_through(runners, store, monkeypatch, error):
    def fail(self, hearing_id):
        raise error(hearing_id)

    monkeypatch.setattr(HearingStore, "find", fail)

    with pytest.raises(error):
        await find_hearing(runners(), store, uuid.uuid4().hex)


async def test_a_running_hearing_has_no_export(runners):
    release = asyncio.Event()
    s = settings()
    models = [*s.judge_models, *s.representative_models, *s.single_models]
    runner = runners(FakeClient({m: [Hold(release)] for m in models}))
    hearing_id = await runner.start(seed=1)
    await asyncio.sleep(0.01)

    found = await find_hearing(runner, None, hearing_id)

    assert found.running is True
    assert found.export() is None
    release.set()


async def test_the_export_is_the_same_from_memory_and_from_the_store(runners, store):
    first, hearing_id = await finished_and_saved(runners, store)

    from_memory = (await find_hearing(first, store, hearing_id)).export()
    from_store = (await find_hearing(runners(), store, hearing_id)).export()

    assert from_memory.model_dump_json() == from_store.model_dump_json()
    assert list(HearingExport.model_fields) == [
        "id",
        "state",
        "created_at",
        "ended_at",
        "events",
        "result",
    ]
