"""Print a sample of what the fake client produces. Offline and free.

Run with: uv run python -m verdikt.demos.fake

It always uses FakeClient, even if an API key is set, so it never calls a real model.
The prompts here are placeholders (see verdikt.demos.prompts for the real ones); the answers
follow the real answer formats from outputs.py, and each is read back with answers.parse. It ends
with the plain count of the rulings, which is a count and never the court's verdict.
"""

import asyncio
import textwrap

from verdikt.answers import ParseResult, count_verdicts, parse
from verdikt.case import CASE, Seat
from verdikt.llm import DemoVoice, FakeClient, LLMClient, Message, Usage
from verdikt.outputs import ADVOCATE_FORMAT, JUDGE_FORMAT, OutputFormat

WIDTH = 88  # characters per printed line


async def _ask(client: LLMClient, model: str, messages: list[Message], **kwargs) -> str:
    """Print a reply, then its usage line. Returns the full text.

    The reply is printed wrapped to a fixed width. A single very long line would be wrapped by
    the terminal instead, and terminals often drop the space at the end of a wrapped row when the
    text is copied, which makes words look glued together.
    """
    text = ""
    async for item in client.stream(
        model, messages, max_tokens=400, max_reasoning_tokens=0, **kwargs
    ):
        if isinstance(item, Usage):
            for line in text.splitlines():
                print(textwrap.fill(line, WIDTH, subsequent_indent="   "))
            print(
                f"  -> {item.input_tokens} tokens in, {item.output_tokens} out,"
                f" ${item.cost_usd:.4f}, {item.latency_s * 1000:.1f} ms,"
                f" simulated={item.simulated}\n"
            )
        else:
            text += item
    return text


def _read_back(text: str, fmt: OutputFormat) -> ParseResult:
    """Read an answer back against its format and print the outcome in one line."""
    result = parse(fmt, text)
    if result.ok:
        outcome = f"OK, {len(fmt.sections)} sections, {len(result.warnings)} warnings"
    else:
        outcome = "FAILED: " + " ".join(problem.message for problem in result.errors)
    print(textwrap.fill(f"Read back: {outcome}", WIDTH))
    return result


async def main() -> None:
    client = FakeClient()
    advocate = CASE.representatives_for(Seat.PROSECUTION)[0]

    print(f"== Argument: {advocate.name} ({advocate.seat.value}) on fake/speaker-a ==")
    argument = await _ask(
        client,
        "fake/speaker-a",
        [{"role": "user", "content": "Write your argument in the advocate format."}],
        output_format=ADVOCATE_FORMAT,
        voice=DemoVoice(side=advocate.seat.value, place=0),
    )
    _read_back(argument, ADVOCATE_FORMAT)
    print()

    rulings = []
    for letter, judge in zip("abc", CASE.judges, strict=False):
        print(f"== Ruling: {judge.label} on fake/judge-{letter} ==")
        ruling = await _ask(
            client,
            f"fake/judge-{letter}",
            [{"role": "user", "content": "Write your ruling in the judge format."}],
            output_format=JUDGE_FORMAT,
        )
        rulings.append(_read_back(ruling, JUDGE_FORMAT))
        print()

    count = count_verdicts(rulings)
    print(f"{count.label}: {count}")
    await client.aclose()


if __name__ == "__main__":
    asyncio.run(main())
