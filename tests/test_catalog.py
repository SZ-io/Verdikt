"""The live model catalog, tested against a fake network and a saved sample. Fully offline."""

import asyncio
import json
import logging
from pathlib import Path

import httpx
import pytest

from verdikt.case import CASE
from verdikt.config import HearingMode, Settings
from verdikt.lineup import LineupError, ModelCatalog, Pool, lineup_from_settings
from verdikt.llm import OPENROUTER_MODELS_URL, FailureKind, LLMError, fetch_model_ids

SAMPLE = json.loads((Path(__file__).parent / "data" / "openrouter_models_sample.json").read_text())
SAMPLE_IDS = {model["id"] for model in SAMPLE["data"]}


def checked_settings() -> Settings:
    """Real-looking pools in which one model per pool is no longer listed.

    Built inside each test, never when the file loads: the fixture that clears model settings
    (tests/conftest.py) only runs once a test starts (B75).
    """
    return Settings(
        _env_file=None,
        judge_models=["a/x", "b/y", "retired/judge", "c/z", "d/w"],
        representative_models=["e/1", "f/2", "gone/rep", "g/3", "h/4", "i/5"],
        require_distinct_families=True,
        check_catalog=True,
    )


def sample_transport(requests: list | None = None) -> httpx.MockTransport:
    def handler(request):
        if requests is not None:
            requests.append(request)
        return httpx.Response(200, json=SAMPLE)

    return httpx.MockTransport(handler)


def failing_transport() -> httpx.MockTransport:
    def handler(request):
        raise httpx.ConnectError("no internet", request=request)

    return httpx.MockTransport(handler)


class Fetches:
    """A catalog fetch that counts its calls and can be switched to failing."""

    def __init__(self):
        self.calls = 0
        self.fail = False

    async def __call__(self) -> set[str]:
        self.calls += 1
        transport = failing_transport() if self.fail else sample_transport()
        return await fetch_model_ids(transport=transport)


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


async def test_fetch_reads_the_ids_without_a_key():
    requests = []

    ids = await fetch_model_ids(transport=sample_transport(requests))

    assert ids == SAMPLE_IDS
    assert str(requests[0].url) == OPENROUTER_MODELS_URL
    assert "authorization" not in requests[0].headers


@pytest.mark.parametrize(
    "handler",
    [
        lambda request: httpx.Response(503),
        lambda request: httpx.Response(200, text="not json"),
        lambda request: httpx.Response(200, json={"unexpected": []}),
    ],
)
async def test_fetch_failures_become_llm_errors(handler):
    with pytest.raises(LLMError, match="Could not read the model catalog"):
        await fetch_model_ids(transport=httpx.MockTransport(handler))


async def test_unlisted_models_are_dropped_before_the_draw():
    catalog = ModelCatalog(fetch=Fetches())

    for seed in range(20):
        lineup = await lineup_from_settings(CASE, checked_settings(), seed=seed, catalog=catalog)

        used = [a.model for a in lineup.assignments] + [
            m for spares in lineup.spares.values() for m in spares
        ]
        assert "retired/judge" not in used
        assert "gone/rep" not in used
        assert set(used) <= SAMPLE_IDS


async def test_catalog_is_fetched_once_and_reused_until_it_expires():
    fetches, clock = Fetches(), Clock()
    catalog = ModelCatalog(fetch=fetches, ttl_s=3600, clock=clock)

    await lineup_from_settings(CASE, checked_settings(), seed=1, catalog=catalog)
    await lineup_from_settings(CASE, checked_settings(), seed=2, catalog=catalog)
    assert fetches.calls == 1

    clock.now += 3601
    await lineup_from_settings(CASE, checked_settings(), seed=3, catalog=catalog)
    assert fetches.calls == 2


async def test_failed_refresh_keeps_the_last_good_list():
    fetches, clock = Fetches(), Clock()
    catalog = ModelCatalog(fetch=fetches, ttl_s=3600, clock=clock)
    assert await catalog.model_ids() == SAMPLE_IDS

    clock.now += 3601
    fetches.fail = True

    assert await catalog.model_ids() == SAMPLE_IDS
    assert fetches.calls == 2


async def test_unreachable_catalog_falls_back_to_the_configured_pools(caplog):
    caplog.set_level(logging.WARNING)
    fetches = Fetches()
    fetches.fail = True
    settings = Settings(_env_file=None, check_catalog=True)  # the fake pools

    lineup = await lineup_from_settings(CASE, settings, seed=1, catalog=ModelCatalog(fetch=fetches))

    assert fetches.calls == 1
    assert all(a.model.startswith("fake/") for a in lineup.assignments)
    assert "using the configured pools" in caplog.text


async def test_catalog_is_not_used_when_the_check_is_off():
    fetches = Fetches()
    settings = Settings(_env_file=None)

    lineup = await lineup_from_settings(CASE, settings, seed=1, catalog=ModelCatalog(fetch=fetches))

    assert fetches.calls == 0
    assert len({a.model for a in lineup.assignments}) == 7


def _network_error(request):
    raise httpx.ConnectError("no internet", request=request)


@pytest.mark.parametrize(
    ("handler", "kind", "status"),
    [
        (lambda request: httpx.Response(401), FailureKind.AUTH, 401),
        (lambda request: httpx.Response(402), FailureKind.CREDIT, 402),
        (lambda request: httpx.Response(503), FailureKind.TRANSIENT, 503),
        (_network_error, FailureKind.TRANSIENT, None),
        (lambda request: httpx.Response(200, text="not json"), FailureKind.PROVIDER, None),
        (lambda request: httpx.Response(200, json={"data": [{}]}), FailureKind.PROVIDER, None),
    ],
    ids=["401", "402", "503", "network error", "not JSON", "entry with no id"],
)
async def test_the_catalog_fetch_uses_the_same_status_table(handler, kind, status):
    calls = []

    def counting(request):
        calls.append(request)
        return handler(request)

    with pytest.raises(LLMError) as failure:
        await fetch_model_ids(transport=httpx.MockTransport(counting))

    assert failure.value.kind is kind
    assert failure.value.status == status
    assert len(calls) == 1  # one try: the catalog falls back to the last good list instead


# --- The single-model list -----------------------------------------------------------------


def listing(*ids: str) -> ModelCatalog:
    """A catalog that lists exactly these ids."""

    async def fetch() -> set[str]:
        return set(ids)

    return ModelCatalog(fetch=fetch)


def single_settings(*models: str) -> Settings:
    return Settings(
        _env_file=None,
        hearing_mode=HearingMode.SINGLE,
        single_models=list(models),
        check_catalog=True,
    )


async def test_a_retired_default_single_model_is_skipped(caplog):
    caplog.set_level(logging.WARNING)
    settings = single_settings("x/a", "x/b", "x/c")

    lineup = await lineup_from_settings(CASE, settings, seed=1, catalog=listing("x/b", "x/c"))

    assert {a.model for a in lineup.assignments} == {"x/b"}
    assert lineup.spares[Pool.JUDGE] == ("x/c",)
    assert "Dropping SINGLE_MODELS models not in the catalog: x/a" in caplog.text


async def test_a_retired_chosen_single_model_gives_a_clear_error():
    settings = single_settings("x/a", "x/b", "x/c")

    with pytest.raises(LineupError, match="x/a cannot be chosen: the model catalog does not list"):
        await lineup_from_settings(
            CASE, settings, model="x/a", seed=1, catalog=listing("x/b", "x/c")
        )


async def test_a_chosen_model_not_in_the_list_is_named_before_the_catalog_is_read():
    fetches = Fetches()
    settings = single_settings("x/a", "x/b")

    with pytest.raises(LineupError, match="other/x is not in SINGLE_MODELS"):
        await lineup_from_settings(
            CASE, settings, model="other/x", seed=1, catalog=ModelCatalog(fetch=fetches)
        )
    assert fetches.calls == 0


async def test_too_few_listed_single_models_give_a_clear_error():
    settings = single_settings("x/a", "x/b")

    with pytest.raises(LineupError, match="SINGLE_MODELS has 1 model; it needs at least 2"):
        await lineup_from_settings(CASE, settings, seed=1, catalog=listing("x/a"))


async def test_unreachable_catalog_keeps_the_single_list_as_it_is(caplog):
    caplog.set_level(logging.WARNING)
    fetches = Fetches()
    fetches.fail = True
    settings = single_settings("x/a", "x/b")

    lineup = await lineup_from_settings(CASE, settings, seed=1, catalog=ModelCatalog(fetch=fetches))

    assert {a.model for a in lineup.assignments} == {"x/a"}
    assert lineup.spares[Pool.JUDGE] == ("x/b",)
    assert "using SINGLE_MODELS as it is" in caplog.text


async def test_multi_mode_does_not_check_the_single_list():
    # Every SINGLE_MODELS entry is unlisted, but a multi-mode hearing does not use them.
    settings = Settings(
        _env_file=None,
        single_models=["retired/a", "retired/b"],
        check_catalog=True,
    )
    catalog = listing(*settings.judge_models, *settings.representative_models)

    lineup = await lineup_from_settings(CASE, settings, seed=1, catalog=catalog)

    assert lineup.mode is HearingMode.MULTI
    assert len({a.model for a in lineup.assignments}) == 7


async def test_single_mode_does_not_check_the_pools():
    # The pools are all unlisted, but a single-model hearing does not use them.
    settings = single_settings("x/a", "x/b")

    lineup = await lineup_from_settings(CASE, settings, seed=1, catalog=listing("x/a", "x/b"))

    assert {a.model for a in lineup.assignments} == {"x/a"}


# --- The caller owns the catalog (B11) -----------------------------------------------------


@pytest.mark.parametrize("mode", [HearingMode.MULTI, HearingMode.SINGLE])
async def test_catalog_check_on_needs_a_catalog(mode):
    # Nothing is fetched: there is no catalog to fetch with, and the network guard in
    # conftest.py would fail the test if anything tried.
    settings = Settings(_env_file=None, check_catalog=True)

    with pytest.raises(ValueError, match="no catalog was passed"):
        await lineup_from_settings(CASE, settings, mode=mode, seed=1)


@pytest.mark.parametrize("mode", [HearingMode.MULTI, HearingMode.SINGLE])
async def test_catalog_check_off_needs_no_catalog(mode):
    settings = Settings(_env_file=None)

    lineup = await lineup_from_settings(CASE, settings, mode=mode, seed=1)

    assert lineup.mode is mode
    assert all(a.model.startswith("fake/") for a in lineup.assignments)


def test_there_is_no_catalog_shared_at_module_level():
    import verdikt.lineup
    import verdikt.lineup.draw
    import verdikt.lineup.from_settings
    import verdikt.lineup.types
    import verdikt.llm.catalog

    for module in (
        verdikt.llm.catalog,
        verdikt.lineup,
        verdikt.lineup.types,
        verdikt.lineup.draw,
        verdikt.lineup.from_settings,
    ):
        assert not any(isinstance(v, ModelCatalog) for v in vars(module).values())


class HeldFetch:
    """A catalog fetch that counts its calls and waits until released."""

    def __init__(self, fail: bool = False):
        self.calls = 0
        self.fail = fail
        self.release = asyncio.Event()

    async def __call__(self) -> set[str]:
        self.calls += 1
        await self.release.wait()
        if self.fail:
            raise LLMError("Could not read the model catalog (test)", kind=FailureKind.TRANSIENT)
        return set(SAMPLE_IDS)


async def wait_until(condition, timeout_s: float = 5.0) -> None:
    async with asyncio.timeout(timeout_s):
        while not condition():
            await asyncio.sleep(0.001)


async def test_callers_asking_together_share_one_refresh():
    fetch = HeldFetch()
    catalog = ModelCatalog(fetch=fetch)

    callers = [asyncio.create_task(catalog.model_ids()) for _ in range(5)]
    await wait_until(lambda: fetch.calls == 1)
    await asyncio.sleep(0.01)  # let the other four reach the lock
    fetch.release.set()
    lists = await asyncio.gather(*callers)

    assert fetch.calls == 1
    assert all(ids == SAMPLE_IDS for ids in lists)


async def test_a_failed_refresh_is_shared_by_callers_asking_together():
    fetch = HeldFetch(fail=True)
    catalog = ModelCatalog(fetch=fetch)

    callers = [asyncio.create_task(catalog.model_ids()) for _ in range(3)]
    await wait_until(lambda: fetch.calls == 1)
    await asyncio.sleep(0.01)
    fetch.release.set()
    lists = await asyncio.gather(*callers)

    assert fetch.calls == 1
    assert lists == [None, None, None]
    # A later call tries again, as before.
    fetch.fail = False
    assert await catalog.model_ids() == SAMPLE_IDS
    assert fetch.calls == 2


async def test_lineups_drawn_together_use_the_configured_pools_after_a_shared_failure():
    fetch = HeldFetch(fail=True)
    catalog = ModelCatalog(fetch=fetch)
    settings = Settings(_env_file=None, check_catalog=True)  # the fake pools

    draws = [
        asyncio.create_task(lineup_from_settings(CASE, settings, seed=s, catalog=catalog))
        for s in range(3)
    ]
    await wait_until(lambda: fetch.calls == 1)
    await asyncio.sleep(0.01)
    fetch.release.set()
    lineups = await asyncio.gather(*draws)

    assert fetch.calls == 1
    for lineup in lineups:
        assert all(a.model.startswith("fake/") for a in lineup.assignments)
