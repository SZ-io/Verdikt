"""Exporting an ended hearing as JSON (GET /hearings/{id}/export.json, issue #84).

The requests reuse the stream tests' helper and fixtures. A restart is serve() again with the same
store: a new runner with an empty memory, on the same SQLite file.
"""

import asyncio
import json

from test_runner import CrashingClient, events_of, settings, wait_for_saves
from test_stream import (
    Request,
    edit_rows,
    finished,
    held_judges,
    serve,  # noqa: F401 (a fixture)
    sse_events,
    start,
    store,  # noqa: F401 (a fixture: a store on a SQLite file in tmp_path)
    store_url,  # noqa: F401 (a fixture: that store's URL)
    stream_bytes,
)

from verdikt.labels import LABELS
from verdikt.llm import Fail, FailureKind, FakeClient
from verdikt.main import EXPORT_RUNNING_MESSAGE
from verdikt.storage import HearingStore

KEYS = ["id", "kind", "state", "created_at", "ended_at", "events", "result"]
FAKE_KEY = "sk-or-" + "fake-key-" + "9" * 12
FAKE_PASSWORD = "fake-" + "pw" * 4 + "-7Q"


async def export(hearing_id: str) -> tuple[Request, bytes]:
    async with Request("GET", f"/hearings/{hearing_id}/export.json") as reply:
        body = await reply.body_bytes()
    return reply, body


async def test_a_finished_hearing_in_memory(serve):  # noqa: F811
    runner = serve()
    hearing_id, _ = await finished(runner)
    _, stream = await stream_bytes(hearing_id)

    reply, body = await export(hearing_id)

    assert reply.status == 200
    assert reply.headers["content-type"] == "application/json"
    assert (
        reply.headers["content-disposition"]
        == f'attachment; filename="verdikt-hearing-{hearing_id}.json"'
    )
    data = json.loads(body)
    assert list(data) == KEYS
    assert data["id"] == hearing_id and data["state"] == "finished"
    assert data["events"] == [json.loads(e["data"]) for e in sse_events(stream)]
    assert data["result"] == json.loads(runner.result(hearing_id).model_dump_json())
    assert data["created_at"].endswith("Z") and data["ended_at"].endswith("Z")
    assert data["ended_at"] >= data["created_at"]


async def test_the_same_export_after_a_restart(serve, store):  # noqa: F811
    runner = serve(store=store)
    hearing_id, _ = await finished(runner)
    await wait_for_saves(runner)
    _, before = await export(hearing_id)

    serve(store=store)  # the restart
    reply, after = await export(hearing_id)

    assert reply.status == 200
    assert after == before


async def test_failed_crashed_and_stopped_hearings_after_a_restart(serve, store):  # noqa: F811
    s = settings()
    auth = FakeClient({m: [Fail(FailureKind.AUTH, status=401)] for m in s.representative_models})
    ids, runners = {}, []
    for state, client in (("failed", auth), ("crashed", CrashingClient())):
        runner = serve(client, store=store)
        ids[state], _ = await finished(runner)
        runners.append(runner)
    stopped_runner = serve(held_judges(asyncio.Event()), store=store)
    ids["stopped"] = await start()
    await asyncio.sleep(0.01)
    await stopped_runner.aclose()  # stopped at shutdown, and saved
    for runner in runners:
        await wait_for_saves(runner)

    serve(store=store)  # the restart
    for state, hearing_id in ids.items():
        reply, body = await export(hearing_id)
        data = json.loads(body)
        assert reply.status == 200, state
        assert data["state"] == state
        if state == "failed":
            assert data["result"]["failure"] is not None
        else:
            assert data["result"] is None
            assert data["events"][-1]["type"] == "hearing_stopped"


async def test_a_running_hearing_is_409(serve):  # noqa: F811
    release = asyncio.Event()
    runner = serve(held_judges(release))
    hearing_id = await start()

    reply, body = await export(hearing_id)

    assert reply.status == 409
    assert json.loads(body) == {"detail": EXPORT_RUNNING_MESSAGE}
    assert runner.status(hearing_id).value == "running"
    release.set()


async def test_an_unknown_id_is_404_with_the_text_for_the_storage_state(serve, store):  # noqa: F811
    serve()
    off, off_body = await export("0" * 32)
    serve(store=store)
    on, on_body = await export("0" * 32)

    assert off.status == on.status == 404
    assert json.loads(off_body) == {"detail": LABELS.not_found_body}
    assert json.loads(on_body) == {"detail": LABELS.not_found_body_saved}


async def test_a_saved_hearing_that_cant_be_read_is_500(serve, store, store_url):  # noqa: F811
    runner = serve(store=store)
    hearing_id, _ = await finished(runner)
    await wait_for_saves(runner)
    edit_rows(store_url, "UPDATE hearings SET storage_version = 2")
    serve(store=store)

    reply, body = await export(hearing_id)

    assert reply.status == 500
    assert json.loads(body) == {"detail": LABELS.reopen_unreadable_body}


async def test_a_database_that_fails_while_loading_is_503(serve, store, store_url):  # noqa: F811
    serve(store=store)
    edit_rows(store_url, "DROP TABLE hearings")

    reply, body = await export("0" * 32)

    assert reply.status == 503
    assert reply.headers["retry-after"] == "30"
    assert json.loads(body) == {"detail": LABELS.reopen_unavailable_body}


async def test_no_secret_in_the_export(serve, store, monkeypatch):  # noqa: F811
    monkeypatch.setenv("OPENROUTER_API_KEY", FAKE_KEY)
    raw = "postgresql://verdikt:" + FAKE_PASSWORD + "@db.example:5432/verdikt"
    monkeypatch.setenv("DATABASE_URL", raw)
    s = settings()  # holds the fake key and URL, as the app's settings would
    assert s.openrouter_api_key.get_secret_value() == FAKE_KEY
    runner = serve(FakeClient(), s, store=store)  # demo client, real-looking settings
    hearing_id = await runner.start(seed=1)  # the start route refuses while a key is set
    await events_of(runner, hearing_id)
    await wait_for_saves(runner)
    _, from_memory = await export(hearing_id)
    serve(FakeClient(), s, store=store)
    _, from_store = await export(hearing_id)

    for body in (from_memory, from_store):
        assert FAKE_KEY.encode() not in body
        assert FAKE_PASSWORD.encode() not in body


async def test_without_a_database(serve):  # noqa: F811
    runner = serve()
    hearing_id, _ = await finished(runner)

    reply, body = await export(hearing_id)

    assert reply.status == 200
    assert list(json.loads(body)) == KEYS


async def test_memory_comes_first_for_the_export(serve, store, monkeypatch):  # noqa: F811
    runner = serve(store=store)
    hearing_id, _ = await finished(runner)
    reads = []
    monkeypatch.setattr(HearingStore, "find", lambda self, i: reads.append(i))

    reply, _ = await export(hearing_id)

    assert reply.status == 200
    assert reads == []


async def test_a_saved_hearing_edited_to_running_is_500_not_running(serve, store, store_url):  # noqa: F811
    # B144: the page, the stream and the export all refuse it as unreadable.
    runner = serve(store=store)
    hearing_id, _ = await finished(runner)
    await wait_for_saves(runner)
    edit_rows(store_url, "UPDATE hearings SET state = 'running'")
    serve(store=store)  # the restart

    reply, body = await export(hearing_id)
    async with Request("GET", f"/hearings/{hearing_id}") as page:
        await page.body_bytes()
    async with Request("GET", f"/hearings/{hearing_id}/events") as events:
        events_body = await events.body_bytes()

    assert reply.status == 500
    assert json.loads(body) == {"detail": LABELS.reopen_unreadable_body}
    assert page.status == 500
    assert events.status == 500
    assert json.loads(events_body) == {"detail": LABELS.reopen_unreadable_body}
