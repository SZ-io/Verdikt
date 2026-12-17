"""Make the event fixtures: real offline hearings, saved as the events a browser would get.

    uv run python tests/make_event_fixtures.py

Each fixture is the full list of one hearing's events, read from the runner exactly as the
stream route sends them, one JSON event per line. They are the contract between the runner and
the hearing page: the page's Node tests (tests/js/hearing/) replay them, and
tests/test_event_fixtures.py runs this generator again and fails if the result differs from the
committed files. When an event changes on purpose, run this script and review the diff.

The hearings are real: the runner, the engine, the lineup and a scripted fake client, with fixed
settings (never read from the environment), fixed seeds and no pace. Only one thing is changed
after the fact: every latency_s, at any depth, is set to LATENCY_S. Latency is the one value
measured on the wall clock, so it differs from run to run. Patching the clock instead would
also drive asyncio's own loop clock (timeouts could fire wrongly), and a patched counter clock
would change its numbers whenever a clock call is added anywhere.

reopened-finished-multi.json is finished-multi's hearing saved to a SQLite file in a temporary
folder and read back by a new, empty runner through verdikt.reopen: what a restarted app streams
(#84). The page's Node tests check that it replays to the same page as the live hearing.

page-data.json is the page data of a hearing's page (verdikt.page), so the Node tests use the
real cast, headings and words. start-data.json is the home page's start data (#76), for the
start form's Node tests (tests/js/start/).
"""

import asyncio
import json
import tempfile
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from pydantic import SecretStr

from verdikt.case import CASE
from verdikt.config import HearingKind, HearingMode, Settings
from verdikt.lineup import ModelCatalog, Pool, lineup_from_settings
from verdikt.llm import FailureKind
from verdikt.llm.fake import Answer, Fail, FakeClient, Hold, Reply
from verdikt.page import build_page_data, build_start_data
from verdikt.reopen import find_hearing
from verdikt.runner import HearingRunner
from verdikt.storage import StorageState, open_store

FIXTURES_DIR = Path(__file__).parent / "data" / "events"
LATENCY_S = 1.0
PAGE_DATA_ID = "fixture"
# A reply that is no argument and no ruling: no labeled sections, so it cannot be read.
UNREADABLE = Reply("This is not an answer in the required format.")
# How long any wait in here may take; a hearing with no pace ends in well under a second.
GUARD_S = 10.0

ADVOCATES = [rep.key for seat in CASE.seats for rep in CASE.representatives_for(seat)]
JUDGES = [judge.key for judge in CASE.judges]


def fixed_settings() -> Settings:
    """Every setting given here, from the defaults in code, so nothing comes from the
    environment or a .env file: the fixtures are the same on every machine."""
    defaults = {name: field.default for name, field in Settings.model_fields.items()}
    return Settings(_env_file=None, **defaults)


def fix_latencies(data: Any) -> Any:
    """The same plain data with every latency_s, at any depth, set to LATENCY_S."""
    if isinstance(data, dict):
        return {k: LATENCY_S if k == "latency_s" else fix_latencies(v) for k, v in data.items()}
    if isinstance(data, list):
        return [fix_latencies(v) for v in data]
    return data


def as_text(events: list[dict]) -> str:
    """One compact JSON event per line, so a change shows as a readable diff."""
    lines = [json.dumps(event, ensure_ascii=False, separators=(",", ":")) for event in events]
    return "[\n" + ",\n".join(lines) + "\n]\n"


async def lineup_models(mode: HearingMode, seed: int) -> tuple[dict[str, str], dict[Pool, tuple]]:
    """Each speaker's starting model and the spares, as the runner will draw them."""
    lineup = await lineup_from_settings(
        CASE, fixed_settings(), mode=mode, seed=seed, catalog=ModelCatalog()
    )
    return {a.entity_key: a.model for a in lineup.assignments}, lineup.spares


Script = dict[str, list]
Stopper = Callable[[HearingRunner, str], Awaitable[None]]


def offline_runner(script: Script, saver=None) -> HearingRunner:
    return HearingRunner(
        FakeClient(script),
        fixed_settings(),
        ModelCatalog(),
        kind=HearingKind.OFFLINE,
        saver=saver,
    )


async def run_one(mode: HearingMode, seed: int, script: Script, stop: Stopper | None = None):
    """Run one hearing to its end and return its events as plain data, latencies fixed."""
    runner = offline_runner(script)
    try:
        async with asyncio.timeout(GUARD_S):
            hearing_id = await runner.start(mode=mode, seed=seed)
            if stop is not None:
                await stop(runner, hearing_id)
            events = [event async for event in runner.follow(hearing_id)]
    finally:
        await runner.aclose()
    return fix_latencies([event.model_dump(mode="json") for event in events])


async def finished_multi() -> list[dict]:
    """A plain multi-model hearing: every speaker answers at once."""
    return await run_one(HearingMode.MULTI, 1, {})


async def finished_single_repair() -> list[dict]:
    """Single-model mode. The first call (an advocate) gets an unreadable reply, so that
    advocate is asked again (a repair). The sixth call, the first judge's, fails, so that
    judge moves to the next model in SINGLE_MODELS. Every speaker shares the one model, so
    its calls take the script's steps in the order they are made."""
    first = fixed_settings().single_models[0]
    steps = [UNREADABLE, *([Answer()] * 4), Fail(FailureKind.PROVIDER, status=404)]
    return await run_one(HearingMode.SINGLE, 2, {first: steps})


async def ruling_not_given() -> list[dict]:
    """One judge's replies cannot be read on its model or on the spare, each after a repair:
    its ruling is not given and the hearing goes on."""
    models, spares = await lineup_models(HearingMode.MULTI, 3)
    judge_model, spare = models[JUDGES[1]], spares[Pool.JUDGE][0]
    return await run_one(
        HearingMode.MULTI, 3, {judge_model: [UNREADABLE] * 2, spare: [UNREADABLE] * 2}
    )


async def advocate_failed() -> list[dict]:
    """One advocate gives no argument (unreadable on both models), which fails the hearing.
    Another advocate is still writing (held), so it is cancelled; the judges never run."""
    models, spares = await lineup_models(HearingMode.MULTI, 4)
    failing, held = models[ADVOCATES[2]], models[ADVOCATES[0]]
    spare = spares[Pool.REPRESENTATIVE][0]
    never = asyncio.Event()
    script = {failing: [UNREADABLE] * 2, spare: [UNREADABLE] * 2, held: [Hold(never)]}
    return await run_one(HearingMode.MULTI, 4, script)


async def wait_for(runner: HearingRunner, hearing_id: str, done: Callable[[list], bool]) -> None:
    """Read the hearing's events until `done` is true of the events so far."""
    seen = []
    async for event in runner.follow(hearing_id):
        seen.append(event)
        if done(seen):
            return


def rulings_done(seen: list, judges: list[str]) -> bool:
    return {e.speaker_key for e in seen if e.type == "ruling_done"} >= set(judges)


async def auth_failed() -> list[dict]:
    """A judge's call is refused for the key (auth), which stops the hearing: no other model
    could help, since every call uses the same key. Its call is held until the other judges
    have ruled, so nothing else is running when it fails: speakers cancelled together end in
    no fixed order, which would make the fixture differ from run to run."""
    models, _ = await lineup_models(HearingMode.MULTI, 5)
    gate = asyncio.Event()
    script = {models[JUDGES[1]]: [Hold(gate, then=Fail(FailureKind.AUTH, status=401))]}

    async def fail_once_the_others_have_ruled(runner: HearingRunner, hearing_id: str) -> None:
        others = [JUDGES[0], JUDGES[2]]
        await wait_for(runner, hearing_id, lambda seen: rulings_done(seen, others))
        gate.set()

    return await run_one(HearingMode.MULTI, 5, script, fail_once_the_others_have_ruled)


async def stopped() -> list[dict]:
    """One judge is held; once the others have ruled, the app shuts down: the runner ends the
    hearing with its own "hearing stopped" event, and the held judge is cancelled. Only one
    speaker is running at the shutdown, so the fixture is the same on every run."""
    models, _ = await lineup_models(HearingMode.MULTI, 6)
    never = asyncio.Event()
    script = {models[JUDGES[2]]: [Hold(never)]}

    async def shut_down_once_the_others_have_ruled(runner: HearingRunner, hearing_id: str) -> None:
        def ready(seen: list) -> bool:
            held_started = any(
                e.type == "attempt_started" and e.speaker_key == JUDGES[2] for e in seen
            )
            return held_started and rulings_done(seen, JUDGES[:2])

        await wait_for(runner, hearing_id, ready)
        await runner.aclose()

    return await run_one(HearingMode.MULTI, 6, script, shut_down_once_the_others_have_ruled)


async def reopened_finished_multi() -> list[dict]:
    """finished-multi's hearing, saved, then reopened after a "restart": a new runner with an
    empty memory, on the same SQLite file, so its events come from the store."""
    with tempfile.TemporaryDirectory() as folder:
        url = SecretStr(f"sqlite:///{folder}/hearings.db")
        store, state = await open_store(fixed_settings().model_copy(update={"database_url": url}))
        assert state is StorageState.ON
        first = offline_runner({}, saver=store)
        restarted = offline_runner({})
        try:
            async with asyncio.timeout(GUARD_S):
                hearing_id = await first.start(mode=HearingMode.MULTI, seed=1)
                async for _ in first.follow(hearing_id):
                    pass
                await first.aclose()  # waits for the save
                found = await find_hearing([restarted], store, hearing_id)
                assert found.saved is not None  # read from the store, not from memory
                events = [event async for event in found.follow(0)]
        finally:
            await first.aclose()
            await restarted.aclose()
            store.close()
    return fix_latencies([event.model_dump(mode="json") for event in events])


SCENARIOS = {
    "finished-multi": finished_multi,
    "finished-single-repair": finished_single_repair,
    "ruling-not-given": ruling_not_given,
    "advocate-failed": advocate_failed,
    "auth-failed": auth_failed,
    "stopped": stopped,
    "reopened-finished-multi": reopened_finished_multi,
}


async def make_fixtures() -> dict[str, str]:
    """Every fixture file's name and text, made fresh."""
    files = {f"{name}.json": as_text(await make()) for name, make in SCENARIOS.items()}
    page_data = build_page_data(PAGE_DATA_ID, HearingKind.OFFLINE)
    files["page-data.json"] = json.dumps(page_data, ensure_ascii=False, indent=2) + "\n"
    start_data = build_start_data(fixed_settings())
    files["start-data.json"] = json.dumps(start_data, ensure_ascii=False, indent=2) + "\n"
    return files


def main() -> None:
    FIXTURES_DIR.mkdir(parents=True, exist_ok=True)
    for name, text in asyncio.run(make_fixtures()).items():
        (FIXTURES_DIR / name).write_text(text)
        print(f"wrote {FIXTURES_DIR / name}")


if __name__ == "__main__":
    main()
