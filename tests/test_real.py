"""Whether a real hearing may start (real.py), with a fake credit check and the fake client."""

import asyncio
import logging

import pytest
from test_runner import events_of, held, make_runner, settings

from verdikt.config import HearingKind, HearingMode
from verdikt.llm import CreditCheck, CreditUnknown
from verdikt.real import RealHearingRefused, RealHearings, RealState
from verdikt.runner import RunnerBusy, RunnerClosed

KEY = "sk-or-test-SECRET-1234567890"
# Real-looking names, all made up here: nothing is ever asked for them.
REAL_LISTS = {
    "judge_models": [f"vendor-{i}/judge" for i in range(5)],
    "representative_models": [f"vendor-{i}/rep" for i in range(5, 12)],
    "single_models": ["vendor-a/one", "vendor-b/two"],
}


def real_settings(**values):
    return settings(**{"openrouter_api_key": KEY, **REAL_LISTS, **values})


class Credit:
    """Stands in for fetch_credit. `left` is what OpenRouter would say; None is unknown."""

    def __init__(self, left: float | None):
        self.left = left
        self.asked = 0

    async def __call__(self) -> float:
        self.asked += 1
        await asyncio.sleep(0)  # a real request always lets others run
        if self.left is None:
            raise CreditUnknown("HTTP 500")
        return self.left


@pytest.fixture
async def make():
    """RealHearings on a real-kind runner with the fake client, closed after the test."""
    made = []

    def build(left, client=None, s=None) -> tuple[RealHearings, Credit]:
        s = s or real_settings()
        runner = make_runner(client, s, kind=HearingKind.REAL)
        made.append(runner)
        credit = Credit(left)
        return RealHearings(s, runner, CreditCheck(credit)), credit

    yield build
    for runner in made:
        await runner.aclose()


def held_everyone(release: asyncio.Event, hearings: int = 3):
    return held([m for models in REAL_LISTS.values() for m in models], release, times=7 * hearings)


async def refusal(real: RealHearings) -> RealState:
    with pytest.raises(RealHearingRefused) as refused:
        await real.start(HearingMode.MULTI)
    assert real.runner is None or real.runner.running == 0
    return refused.value.state


# --- The state ---------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("left", "state"),
    [
        (7.31, RealState.OPEN),
        (1.00, RealState.OPEN),
        (0.99, RealState.BUDGET),
        (0, RealState.BUDGET),
        (-0.10, RealState.BUDGET),
        (None, RealState.UNCHECKED),
    ],
)
async def test_the_credit_decides_the_state_and_the_start(make, left, state):
    real, _ = make(left)

    assert await real.state() is state
    if state is RealState.OPEN:
        hearing_id = await real.start(HearingMode.MULTI)
        assert (await events_of(real.runner, hearing_id))[-1].type == "hearing_finished"
    else:
        assert await refusal(real) is state


async def test_the_minimum_is_the_setting(make):
    real, _ = make(0.30, s=real_settings(min_credit_per_hearing_usd=0.25))

    assert await real.state() is RealState.OPEN


async def test_no_key_is_not_open():
    real = RealHearings(settings())

    assert await real.state() is RealState.NOT_OPEN
    assert await refusal(real) is RealState.NOT_OPEN


@pytest.mark.parametrize("name", REAL_LISTS)
async def test_a_key_with_a_made_up_list_is_not_open(make, caplog, name):
    defaults = {name: getattr(settings(), name)}
    s = real_settings(**defaults)

    real, credit = make(5.0, s=s)

    [line] = [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING]
    assert name.upper() in line
    assert not any(other.upper() in line for other in REAL_LISTS if other != name)
    assert KEY not in line
    assert await real.state() is RealState.NOT_OPEN
    assert await refusal(real) is RealState.NOT_OPEN
    assert credit.asked == 0


async def test_one_made_up_name_among_real_ones_is_enough_to_stay_closed(make):
    real, _ = make(5.0, s=real_settings(single_models=["vendor-a/one", "fake/single-model-2"]))

    assert await real.state() is RealState.NOT_OPEN


# --- A start -----------------------------------------------------------------------------------


async def test_a_start_checks_again_although_the_page_said_open(make):
    real, credit = make(5.0)
    assert await real.state() is RealState.OPEN

    credit.left = 0.2  # spent within the same minute

    assert await refusal(real) is RealState.BUDGET
    assert await real.state() is RealState.BUDGET  # the page's answer is replaced too
    assert credit.asked == 2


async def test_credit_for_one_hearing_pressed_twice(make):
    release = asyncio.Event()
    real, _ = make(1.50, held_everyone(release))

    results = await asyncio.gather(
        real.start(HearingMode.MULTI), real.start(HearingMode.MULTI), return_exceptions=True
    )

    assert sorted(type(r).__name__ for r in results) == ["RunnerBusy", "str"]
    assert real.runner.running == 1
    release.set()


async def test_the_credit_each_running_hearing_needs_is_kept_for_it(make):
    release = asyncio.Event()
    real, credit = make(3.00, held_everyone(release))
    await real.start(HearingMode.MULTI)

    credit.left = 1.99
    with pytest.raises(RunnerBusy) as busy:
        await real.start(HearingMode.MULTI)
    assert not any(char.isdigit() for char in str(busy.value))  # no amount
    assert await real.state() is RealState.OPEN  # busy, not "budget used up"

    credit.left = 2.00
    await real.start(HearingMode.SINGLE)
    assert real.runner.running == 2
    release.set()


async def test_offline_hearings_do_not_count(make):
    release = asyncio.Event()
    s = settings()
    offline = make_runner(held([*s.judge_models, *s.representative_models], release, times=3))
    for _ in range(3):
        await offline.start()
    real, _ = make(1.00)

    hearing_id = await real.start(HearingMode.MULTI)

    assert (await events_of(real.runner, hearing_id))[-1].type == "hearing_finished"
    assert offline.running == 3
    release.set()
    await offline.aclose()


async def test_a_refused_start_does_not_block_the_next_one(make):
    real, credit = make(None)
    assert await refusal(real) is RealState.UNCHECKED

    credit.left = 5.0

    assert await real.start(HearingMode.MULTI)


async def test_the_runners_own_refusals_pass_through(make):
    real, _ = make(5.0)
    await real.runner.aclose()

    with pytest.raises(RunnerClosed):
        await real.start(HearingMode.MULTI)
