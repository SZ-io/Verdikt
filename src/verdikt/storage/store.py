"""Saving an ended hearing as one row, and reading it back.

HearingStore is plain, synchronous code: the runner calls save in a worker thread
(asyncio.to_thread), so a save never blocks a stream. A failed save is logged with the
hearing's id and never raised, so it can never stop a hearing or the app.

open_store, called once by the app's lifespan, decides the storage state: off (no
DATABASE_URL), on (the table is there), or error (the database could not be opened; the app
runs without saving).

find, used by the routes to reopen a saved hearing (#84), never lets a database or validation
error out untyped: it raises UnreadableHearing or StorageUnavailable, each logged once.

summaries, used by the past hearings page (#85), lists saved hearings a page at a time from the
summary columns only: it never reads the events or the result. A database error is reported as
StorageUnavailable, logged once.

Every message that holds error text goes through redact, so the database password never
reaches a log line, not even inside a traceback.
"""

import asyncio
import logging
import traceback
from datetime import UTC, datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, RootModel, ValidationError
from sqlalchemy import Engine
from sqlmodel import Session, col, select

from verdikt.config import HearingMode, Settings
from verdikt.hearing import HearingResult, HearingStarted
from verdikt.prompts import PROMPT_VERSION
from verdikt.runner import EndedHearing, RunnerEvent, RunState
from verdikt.storage.db import engine_url, hidden_url, make_engine, redact
from verdikt.storage.models import STORAGE_VERSION, HearingRow

log = logging.getLogger(__name__)

NOT_GIVEN_KEY = "not given"  # the count's own wording, as the page shows it


class StorageState(StrEnum):
    """Whether ended hearings are saved in this run of the app. Decided once, at startup."""

    ON = "on"  # saved
    OFF = "off"  # no DATABASE_URL: nothing is saved, as before saving existed
    ERROR = "error"  # DATABASE_URL is set, but the database could not be opened at startup


class UnreadableHearing(Exception):
    """A saved row that can't be read back: it fails validation, or has an unknown
    storage_version. Reading it again will not help (the page answers 500)."""


class StorageUnavailable(Exception):
    """The database could not be read (it can't be reached, or the table is missing). It may
    work again later (the page answers 503)."""


class EventLog(RootModel[list[RunnerEvent]]):
    """A hearing's events as one JSON array: each item exactly as the live stream sends it."""


class SavedHearing(BaseModel):
    """A saved hearing, read back: every column, with the events and the result parsed."""

    model_config = ConfigDict(frozen=True)

    id: str
    created_at: datetime  # UTC
    ended_at: datetime  # UTC
    state: RunState
    mode: HearingMode
    seed: int
    prompt_version: str
    case_id: str
    simulated: bool
    total_input_tokens: int | None
    total_output_tokens: int | None
    total_cost_usd: float | None
    cost_complete: bool | None
    ruling_counts: dict[str, int] | None
    event_count: int
    events: list[RunnerEvent]
    result: HearingResult | None
    storage_version: int


# The states a saved row may hold: every end state, never running (B144).
ENDED_STATES = tuple(state.value for state in RunState if state is not RunState.RUNNING)


class HearingSummary(BaseModel):
    """A saved hearing's summary, for the past hearings page: no events, no result.

    The count is split in two, so the page never needs to know the column's "not given" key:
    counts holds the verdicts only, not_given the rest. Both are None when there is no count
    (a failed, crashed or stopped hearing).
    """

    model_config = ConfigDict(frozen=True)

    id: str
    created_at: datetime  # UTC
    ended_at: datetime  # UTC
    state: RunState
    mode: HearingMode
    simulated: bool
    total_cost_usd: float | None
    cost_complete: bool | None
    counts: dict[str, int] | None
    not_given: int | None


# The columns summaries reads, by name: never events or result (design D3 of past-hearings).
_SUMMARY_COLUMNS = (
    HearingRow.id,
    HearingRow.created_at,
    HearingRow.ended_at,
    HearingRow.state,
    HearingRow.mode,
    HearingRow.simulated,
    HearingRow.total_cost_usd,
    HearingRow.cost_complete,
    HearingRow.ruling_counts,
)


def _summary(row) -> HearingSummary:
    """One listed row as a HearingSummary. Raises ValidationError for a row that breaks a rule."""
    ruling_counts = row.ruling_counts
    counts = None
    not_given = None
    if ruling_counts is not None:
        counts = {k: v for k, v in ruling_counts.items() if k != NOT_GIVEN_KEY}
        not_given = ruling_counts.get(NOT_GIVEN_KEY, 0)
    return HearingSummary(
        id=row.id,
        created_at=_utc(row.created_at),
        ended_at=_utc(row.ended_at),
        state=row.state,
        mode=row.mode,
        simulated=row.simulated,
        total_cost_usd=row.total_cost_usd,
        cost_complete=row.cost_complete,
        counts=counts,
        not_given=not_given,
    )


def _prompt_version(ended: EndedHearing) -> str:
    """From "hearing started"; a hearing cancelled before its first step has none, and then
    the engine would have written the current PROMPT_VERSION."""
    for event in ended.events:
        if isinstance(event, HearingStarted):
            return event.prompt_version
    return PROMPT_VERSION


def _utc(moment: datetime) -> datetime:
    """The moment in UTC. SQLite keeps no time zone, so a time read back from it is naive:
    it was saved as UTC (row_from converts every time first)."""
    if moment.tzinfo is None:
        return moment.replace(tzinfo=UTC)
    return moment.astimezone(UTC)


def row_from(ended: EndedHearing) -> HearingRow:
    """The row for an ended hearing. Reads only the hearing, never the settings, so no key or
    URL can end up in it."""
    result = ended.result
    count = result.count if result else None
    return HearingRow(
        id=ended.id,
        # Converted to UTC before saving: SQLite drops a time zone without converting it.
        created_at=_utc(ended.created_at),
        ended_at=_utc(ended.ended_at),
        state=ended.state.value,
        mode=HearingMode(ended.mode).value,
        seed=ended.seed,
        prompt_version=_prompt_version(ended),
        case_id=ended.case_id,
        simulated=ended.simulated,
        total_input_tokens=result.total_input_tokens if result else None,
        total_output_tokens=result.total_output_tokens if result else None,
        total_cost_usd=result.total_cost_usd if result else None,
        cost_complete=result.cost_complete if result else None,
        ruling_counts={**count.counts, NOT_GIVEN_KEY: count.not_given} if count else None,
        event_count=len(ended.events),
        events=EventLog(list(ended.events)).model_dump_json(),
        result=result.model_dump_json() if result else None,
        storage_version=STORAGE_VERSION,
    )


def _error_text(exc: BaseException) -> str:
    return "".join(traceback.format_exception(exc)).rstrip()


class HearingStore:
    """Saves ended hearings to the database, and reads one back by id."""

    def __init__(self, engine: Engine, raw_url: str):
        self._engine = engine
        self._raw_url = raw_url  # only to take it out of error messages (redact)

    def __repr__(self) -> str:
        return f"HearingStore({hidden_url(self._raw_url)})"

    def save(self, ended: EndedHearing) -> None:
        """Insert one row for the hearing. Never raises: a failure is logged with the id."""
        try:
            row = row_from(ended)
            with Session(self._engine) as session:
                session.add(row)
                session.commit()
        except Exception as exc:
            log.error(
                "Hearing %s could not be saved; it stays in memory only. %s",
                ended.id,
                redact(_error_text(exc), self._raw_url),
            )

    def load(self, hearing_id: str) -> SavedHearing | None:
        """The saved hearing, or None for an id that was never saved.

        The strict form: errors are raised as they are. The routes use find instead, which
        wraps this. The events and the result are read with model_validate_json, so a saved
        record that breaks a rule of the records (for example a checked answer with both errors
        and an answer, B50) is refused with a ValidationError. An unknown storage_version, or a
        state of running (B144: only ended hearings are saved), raises a ValueError.
        """
        with Session(self._engine) as session:
            row = session.get(HearingRow, hearing_id)
        if row is None:
            return None
        if row.storage_version != STORAGE_VERSION:
            raise ValueError(
                f"Hearing {hearing_id} was saved with storage version {row.storage_version}; "
                f"this app reads version {STORAGE_VERSION}."
            )
        if row.state == RunState.RUNNING:  # only ended hearings are saved (B144)
            raise ValueError(f"Hearing {hearing_id} was saved as running, which no hearing is.")
        return SavedHearing(
            id=row.id,
            created_at=_utc(row.created_at),
            ended_at=_utc(row.ended_at),
            state=RunState(row.state),
            mode=HearingMode(row.mode),
            seed=row.seed,
            prompt_version=row.prompt_version,
            case_id=row.case_id,
            simulated=row.simulated,
            total_input_tokens=row.total_input_tokens,
            total_output_tokens=row.total_output_tokens,
            total_cost_usd=row.total_cost_usd,
            cost_complete=row.cost_complete,
            ruling_counts=row.ruling_counts,
            event_count=row.event_count,
            events=EventLog.model_validate_json(row.events).root,
            result=None if row.result is None else HearingResult.model_validate_json(row.result),
            storage_version=row.storage_version,
        )

    def find(self, hearing_id: str) -> SavedHearing | None:
        """The saved hearing, or None for an id that was never saved: load for the routes.

        Never lets an error out untyped, so no caller needs the database libraries: a row that
        fails validation or has an unknown storage_version raises UnreadableHearing, and any
        other error (the database can't be reached, the table is missing) raises
        StorageUnavailable. Each is logged once with the id, the password hidden.
        """
        try:
            return self.load(hearing_id)
        except (ValidationError, ValueError) as exc:
            log.error(
                "Saved hearing %s could not be read, so it can't be shown. %s",
                hearing_id,
                redact(_error_text(exc), self._raw_url),
            )
            raise UnreadableHearing(hearing_id) from None
        except Exception as exc:
            log.error(
                "Saved hearing %s could not be loaded: the database could not be read. %s",
                hearing_id,
                redact(_error_text(exc), self._raw_url),
            )
            raise StorageUnavailable(hearing_id) from None

    def summaries(self, *, limit: int, offset: int) -> list[HearingSummary]:
        """Saved hearings' summaries, newest start first (the id breaks ties), `limit` of them
        after skipping `offset`.

        Reads the named summary columns only, never the events or the result. Rows with an
        unknown storage_version, or a state that is not an end state, are left out in SQL, so
        a page stays full. A row whose summary fails validation (a hand-edited row) is skipped
        with one log line naming its id. Any database error is logged once, the password
        hidden, and raised as StorageUnavailable.
        """
        query = (
            select(*_SUMMARY_COLUMNS)
            .where(HearingRow.storage_version == STORAGE_VERSION)
            .where(col(HearingRow.state).in_(ENDED_STATES))
            .order_by(col(HearingRow.created_at).desc(), col(HearingRow.id).desc())
            .limit(limit)
            .offset(offset)
        )
        try:
            with Session(self._engine) as session:
                found = session.exec(query).all()
        except Exception as exc:
            log.error(
                "Saved hearings could not be listed: the database could not be read. %s",
                redact(_error_text(exc), self._raw_url),
            )
            raise StorageUnavailable("list") from None
        listed = []
        for row in found:
            try:
                listed.append(_summary(row))
            except ValidationError as exc:
                log.error(
                    "Saved hearing %s could not be listed, so it is left out. %s",
                    row.id,
                    redact(_error_text(exc), self._raw_url),
                )
        return listed

    def close(self) -> None:
        """Close the database connections. Safe to call more than once."""
        self._engine.dispose()


def _create_table(engine: Engine) -> None:
    HearingRow.metadata.create_all(engine, tables=[HearingRow.__table__])


async def open_store(settings: Settings) -> tuple[HearingStore | None, StorageState]:
    """Decide the storage state once, at startup, and open the store when it is on.

    No DATABASE_URL: (None, off). The table created (or already there): (store, on). Anything
    that goes wrong (a malformed or unsupported URL, a database that can't be reached, a
    refused login): one loud error line with the password hidden, and (None, error), so the
    app starts and runs without saving. Never raises an Exception.
    """
    if settings.database_url is None or not settings.database_url.get_secret_value():
        log.info("Storage is off: DATABASE_URL is not set, so hearings are not saved.")
        return None, StorageState.OFF
    raw = settings.database_url.get_secret_value()
    engine = None
    try:
        engine = make_engine(engine_url(raw))
        await asyncio.to_thread(_create_table, engine)
    except Exception as exc:
        log.error(
            "STORAGE ERROR: the database at %s could not be opened, so hearings will NOT be "
            "saved until the app restarts with a working DATABASE_URL. %s",
            hidden_url(raw),
            redact(_error_text(exc), raw),
        )
        if engine is not None:
            await asyncio.to_thread(engine.dispose)
        return None, StorageState.ERROR
    log.info("Storage is on: hearings are saved to %s.", hidden_url(raw))
    return HearingStore(engine, raw), StorageState.ON
