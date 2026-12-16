"""A refused model call: the key running out, told apart from every other refusal.

The refusals are written as OpenRouter's public docs describe them (read 2026-12-16), against a
fake network: no real key has ever been spent to see one. Step 13 checks them for real.
"""

import httpx
import pytest
from test_llm_openrouter import USAGE, Sleeps, collect, make_client, ok_reply, sse

from verdikt.llm import FailureKind, LLMError

KEY_LIMIT = "openrouter_key_limit"
IN_FLIGHT = "openrouter_in_flight_budget"
AMOUNTS = "Key limit exceeded: $10.02 of $10.00 used. You can only afford 1234 tokens."


def error(code: int, source=None, message: str = AMOUNTS) -> dict:
    metadata = {} if source is None else {"metadata": {"limit_source": source}}
    return {"error": {"code": code, "message": message, **metadata}}


async def corrupt():
    """A body that fails while it is read, not when the reply is built (as bytes would)."""
    yield b"not gzip"


async def failure_of(*responses, sleeps=None) -> tuple[LLMError, int]:
    """The error a call ends with when it gets these replies (the last one repeats), and how
    many requests it made."""
    calls = []

    def handler(request):
        calls.append(request)
        make = responses[min(len(calls), len(responses)) - 1]
        return make()

    with pytest.raises(LLMError) as failure:
        await collect(make_client(handler, sleeps))
    return failure.value, len(calls)


def assert_no_amount(failure: LLMError) -> None:
    assert "vendor/some-model" in str(failure)
    for text in ("$", "10.02", "10.00", "1234", "afford"):
        assert text not in str(failure)


@pytest.mark.parametrize(
    "reply",
    [
        lambda: httpx.Response(403, json=error(403, KEY_LIMIT)),
        lambda: httpx.Response(402, json=error(402, KEY_LIMIT)),
        lambda: httpx.Response(402, json=error(402, "openrouter_credits")),
        lambda: httpx.Response(402, json=error(402)),
        lambda: httpx.Response(402, content=b"not json"),
        lambda: httpx.Response(402, content=b"\xff\xfe"),
        lambda: httpx.Response(402),
        lambda: httpx.Response(402, json=["a list"]),
        lambda: httpx.Response(402, json={"error": {"code": 402, "metadata": "text"}}),
        lambda: httpx.Response(402, json=error(402, source=5)),
        lambda: httpx.Response(402, headers={"content-encoding": "gzip"}, content=corrupt()),
    ],
    ids=[
        "403 key limit",
        "402 key limit",
        "402 credits",
        "402 no source",
        "402 not json",
        "402 not text",
        "402 empty",
        "402 a list",
        "402 strange metadata",
        "402 strange source",
        "402 corrupt body",
    ],
)
async def test_a_spent_key_is_a_credit_failure_at_once_with_no_amount(reply):
    failure, calls = await failure_of(reply)

    assert failure.kind is FailureKind.CREDIT
    assert failure.status in (402, 403)
    assert str(failure.status) in str(failure)
    assert calls == 1
    assert_no_amount(failure)


@pytest.mark.parametrize(
    "reply",
    [
        lambda: httpx.Response(403, json=error(403, message="flagged")),
        lambda: httpx.Response(
            403, json={"error": {"code": 403, "message": "flagged", "metadata": {"reasons": ["x"]}}}
        ),
        lambda: httpx.Response(403, content=b"flagged"),
    ],
    ids=["no source", "moderation", "not json"],
)
async def test_any_other_403_stays_a_provider_failure(reply):
    failure, calls = await failure_of(reply)

    assert (failure.kind, failure.status, calls) == (FailureKind.PROVIDER, 403, 1)
    assert "flagged" in str(failure)  # the provider's reason is still told


async def test_a_403_for_another_limit_is_a_provider_failure_with_no_amount():
    failure, _ = await failure_of(lambda: httpx.Response(403, json=error(403, "some_other_limit")))

    assert failure.kind is FailureKind.PROVIDER
    assert_no_amount(failure)


def in_flight() -> httpx.Response:
    return httpx.Response(402, headers={"Retry-After": "5"}, json=error(402, IN_FLIGHT))


async def test_too_much_in_flight_waits_and_tries_again():
    replies = [in_flight(), ok_reply()]
    sleeps = Sleeps()

    text, usage = await collect(make_client(lambda request: replies.pop(0), sleeps))

    assert text == "Hello court."
    assert usage.client_attempts == 2
    [pause] = sleeps.calls
    assert 5 <= pause <= 5.5  # Retry-After, plus at most half a second of jitter


async def test_too_much_in_flight_every_time_is_transient():
    failure, calls = await failure_of(in_flight)

    assert (failure.kind, failure.status, calls) == (FailureKind.TRANSIENT, 402, 3)
    assert_no_amount(failure)


def streamed(*events: dict) -> httpx.Response:
    return httpx.Response(200, content=sse(*events))


@pytest.mark.parametrize(
    "event",
    [error(402), error(402, KEY_LIMIT), error(403, KEY_LIMIT), error("402")],
    ids=["402", "402 key limit", "403 key limit", "402 as text"],
)
async def test_the_credit_running_out_inside_the_stream(event):
    text = {"choices": [{"delta": {"content": "Hel"}}], "usage": USAGE}

    failure, calls = await failure_of(lambda: streamed(text, event))

    assert (failure.kind, failure.status, calls) == (FailureKind.CREDIT, None, 1)
    assert failure.usage.cost_usd == USAGE["cost"]  # what was spent is still counted
    assert_no_amount(failure)


@pytest.mark.parametrize(
    "event", [error(403, message="flagged"), error(500, message="flagged")], ids=["403", "500"]
)
async def test_any_other_error_inside_the_stream_stays_a_provider_failure(event):
    failure, calls = await failure_of(lambda: streamed(event))

    assert (failure.kind, calls) == (FailureKind.PROVIDER, 1)
    assert "flagged" in str(failure)


async def test_too_much_in_flight_inside_the_stream_is_retried_before_any_text():
    replies = [streamed(error(402, IN_FLIGHT)), ok_reply()]

    text, _ = await collect(make_client(lambda request: replies.pop(0)))

    assert text == "Hello court."


async def test_too_much_in_flight_after_some_text_is_transient_and_not_retried():
    text = {"choices": [{"delta": {"content": "Hel"}}]}

    failure, calls = await failure_of(lambda: streamed(text, error(402, IN_FLIGHT)))

    assert (failure.kind, calls) == (FailureKind.TRANSIENT, 1)
    assert_no_amount(failure)
