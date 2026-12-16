"""The real model client: streams replies from OpenRouter over the internet. It costs money.

It retries short-lived failures, gives every call one deadline, checks every streamed piece and
reports what each call used. The API key is only ever placed in the request header.
"""

import asyncio
import contextlib
import json
import logging
import random
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Annotated, NoReturn

import httpx
from pydantic import (
    BaseModel,
    Field,
    ValidationError,
    ValidatorFunctionWrapHandler,
    field_validator,
)

from verdikt.llm.types import DemoVoice, FailureKind, LLMError, Message, Usage, _kind_for

if TYPE_CHECKING:  # for type hints only: at runtime this module imports neither outputs nor case
    from verdikt.outputs import OutputFormat

log = logging.getLogger(__name__)

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"


class _Retryable(Exception):
    """Internal: a failure worth trying again (rate limit, server error, timeout)."""

    def __init__(self, reason: str, retry_after: float | None = None, status: int | None = None):
        super().__init__(reason)
        self.reason = reason
        self.retry_after = retry_after
        self.status = status


# What OpenRouter's error.metadata.limit_source says when a spending limit refused a call
# (its public docs, read 2026-12-16; to be checked with a real key at step 13).
KEY_LIMIT = "openrouter_key_limit"  # the key's own limit is used up; sent with 403 or 402
IN_FLIGHT_BUDGET = "openrouter_in_flight_budget"  # too many calls at once; passes by itself


def _read_error(error: object) -> tuple[int | None, str | None]:
    """The code and the limit_source of an "error" object; None for each one that isn't there.

    The two are read apart, so a strange limit_source never hides the code.
    """
    if not isinstance(error, dict):
        return None, None
    code, metadata = error.get("code"), error.get("metadata")
    source = metadata.get("limit_source") if isinstance(metadata, dict) else None
    return (
        int(code) if str(code) in ("402", "403") else None,  # the only codes that matter here
        source if isinstance(source, str) else None,
    )


def _error_in(body: bytes) -> object:
    """The "error" object of an HTTP error reply, or None when the body holds none."""
    try:
        data = json.loads(body)
    except ValueError:  # not JSON, or not text
        return None
    return data.get("error") if isinstance(data, dict) else None


def _refusal_kind(code: int, limit_source: str | None) -> FailureKind:
    """The kind of a refused call: the shared table, with the two exceptions for a spent key."""
    if code == 402 and limit_source == IN_FLIGHT_BUDGET:
        return FailureKind.TRANSIENT
    if code == 403 and limit_source == KEY_LIMIT:
        return FailureKind.CREDIT
    return _kind_for(code)


# Said instead of the provider's own text whenever a spending limit refused the call: that text
# can name the key's limit and what was spent, and the message reaches the events and the export.
OUT_OF_CREDIT = "the OpenRouter key has no credit left"
LIMIT_REACHED = "refused by a spending limit"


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
    """What OpenRouter reports at the end of a reply when asked to include usage.

    The cost counts only when it is a real number of 0 or more. Any other cost is None,
    "unknown", and never makes the reply fail: the answer is already paid for (B23).
    """

    prompt_tokens: int
    completion_tokens: int
    # strict: no text and no true/false. allow_inf_nan=False: JSON text may hold NaN or Infinity.
    cost: Annotated[float, Field(strict=True, ge=0, allow_inf_nan=False)] | None = None

    @field_validator("cost", mode="wrap")
    @classmethod
    def _unusable_is_unknown(cls, value: object, check: ValidatorFunctionWrapHandler):
        try:
            return check(value)
        except ValidationError:
            return None


def _usage_from(
    model: str, reported: dict | None, latency_s: float, client_attempts: int
) -> Usage | None:
    """The Usage record for a reply, or None if OpenRouter did not report its tokens. The
    cost in it is None when the reported one can't be used.

    latency_s is the time of the attempt that produced the reply, and client_attempts that
    attempt's number (B12).
    """
    try:
        counts = _ReportedUsage.model_validate(reported)
    except ValidationError:
        return None
    return Usage(
        model=model,
        input_tokens=counts.prompt_tokens,
        output_tokens=counts.completion_tokens,
        cost_usd=counts.cost,
        latency_s=latency_s,
        simulated=False,
        client_attempts=client_attempts,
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
        return FailureKind.INCOMPLETE, "the reply did not report its token counts"
    return None


@dataclass
class _AttemptState:
    """What one attempt has seen so far, so a failure can still report the usage (B22).

    Filled in by _one_attempt as the reply arrives, and read by stream's error handling, which
    is where errors raised by httpx itself (a dropped connection, a corrupt body) are caught.
    The usage's latency runs from this attempt's start, so retry waits are left out (B12).
    """

    number: int  # which attempt of the call this is, from 1
    clock: Callable[[], float]
    start: float  # clock() when this attempt began
    reported: dict | None = None  # the last usage the stream reported
    text_sent: bool = False  # True once any text has been handed to the caller

    def usage(self, model: str) -> Usage | None:
        return _usage_from(model, self.reported, self.clock() - self.start, self.number)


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
        clock: Callable[[], float] = time.monotonic,  # measures latency; tests pass a fake one
    ):
        self._api_key = api_key
        self._max_attempts = max_attempts
        self._base_delay_s = base_delay_s
        self._max_delay_s = max_delay_s
        self._sleep = sleep
        self._clock = clock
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
        voice: DemoVoice | None = None,
    ) -> AsyncIterator[str | Usage]:
        body = _request_body(model, messages, max_tokens, max_reasoning_tokens)
        loop = asyncio.get_running_loop()
        # One deadline for the whole call: a retry never gets a fresh one (design D7).
        deadline = loop.time() + self._call_timeout_s
        out_of_time = f"{model}: no complete reply within {self._call_timeout_s:g} s"
        for attempt in range(1, self._max_attempts + 1):
            # A retried attempt starts its reply, and its latency, from scratch.
            state = _AttemptState(number=attempt, clock=self._clock, start=self._clock())
            try:
                async for item in self._one_attempt(model, body, state, deadline):
                    if isinstance(item, str):
                        state.text_sent = True
                    yield item
                return
            except TimeoutError:
                raise LLMError(
                    out_of_time, kind=FailureKind.TRANSIENT, usage=state.usage(model)
                ) from None
            except httpx.DecodingError:
                # A corrupt (for example badly compressed) body: the provider's fault, not
                # retried here; the hearing can move the speaker to a spare (B24).
                raise LLMError(
                    f"{model}: the reply could not be decoded",
                    kind=FailureKind.PROVIDER,
                    usage=state.usage(model),
                ) from None
            except (_Retryable, httpx.TransportError) as exc:
                reason = exc.reason if isinstance(exc, _Retryable) else type(exc).__name__
                if state.text_sent:
                    raise LLMError(
                        f"{model}: the reply broke off midway ({reason})",
                        kind=FailureKind.TRANSIENT,
                        usage=state.usage(model),
                    ) from None
                status = exc.status if isinstance(exc, _Retryable) else None
                if attempt == self._max_attempts:
                    raise LLMError(
                        f"{model}: failed after {attempt} attempts (last: {reason})",
                        kind=FailureKind.TRANSIENT,
                        status=status,
                        usage=state.usage(model),
                    ) from None
                # Raised if the deadline comes before the next attempt can start. It keeps the
                # last status and usage, like the last-attempt error above (B69).
                out_of_time_error = LLMError(
                    f"{out_of_time} (last: {reason})",
                    kind=FailureKind.TRANSIENT,
                    status=status,
                    usage=state.usage(model),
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
        self, model: str, body: dict, state: _AttemptState, deadline: float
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
            async for item in self._read_reply(model, resp, state, deadline):
                yield item
        finally:
            await resp.aclose()

    async def _read_reply(
        self,
        model: str,
        resp: httpx.Response,
        state: _AttemptState,
        deadline: float,
    ) -> AsyncIterator[str | Usage]:
        """Check the status, then hand out the reply's text, then its usage."""
        if resp.status_code != 200:
            await self._refuse(model, resp, deadline)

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
                chunk = self._read_chunk(model, payload, state.usage(model))
                state.reported = chunk.usage or state.reported
                if chunk.error is not None:
                    raise self._stream_error(model, chunk.error, state.usage(model))
                for choice in chunk.choices:
                    piece = choice.delta.content if choice.delta else None
                    if piece:
                        has_text = has_text or bool(piece.strip())
                        yield piece
                    finish_reason = choice.finish_reason or finish_reason

        usage = state.usage(model)
        problem = _bad_ending(finished, finish_reason, has_text, usage)
        if problem:
            kind, reason = problem
            # Not retried here: text may already have been handed out. The caller decides
            # whether to retry or use a spare, and must discard any text it received.
            raise LLMError(f"{model}: {reason}", kind=kind, usage=usage)
        yield usage

    async def _refuse(self, model: str, resp: httpx.Response, deadline: float) -> NoReturn:
        """Raise the failure for a status other than 200. Only a transient one is retried."""
        status = resp.status_code
        if _kind_for(status) is FailureKind.TRANSIENT:
            raise _Retryable(f"HTTP {status}", _parse_retry_after(resp), status)
        try:
            async with asyncio.timeout_at(deadline):
                raw = await resp.aread()
        except (httpx.HTTPError, TimeoutError):
            if status != 402:
                raise
            raw = b""  # a 402 needs no body to mean that the credit is used up
        _, limit_source = _read_error(_error_in(raw))
        kind = _refusal_kind(status, limit_source)
        if kind is FailureKind.TRANSIENT:
            raise _Retryable(f"HTTP {status}", _parse_retry_after(resp), status)
        if kind is FailureKind.CREDIT:
            detail = OUT_OF_CREDIT
        elif limit_source:
            detail = LIMIT_REACHED
        else:
            detail = raw.decode(errors="replace")[:300]
        raise LLMError(self._scrub(f"{model}: HTTP {status}: {detail}"), kind=kind, status=status)

    def _stream_error(
        self, model: str, error: dict | str, usage: Usage | None
    ) -> LLMError | _Retryable:
        """The failure for an error inside the stream: a provider failure, unless it says that a
        spending limit refused the call (the same rules as for an HTTP refusal)."""
        code, limit_source = _read_error(error)
        if code is not None:
            kind = _refusal_kind(code, limit_source)
            if kind is FailureKind.TRANSIENT:
                return _Retryable(f"error {code} in the stream")
            if kind is FailureKind.CREDIT:
                return LLMError(f"{model}: error {code}: {OUT_OF_CREDIT}", kind=kind, usage=usage)
        if limit_source:
            message = LIMIT_REACHED
        else:
            message = error.get("message", error) if isinstance(error, dict) else error
        return LLMError(
            self._scrub(f"{model}: provider error: {message}"),
            kind=FailureKind.PROVIDER,
            usage=usage,
        )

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
