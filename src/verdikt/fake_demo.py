"""Print a sample of what the fake client produces. Offline and free.

Run with: uv run python -m verdikt.fake_demo

It always uses FakeClient, even if an API key is set, so it never calls a real model.
The prompts here are placeholders; the real prompts arrive with the hearing engine.
"""

import asyncio
import json
import textwrap

from verdikt.case import CASE, Seat
from verdikt.llm import FakeClient, LLMClient, Message, Usage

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
            print(textwrap.fill(text, WIDTH))
            print(
                f"  -> {item.input_tokens} tokens in, {item.output_tokens} out,"
                f" ${item.cost_usd:.4f}, {item.latency_s * 1000:.1f} ms,"
                f" simulated={item.simulated}\n"
            )
        else:
            text += item
    return text


async def main() -> None:
    client = FakeClient()
    prosecutor = CASE.representatives_for(Seat.PROSECUTION)[0]
    defender = CASE.representatives_for(Seat.DEFENSE)[0]
    judge = CASE.judges[0]

    print(f"== Opening speech: {prosecutor.name} ({prosecutor.seat.value}) on fake/speaker-a ==")
    opening = await _ask(
        client,
        "fake/speaker-a",
        [
            {
                "role": "user",
                "content": "Give your opening statement on the question before the court.",
            }
        ],
    )

    print(f"== Reply: {defender.name} ({defender.seat.value}) on fake/speaker-b ==")
    await _ask(
        client,
        "fake/speaker-b",
        [{"role": "user", "content": f"The transcript so far:\n{opening}\n\nGive your reply."}],
    )

    print(f"== Judge opinion: method of {judge.name} on fake/judge-a (JSON mode) ==")
    raw = await _ask(
        client,
        "fake/judge-a",
        [{"role": "user", "content": "Write your opinion as JSON."}],
        json_output=True,
    )
    print(textwrap.fill(f"Parsed as JSON: {json.loads(raw)}", WIDTH))
    await client.aclose()


if __name__ == "__main__":
    asyncio.run(main())
