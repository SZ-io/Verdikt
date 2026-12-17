"""Saving ended hearings (the storage package, issue #83): the setting, the URL, the table, the
store's save and load, and secrets.

Every test uses SQLite in tmp_path. No test makes a Postgres engine connect: psycopg connects
through its own C library, which the no_network fixture in conftest.py cannot block.
"""

import asyncio
import dataclasses
import json
import logging
import re
import uuid
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote, quote_plus

import pytest
from conftest import CLEARED_SETTINGS
from pydantic import SecretStr, ValidationError
from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    DateTime,
    Float,
    Integer,
    String,
    Text,
    create_engine,
    text,
)
from sqlalchemy.exc import ArgumentError

from verdikt.answers import ERROR_CODES
from verdikt.case import CASE
from verdikt.config import HearingKind, HearingMode, Settings
from verdikt.hearing import HearingResult, HearingStarted, HearingStatus, run_hearing
from verdikt.lineup import ModelCatalog, draw_lineup
from verdikt.llm import Fail, FailureKind, FakeClient, Hold
from verdikt.outputs import JUDGE_FORMAT
from verdikt.prompts import PROMPT_VERSION
from verdikt.runner import EndedHearing, HearingRunner, HearingStopped, RunState
from verdikt.storage import (
    HIDDEN,
    POSTGRES_DRIVER,
    STORAGE_VERSION,
    TIMEOUT_S,
    EventLog,
    HearingRow,
    HearingStore,
    StorageState,
    StorageUnavailable,
    UnreadableHearing,
    UnsupportedDatabase,
    engine_options,
    engine_url,
    hidden_url,
    make_engine,
    open_store,
    redact,
)

ROOT = Path(__file__).parents[1]

# A password built from parts, so no URL with a password is written in the repo (gitleaks).
FAKE_PASSWORD = "fake-" + "pw" * 4 + "-7Q"


# --- The setting (design D7) -------------------------------------------------------------------


def test_database_url_defaults_to_none():
    assert Settings(_env_file=None).database_url is None


def test_an_empty_database_url_counts_as_unset(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "")

    assert Settings(_env_file=None).database_url is None


def test_database_url_is_a_secret(tmp_path):
    url = f"sqlite:///{tmp_path}/v.db"

    settings = Settings(_env_file=None, database_url=url)

    assert isinstance(settings.database_url, SecretStr)
    assert settings.database_url.get_secret_value() == url


def test_printing_the_settings_hides_the_url():
    url = "sqlite://user:" + FAKE_PASSWORD + "@/v.db"

    settings = Settings(_env_file=None, database_url=url)

    assert FAKE_PASSWORD not in repr(settings)
    assert FAKE_PASSWORD not in str(settings)
    assert url not in repr(settings)


def test_conftest_clears_database_url():
    assert "DATABASE_URL" in CLEARED_SETTINGS


def test_cis_junk_database_url_can_never_reach_a_network():
    """CI's junk value must not be a Postgres URL: psycopg would get past the network block."""
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")

    values = re.findall(r"^\s*DATABASE_URL:\s*(\S+)\s*$", ci, flags=re.MULTILINE)

    assert values == ["junk-database-url-for-ci"]
    assert "://" not in values[0]


# --- The URL and the engine (design D6) --------------------------------------------------------


@pytest.mark.parametrize(
    "raw",
    [
        "postgres://db.example:5432/verdikt?sslmode=require",
        "postgresql://db.example:5432/verdikt?sslmode=require",
    ],
)
def test_both_postgres_forms_use_psycopg_and_keep_the_rest(raw):
    url = engine_url(raw)

    assert url.drivername == POSTGRES_DRIVER
    assert (url.host, url.port, url.database) == ("db.example", 5432, "verdikt")
    assert dict(url.query) == {"sslmode": "require"}


def test_the_password_survives_the_mapping():
    password = FAKE_PASSWORD + "@/:"  # characters that must be quoted in a URL
    raw = "postgresql://user:" + quote(password, safe="") + "@db.example/verdikt"

    url = engine_url(raw)

    assert url.password == password
    assert url.username == "user"


@pytest.mark.parametrize(
    "raw", ["postgresql+psycopg://db.example/verdikt", "sqlite:///some/dir/v.db"]
)
def test_other_supported_urls_are_left_alone(raw):
    assert engine_url(raw).render_as_string(hide_password=False) == raw


@pytest.mark.parametrize(
    "raw", ["mysql://db.example/verdikt", "postgresql+psycopg2://db.example/verdikt", "http://x/y"]
)
def test_other_databases_are_refused_by_scheme(raw):
    with pytest.raises(UnsupportedDatabase, match="only Postgres"):
        engine_url(raw)


@pytest.mark.parametrize("raw", ["sqlite://", "sqlite:///:memory:"])
def test_an_in_memory_sqlite_database_is_refused(raw):
    with pytest.raises(UnsupportedDatabase, match="in-memory"):
        engine_url(raw)


@pytest.mark.parametrize("raw", ["garbage text", "postgress//user@host/db", ""])
def test_text_that_is_not_a_url_is_refused(raw):
    with pytest.raises(ArgumentError):
        engine_url(raw)


def test_hidden_url_hides_the_password():
    raw = "postgresql://user:" + FAKE_PASSWORD + "@db.example/verdikt"

    shown = hidden_url(raw)

    assert FAKE_PASSWORD not in shown
    assert shown == "postgresql://user:***@db.example/verdikt"


def test_hidden_url_of_garbage_shows_none_of_it():
    raw = "not a url user:" + FAKE_PASSWORD

    assert FAKE_PASSWORD not in hidden_url(raw)
    assert "not a url" not in hidden_url(raw)


def test_redact_hides_the_url_the_password_and_its_quoted_forms():
    password = FAKE_PASSWORD + "@/ +"
    quoted = quote(password, safe="")
    raw = "postgresql://user:" + quoted + "@db.example/verdikt"
    text = f"failed for {raw}; password {password}; quoted {quoted}; plus {quote_plus(password)}"

    redacted = redact(text, raw)

    assert FAKE_PASSWORD not in redacted
    assert quoted not in redacted
    assert raw not in redacted
    assert redacted.count(HIDDEN) == 4


def test_redact_finds_the_password_in_text_that_is_not_a_url():
    raw = "postgress//user:" + FAKE_PASSWORD + "@db.example/verdikt"  # make_url refuses it

    redacted = redact(f"bad: {FAKE_PASSWORD}", raw)

    assert FAKE_PASSWORD not in redacted


def test_sqlite_engine_options(tmp_path):
    url = engine_url(f"sqlite:///{tmp_path}/v.db")

    engine = make_engine(url)

    assert engine_options(url)["connect_args"] == {"check_same_thread": False, "timeout": TIMEOUT_S}
    assert engine.echo is False
    assert engine.pool._pre_ping is True
    assert engine.pool._timeout == TIMEOUT_S
    engine.dispose()


def test_postgres_engine_options_without_connecting():
    url = engine_url("postgresql://db.example/verdikt")

    engine = make_engine(url)  # creating an engine connects to nothing

    assert engine_options(url)["connect_args"] == {
        "connect_timeout": TIMEOUT_S,
        "options": f"-c statement_timeout={TIMEOUT_S * 1000}",
    }
    assert engine.dialect.driver == "psycopg"
    assert engine.echo is False
    assert engine.pool._pre_ping is True
    assert engine.pool._timeout == TIMEOUT_S


# --- The table (design D2) ---------------------------------------------------------------------

# name: (SQL type, nullable). The names are fixed before merge: #84 and #85 read them.
COLUMNS = {
    "id": (String, False),
    "created_at": (DateTime, False),
    "ended_at": (DateTime, False),
    "state": (String, False),
    "mode": (String, False),
    "seed": (BigInteger, False),
    "prompt_version": (String, False),
    "case_id": (String, False),
    "simulated": (Boolean, False),
    "total_input_tokens": (Integer, True),
    "total_output_tokens": (Integer, True),
    "total_cost_usd": (Float, True),
    "cost_complete": (Boolean, True),
    "ruling_counts": (JSON, True),
    "event_count": (Integer, False),
    "events": (Text, False),
    "result": (Text, True),
    "storage_version": (Integer, False),
}


def test_the_table_has_exactly_the_planned_columns():
    table = HearingRow.__table__

    assert table.name == "hearings"
    assert [column.name for column in table.columns] == list(COLUMNS)
    for column in table.columns:
        sql_type, nullable = COLUMNS[column.name]
        assert type(column.type) is sql_type, column.name
        assert column.nullable is nullable, column.name
    assert [column.name for column in table.primary_key.columns] == ["id"]
    assert table.columns["id"].type.length == 32
    assert table.columns["ruling_counts"].type.none_as_null is True  # SQL NULL, not 'null'


def test_times_keep_their_time_zone_and_the_seed_is_a_bigint():
    table = HearingRow.__table__

    assert table.columns["created_at"].type.timezone is True
    assert table.columns["ended_at"].type.timezone is True
    # Seeds go up to 2**32 - 1 (lineup/draw.py); a Postgres INTEGER stops at 2**31 - 1.
    assert isinstance(table.columns["seed"].type, BigInteger)


def test_no_column_is_named_after_a_verdict():
    choices = next(section.choices for section in JUDGE_FORMAT.sections if section.choices)
    verdict_names = {choice.lower().replace(" ", "_") for choice in choices} | {"not_given"}

    names = {column.name.lower() for column in HearingRow.__table__.columns}

    assert not names & verdict_names
    assert not any(verdict in name for name in names for verdict in verdict_names)


def test_the_storage_version_starts_at_1():
    assert STORAGE_VERSION == 1
    assert HearingRow.model_fields["storage_version"].default == 1


# --- Ended hearings from real offline runs -----------------------------------------------------

ADVOCATES = [rep.key for rep in CASE.representatives]
JUDGES = [judge.key for judge in CASE.judges]
CREATED = datetime(2026, 12, 9, 10, 0, 0, tzinfo=UTC)
ENDED = datetime(2026, 12, 9, 10, 0, 14, tzinfo=UTC)


def multi_lineup(seed=1):
    settings = Settings(_env_file=None)
    return draw_lineup(CASE, settings.judge_models, settings.representative_models, seed=seed)


async def engine_run(client=None, seed=1):
    """The events and result of a real offline hearing, as the runner would hold them."""
    lineup = multi_lineup(seed)
    events = []
    result = await run_hearing(client or FakeClient(), lineup, emit=events.append)
    return lineup, events, result


def ended(lineup, events, result, state, hearing_id=None) -> EndedHearing:
    return EndedHearing(
        id=hearing_id or uuid.uuid4().hex,
        state=state,
        created_at=CREATED,
        ended_at=ENDED,
        mode=lineup.mode,
        seed=lineup.seed,
        case_id=CASE.charge_sheet.case_id,
        simulated=True,
        events=tuple(events),
        result=result,
    )


async def finished_hearing(seed=1) -> EndedHearing:
    lineup, events, result = await engine_run(seed=seed)
    assert result.status is HearingStatus.FINISHED
    return ended(lineup, events, result, RunState.FINISHED)


async def failed_hearing() -> EndedHearing:
    lineup = multi_lineup()
    client = FakeClient({lineup.model_for(ADVOCATES[0]): [Fail(FailureKind.AUTH, status=401)]})
    lineup, events, result = await engine_run(client)
    assert result.status is HearingStatus.FAILED
    return ended(lineup, events, result, RunState.FAILED)


async def cut_hearing(reason: str, keep: int = 3) -> EndedHearing:
    """A crashed or stopped hearing: the first events of a real run, then the runner's final
    event, and no result (as the runner keeps them)."""
    lineup, events, _ = await engine_run()
    state = RunState.CRASHED if reason == "crashed" else RunState.STOPPED
    final = HearingStopped(reason=reason, message=f"{reason} in a test")
    return ended(lineup, [*events[:keep], final], None, state)


async def every_end_state() -> list[EndedHearing]:
    return [
        await finished_hearing(),
        await failed_hearing(),
        await cut_hearing("crashed"),
        await cut_hearing("shutdown"),
    ]


@pytest.fixture
def database_url(tmp_path) -> str:
    return f"sqlite:///{tmp_path}/hearings.db"


@pytest.fixture
async def store(database_url):
    opened, state = await open_store(Settings(_env_file=None, database_url=database_url))
    assert state is StorageState.ON
    yield opened
    opened.close()


def rows(database_url: str) -> list[dict]:
    """Every saved row, read with plain SQL (not through the store)."""
    engine = create_engine(database_url)
    with engine.connect() as connection:
        found = [dict(row._mapping) for row in connection.execute(text("SELECT * FROM hearings"))]
    engine.dispose()
    return found


# --- A row from an ended hearing (design D2, D3) -----------------------------------------------


async def test_each_end_state_saves_one_row_with_its_state(store, database_url):
    hearings = await every_end_state()

    for hearing in hearings:
        store.save(hearing)

    saved = {row["id"]: row["state"] for row in rows(database_url)}
    assert saved == {hearing.id: hearing.state.value for hearing in hearings}
    assert sorted(saved.values()) == ["crashed", "failed", "finished", "stopped"]


async def test_the_summary_of_a_finished_hearing(store, database_url):
    hearing = await finished_hearing()
    result = hearing.result

    store.save(hearing)

    [row] = rows(database_url)
    assert row["mode"] == result.mode.value
    assert row["seed"] == result.seed
    assert row["prompt_version"] == result.prompt_version == PROMPT_VERSION
    assert row["case_id"] == result.case_id
    assert row["total_input_tokens"] == result.total_input_tokens
    assert row["total_output_tokens"] == result.total_output_tokens
    assert row["total_cost_usd"] == pytest.approx(result.total_cost_usd)
    assert bool(row["cost_complete"]) is result.cost_complete
    assert bool(row["simulated"]) is True
    assert row["event_count"] == len(hearing.events)
    assert row["storage_version"] == 1


async def test_ruling_counts_follow_the_case_order_with_not_given(store):
    hearing = await finished_hearing()
    count = hearing.result.count

    store.save(hearing)

    counts = store.load(hearing.id).ruling_counts
    assert list(counts) == [*count.counts, "not given"]
    assert counts == {**count.counts, "not given": count.not_given}
    assert sum(counts.values()) == len(JUDGES)


async def test_failed_crashed_and_stopped_have_no_count(store, database_url):
    hearings = [await failed_hearing(), await cut_hearing("crashed"), await cut_hearing("shutdown")]

    for hearing in hearings:
        store.save(hearing)

    for row in rows(database_url):
        assert row["ruling_counts"] is None


async def test_a_failed_hearing_keeps_its_totals(store, database_url):
    hearing = await failed_hearing()

    store.save(hearing)

    [row] = rows(database_url)
    assert row["total_input_tokens"] == hearing.result.total_input_tokens
    assert row["result"] is not None


async def test_crashed_and_stopped_have_no_result_or_totals(store, database_url):
    hearings = [await cut_hearing("crashed"), await cut_hearing("shutdown")]

    for hearing in hearings:
        store.save(hearing)

    for row in rows(database_url):
        for column in ("result", "total_input_tokens", "total_output_tokens", "total_cost_usd"):
            assert row[column] is None, column
        assert row["cost_complete"] is None
        assert row["event_count"] == 4


async def test_a_stopped_hearing_takes_its_summary_from_hearing_started(store, database_url):
    hearing = await cut_hearing("shutdown")
    started = hearing.events[0]

    store.save(hearing)

    [row] = rows(database_url)
    assert isinstance(started, HearingStarted)
    assert (row["mode"], row["seed"], row["prompt_version"]) == (
        started.mode.value,
        started.seed,
        started.prompt_version,
    )


async def test_no_hearing_started_gives_the_current_prompt_version(store, database_url):
    hearing = await cut_hearing("shutdown", keep=0)  # cancelled before its first step (B81)

    store.save(hearing)

    [row] = rows(database_url)
    assert row["prompt_version"] == PROMPT_VERSION
    assert row["event_count"] == 1


async def test_events_are_saved_exactly_as_streamed(store, database_url):
    hearings = await every_end_state()

    for hearing in hearings:
        store.save(hearing)

    saved = {row["id"]: row["events"] for row in rows(database_url)}
    for hearing in hearings:
        items = json.loads(saved[hearing.id])
        assert items == [json.loads(event.model_dump_json()) for event in hearing.events]
        # Byte for byte: the same text the stream sends for each event (main.sse_bytes).
        streamed = ",".join(event.model_dump_json() for event in hearing.events)
        assert saved[hearing.id] == f"[{streamed}]"


# --- Reading a saved hearing back (storage spec: "A saved hearing reads back unchanged") -------


async def test_every_end_state_round_trips(store):
    for hearing in await every_end_state():
        store.save(hearing)

        loaded = store.load(hearing.id)

        assert loaded.id == hearing.id
        assert loaded.state is hearing.state
        assert loaded.events == list(hearing.events)
        assert loaded.result == hearing.result
        assert loaded.mode is hearing.mode
        assert loaded.seed == hearing.seed
        assert loaded.case_id == hearing.case_id
        assert loaded.simulated is True


async def test_a_failed_hearing_keeps_its_failure(store):
    hearing = await failed_hearing()

    store.save(hearing)

    loaded = store.load(hearing.id)
    assert loaded.result.failure == hearing.result.failure
    assert loaded.result.failure.speaker_key == ADVOCATES[0]


@pytest.mark.parametrize("reason", ["shutdown", "crashed"])
async def test_a_cut_hearing_ends_with_hearing_stopped_and_no_result(store, reason):
    hearing = await cut_hearing(reason)

    store.save(hearing)

    loaded = store.load(hearing.id)
    assert isinstance(loaded.events[-1], HearingStopped)
    assert loaded.events[-1].reason == reason
    assert loaded.result is None


async def test_loaded_times_are_utc_aware_although_sqlite_keeps_no_time_zone(store, database_url):
    hearing = await finished_hearing()

    store.save(hearing)

    [row] = rows(database_url)
    engine = create_engine(database_url)
    with engine.connect() as connection:
        raw = connection.execute(text("SELECT created_at FROM hearings")).scalar_one()
    engine.dispose()
    assert "+" not in str(raw)  # SQLite stores the time with no zone...
    loaded = store.load(hearing.id)
    for moment in (loaded.created_at, loaded.ended_at):
        assert moment.tzinfo is not None  # ...and load gives it back as UTC
        assert moment.utcoffset() == timedelta(0)
    assert (loaded.created_at, loaded.ended_at) == (CREATED, ENDED)
    assert loaded.ended_at >= loaded.created_at


async def test_a_time_in_another_zone_is_saved_as_the_same_moment(store):
    plus_two = timezone(timedelta(hours=2))
    hearing = dataclasses.replace(await finished_hearing(), created_at=CREATED.astimezone(plus_two))

    store.save(hearing)

    loaded = store.load(hearing.id)
    assert loaded.created_at == CREATED
    assert loaded.created_at.utcoffset() == timedelta(0)


async def test_an_unknown_id_gives_nothing(store):
    assert store.load(uuid.uuid4().hex) is None


def contradictory(result_json: str) -> str:
    """The result with its first checked answer holding both an answer and an error (B50)."""
    data = json.loads(result_json)
    checked = next(s["result"] for s in data["speakers"] if s["result"] and s["result"]["answer"])
    checked["errors"] = [{"section": None, "code": sorted(ERROR_CODES)[0], "message": "x"}]
    return json.dumps(data)


async def test_a_broken_row_is_refused(store, database_url):
    hearing = await finished_hearing()
    store.save(hearing)
    [row] = rows(database_url)
    engine = create_engine(database_url)
    with engine.begin() as connection:
        connection.execute(
            text("UPDATE hearings SET result = :result"), {"result": contradictory(row["result"])}
        )
    engine.dispose()

    with pytest.raises(ValidationError, match="cannot also have an answer"):
        store.load(hearing.id)


async def test_an_unknown_storage_version_is_named(store, database_url):
    hearing = await finished_hearing()
    store.save(hearing)
    engine = create_engine(database_url)
    with engine.begin() as connection:
        connection.execute(text("UPDATE hearings SET storage_version = 2"))
    engine.dispose()

    with pytest.raises(ValueError, match="storage version 2"):
        store.load(hearing.id)


async def test_load_reads_events_and_result_with_model_validate_json(store, monkeypatch):
    hearing = await finished_hearing()
    store.save(hearing)
    calls = []
    read_events, read_result = EventLog.model_validate_json, HearingResult.model_validate_json

    def spy(name, original):
        def wrapper(data, *args, **kwargs):
            calls.append((name, type(data)))
            return original(data, *args, **kwargs)

        return wrapper

    monkeypatch.setattr(EventLog, "model_validate_json", spy("events", read_events))
    monkeypatch.setattr(HearingResult, "model_validate_json", spy("result", read_result))

    loaded = store.load(hearing.id)

    assert calls == [("events", str), ("result", str)]
    assert loaded.result == hearing.result


def test_load_points_the_routes_to_find():
    assert "find" in HearingStore.load.__doc__


# --- find: the routes' load, with typed errors (reopen-hearings, design D2) --------------------


def edit_rows(database_url: str, sql: str, **params) -> None:
    engine = create_engine(database_url)
    with engine.begin() as connection:
        connection.execute(text(sql), params)
    engine.dispose()


async def test_find_gives_what_load_gives(store):
    hearing = await finished_hearing()
    store.save(hearing)

    assert store.find(hearing.id) == store.load(hearing.id)


async def test_find_of_an_unknown_id_gives_nothing_and_logs_nothing(store, caplog):
    assert store.find(uuid.uuid4().hex) is None
    assert storage_errors(caplog) == []


async def test_find_of_a_row_that_fails_validation_is_unreadable(store, database_url, caplog):
    hearing = await finished_hearing()
    store.save(hearing)
    [row] = rows(database_url)
    edit_rows(database_url, "UPDATE hearings SET result = :r", r=contradictory(row["result"]))

    with pytest.raises(UnreadableHearing):
        store.find(hearing.id)

    [record] = storage_errors(caplog)
    assert hearing.id in record.getMessage()


def with_a_two_point_argument(events_json: str) -> str:
    """The events with the first argument_done's answer cut to two points (#101)."""
    events = json.loads(events_json)
    done = next(e for e in events if e["type"] == "argument_done" and e.get("answer"))
    done["answer"]["argument"] = done["answer"]["argument"][:2]
    return json.dumps(events)


async def test_find_of_a_row_whose_argument_done_answer_is_broken_is_unreadable(
    store, database_url, caplog
):
    hearing = await finished_hearing()
    store.save(hearing)
    [row] = rows(database_url)
    edit_rows(
        database_url, "UPDATE hearings SET events = :e", e=with_a_two_point_argument(row["events"])
    )

    with pytest.raises(UnreadableHearing):
        store.find(hearing.id)

    [record] = storage_errors(caplog)
    assert hearing.id in record.getMessage()


async def test_find_of_an_unknown_storage_version_is_unreadable(store, database_url, caplog):
    hearing = await finished_hearing()
    store.save(hearing)
    edit_rows(database_url, "UPDATE hearings SET storage_version = 2")

    with pytest.raises(UnreadableHearing):
        store.find(hearing.id)

    [record] = storage_errors(caplog)
    assert hearing.id in record.getMessage()


async def test_find_with_the_table_gone_is_unavailable_not_a_database_error(
    store, database_url, caplog
):
    edit_rows(database_url, "DROP TABLE hearings")
    hearing_id = uuid.uuid4().hex

    with pytest.raises(StorageUnavailable) as caught:
        store.find(hearing_id)

    assert not type(caught.value).__module__.startswith(("sqlalchemy", "sqlmodel"))
    assert caught.value.__cause__ is None  # nothing of the database's error is carried along
    [record] = storage_errors(caplog)
    assert hearing_id in record.getMessage()


async def test_finds_log_never_holds_the_password(database_url, monkeypatch, caplog):
    raw = "postgresql://verdikt:" + FAKE_PASSWORD + "@db.example:5432/verdikt"
    store = HearingStore(make_engine(engine_url(database_url)), raw)

    def fail(self, hearing_id):
        raise RuntimeError(f"could not reach {raw} (password {FAKE_PASSWORD})")

    monkeypatch.setattr(HearingStore, "load", fail)

    with pytest.raises(StorageUnavailable):
        store.find("a" * 32)

    [record] = storage_errors(caplog)
    assert FAKE_PASSWORD not in caplog.text
    assert raw not in caplog.text
    assert HIDDEN in record.getMessage()
    store.close()


# --- Failed saves and secrets (storage spec) ---------------------------------------------------


def storage_errors(caplog) -> list[logging.LogRecord]:
    return [r for r in caplog.records if r.name.startswith("verdikt.storage") and r.levelno >= 40]


async def test_a_failed_save_is_logged_with_the_id_and_never_raised(store, database_url, caplog):
    engine = create_engine(database_url)
    with engine.begin() as connection:
        connection.execute(text("DROP TABLE hearings"))
    engine.dispose()
    hearing = await finished_hearing()

    store.save(hearing)  # does not raise

    [record] = storage_errors(caplog)
    assert hearing.id in record.getMessage()
    assert "could not be saved" in record.getMessage()


async def test_saving_the_same_hearing_twice_is_a_logged_failure(store, database_url, caplog):
    hearing = await finished_hearing()

    store.save(hearing)
    store.save(hearing)

    assert len(rows(database_url)) == 1
    [record] = storage_errors(caplog)
    assert hearing.id in record.getMessage()


async def test_a_failed_saves_log_never_holds_the_password(database_url, monkeypatch, caplog):
    raw = "postgresql://verdikt:" + FAKE_PASSWORD + "@db.example:5432/verdikt"
    engine = make_engine(engine_url(database_url))
    store = HearingStore(engine, raw)

    def fail(ended):
        raise RuntimeError(f"could not reach {raw} (password {FAKE_PASSWORD})")

    monkeypatch.setattr("verdikt.storage.store.row_from", fail)
    hearing = await finished_hearing()

    store.save(hearing)

    [record] = storage_errors(caplog)
    assert FAKE_PASSWORD not in caplog.text
    assert raw not in caplog.text
    assert HIDDEN in record.getMessage()
    assert FAKE_PASSWORD not in repr(store)
    store.close()


async def test_the_api_key_is_never_in_the_saved_row(store, database_url, monkeypatch):
    fake_key = "sk-or-" + "fake-key-" + "9" * 12
    monkeypatch.setenv("OPENROUTER_API_KEY", fake_key)
    assert Settings(_env_file=None).openrouter_api_key.get_secret_value() == fake_key
    hearings = await every_end_state()

    for hearing in hearings:
        store.save(hearing)

    engine = create_engine(database_url)
    with engine.connect() as connection:
        saved = connection.execute(text("SELECT * FROM hearings")).all()
    engine.dispose()
    assert len(saved) == 4
    for row in saved:
        for value in row:
            assert fake_key not in str(value)
    assert fake_key not in Path(database_url.removeprefix("sqlite:///")).read_bytes().decode(
        "utf-8", errors="replace"
    )


# --- The storage state at startup (storage spec: "The database setting decides the state") -----


def settings_with(url: str | None) -> Settings:
    return Settings(_env_file=None, database_url=url)


async def test_no_url_means_off_and_nothing_is_created(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    opened, state = await open_store(settings_with(None))

    assert (opened, state) == (None, StorageState.OFF)
    assert list(tmp_path.iterdir()) == []


async def test_an_empty_url_means_off(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "")

    assert (await open_store(Settings(_env_file=None)))[1] is StorageState.OFF


async def test_a_sqlite_file_means_on_with_an_empty_table(database_url, tmp_path):
    opened, state = await open_store(settings_with(database_url))

    assert state is StorageState.ON
    assert (tmp_path / "hearings.db").exists()
    assert rows(database_url) == []
    opened.close()


async def test_opening_again_keeps_saved_hearings(database_url):
    first, _ = await open_store(settings_with(database_url))
    hearing = await finished_hearing()
    first.save(hearing)
    first.close()

    second, state = await open_store(settings_with(database_url))

    assert state is StorageState.ON
    assert second.load(hearing.id).result == hearing.result
    second.close()


async def test_a_database_that_cant_be_opened_means_error(tmp_path, caplog):
    url = f"sqlite:///{tmp_path}/no-such-folder/hearings.db"

    opened, state = await open_store(settings_with(url))

    assert (opened, state) == (None, StorageState.ERROR)
    [record] = storage_errors(caplog)
    assert "STORAGE ERROR" in record.getMessage()
    assert hidden_url(url) in record.getMessage()
    assert "will NOT be saved" in record.getMessage()


async def test_a_failed_start_never_logs_the_password(caplog):
    url = "sqlite://verdikt:" + FAKE_PASSWORD + "@/hearings.db"  # SQLite refuses a password

    opened, state = await open_store(settings_with(url))

    assert (opened, state) == (None, StorageState.ERROR)
    assert len(storage_errors(caplog)) == 1
    assert FAKE_PASSWORD not in caplog.text


async def test_an_error_holding_the_url_is_logged_with_the_password_hidden(monkeypatch, caplog):
    # 127.0.0.1:9 (discard), so even if the patch below failed, nothing could reach a server.
    url = "postgresql://verdikt:" + FAKE_PASSWORD + "@127.0.0.1:9/verdikt"
    called = []

    def refuse(engine):
        called.append(engine)
        raise RuntimeError(f"connection to {url} refused for password {FAKE_PASSWORD}")

    monkeypatch.setattr("verdikt.storage.store._create_table", refuse)

    opened, state = await open_store(settings_with(url))

    assert called
    assert (opened, state) == (None, StorageState.ERROR)
    [record] = storage_errors(caplog)
    assert "postgresql://verdikt:***@127.0.0.1:9/verdikt" in record.getMessage()
    assert FAKE_PASSWORD not in caplog.text


@pytest.mark.parametrize(
    "url",
    [
        "garbage text",
        "postgress//verdikt:" + FAKE_PASSWORD + "@db.example/verdikt",
        "mysql://verdikt:" + FAKE_PASSWORD + "@db.example/verdikt",
        "http://verdikt:" + FAKE_PASSWORD + "@db.example/verdikt",
        "postgresql+psycopg2://verdikt:" + FAKE_PASSWORD + "@db.example/verdikt",
        "sqlite://",
        "sqlite:///:memory:",
    ],
)
async def test_a_malformed_or_unsupported_url_means_error_not_a_crash(url, caplog):
    opened, state = await open_store(settings_with(url))  # never raises

    assert (opened, state) == (None, StorageState.ERROR)
    [record] = storage_errors(caplog)
    assert record.levelno == logging.ERROR
    assert "STORAGE ERROR" in record.getMessage()
    assert FAKE_PASSWORD not in caplog.text


async def test_the_state_values_are_the_healthz_words():
    assert [state.value for state in StorageState] == ["on", "off", "error"]


# --- End to end: the runner and a real store (storage and runner specs) ------------------------


class CrashingClient:
    """A model client with a bug: every call raises an error that is not a model error."""

    async def stream(self, model, messages, **kwargs):
        raise RuntimeError("a bug in the client")
        yield  # makes this an async generator

    async def aclose(self) -> None:
        pass


def runner_with(store, client=None, settings=None) -> HearingRunner:
    return HearingRunner(
        client or FakeClient(),
        settings or Settings(_env_file=None),
        ModelCatalog(),
        kind=HearingKind.OFFLINE,
        saver=store,
    )


async def follow_all(runner, hearing_id) -> list:
    async with asyncio.timeout(10):
        return [event async for event in runner.follow(hearing_id)]


async def test_every_end_state_round_trips_through_the_runner(store):
    s = Settings(_env_file=None)
    release = asyncio.Event()
    refused = FakeClient({m: [Fail(FailureKind.AUTH, status=401)] for m in s.representative_models})
    held = FakeClient({m: [Hold(release)] for m in [*s.judge_models, *s.representative_models]})
    runners = {
        RunState.FINISHED: runner_with(store),
        RunState.FAILED: runner_with(store, refused),
        RunState.CRASHED: runner_with(store, CrashingClient()),
        RunState.STOPPED: runner_with(store, held),
    }
    ids, seen = {}, {}
    for state, runner in runners.items():
        ids[state] = await runner.start(seed=3)
    for state in (RunState.FINISHED, RunState.FAILED, RunState.CRASHED):
        seen[state] = await follow_all(runners[state], ids[state])
    reader = asyncio.create_task(follow_all(runners[RunState.STOPPED], ids[RunState.STOPPED]))
    await asyncio.sleep(0.01)
    for runner in runners.values():
        await runner.aclose()  # the stopped one is saved before this returns
    seen[RunState.STOPPED] = await reader

    for state, runner in runners.items():
        loaded = store.load(ids[state])
        assert loaded.state is state
        assert loaded.events == seen[state]
        assert loaded.result == runner.result(ids[state])
        started = seen[state][0]
        assert (loaded.mode, loaded.seed) == (started.mode, started.seed) == (HearingMode.MULTI, 3)
        assert loaded.created_at <= loaded.ended_at
        assert loaded.created_at.utcoffset() == timedelta(0)
    assert store.load(ids[RunState.STOPPED]).events[-1].reason == "shutdown"
    assert store.load(ids[RunState.CRASHED]).events[-1].reason == "crashed"


async def test_nothing_is_saved_while_running(store, database_url):
    s = Settings(_env_file=None)
    release = asyncio.Event()
    held = FakeClient({m: [Hold(release)] for m in [*s.judge_models, *s.representative_models]})
    runner = runner_with(store, held)
    hearing_id = await runner.start(seed=1)
    await asyncio.sleep(0.01)

    assert store.load(hearing_id) is None
    assert rows(database_url) == []
    release.set()
    await follow_all(runner, hearing_id)
    await runner.aclose()
    assert store.load(hearing_id).state is RunState.FINISHED


async def test_the_api_key_is_never_saved_through_the_runner(store, database_url):
    fake_key = "sk-or-" + "fake-key-" + "8" * 12
    runner = runner_with(store, settings=Settings(_env_file=None, openrouter_api_key=fake_key))
    hearing_id = await runner.start(seed=1)
    await follow_all(runner, hearing_id)
    await runner.aclose()

    [row] = rows(database_url)
    assert row["id"] == hearing_id
    assert all(fake_key not in str(value) for value in row.values())


# --- B136: a password with an unencoded "@" ----------------------------------------------------

# postgresql://u:s3cr@tpw@127.0.0.1:9/db, built from parts (gitleaks). The password is "s3cr@tpw":
# it ends at the LAST "@" before the host. make_url alone ends it at the first "@".
AT_PASSWORD = "s3cr" + "@" + "tpw"
AT_URL = "postgresql://u:" + AT_PASSWORD + "@127.0.0.1:9/db"
AT_PIECES = ("s3cr", "tpw", AT_PASSWORD)


def test_hidden_url_hides_a_password_with_an_at_sign():
    shown = hidden_url(AT_URL)

    assert shown == "postgresql://u:***@127.0.0.1:9/db"
    assert not any(piece in shown for piece in AT_PIECES)


def test_redact_hides_a_password_with_an_at_sign():
    redacted = redact(f"failed for {AT_URL}; password {AT_PASSWORD}", AT_URL)

    assert not any(piece in redacted for piece in AT_PIECES)


def test_a_url_with_an_unencoded_at_sign_is_refused_by_name():
    with pytest.raises(UnsupportedDatabase, match="%40") as refused:
        engine_url(AT_URL)

    assert not any(piece in str(refused.value) for piece in AT_PIECES)


async def test_the_storage_error_line_holds_no_part_of_a_password_with_an_at_sign(caplog):
    opened, state = await open_store(settings_with(AT_URL))  # refused before any connection

    assert (opened, state) == (None, StorageState.ERROR)
    [record] = storage_errors(caplog)
    assert "STORAGE ERROR" in record.getMessage()
    assert "postgresql://u:***@127.0.0.1:9/db" in record.getMessage()
    assert not any(piece in caplog.text for piece in AT_PIECES)


# --- B140: an "@" in the path or the query is not in the password ------------------------------

AT_IN_QUERY = "postgresql://u:pw@db.example/verdikt?application_name=a@b"
AT_IN_PATH = "sqlite:///data/a@b@c.db"


def test_an_at_sign_in_the_query_is_accepted():
    url = engine_url(AT_IN_QUERY)

    assert (url.drivername, url.username, url.host, url.database) == (
        POSTGRES_DRIVER,
        "u",
        "db.example",
        "verdikt",
    )
    assert url.query == {"application_name": "a@b"}


def test_an_at_sign_in_the_path_is_accepted():
    url = engine_url(AT_IN_PATH)

    assert (url.drivername, url.database) == ("sqlite", "data/a@b@c.db")


def test_an_at_sign_in_the_password_is_still_refused():
    with pytest.raises(UnsupportedDatabase, match="%40"):
        engine_url(AT_URL)


def test_hidden_url_reads_the_host_before_an_at_sign_in_the_query():
    assert hidden_url(AT_IN_QUERY) == "postgresql://u:***@db.example/verdikt"


# --- B139: a password in the query ------------------------------------------------------------

# libpq reads a password from the query too: ?user=u&password=... Built from parts (gitleaks).
QUERY_PASSWORD = "qpw-s3cr" + "@" + "tpw"  # decoded; written with "@" as %40 in the URL
QUERY_PASSWORD_WRITTEN = QUERY_PASSWORD.replace("@", "%40")
QUERY_PIECES = ("qpw-s3cr", "tpw", QUERY_PASSWORD, QUERY_PASSWORD_WRITTEN)
PASSWORD_KEY = "pass" + "word"


def query_url(base: str, key: str = PASSWORD_KEY) -> str:
    return f"{base}?user=u&{key}={QUERY_PASSWORD_WRITTEN}&sslmode=require"


def assert_no_query_password(text: str) -> None:
    assert not any(piece in text for piece in QUERY_PIECES), text


@pytest.mark.parametrize("key", [PASSWORD_KEY, PASSWORD_KEY.upper(), "Pass" + "Word"])
def test_hidden_url_never_shows_the_query(key):
    shown = hidden_url(query_url("postgresql://127.0.0.1:9/db", key))

    assert shown == "postgresql://127.0.0.1:9/db"
    assert_no_query_password(shown)


def test_hidden_url_drops_the_query_of_a_url_with_an_at_sign_in_the_password():
    shown = hidden_url(query_url(AT_URL))

    assert shown == "postgresql://u:***@127.0.0.1:9/db"
    assert_no_query_password(shown)


@pytest.mark.parametrize("key", [PASSWORD_KEY, PASSWORD_KEY.upper(), "Pass" + "Word"])
def test_redact_hides_a_password_in_the_query_raw_and_url_encoded(key):
    raw = query_url("postgresql://127.0.0.1:9/db", key)
    text = f"connect failed: password={QUERY_PASSWORD}; given as {QUERY_PASSWORD_WRITTEN}"

    redacted = redact(text, raw)

    assert_no_query_password(redacted)
    assert "connect failed" in redacted


@pytest.mark.filterwarnings("ignore:Query string argument")  # pysqlite ignores the key
async def test_the_storage_is_on_line_and_the_repr_hold_no_query_password(tmp_path, caplog):
    caplog.set_level(logging.INFO, logger="verdikt.storage")
    raw = query_url(f"sqlite:///{tmp_path}/hearings.db")

    opened, state = await open_store(settings_with(raw))
    try:
        assert state is StorageState.ON
        [line] = [r.getMessage() for r in caplog.records if "Storage is on" in r.getMessage()]
        assert line.endswith(f"saved to sqlite:///{tmp_path}/hearings.db.")
        assert_no_query_password(caplog.text)
        assert_no_query_password(repr(opened))
    finally:
        opened.close()


@pytest.mark.filterwarnings("ignore:Query string argument")  # pysqlite ignores the keys
@pytest.mark.parametrize(
    "base",
    [
        "postgresql+asyncpg://127.0.0.1:9/db",  # refused before any connection
        "sqlite:///{tmp_path}/no-such-folder/hearings.db",  # the file can't be opened
    ],
)
async def test_the_storage_error_line_holds_no_query_password(base, tmp_path, caplog):
    raw = query_url(base.format(tmp_path=tmp_path))

    opened, state = await open_store(settings_with(raw))

    assert (opened, state) == (None, StorageState.ERROR)
    [record] = storage_errors(caplog)
    assert "STORAGE ERROR" in record.getMessage()
    assert_no_query_password(caplog.text)


async def test_find_of_a_row_saved_as_running_is_unreadable(store, database_url, caplog):
    # B144: only ended hearings are saved, so a running state means a damaged row.
    hearing = await finished_hearing()
    store.save(hearing)
    edit_rows(database_url, "UPDATE hearings SET state = 'running'")

    with pytest.raises(ValueError, match="running"):
        store.load(hearing.id)
    with pytest.raises(UnreadableHearing):
        store.find(hearing.id)

    [record] = storage_errors(caplog)
    assert hearing.id in record.getMessage()


# --- summaries: the past hearings page's list (past-hearings, design D3) ------------------------


def at(minutes: int) -> datetime:
    return CREATED + timedelta(minutes=minutes)


async def save_many(store, count: int, *, template: EndedHearing | None = None) -> list[str]:
    """Save `count` copies of one finished hearing, each with its own id and a start time one
    minute apart (the first is the oldest). Returns their ids, oldest first."""
    template = template or await finished_hearing()
    ids = []
    took = ENDED - CREATED
    for minute in range(count):
        hearing_id = uuid.uuid4().hex
        start = at(minute)
        store.save(
            dataclasses.replace(template, id=hearing_id, created_at=start, ended_at=start + took)
        )
        ids.append(hearing_id)
    return ids


async def test_summaries_are_newest_first(store):
    ids = await save_many(store, 3)

    listed = store.summaries(limit=10, offset=0)

    assert [s.id for s in listed] == ids[::-1]


async def test_equal_start_times_are_ordered_by_id_every_time(store):
    template = await finished_hearing()
    for hearing_id in ("a" * 32, "f" * 32, "0" * 32):
        store.save(dataclasses.replace(template, id=hearing_id))

    first = [s.id for s in store.summaries(limit=10, offset=0)]
    again = [s.id for s in store.summaries(limit=10, offset=0)]

    assert first == ["f" * 32, "a" * 32, "0" * 32]
    assert again == first


async def test_limit_and_offset(store):
    ids = await save_many(store, 25)

    listed = store.summaries(limit=21, offset=20)

    assert [s.id for s in listed] == ids[:5][::-1]


async def test_an_offset_past_the_end_gives_nothing(store, caplog):
    await save_many(store, 3)

    assert store.summaries(limit=21, offset=40) == []
    assert storage_errors(caplog) == []


async def test_summaries_select_neither_the_events_nor_the_result(store):
    from sqlalchemy import event

    await save_many(store, 2)
    statements = []

    def record(conn, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    event.listen(store._engine, "before_cursor_execute", record)
    try:
        store.summaries(limit=21, offset=0)
    finally:
        event.remove(store._engine, "before_cursor_execute", record)

    selects = [s for s in statements if s.lstrip().upper().startswith("SELECT")]
    assert selects  # the listing really ran a query
    for statement in selects:
        assert not re.search(r"hearings\.events\b", statement)
        assert not re.search(r"hearings\.result\b", statement)
        assert "*" not in statement


async def test_a_row_with_broken_events_and_result_still_lists(store, database_url):
    [hearing_id] = await save_many(store, 1)
    edit_rows(database_url, "UPDATE hearings SET events = 'not json', result = 'not json'")

    [listed] = store.summaries(limit=21, offset=0)

    assert listed.id == hearing_id


async def test_rows_that_cant_be_listed_are_left_out(store, database_url):
    ids = await save_many(store, 3)
    edit_rows(database_url, "UPDATE hearings SET storage_version = 2 WHERE id = :i", i=ids[0])
    edit_rows(database_url, "UPDATE hearings SET state = 'running' WHERE id = :i", i=ids[1])

    listed = store.summaries(limit=21, offset=0)

    assert [s.id for s in listed] == [ids[2]]


async def test_a_summary_that_fails_validation_is_skipped_and_logged(store, database_url, caplog):
    ids = await save_many(store, 2)
    edit_rows(database_url, "UPDATE hearings SET mode = 'triple' WHERE id = :i", i=ids[0])

    listed = store.summaries(limit=21, offset=0)

    assert [s.id for s in listed] == [ids[1]]
    [record] = storage_errors(caplog)
    assert ids[0] in record.getMessage()


async def test_the_summary_of_a_listed_finished_demo_hearing(store):
    hearing = await finished_hearing()
    store.save(hearing)
    result = hearing.result

    [summary] = store.summaries(limit=21, offset=0)

    assert summary.id == hearing.id
    assert summary.state is RunState.FINISHED
    assert summary.mode is HearingMode(hearing.mode)
    assert summary.simulated is True
    assert summary.created_at == CREATED
    assert summary.ended_at == ENDED
    assert summary.created_at.tzinfo is not None
    assert summary.total_cost_usd == result.total_cost_usd
    assert summary.cost_complete == result.cost_complete
    assert summary.counts == result.count.counts
    assert summary.not_given == result.count.not_given


async def test_a_listed_stopped_hearing_has_no_count_and_no_cost(store):
    store.save(await cut_hearing("shutdown"))

    [summary] = store.summaries(limit=21, offset=0)

    assert summary.state is RunState.STOPPED
    assert summary.counts is None
    assert summary.not_given is None
    assert summary.total_cost_usd is None


async def test_listing_with_the_table_gone_is_unavailable_not_a_database_error(
    store, database_url, caplog
):
    edit_rows(database_url, "DROP TABLE hearings")

    with pytest.raises(StorageUnavailable) as caught:
        store.summaries(limit=21, offset=0)

    assert not type(caught.value).__module__.startswith(("sqlalchemy", "sqlmodel"))
    assert caught.value.__cause__ is None
    assert len(storage_errors(caplog)) == 1


async def test_a_failed_listings_log_never_holds_the_password(database_url, monkeypatch, caplog):
    raw = "postgresql://verdikt:" + FAKE_PASSWORD + "@db.example:5432/verdikt"
    store = HearingStore(make_engine(engine_url(database_url)), raw)

    class Failing:
        def __init__(self, engine):
            pass

        def __enter__(self):
            raise RuntimeError(f"could not reach {raw} (password {FAKE_PASSWORD})")

        def __exit__(self, *args):
            return False

    monkeypatch.setattr("verdikt.storage.store.Session", Failing)

    with pytest.raises(StorageUnavailable):
        store.summaries(limit=21, offset=0)

    [record] = storage_errors(caplog)
    assert FAKE_PASSWORD not in caplog.text
    assert raw not in caplog.text
    assert HIDDEN in record.getMessage()
    store.close()
