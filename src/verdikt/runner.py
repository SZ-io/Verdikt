"""Run hearings inside the app: in the background, followed by any number of readers.

The app creates one HearingRunner when it starts (main.py) and closes it when it stops. Starting
a hearing draws a fresh lineup and runs the engine (the hearing package) as its own task, so it
runs to its end whether or not anyone is reading, and returns an id to find it again.

Each hearing keeps one log of its events. A reader keeps its own position in that log: it gets
every event from the start (or from a given index), then each new one, until the last. The
engine's event function only appends to the log and wakes readers; it never waits, so a slow
reader can never slow a hearing.

Only MAX_RUNNING_HEARINGS hearings run at once; a start over the limit is refused at once, with
no queue. The last KEEP_FINISHED_HEARINGS hearings that ended stay in memory. Everything here
lives in this one process's memory, so the app runs as a single process and a restart loses every
hearing (docs/adr/0010-in-memory-hearing-runner.md); saving hearings is step 9.
"""

import asyncio
import logging
import uuid
from collections import deque
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Annotated, Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field

from verdikt.case import CASE, Case
from verdikt.config import HearingMode, Settings
from verdikt.hearing import HearingEvent, HearingResult, HearingStatus, run_hearing
from verdikt.lineup import Lineup, ModelCatalog, lineup_from_settings
from verdikt.llm import LLMClient

log = logging.getLogger(__name__)

# How many hearings that have ended stay in memory, with their result and events. When one more
# ends, the one that ended first is dropped.
KEEP_FINISHED_HEARINGS = 20

# On shutdown, how long to wait for cancelled hearings to finish recording before marking them
# stopped anyway.
SHUTDOWN_WAIT_S = 5.0

CRASHED_MESSAGE = "The hearing stopped because of an internal error."
SHUTDOWN_MESSAGE = "The app shut down before the hearing ended."


class RunState(StrEnum):
    RUNNING = "running"
    FINISHED = "finished"  # the engine finished the hearing
    FAILED = "failed"  # the engine failed the hearing (a model failure; see verdikt.hearing)
    CRASHED = "crashed"  # an unexpected error inside the hearing
    STOPPED = "stopped"  # the app shut down while it was running


class HearingStopped(BaseModel):
    """The runner's own last event, for a hearing the engine did not get to end."""

    model_config = ConfigDict(frozen=True)

    type: Literal["hearing_stopped"] = "hearing_stopped"
    reason: Literal["crashed", "shutdown"]
    message: str


RunnerEvent = Annotated[HearingEvent | HearingStopped, Field(discriminator="type")]


@dataclass(frozen=True)
class EndedHearing:
    """What the runner hands to a saver when a hearing ends: everything it holds about it.

    Built in the event loop, then read in a worker thread, so it holds only frozen values: the
    events are a tuple of frozen models, and the result is frozen too.
    """

    id: str
    state: RunState  # finished, failed, crashed or stopped; never running
    created_at: datetime  # UTC, when start() created the hearing
    ended_at: datetime  # UTC, when it ended
    mode: HearingMode  # from the lineup, as in "hearing started"
    seed: int  # from the lineup, as in "hearing started"
    case_id: str
    simulated: bool  # True in demo mode, when the fake client gives every answer
    events: tuple[RunnerEvent, ...]
    result: HearingResult | None  # None for a crashed or stopped hearing


class HearingSaver(Protocol):
    """Anything that can save an ended hearing. Called in a worker thread, once per hearing.

    The runner imports nothing from the storage package: storage implements this.
    """

    def save(self, ended: EndedHearing) -> None: ...


class RunnerBusy(Exception):
    """The limit on hearings running at once is reached."""


class RunnerClosed(Exception):
    """The app is shutting down, so no hearing can start."""


class UnknownHearing(LookupError):
    """No hearing with that id: never started, or dropped from memory."""


@dataclass(eq=False)
class _Run:
    """One hearing: its log of events, its state and, once the engine ends it, its result."""

    id: str
    state: RunState = RunState.RUNNING
    events: list[RunnerEvent] = field(default_factory=list)
    result: HearingResult | None = None
    task: asyncio.Task | None = None  # a strong reference, so the task is never collected
    ended: bool = False
    released: bool = False  # its slot given back and its id listed as ended (exactly once)
    changed: asyncio.Event = field(default_factory=asyncio.Event)

    def add(self, event: RunnerEvent) -> None:
        """Append one event and wake every waiting reader. Never waits (the engine's emit).

        Once the hearing has ended, nothing more is added: its last event stays its last, even
        if a hearing that ignored its cancellation at shutdown carries on for a moment.
        """
        if self.ended:
            return
        self.events.append(event)
        self._wake()

    def end(self, state: RunState) -> None:
        """Mark the hearing ended (only the first time) and wake readers so they return."""
        if self.ended:
            return
        self.state = state
        self.ended = True
        self._wake()

    def _wake(self) -> None:
        woken, self.changed = self.changed, asyncio.Event()
        woken.set()


class HearingRunner:
    def __init__(
        self,
        client: LLMClient,
        settings: Settings,
        catalog: ModelCatalog,
        *,
        case: Case = CASE,
        shutdown_wait_s: float = SHUTDOWN_WAIT_S,
    ):
        self._client = client
        self._settings = settings
        self._catalog = catalog
        self._case = case
        self._shutdown_wait_s = shutdown_wait_s
        self._runs: dict[str, _Run] = {}
        self._ended: deque[str] = deque()
        self._running = 0
        self._closing = False

    @property
    def running(self) -> int:
        """How many hearings are running now (each holds one of the limited slots)."""
        return self._running

    async def start(
        self,
        *,
        mode: HearingMode | str | None = None,
        model: str | None = None,
        seed: int | None = None,
    ) -> str:
        """Start a hearing in the background and return its id.

        Raises RunnerClosed during shutdown, RunnerBusy at the limit, and LineupError (or the
        catalog's ValueError) when the lineup cannot be drawn; then no hearing is created.
        """
        if self._closing:
            raise RunnerClosed("The app is shutting down, so no hearing can start.")
        limit = self._settings.max_running_hearings
        if self._running >= limit:
            raise RunnerBusy(
                f"{limit} hearings are already running, the most allowed at once "
                f"(limit {limit}, MAX_RUNNING_HEARINGS). Try again when one ends."
            )
        # The slot is taken before any await, so starts made together can't pass the limit.
        self._running += 1
        try:
            lineup = await lineup_from_settings(
                self._case, self._settings, mode=mode, model=model, seed=seed, catalog=self._catalog
            )
            if self._closing:  # shutdown began while the lineup was being drawn
                raise RunnerClosed("The app is shutting down, so no hearing can start.")
        except BaseException:
            self._running -= 1
            raise

        run = _Run(id=uuid.uuid4().hex)
        self._runs[run.id] = run
        run.task = asyncio.create_task(self._run(run, lineup), name=f"hearing-{run.id}")
        # Runs however the task ends, even when it is cancelled before its first step, which
        # never enters _run at all (B81).
        run.task.add_done_callback(lambda task: self._task_done(run, task))
        return run.id

    async def _run(self, run: _Run, lineup: Lineup) -> None:
        try:
            result = await run_hearing(self._client, lineup, case=self._case, emit=run.add)
            if not run.ended:  # not already marked stopped at shutdown
                run.result = result
            run.end(
                RunState.FINISHED if result.status is HearingStatus.FINISHED else RunState.FAILED
            )
        except asyncio.CancelledError:
            self._stop(run, RunState.STOPPED, "shutdown", SHUTDOWN_MESSAGE)
            raise
        except Exception:
            log.exception("Hearing %s crashed", run.id)
            self._stop(run, RunState.CRASHED, "crashed", CRASHED_MESSAGE)
        finally:
            self._release(run)  # at once, so a reader that sees the end can start another

    def _task_done(self, run: _Run, task: asyncio.Task) -> None:
        """The task's done-callback: covers a task cancelled before it ever ran."""
        if task.cancelled():
            self._stop(run, RunState.STOPPED, "shutdown", SHUTDOWN_MESSAGE)
        self._release(run)

    def _release(self, run: _Run) -> None:
        """Give back the hearing's slot and list it as ended. Only once per hearing: both
        _run's finally and the task's done-callback call this."""
        if run.released:
            return
        run.released = True
        self._running -= 1
        self._remember_ended(run)

    def _stop(self, run: _Run, state: RunState, reason: str, message: str) -> None:
        """End a hearing the engine did not end, with the runner's own last event. Only once."""
        if run.ended:
            return
        run.add(HearingStopped(reason=reason, message=message))
        run.end(state)

    def _remember_ended(self, run: _Run) -> None:
        self._ended.append(run.id)
        while len(self._ended) > KEEP_FINISHED_HEARINGS:
            self._runs.pop(self._ended.popleft(), None)

    def _get(self, hearing_id: str) -> _Run:
        try:
            return self._runs[hearing_id]
        except KeyError:
            raise UnknownHearing(f"No hearing with id {hearing_id!r}.") from None

    def follow(self, hearing_id: str, *, start: int = 0) -> AsyncIterator[RunnerEvent]:
        """The hearing's events, from index `start`, then each new one until its last.

        The id is checked now, so an unknown id raises UnknownHearing at the call.
        """
        return self._follow(self._get(hearing_id), max(start, 0))

    @staticmethod
    async def _follow(run: _Run, position: int) -> AsyncIterator[RunnerEvent]:
        while True:
            while position < len(run.events):
                yield run.events[position]
                position += 1
            if run.ended:
                return
            # Nothing can change between the checks above and here: one event loop, no await.
            await run.changed.wait()

    def status(self, hearing_id: str) -> RunState:
        return self._get(hearing_id).state

    def result(self, hearing_id: str) -> HearingResult | None:
        """The engine's record, once it has ended the hearing; None while running, or when the
        hearing crashed or was stopped."""
        return self._get(hearing_id).result

    async def aclose(self) -> None:
        """Shut down: refuse new starts, cancel running hearings, and end every one of them.

        Waits at most shutdown_wait_s for the cancelled hearings; any still not ended is marked
        stopped anyway, so every reader ends. Hearings that already ended are left alone.
        """
        self._closing = True
        running = [run for run in self._runs.values() if not run.ended and run.task]
        for run in running:
            run.task.cancel()
        if running:
            await asyncio.wait([run.task for run in running], timeout=self._shutdown_wait_s)
        for run in running:
            self._stop(run, RunState.STOPPED, "shutdown", SHUTDOWN_MESSAGE)
