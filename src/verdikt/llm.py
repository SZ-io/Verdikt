"""The only module that talks to a language model provider.

The rest of the app asks for a reply through one interface, LLMClient, and gets text back piece
by piece, followed by one Usage record (tokens, cost, time taken). FakeClient fills that role
for now:

- FakeClient makes up a simulated reply on the spot. It is offline, free and always gives the
  same answer to the same question. It is used in demo mode (no API key) and in every test.

Model names always come in as arguments. This module never picks a model.
"""

import hashlib
import json
import random
import time
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Protocol

# One chat message, e.g. {"role": "user", "content": "..."}. Roles are "system", "user" or
# "assistant", as in the OpenAI-style chat format that OpenRouter accepts.
Message = dict[str, str]

SIMULATED_MARKER = "[SIMULATED]"


@dataclass(frozen=True)
class Usage:
    """What one model call used. It always comes last, after all the text."""

    model: str
    input_tokens: int
    output_tokens: int
    cost_usd: float | None  # None when the provider did not report a cost
    latency_s: float  # from sending the request to receiving the last piece
    simulated: bool  # True when the reply came from FakeClient, not a real model


class LLMError(Exception):
    """A model call failed for good (after any retries). The message never contains the key."""


class LLMClient(Protocol):
    """Anything that can stream a model reply. The hearing code only ever sees this."""

    def stream(
        self,
        model: str,
        messages: list[Message],
        *,
        max_tokens: int,
        max_reasoning_tokens: int,
        json_output: bool = False,
    ) -> AsyncIterator[str | Usage]:
        """Yield the reply as text pieces, then exactly one Usage record.

        max_tokens caps the length of the visible reply. max_reasoning_tokens caps the hidden
        "thinking" some models do first, which is also billed. json_output asks for a reply that
        is a single JSON object (used for judge opinions).
        """
        ...

    async def aclose(self) -> None:
        """Release network connections. Safe to call more than once."""
        ...


# --- Fake client ---------------------------------------------------------------------------

# Simulated sentences. They are deliberately generic: the fake client does not read the case
# file, it only has to produce text that looks and flows like a turn in a hearing.
# Speech sentences never refer to an earlier speaker, because an opening statement has none.
_FAKE_SPEECH_SENTENCES = (
    "The agreed facts have to be read together, not one at a time.",
    "The question is not whether the harm was terrible, but whether this act was necessary.",
    "A safer alternative must be shown to have been realistic, not merely imaginable.",
    "Lack of formal authority matters, but it does not settle the question by itself.",
    "The danger has to be judged by what was known at the moment, not by hindsight.",
    "The scale of the threatened harm cannot be left out of the analysis.",
    "I ask the court to weigh each fact as it stood at the time.",
    "Necessity is a narrow defense and must be shown, not assumed.",
)

# Judge sentences are neutral: a judge belongs to no side.
_FAKE_JUDGE_SENTENCES = (
    "One party argues that the threatened harm was grave enough to require immediate action.",
    "Another party argues that safer alternatives were never shown to be unavailable.",
    "The agreed facts must be read together, not one at a time.",
    "The danger must be judged by what was known at the moment, not by hindsight.",
    "Lack of formal authority is relevant, but it does not settle the question alone.",
    "The answer turns on whether the act was necessary, not merely understandable.",
)


class FakeClient:
    """A stand-in for a real model: offline, free, deterministic and clearly marked simulated.

    The same model name and messages always give the same reply, which makes tests repeatable.
    A speech quotes the start of the last message it was given, so it is easy to see that each
    speaker really receives the transcript so far.
    """

    async def stream(
        self,
        model: str,
        messages: list[Message],
        *,
        max_tokens: int,
        max_reasoning_tokens: int,
        json_output: bool = False,
    ) -> AsyncIterator[str | Usage]:
        start = time.monotonic()
        rng = random.Random(_fingerprint(model, messages))
        if json_output:
            text = _fake_opinion(model, rng)
        else:
            text = _fake_speech(model, messages, rng)

        # Hand the text out in small pieces, the way a real streaming reply arrives.
        for piece in _split_into_pieces(text):
            yield piece

        yield Usage(
            model=model,
            input_tokens=sum(len(m["content"].split()) for m in messages),
            output_tokens=len(text.split()),
            cost_usd=0.0,
            latency_s=time.monotonic() - start,
            simulated=True,
        )

    async def aclose(self) -> None:
        pass


def _fingerprint(model: str, messages: list[Message]) -> int:
    """A number that depends only on the model name and the messages (same input, same reply)."""
    raw = json.dumps([model, messages], sort_keys=True).encode()
    return int.from_bytes(hashlib.sha256(raw).digest()[:8], "big")


def _fake_speech(model: str, messages: list[Message], rng: random.Random) -> str:
    last = messages[-1]["content"] if messages else ""
    quoted = " ".join(last.split()[:12]).rstrip(".")
    body = " ".join(rng.sample(_FAKE_SPEECH_SENTENCES, 3))
    return (
        f"{SIMULATED_MARKER} Simulated speech from {model}; no real model was called. "
        f'Responding to the last message, which began: "{quoted}". {body}'
    )


def _fake_opinion(model: str, rng: random.Random) -> str:
    """A judge opinion as one JSON object, with no text around it so it parses on its own."""
    opinion = {
        "opinion": rng.choice(["justified", "not_justified"]),
        "reasons": (
            f"{SIMULATED_MARKER} Simulated opinion from {model}; no real model was called. "
            + " ".join(rng.sample(_FAKE_JUDGE_SENTENCES, 2))
        ),
    }
    return json.dumps(opinion)


def _split_into_pieces(text: str, size: int = 16) -> list[str]:
    return [text[i : i + size] for i in range(0, len(text), size)]
