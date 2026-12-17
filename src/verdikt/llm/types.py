"""The shared terms of every model call: messages, usage, failures and the client interface.

Both clients (fake.py and openrouter.py) and every caller use these. The table that turns an
HTTP status into a failure kind is here too, because model calls and the catalog fetch share it.
"""

from collections.abc import AsyncIterator
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:  # for type hints only: at runtime this module imports neither outputs nor case
    from verdikt.outputs import OutputFormat

# One chat message, e.g. {"role": "user", "content": "..."}. Roles are "system", "user" or
# "assistant", as in the OpenAI-style chat format that OpenRouter accepts.
Message = dict[str, str]


@dataclass(frozen=True)
class Usage:
    """What one model call used. It always comes last, after all the text."""

    model: str
    input_tokens: int
    output_tokens: int
    cost_usd: float | None  # None: unknown, the reply reported no cost that can be used (B23)
    # From the start of the attempt that produced this reply to its last piece; waits between
    # retries are left out (B12).
    latency_s: float
    simulated: bool  # True when the reply came from FakeClient, not a real model
    # How many times the client sent the request for this call, its own retries included: the
    # number of the attempt that produced this reply. Not the engine's attempts (one per call).
    client_attempts: int = 1


@dataclass(frozen=True)
class DemoVoice:
    """Which advocate is speaking, so a simulated argument can argue its own side.

    Only the fake client uses it; the real client never sends it. The side is plain text, so this
    package needs nothing from the case.
    """

    side: str  # "defense" or "prosecution", as the case names its seats
    place: int  # the advocate's place among that side's advocates, counted from 0


class FailureKind(StrEnum):
    """What kind of failure ended a model call. The hearing reads this, never the message."""

    AUTH = "auth"  # the key was refused (HTTP 401)
    CREDIT = "credit"  # the key has no credit left (HTTP 402, or 403 at the key's limit)
    BAD_REQUEST = "bad_request"  # the provider refused the request (HTTP 400, 413, 422)
    INCOMPLETE = "incomplete"  # the reply ended badly: cut off, filtered, empty, no usage
    TRANSIENT = "transient"  # rate limits, server errors, network errors, the call deadline
    PROVIDER = "provider"  # the provider or model failed: an error in the reply, 403, 404

    @property
    def stops_hearing(self) -> bool:
        """True when no other model can help, so the hearing must stop.

        Every model is called with the same key, so a refused key or used-up credit fails for
        every spare too. Every other kind allows the speaker to move to a spare model.
        """
        return self in (FailureKind.AUTH, FailureKind.CREDIT)


class LLMError(Exception):
    """A model call failed for good (after any retries). The message never contains the key.

    `kind` says what kind of failure it was. `status` is the HTTP status when the failure came
    from a response other than 200, otherwise None. `usage` holds the failed call's tokens and
    cost when the provider reported them (a reply cut off at max_tokens is still paid for), so
    money spent on failed calls can be counted.
    """

    def __init__(
        self,
        message: str,
        *,
        kind: FailureKind,
        status: int | None = None,
        usage: Usage | None = None,
    ):
        super().__init__(message)
        self.kind = kind
        self.status = status
        self.usage = usage


class LLMClient(Protocol):
    """Anything that can stream a model reply. The hearing code only ever sees this."""

    def stream(
        self,
        model: str,
        messages: list[Message],
        *,
        max_tokens: int,
        max_reasoning_tokens: int,
        output_format: "OutputFormat | None" = None,
        voice: DemoVoice | None = None,
    ) -> AsyncIterator[str | Usage]:
        """Yield the reply as text pieces, then exactly one Usage record.

        max_tokens is the overall ceiling for the call. Some models count their hidden
        "thinking" inside it, so the prompts package sets it to the room for the answer plus the
        thinking cap. max_reasoning_tokens caps that thinking, which is also billed. output_format
        is the answer format the prompt asks for (outputs.py). The real client cannot enforce it
        and ignores it; the fake client answers in it. voice says which advocate is speaking
        (none for a judge): the fake client picks its sentences by it, and the real client
        ignores it and never sends it.
        """
        ...

    async def aclose(self) -> None:
        """Release network connections. Safe to call more than once."""
        ...


# What each HTTP status other than 200 means. 5xx is always transient; a status not listed here
# is a provider failure, which allows a spare rather than stopping a visitor's hearing.
# openrouter.py reads two refused model calls more closely: a 403 for the key's own limit is
# CREDIT, and a 402 for too many calls in flight is TRANSIENT.
_STATUS_KINDS = {
    401: FailureKind.AUTH,
    402: FailureKind.CREDIT,
    400: FailureKind.BAD_REQUEST,
    413: FailureKind.BAD_REQUEST,
    422: FailureKind.BAD_REQUEST,
    403: FailureKind.PROVIDER,  # OpenRouter: the input was flagged by moderation
    404: FailureKind.PROVIDER,  # OpenRouter: no provider serves this model
    408: FailureKind.TRANSIENT,
    429: FailureKind.TRANSIENT,
}


def _kind_for(status: int) -> FailureKind:
    """The failure kind for an HTTP status other than 200."""
    if status >= 500:
        return FailureKind.TRANSIENT
    return _STATUS_KINDS.get(status, FailureKind.PROVIDER)
