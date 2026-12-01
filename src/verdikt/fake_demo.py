"""Print a sample of what the fake client produces. Offline and free.

Run with: uv run python -m verdikt.fake_demo

It always uses FakeClient, even if an API key is set, so it never calls a real model.
The prompts here are placeholders (see prompts_demo for the real ones); the answers follow the
real answer formats from outputs.py.
"""

import asyncio
import re
import textwrap

from verdikt.case import CASE, Seat
from verdikt.llm import FakeClient, LLMClient, Message, Usage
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


def _labels_found(text: str, fmt: OutputFormat) -> list[str]:
    """The format's labels that start a line of the answer, in the order they appear."""
    pattern = "|".join(re.escape(section.label) for section in fmt.sections)
    return re.findall(rf"^({pattern}):", text, flags=re.MULTILINE)


async def main() -> None:
    client = FakeClient()
    advocate = CASE.representatives_for(Seat.PROSECUTION)[0]
    judge = CASE.judges[0]

    print(f"== Argument: {advocate.name} ({advocate.seat.value}) on fake/speaker-a ==")
    argument = await _ask(
        client,
        "fake/speaker-a",
        [{"role": "user", "content": "Write your argument in the advocate format."}],
        output_format=ADVOCATE_FORMAT,
    )
    print(
        textwrap.fill(
            f"Sections found: {', '.join(_labels_found(argument, ADVOCATE_FORMAT))}", WIDTH
        )
    )
    print()

    print(f"== Ruling: {judge.label} on fake/judge-a ==")
    ruling = await _ask(
        client,
        "fake/judge-a",
        [{"role": "user", "content": "Write your ruling in the judge format."}],
        output_format=JUDGE_FORMAT,
    )
    print(textwrap.fill(f"Sections found: {', '.join(_labels_found(ruling, JUDGE_FORMAT))}", WIDTH))
    await client.aclose()


if __name__ == "__main__":
    asyncio.run(main())
