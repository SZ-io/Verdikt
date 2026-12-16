"""May a real hearing start? The one module that joins the key's credit and the real runner.

A real hearing spends money, so it starts only with a key, real model names and enough credit
left on the key, read fresh at every start. Offline hearings never pass through here: they are
always available. Nothing in here gives out an amount: a caller learns a RealState and no more.
"""

import asyncio
import logging
from enum import StrEnum

from verdikt.config import MADE_UP_PREFIX, MODEL_LISTS, HearingMode, Settings
from verdikt.llm import CreditCheck
from verdikt.runner import HearingRunner, RunnerBusy

log = logging.getLogger(__name__)

CREDIT_IN_USE_MESSAGE = (
    "The credit that is left is needed by a real hearing already running. Try again when it ends."
)


class RealState(StrEnum):
    """Whether a real hearing can start. The only thing the browser is told about the key."""

    OPEN = "open"
    BUDGET = "budget"  # less credit left than one hearing needs
    NOT_OPEN = "not_open"  # no key, or the model lists still hold made-up names
    UNCHECKED = "unchecked"  # the credit can't be read, or the key has no limit


class RealHearingRefused(Exception):
    """A real hearing can't start now, and waiting for another hearing to end won't help."""

    def __init__(self, state: RealState):
        super().__init__(state.value)
        self.state = state


def made_up_lists(settings: Settings) -> list[str]:
    """The model settings that still hold a made-up name, as environment variable names."""
    return [
        name.upper()
        for name in MODEL_LISTS
        if any(model.startswith(MADE_UP_PREFIX) for model in getattr(settings, name))
    ]


class RealHearings:
    """Decides whether a real hearing may start, and starts it. The app creates one at startup,
    with the real runner and the credit check, or without either when no key is set."""

    def __init__(
        self,
        settings: Settings,
        runner: HearingRunner | None = None,
        credit: CreditCheck | None = None,
    ):
        self.runner = runner
        self._credit = credit
        self._minimum = settings.min_credit_per_hearing_usd
        self._ready = runner is not None and credit is not None
        if self._ready and (missing := made_up_lists(settings)):
            self._ready = False
            log.warning(
                "Real hearings are not open: a key is set, but these settings still need real "
                "model names: %s.",
                ", ".join(missing),
            )
        # One start at a time: two starts together must not both count on the same credit.
        self._starting = asyncio.Lock()

    async def state(self) -> RealState:
        """The state for the page, from an answer at most a minute old."""
        if not self._ready:
            return RealState.NOT_OPEN
        return self._judge(await self._credit.remaining())

    async def start(self, mode: HearingMode) -> str:
        """Start a real hearing and return its id.

        Raises RealHearingRefused when the state is not open, RunnerBusy when the credit left is
        needed by real hearings already running, and whatever HearingRunner.start raises.
        """
        if not self._ready:
            raise RealHearingRefused(RealState.NOT_OPEN)
        async with self._starting:
            left = await self._credit.remaining(fresh=True)
            state = self._judge(left)
            if state is not RealState.OPEN:
                raise RealHearingRefused(state)
            # Each hearing already running may still spend up to its own share.
            if left < (self.runner.running + 1) * self._minimum:
                raise RunnerBusy(CREDIT_IN_USE_MESSAGE)
            return await self.runner.start(mode=mode)

    def _judge(self, left: float | None) -> RealState:
        if left is None:
            return RealState.UNCHECKED
        return RealState.OPEN if left >= self._minimum else RealState.BUDGET
