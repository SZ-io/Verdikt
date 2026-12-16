"""Run hearings inside the app: in the background, followed by any number of readers.

The app creates one HearingRunner per kind of hearing when it starts (main.py), offline always and
real only with a key, and closes them when it stops. Each has its own client, limit and memory.
Starting a hearing draws a fresh lineup and runs the engine (the hearing package) as its own task,
so it runs to its end whether or not anyone is reading, and returns an id to find it again.

Each hearing keeps one log of its events. A reader keeps its own position in that log: it gets
every event from the start (or from a given index), then each new one, until the last. The
engine's event function only appends to the log and wakes readers; it never waits, so a slow
reader can never slow a hearing.

Only MAX_RUNNING_HEARINGS hearings of a runner run at once; a start over the limit is refused at
once, with no queue. The last KEEP_FINISHED_HEARINGS hearings of a runner that ended stay in memory.
Running hearings live in this one process's memory, so the app runs as a single process
(docs/adr/0010-in-memory-hearing-runner.md).

Given a saver (the storage package, when DATABASE_URL is set), the runner hands each hearing to
it exactly once, when it ends, in any of the four end states. The save runs in a worker thread,
so it never makes a hearing or a reader wait, and shutdown waits at most SAVE_WAIT_S for the
saves still pending (docs/adr/0011-saving-hearings.md). The memory of hearings is the same with
or without a saver. The runner never reads the database: a saved hearing that has left its
memory is reopened by verdikt.reopen, which asks the runner first and the store second (#84).
snapshot gives an ended hearing as the same EndedHearing a saver gets, for the export.
"""

import asyncio
import logging
import uuid
from collections import deque
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Annotated, Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field

from verdikt.case import CASE, Case
from verdikt.config import HearingKind, HearingMode, Settings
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

# On shutdown, after that, how long to wait for the saves still pending. Together about 10 s,
# after uvicorn's 10 s for open streams: about 20 s in all, inside Render's 30 s shutdown delay
# before SIGKILL (docs/adr/0011-saving-hearings.md).
SAVE_WAIT_S = 5.0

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
    simulated: bool  # True exactly when the hearing is offline: the fake client gave every answer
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
    mode: HearingMode
    seed: int
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    ended_at: datetime | None = None  # UTC, set by HearingRunner._end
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

    def end(self, state: RunState) -> bool:
        """Mark the hearing ended (only the first time) and wake readers so they return.

        True when this call ended it; False when it had already ended.
        """
        if self.ended:
            return False
        self.state = state
        self.ended = True
        self._wake()
        return True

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
        kind: HearingKind,
        case: Case = CASE,
        shutdown_wait_s: float = SHUTDOWN_WAIT_S,
        saver: HearingSaver | None = None,
        save_wait_s: float = SAVE_WAIT_S,
    ):
        self.kind = kind  # of every hearing it runs; the client must match it
        self._client = client
        self._settings = settings
        self._catalog = catalog
        self._case = case
        self._shutdown_wait_s = shutdown_wait_s
        self._saver = saver
        self._save_wait_s = save_wait_s
        self._saves: dict[asyncio.Task, str] = {}  # pending saves: task -> hearing id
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

        run = _Run(id=uuid.uuid4().hex, mode=lineup.mode, seed=lineup.seed)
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
            self._end(
                run,
                RunState.FINISHED if result.status is HearingStatus.FINISHED else RunState.FAILED,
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
        self._end(run, state)

    def _end(self, run: _Run, state: RunState) -> None:
        """The one place a hearing ends: mark it, then hand it to the saver, exactly once.

        A hearing that ends again later (one that ignored its cancellation at shutdown and
        finished after it was marked stopped) is already ended, so it is not saved again.
        """
        if not run.end(state):
            return
        run.ended_at = datetime.now(UTC)
        if self._saver is None:
            return
        ended = self._snapshot(run)
        task = asyncio.create_task(self._save(ended), name=f"save-{run.id}")
        self._saves[task] = run.id
        task.add_done_callback(self._saves.pop)

    def _snapshot(self, run: _Run) -> EndedHearing:
        """The ended hearing as one frozen record: what the saver gets, and what snapshot gives
        for the export, so the two always hold the same values."""
        return EndedHearing(
            id=run.id,
            state=run.state,
            created_at=run.created_at,
            ended_at=run.ended_at,
            mode=run.mode,
            seed=run.seed,
            case_id=self._case.charge_sheet.case_id,
            simulated=self.kind is HearingKind.OFFLINE,
            events=tuple(run.events),  # final: add() refuses events once a hearing has ended
            result=run.result,
        )

    async def _save(self, ended: EndedHearing) -> None:
        """Run the saver in a worker thread. A failure is logged and never raised (the storage
        package logs its own failures, redacted; this covers any other saver)."""
        try:
            await asyncio.to_thread(self._saver.save, ended)
        except Exception as exc:
            log.error("Hearing %s could not be saved (%s).", ended.id, type(exc).__name__)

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

    def snapshot(self, hearing_id: str) -> EndedHearing | None:
        """The ended hearing's record, the same as a saver gets; None while it runs. Raises
        UnknownHearing for an id this runner does not hold."""
        run = self._get(hearing_id)
        if not run.ended:
            return None
        return self._snapshot(run)

    def result(self, hearing_id: str) -> HearingResult | None:
        """The engine's record, once it has ended the hearing; None while running, or when the
        hearing crashed or was stopped."""
        return self._get(hearing_id).result

    async def aclose(self) -> None:
        """Shut down: refuse new starts, cancel running hearings, end every one of them, and
        wait for the saves still pending.

        Waits at most shutdown_wait_s for the cancelled hearings; any still not ended is marked
        stopped anyway, so every reader ends. Hearings that already ended are left alone. Then
        waits at most save_wait_s for pending saves, and logs the id of each one still running.
        """
        self._closing = True
        running = [run for run in self._runs.values() if not run.ended and run.task]
        for run in running:
            run.task.cancel()
        if running:
            await asyncio.wait([run.task for run in running], timeout=self._shutdown_wait_s)
        for run in running:
            self._stop(run, RunState.STOPPED, "shutdown", SHUTDOWN_MESSAGE)
        await self._wait_for_saves()

    async def _wait_for_saves(self) -> None:
        if not self._saves:
            return
        _, pending = await asyncio.wait(list(self._saves), timeout=self._save_wait_s)
        for task in pending:
            log.warning(
                "Hearing %s was not saved before shutdown (still saving after %.1f s).",
                self._saves.get(task, "?"),
                self._save_wait_s,
            )
