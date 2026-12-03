"""Run one full hearing in the terminal with simulated answers. Offline and free.

Run with: uv run python -m verdikt.demos.hearing [--seed N] [--failures]

It always uses the fake client, even when a key is set, and the default (fake) models, so it
needs no internet and costs nothing. The four advocates argue, then the three judges rule; the
demo prints each argument as the judges read it, each ruling, any switch to a spare model, and
the count of rulings.

With --failures, two failures are scripted: one advocate's first answer cannot be read (it gets
a repair request), and one judge's first model fails (that judge moves to a spare). The scripts
are set per model, and in single-model mode every speaker shares one model, so --failures always
runs in multi-model mode.
"""

import argparse
import asyncio

from verdikt.case import CASE
from verdikt.config import HearingMode, Settings
from verdikt.hearing import (
    HearingEvent,
    HearingResult,
    RepairRequested,
    SpeakerStatus,
    Switched,
    run_hearing,
)
from verdikt.lineup import Lineup, draw_lineup, draw_single_lineup
from verdikt.llm import Fail, FailureKind, FakeClient, Reply
from verdikt.prompts import argument_from

LABELS = {rep.key: f"{rep.name} ({rep.seat.value})" for rep in CASE.representatives} | {
    judge.key: judge.label for judge in CASE.judges
}

BROKEN_ARGUMENT = "Position: This simulated answer has only one section."


def draw(settings: Settings, mode: HearingMode, seed: int) -> Lineup:
    if mode == HearingMode.SINGLE:
        return draw_single_lineup(CASE, settings.single_models, seed=seed)
    return draw_lineup(
        CASE,
        settings.judge_models,
        settings.representative_models,
        seed=seed,
        require_distinct_families=settings.require_distinct_families,
    )


def failure_script(lineup: Lineup) -> dict:
    """A broken first answer for the first advocate and a failed call for the first judge."""
    return {
        lineup.model_for(CASE.representatives[0].key): [Reply(BROKEN_ARGUMENT)],
        lineup.model_for(CASE.judges[0].key): [Fail(FailureKind.PROVIDER)],
    }


def show_event(event: HearingEvent) -> None:
    """Print the events worth seeing as they happen; the speeches are printed at the end."""
    if event.type == "hearing_started":
        print(f"Mode {event.mode.value}, seed {event.seed}, prompts {event.prompt_version}")
        for key, model in event.models.items():
            print(f"  {LABELS[key]:<44} {model}")
    elif isinstance(event, RepairRequested):
        problems = " ".join(problem.message for problem in event.problems)
        print(f"Repair requested for {LABELS[event.speaker_key]}: {problems}")
    elif isinstance(event, Switched):
        print(
            f"Switch: {LABELS[event.speaker_key]} moves from {event.old_model} to"
            f" {event.new_model} ({event.reason})"
        )


def show_result(result: HearingResult) -> None:
    print()
    for record in result.speakers:
        print(f"== {LABELS[record.key]} ({record.final_model}) ==")
        if record.status is not SpeakerStatus.GIVEN:
            print(f"  No answer: {record.status.value}, {record.gave_up_reason}\n")
            continue
        if record.role.value == "advocate":
            print(argument_from(record.key, record.result).text)
        else:
            print(record.raw_text)
        print()

    if result.failure is not None:
        print(f"The hearing failed: {result.failure.message}")
    else:
        print(f"{result.count.label}: {result.count}")
    calls = sum(len(record.attempts) for record in result.speakers)
    print(
        f"{calls} calls, {result.total_input_tokens} input and {result.total_output_tokens}"
        f" output tokens, ${result.total_cost_usd:.4f} (simulated)"
    )


async def run(seed: int, failures: bool) -> HearingResult:
    settings = Settings(_env_file=None)
    mode = HearingMode.MULTI if failures else settings.hearing_mode
    lineup = draw(settings, mode, seed)
    client = FakeClient(failure_script(lineup)) if failures else FakeClient()
    result = await run_hearing(client, lineup, emit=show_event)
    show_result(result)
    return result


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Run one simulated hearing, offline and free.")
    parser.add_argument("--seed", type=int, default=1, help="the hearing's seed (default 1)")
    parser.add_argument(
        "--failures", action="store_true", help="script a repair and a switch to a spare"
    )
    args = parser.parse_args(argv)
    asyncio.run(run(args.seed, args.failures))


if __name__ == "__main__":
    main()
