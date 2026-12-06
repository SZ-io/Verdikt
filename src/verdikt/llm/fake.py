"""The fake model client: offline, free, deterministic and clearly marked simulated.

It is used in demo mode (no API key) and in every test. Given a script, it can also reply, fail
or wait on cue for each model, so every failure the hearing must handle can be tested offline.
Given a pace, it pauses between the pieces of text it hands out, so a demo hearing can be watched
as it streams (DEMO_PACE_S in settings; 0 by default, so tests never wait).
"""

import asyncio
import copy
import hashlib
import json
import math
import random
import time
from collections import deque
from collections.abc import AsyncIterator, Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from verdikt.llm.types import FailureKind, LLMError, Message, Usage

if TYPE_CHECKING:  # for type hints only: at runtime this module imports neither outputs nor case
    from verdikt.outputs import OutputFormat

SIMULATED_MARKER = "[SIMULATED]"

# Simulated sentences. They are deliberately generic: the fake client does not read the case
# file, it only has to produce text that looks and flows like a turn in a hearing.
# Speech sentences never refer to an earlier speaker, because each advocate argues on their own.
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


# --- Script steps for the fake client: what one call to a model does ------------------------


@dataclass(frozen=True)
class Answer:
    """The normal simulated answer, exactly as an unscripted fake client gives it."""


@dataclass(frozen=True)
class Reply:
    """Stream this exact text, then a simulated usage record (e.g. a broken answer)."""

    text: str


@dataclass(frozen=True)
class Fail:
    """Stream after_text (if any), then raise an LLMError with this kind, status and usage."""

    kind: FailureKind
    status: int | None = None
    usage: Usage | None = None
    after_text: str = ""


@dataclass(frozen=True)
class Hold:
    """Hand out nothing until the event is set, then carry on with `then`."""

    event: asyncio.Event
    then: "Answer | Reply | Fail" = field(default_factory=Answer)


Step = Answer | Reply | Fail | Hold


class FakeClient:
    """A stand-in for a real model: offline, free, deterministic and clearly marked simulated.

    The same model name and messages always give the same reply, which makes tests repeatable.
    Given an answer format, it answers in that format's sections. Without one, it gives a plain
    speech that quotes the start of the last message, so it is easy to see what it was sent.

    A script ({model: [steps]}) makes calls to a model reply, fail or wait on cue: each call
    takes that model's next step, and gets the normal answer once its steps run out. A scripted
    client records every call in `calls` as (model, a copy of the messages). An unscripted one
    records nothing: in demo mode it serves every visitor, so a record would only grow.

    A pace above 0 makes it wait pace_s seconds between one piece of text and the next (never
    before the first or after the last), through the sleep function it is given. Tests pass a
    sleep that records its calls, so they count the pauses instead of timing them. The pace
    changes when the pieces arrive and the usage's latency, nothing else.
    """

    def __init__(
        self,
        script: Mapping[str, Sequence[Step]] | None = None,
        *,
        pace_s: float = 0.0,
        sleep: Callable[[float], Awaitable[object]] = asyncio.sleep,
    ):
        if not math.isfinite(pace_s) or pace_s < 0:
            raise ValueError(f"pace_s must be a finite number of 0 or more, not {pace_s!r}")
        self._steps = {model: deque(steps) for model, steps in (script or {}).items()}
        self._recording = script is not None
        self._pace_s = pace_s
        self._sleep = sleep
        self.calls: list[tuple[str, list[Message]]] = []

    async def stream(
        self,
        model: str,
        messages: list[Message],
        *,
        max_tokens: int,
        max_reasoning_tokens: int,
        output_format: "OutputFormat | None" = None,
    ) -> AsyncIterator[str | Usage]:
        start = time.monotonic()
        if self._recording:
            self.calls.append((model, copy.deepcopy(messages)))
        queue = self._steps.get(model)
        step = queue.popleft() if queue else Answer()

        if isinstance(step, Hold):
            await step.event.wait()
            step = step.then
        if isinstance(step, Fail):
            async for piece in self._hand_out(step.after_text):
                yield piece
            raise LLMError(
                f"{model}: scripted {step.kind} failure",
                kind=step.kind,
                status=step.status,
                usage=step.usage,
            )
        if isinstance(step, Reply):
            text = step.text
        else:
            rng = random.Random(_fingerprint(model, messages))
            if output_format is not None:
                text = _fake_answer(output_format, rng)
            else:
                text = _fake_speech(messages, rng)

        async for piece in self._hand_out(text):
            yield piece

        yield Usage(
            model=model,
            input_tokens=sum(len(m["content"].split()) for m in messages),
            output_tokens=len(text.split()),
            cost_usd=0.0,
            latency_s=time.monotonic() - start,
            simulated=True,
        )

    async def _hand_out(self, text: str) -> AsyncIterator[str]:
        """The text in small pieces, the way a real streaming reply arrives, with the pace
        waited between one piece and the next."""
        for index, piece in enumerate(_split_into_pieces(text)):
            if index and self._pace_s > 0:
                await self._sleep(self._pace_s)
            yield piece

    async def aclose(self) -> None:
        pass


def _fingerprint(model: str, messages: list[Message]) -> int:
    """A number that depends only on the model name and the messages (same input, same reply)."""
    raw = json.dumps([model, messages], sort_keys=True).encode()
    return int.from_bytes(hashlib.sha256(raw).digest()[:8], "big")


# The fake text never names the model: a speech is fed back into later prompts, and no prompt
# may ever show a model id. The model only shapes which sentences are picked.


def _fake_speech(messages: list[Message], rng: random.Random) -> str:
    last = messages[-1]["content"] if messages else ""
    quoted = " ".join(last.split()[:12]).rstrip(".")
    body = " ".join(rng.sample(_FAKE_SPEECH_SENTENCES, 3))
    return (
        f"{SIMULATED_MARKER} Simulated speech; no real model was called. "
        f'Responding to the last message, which began: "{quoted}". {body}'
    )


def _fake_answer(output_format: "OutputFormat", rng: random.Random) -> str:
    """An answer in the given format: every section in order, each on its own line.

    It follows the format's counts, word limits, sentence limits and allowed values, so it reads
    back with no errors and no warnings (verdikt.answers). The simulated marker has no full stop and
    is counted within the word limit, so it breaks no limit. A format with a fixed-choice section
    (the verdict) is a ruling, so it uses the neutral judge sentences; otherwise the speech
    sentences.
    """
    is_ruling = any(section.choices for section in output_format.sections)
    pool = _FAKE_JUDGE_SENTENCES if is_ruling else _FAKE_SPEECH_SENTENCES
    marked = False  # the simulated marker goes once, at the start of the first free text
    lines = []
    for section in output_format.sections:
        if section.choices:
            lines.append(f"{section.label}: {rng.choice(section.choices)}")
            continue
        count = rng.randint(section.min_count, section.max_count)
        items = []
        for _ in range(count):
            prefix = "" if marked else f"{SIMULATED_MARKER} "
            marked = True
            words_left = section.max_words - len(prefix.split())
            items.append(
                prefix + _fake_sentences(pool, words_left, rng, section.max_sentences or 2)
            )
        if section.is_list:
            numbered = "\n".join(f"{number}. {item}" for number, item in enumerate(items, 1))
            lines.append(f"{section.label}:\n{numbered}")
        else:
            lines.append(f"{section.label}: {items[0]}")
    return "\n".join(lines)


def _fake_sentences(
    pool: tuple[str, ...], max_words: int, rng: random.Random, max_sentences: int = 2
) -> str:
    """Up to max_sentences sentences from the pool that fit within max_words together."""
    chosen: list[str] = []
    for sentence in rng.sample(pool, len(pool)):
        if len(chosen) == max_sentences:
            break
        if sum(len(s.split()) for s in chosen) + len(sentence.split()) <= max_words:
            chosen.append(sentence)
    return " ".join(chosen) or "Simulated."


def _split_into_pieces(text: str, size: int = 16) -> list[str]:
    return [text[i : i + size] for i in range(0, len(text), size)]
