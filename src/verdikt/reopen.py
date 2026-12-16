"""Find a hearing in memory or in the store, and build its export (#84).

The one module that knows both the runners and the store (design D1 of the reopen-hearings
change). The runners, one per kind of hearing, are asked first: a running hearing, and the last
hearings that ended, are in their memory. Only an id none of them holds is looked up in the store,
when storage is on. A saved hearing is never put back into a runner's memory, so each 20-hearing
memory stays as it is.

The routes in main.py use find_hearing for the page, the event stream and the export. The
store's own errors (UnreadableHearing, StorageUnavailable) pass through to them unchanged.
"""

import asyncio
import re
from collections.abc import AsyncIterator, Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from verdikt.config import HearingKind
from verdikt.hearing import HearingResult
from verdikt.runner import EndedHearing, HearingRunner, RunnerEvent, RunState, UnknownHearing
from verdikt.storage import HearingStore, SavedHearing

# A hearing's id is the runner's uuid4().hex: exactly 32 lowercase hex characters. Any other id
# can't name a hearing, so it is not found without asking the runner or the store (B143: an id
# holding a NUL byte made Postgres refuse the query, which looked like a database fault).
_HEARING_ID = re.compile(r"[0-9a-f]{32}")


def is_hearing_id(hearing_id: str) -> bool:
    return _HEARING_ID.fullmatch(hearing_id) is not None


def _kind_of(record: EndedHearing | SavedHearing) -> HearingKind:
    """An ended hearing's kind. Its simulated flag says it, in every row ever saved, so the kind
    needs no column of its own (design D8 of the real-and-offline-hearings change)."""
    return HearingKind.OFFLINE if record.simulated else HearingKind.REAL


class HearingNotFound(LookupError):
    """No hearing with that id: not in memory, and not saved (or storage is not on)."""


class HearingExport(BaseModel):
    """An ended hearing as one JSON document: the same from memory and from the store.

    Not the saved row: its summary columns copy what events and result already hold, and its
    storage_version is a detail of the table (design D5).
    """

    model_config = ConfigDict(frozen=True)

    id: str
    kind: HearingKind
    state: RunState  # finished, failed, crashed or stopped; never running
    created_at: datetime  # UTC
    ended_at: datetime  # UTC
    events: list[RunnerEvent]  # each exactly as the event stream sends it, in order
    result: HearingResult | None  # None for a crashed or stopped hearing

    @classmethod
    def of(cls, record: EndedHearing | SavedHearing) -> "HearingExport":
        return cls(
            id=record.id,
            kind=_kind_of(record),
            state=record.state,
            created_at=record.created_at,
            ended_at=record.ended_at,
            events=list(record.events),
            result=record.result,
        )


async def _replay(events: Sequence[RunnerEvent], position: int) -> AsyncIterator[RunnerEvent]:
    """A saved hearing's reader: what is left from `position`, then the end, never a wait."""
    for event in events[position:]:
        yield event


@dataclass(frozen=True)
class FoundHearing:
    """A hearing that was found: in a runner's memory (runner set) or saved (saved set).

    For a hearing in memory, each method asks the runner at the moment it is called. The routes
    call follow and running with no await in between, so the runner cannot drop the hearing
    between the two.
    """

    id: str
    runner: HearingRunner | None = None
    saved: SavedHearing | None = None

    @property
    def kind(self) -> HearingKind:
        return self.runner.kind if self.saved is None else _kind_of(self.saved)

    @property
    def running(self) -> bool:
        if self.saved is not None:
            return False  # only ended hearings are saved
        return self.runner.status(self.id) is RunState.RUNNING

    def follow(self, start: int = 0) -> AsyncIterator[RunnerEvent]:
        """The events from index `start`; for a hearing in memory, then each new one."""
        if self.saved is not None:
            return _replay(self.saved.events, max(start, 0))
        return self.runner.follow(self.id, start=start)

    def export(self) -> HearingExport | None:
        """The export, or None while the hearing runs."""
        record = self.saved if self.saved is not None else self.runner.snapshot(self.id)
        return None if record is None else HearingExport.of(record)


async def find_hearing(
    runners: Iterable[HearingRunner], store: HearingStore | None, hearing_id: str
) -> FoundHearing:
    """The hearing: from memory first, then from the store (in a worker thread, as saves run).

    An id that is not 32 lowercase hex characters raises HearingNotFound at once: no runner and
    no store is asked (B143). Raises HearingNotFound when none holds it. The
    store's UnreadableHearing and StorageUnavailable pass through. A hearing found in memory is
    returned without an await, so the caller's next call on it sees the same runner state.
    """
    if not is_hearing_id(hearing_id):
        raise HearingNotFound(hearing_id)
    for runner in runners:
        try:
            runner.status(hearing_id)
        except UnknownHearing:
            continue
        return FoundHearing(hearing_id, runner=runner)
    if store is None:
        raise HearingNotFound(hearing_id)
    saved = await asyncio.to_thread(store.find, hearing_id)
    if saved is None:
        raise HearingNotFound(hearing_id)
    return FoundHearing(hearing_id, saved=saved)
