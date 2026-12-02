"""The only module that talks to a language model provider.

The rest of the app asks for a reply through one interface, LLMClient, and gets text back piece
by piece, followed by one Usage record (tokens, cost, time taken). Two clients fill that role:

- OpenRouterClient sends the request to OpenRouter over the internet. It costs money.
- FakeClient makes up a simulated reply on the spot. It is offline, free and always gives the
  same answer to the same question. It is used in demo mode (no API key) and in every test.
  Given a script, it can also reply, fail or wait on cue for each model, so every failure the
  hearing must handle can be tested offline.

Model names always come in as arguments. This module never picks a model.
"""

import asyncio
import contextlib
import copy
import hashlib
import json
import logging
import random
import time
from collections import deque
from collections.abc import AsyncIterator, Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from typing import TYPE_CHECKING, Protocol

import httpx
from pydantic import BaseModel, ValidationError

from verdikt.config import Settings

if TYPE_CHECKING:  # for type hints only: at runtime this module imports neither outputs nor case
    from verdikt.outputs import OutputFormat

log = logging.getLogger(__name__)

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
    cost_usd: float  # a reply that reports no cost is treated as a failed call
    latency_s: float  # from the first attempt to the last piece, including any retry waits
    simulated: bool  # True when the reply came from FakeClient, not a real model


class FailureKind(StrEnum):
    """What kind of failure ended a model call. The hearing reads this, never the message."""

    AUTH = "auth"  # the key was refused (HTTP 401)
    CREDIT = "credit"  # the key has no credit left (HTTP 402)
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
    ) -> AsyncIterator[str | Usage]:
        """Yield the reply as text pieces, then exactly one Usage record.

        max_tokens is the overall ceiling for the call. Some models count their hidden
        "thinking" inside it, so prompts.py sets it to the room for the answer plus the thinking
        cap. max_reasoning_tokens caps that thinking, which is also billed. output_format is the
        answer format the prompt asks for (outputs.py). The real client cannot enforce it and
        ignores it; the fake client answers in it.
        """
        ...

    async def aclose(self) -> None:
        """Release network connections. Safe to call more than once."""
        ...


def get_client(settings: Settings) -> LLMClient:
    """The real client when a key is configured, otherwise the fake one (demo mode)."""
    if settings.demo_mode:
        return FakeClient()
    return OpenRouterClient(settings.openrouter_api_key.get_secret_value())


# --- Fake client ---------------------------------------------------------------------------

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
    """

    def __init__(self, script: Mapping[str, Sequence[Step]] | None = None):
        self._steps = {model: deque(steps) for model, steps in (script or {}).items()}
        self._recording = script is not None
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
            for piece in _split_into_pieces(step.after_text):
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
    back with no errors and no warnings (answers.py). The simulated marker has no full stop and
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


# --- OpenRouter client ---------------------------------------------------------------------

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"


class _Retryable(Exception):
    """Internal: a failure worth trying again (rate limit, server error, timeout)."""

    def __init__(self, reason: str, retry_after: float | None = None, status: int | None = None):
        super().__init__(reason)
        self.reason = reason
        self.retry_after = retry_after
        self.status = status


# The shape of one streamed piece from OpenRouter. Only the fields we use are listed; others
# are ignored. A piece that does not fit (wrong types, a list, plain text) fails validation.


class _Delta(BaseModel):
    content: str | None = None


class _Choice(BaseModel):
    delta: _Delta | None = None
    finish_reason: str | None = None


class _Chunk(BaseModel):
    choices: list[_Choice] = []
    usage: dict | None = None
    error: dict | str | None = None


class _ReportedUsage(BaseModel):
    """What OpenRouter reports at the end of a reply when asked to include usage."""

    prompt_tokens: int
    completion_tokens: int
    cost: float


def _usage_from(model: str, reported: dict | None, start: float) -> Usage | None:
    """The Usage record for a reply, or None if OpenRouter did not report tokens and cost."""
    try:
        counts = _ReportedUsage.model_validate(reported)
    except ValidationError:
        return None
    return Usage(
        model=model,
        input_tokens=counts.prompt_tokens,
        output_tokens=counts.completion_tokens,
        cost_usd=counts.cost,
        latency_s=time.monotonic() - start,
        simulated=False,
    )


def _bad_ending(
    finished: bool, finish_reason: str | None, has_text: bool, usage: Usage | None
) -> tuple[FailureKind, str] | None:
    """Why a reply that arrived without errors still cannot count as a success, if it can't.

    "error" is checked first because it says why the reply ended. A content filter is treated
    like a cut-off at max_tokens: the reply was cut short, and another model may answer.
    """
    if not finished:
        return FailureKind.INCOMPLETE, "the reply ended without [DONE]"
    if finish_reason == "error":
        return FailureKind.PROVIDER, "the provider ended the reply with an error"
    if finish_reason == "length":
        return FailureKind.INCOMPLETE, "the reply was cut off at max_tokens"
    if finish_reason == "content_filter":
        return FailureKind.INCOMPLETE, "the reply was stopped by a content filter"
    if not has_text:
        return FailureKind.INCOMPLETE, "the reply was empty"
    if usage is None:
        return FailureKind.INCOMPLETE, "the reply did not report its token counts and cost"
    return None


@dataclass
class _AttemptState:
    """What one attempt has seen so far, so a failure can still report the usage (B22).

    Filled in by _one_attempt as the reply arrives, and read by stream's error handling, which
    is where errors raised by httpx itself (a dropped connection, a corrupt body) are caught.
    """

    reported: dict | None = None  # the last usage the stream reported
    text_sent: bool = False  # True once any text has been handed to the caller

    def usage(self, model: str, start: float) -> Usage | None:
        return _usage_from(model, self.reported, start)


class OpenRouterClient:
    """Streams replies from OpenRouter, retrying short-lived failures.

    Retries happen only before any text has been handed to the caller. Once text has been
    shown, it cannot be taken back, so a failure after that point is reported as an LLMError.

    Each call has one deadline (call_timeout_s), set when it starts. It covers connecting, the
    response headers, every wait for data and every retry and pause, so keep-alive messages
    cannot hold a call open (B25). When it passes, the call fails as transient, with no retry.

    The API key is only ever placed in the request header. It is never logged, and it is
    removed from any error text before that text is raised.
    """

    def __init__(
        self,
        api_key: str,
        *,
        max_attempts: int = 3,
        base_delay_s: float = 1.0,
        max_delay_s: float = 30.0,
        timeout: httpx.Timeout = httpx.Timeout(60.0, connect=10.0),  # noqa: B008
        call_timeout_s: float = 120.0,  # the whole call, retries and pauses included
        transport: httpx.AsyncBaseTransport | None = None,  # tests pass a fake network here
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,  # tests skip the waiting
    ):
        self._api_key = api_key
        self._max_attempts = max_attempts
        self._base_delay_s = base_delay_s
        self._max_delay_s = max_delay_s
        self._sleep = sleep
        self._call_timeout_s = call_timeout_s
        self._http = httpx.AsyncClient(timeout=timeout, transport=transport)

    def __repr__(self) -> str:
        return "OpenRouterClient(api_key=***)"

    async def stream(
        self,
        model: str,
        messages: list[Message],
        *,
        max_tokens: int,
        max_reasoning_tokens: int,
        output_format: "OutputFormat | None" = None,
    ) -> AsyncIterator[str | Usage]:
        body = _request_body(model, messages, max_tokens, max_reasoning_tokens)
        start = time.monotonic()
        loop = asyncio.get_running_loop()
        # One deadline for the whole call: a retry never gets a fresh one (design D7).
        deadline = loop.time() + self._call_timeout_s
        out_of_time = f"{model}: no complete reply within {self._call_timeout_s:g} s"
        for attempt in range(1, self._max_attempts + 1):
            state = _AttemptState()  # a retried attempt starts its reply from scratch
            try:
                async for item in self._one_attempt(model, body, start, state, deadline):
                    if isinstance(item, str):
                        state.text_sent = True
                    yield item
                return
            except TimeoutError:
                raise LLMError(
                    out_of_time, kind=FailureKind.TRANSIENT, usage=state.usage(model, start)
                ) from None
            except httpx.DecodingError:
                # A corrupt (for example badly compressed) body: the provider's fault, not
                # retried here; the hearing can move the speaker to a spare (B24).
                raise LLMError(
                    f"{model}: the reply could not be decoded",
                    kind=FailureKind.PROVIDER,
                    usage=state.usage(model, start),
                ) from None
            except (_Retryable, httpx.TransportError) as exc:
                reason = exc.reason if isinstance(exc, _Retryable) else type(exc).__name__
                if state.text_sent:
                    raise LLMError(
                        f"{model}: the reply broke off midway ({reason})",
                        kind=FailureKind.TRANSIENT,
                        usage=state.usage(model, start),
                    ) from None
                status = exc.status if isinstance(exc, _Retryable) else None
                if attempt == self._max_attempts:
                    raise LLMError(
                        f"{model}: failed after {attempt} attempts (last: {reason})",
                        kind=FailureKind.TRANSIENT,
                        status=status,
                        usage=state.usage(model, start),
                    ) from None
                # Raised if the deadline comes before the next attempt can start. It keeps the
                # last status and usage, like the last-attempt error above (B69).
                out_of_time_error = LLMError(
                    f"{out_of_time} (last: {reason})",
                    kind=FailureKind.TRANSIENT,
                    status=status,
                    usage=state.usage(model, start),
                )
                retry_after = exc.retry_after if isinstance(exc, _Retryable) else None
                delay = self._delay(attempt, retry_after)
                if loop.time() + delay >= deadline:
                    # The pause would end past the deadline, so give up now instead of waiting.
                    raise out_of_time_error from None
                log.warning(
                    "%s: %s on attempt %d/%d, retrying in %.1fs",
                    model,
                    reason,
                    attempt,
                    self._max_attempts,
                    delay,
                )
            # The pause runs outside the except handlers above, so a deadline that fires during
            # it is caught here and always becomes an LLMError, never a bare TimeoutError (B67).
            try:
                async with asyncio.timeout_at(deadline):
                    await self._sleep(delay)
            except TimeoutError:
                raise out_of_time_error from None

    async def _one_attempt(
        self, model: str, body: dict, start: float, state: _AttemptState, deadline: float
    ) -> AsyncIterator[str | Usage]:
        """One attempt. Every wait runs against the call's deadline, never across a yield.

        A timeout block left open across a yield would cancel the caller's code instead of this
        generator, so each await gets its own block, all ending at the same deadline.
        """
        headers = {"Authorization": f"Bearer {self._api_key}"}
        request = self._http.build_request("POST", OPENROUTER_URL, json=body, headers=headers)
        async with asyncio.timeout_at(deadline):
            resp = await self._http.send(request, stream=True)
        try:
            async for item in self._read_reply(model, resp, start, state, deadline):
                yield item
        finally:
            await resp.aclose()

    async def _read_reply(
        self,
        model: str,
        resp: httpx.Response,
        start: float,
        state: _AttemptState,
        deadline: float,
    ) -> AsyncIterator[str | Usage]:
        """Check the status, then hand out the reply's text, then its usage."""
        if resp.status_code != 200:
            kind = _kind_for(resp.status_code)
            if kind is FailureKind.TRANSIENT:
                raise _Retryable(
                    f"HTTP {resp.status_code}", _parse_retry_after(resp), resp.status_code
                )
            async with asyncio.timeout_at(deadline):
                raw = await resp.aread()
            detail = raw.decode(errors="replace")[:300]
            raise LLMError(
                self._scrub(f"{model}: HTTP {resp.status_code}: {detail}"),
                kind=kind,
                status=resp.status_code,
            )

        finished = has_text = False
        finish_reason = None
        async with contextlib.aclosing(_sse_data(resp)) as events:
            while True:
                async with asyncio.timeout_at(deadline):
                    payload = await anext(events, None)
                if payload is None:
                    break
                if payload == "[DONE]":
                    finished = True
                    break
                chunk = self._read_chunk(model, payload, state.usage(model, start))
                state.reported = chunk.usage or state.reported
                if chunk.error is not None:
                    error = chunk.error
                    message = error.get("message", error) if isinstance(error, dict) else error
                    raise LLMError(
                        self._scrub(f"{model}: provider error: {message}"),
                        kind=FailureKind.PROVIDER,
                        usage=state.usage(model, start),
                    )
                for choice in chunk.choices:
                    piece = choice.delta.content if choice.delta else None
                    if piece:
                        has_text = has_text or bool(piece.strip())
                        yield piece
                    finish_reason = choice.finish_reason or finish_reason

        usage = state.usage(model, start)
        problem = _bad_ending(finished, finish_reason, has_text, usage)
        if problem:
            kind, reason = problem
            # Not retried here: text may already have been handed out. The caller decides
            # whether to retry or use a spare, and must discard any text it received.
            raise LLMError(f"{model}: {reason}", kind=kind, usage=usage)
        yield usage

    def _read_chunk(self, model: str, payload: str, usage: Usage | None) -> _Chunk:
        """One piece of the stream, checked against the shape above.

        Anything else (not JSON, a list, wrong types, ...) becomes an LLMError, carrying any
        usage already reported, so a strange reply can never crash the caller with some other
        kind of error.
        """
        try:
            return _Chunk.model_validate_json(payload)
        except ValidationError as exc:
            kind = "not JSON" if exc.errors()[0]["type"] == "json_invalid" else "unexpected shape"
            raise LLMError(
                f"{model}: unreadable reply ({kind})", kind=FailureKind.PROVIDER, usage=usage
            ) from None

    def _delay(self, attempt: int, retry_after: float | None) -> float:
        """Seconds to wait before the next attempt.

        Uses the server's Retry-After when it gives one, otherwise doubles the wait each time
        (1s, 2s, 4s, ...). A little randomness ("jitter") is added so that many clients that
        failed together do not all retry at the same instant.
        """
        if retry_after is not None:
            wait = retry_after
        else:
            wait = self._base_delay_s * 2 ** (attempt - 1)
        return min(wait, self._max_delay_s) + random.uniform(0, self._base_delay_s / 2)

    def _scrub(self, text: str) -> str:
        """Remove the API key from text, in case a server ever echoes it back."""
        return text.replace(self._api_key, "***") if self._api_key else text

    async def aclose(self) -> None:
        await self._http.aclose()


def _request_body(
    model: str,
    messages: list[Message],
    max_tokens: int,
    max_reasoning_tokens: int,
) -> dict:
    """The JSON body OpenRouter expects for one streamed chat request."""
    body = {
        "model": model,
        "messages": messages,
        "max_tokens": max_tokens,
        "reasoning": {"max_tokens": max_reasoning_tokens},
        "stream": True,
        "usage": {"include": True},  # ask OpenRouter to report tokens and cost at the end
    }
    return body


# What each HTTP status other than 200 means. 5xx is always transient; a status not listed here
# is a provider failure, which allows a spare rather than stopping a visitor's hearing.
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


def _parse_retry_after(resp: httpx.Response) -> float | None:
    """The Retry-After header in seconds, if the server sent one as a plain number."""
    try:
        return max(0.0, float(resp.headers["retry-after"]))
    except (KeyError, ValueError):
        return None


async def _sse_data(resp: httpx.Response) -> AsyncIterator[str]:
    """Read a Server-Sent Events stream and yield the data of each event, as text.

    SSE is a plain-text format: each event is a line starting with "data: ". Blank lines
    separate events, and lines starting with ":" are comments (OpenRouter sends them as
    keep-alives); both are skipped. The last event is "[DONE]".
    """
    async for line in resp.aiter_lines():
        if line.startswith("data:"):
            yield line.removeprefix("data:").strip()


# --- Model catalog -------------------------------------------------------------------------

OPENROUTER_MODELS_URL = "https://openrouter.ai/api/v1/models"


async def fetch_model_ids(
    *, timeout_s: float = 10.0, transport: httpx.AsyncBaseTransport | None = None
) -> set[str]:
    """The ids of every model OpenRouter lists right now.

    Reading the list needs no API key and costs nothing. Raises LLMError when the list cannot
    be read, so the caller can fall back to the models it already knows. It makes one try: an
    HTTP status maps to a kind through the same table as model calls, a network error is
    transient, and a list that cannot be read is a provider failure.
    """
    prefix = "Could not read the model catalog"
    try:
        async with httpx.AsyncClient(timeout=timeout_s, transport=transport) as http:
            resp = await http.get(OPENROUTER_MODELS_URL)
    except httpx.DecodingError:
        raise LLMError(f"{prefix} (DecodingError)", kind=FailureKind.PROVIDER) from None
    except httpx.HTTPError as exc:
        raise LLMError(f"{prefix} ({type(exc).__name__})", kind=FailureKind.TRANSIENT) from None
    if resp.status_code != 200:
        raise LLMError(
            f"{prefix} (HTTP {resp.status_code})",
            kind=_kind_for(resp.status_code),
            status=resp.status_code,
        )
    try:
        return {model["id"] for model in resp.json()["data"]}
    except (ValueError, KeyError, TypeError) as exc:
        raise LLMError(f"{prefix} ({type(exc).__name__})", kind=FailureKind.PROVIDER) from None
