"""The key's remaining credit (llm/credit.py), against a fake network. No real key, no request."""

import asyncio
import logging
import time

import httpx
import pytest
from pydantic import SecretStr

from verdikt.llm import OPENROUTER_KEY_URL, CreditCheck, CreditUnknown, fetch_credit

KEY = SecretStr("sk-or-test-SECRET-1234567890")


async def read(handler, **kwargs) -> float:
    return await fetch_credit(KEY, transport=httpx.MockTransport(handler), **kwargs)


def reply(text: str, status: int = 200) -> httpx.Response:
    return httpx.Response(status, content=text)


def limit(value: str) -> str:
    return f'{{"data": {{"label": "x", "limit": 10, "limit_remaining": {value}}}}}'


@pytest.mark.parametrize(("value", "left"), [("7.31", 7.31), ("10", 10), ("0", 0), ("-0.1", -0.1)])
async def test_a_limited_key(value, left):
    assert await read(lambda request: reply(limit(value))) == left


async def test_one_request_with_the_key_in_the_header_only():
    requests = []

    def handler(request):
        requests.append(request)
        return reply(limit("7.31"))

    await read(handler)

    [request] = requests
    assert (request.method, str(request.url)) == ("GET", OPENROUTER_KEY_URL)
    assert OPENROUTER_KEY_URL == "https://openrouter.ai/api/v1/key"
    assert request.headers["authorization"] == f"Bearer {KEY.get_secret_value()}"
    assert request.content == b""


def refuse_connection(request):
    raise httpx.ConnectError(f"no route for {KEY.get_secret_value()}")


def time_out(request):
    raise httpx.ReadTimeout("timed out")


UNKNOWN = {
    "no limit": lambda r: reply(limit("null")),
    "missing": lambda r: reply('{"data": {"limit": 10}}'),
    "no data": lambda r: reply("{}"),
    "text": lambda r: reply(limit('"7.31"')),
    "true": lambda r: reply(limit("true")),
    "NaN": lambda r: reply(limit("NaN")),
    "Infinity": lambda r: reply(limit("Infinity")),
    "a list": lambda r: reply("[7.31]"),
    "not json": lambda r: reply("7.31 left"),
    "HTTP 401": lambda r: reply(f"bad key {KEY.get_secret_value()} 7.31", 401),
    "HTTP 429": lambda r: reply(limit("7.31"), 429),
    "HTTP 500": lambda r: reply("", 500),
    "a redirect": lambda r: httpx.Response(302, headers={"location": "https://example.com/7.31"}),
    "network error": refuse_connection,
    "timeout": time_out,
}


@pytest.mark.parametrize("handler", UNKNOWN.values(), ids=UNKNOWN)
async def test_unknown_with_one_try_and_nothing_secret_in_the_log(handler, caplog):
    caplog.set_level(logging.DEBUG)
    requests = []

    def counting(request):
        requests.append(request)
        return handler(request)

    with pytest.raises(CreditUnknown):
        await read(counting)
    assert len(requests) == 1
    check = CreditCheck(lambda: read(handler))
    assert await check.remaining() is None

    assert "remaining credit is unknown" in caplog.text
    assert KEY.get_secret_value() not in caplog.text
    assert "7.31" not in caplog.text


async def test_a_key_that_cannot_be_sent_is_unknown():
    for key in ("sk-or-א", "sk-or-\n"):
        with pytest.raises(CreditUnknown) as failure:
            await fetch_credit(SecretStr(key), transport=httpx.MockTransport(refuse_connection))
        assert key not in str(failure.value)


async def test_a_slow_reply_is_given_up_on():
    async def slow(request):
        await asyncio.sleep(30)

    began = time.monotonic()
    with pytest.raises(CreditUnknown, match="TimeoutError"):
        await read(slow, timeout_s=0.05)

    assert time.monotonic() - began < 5


async def test_a_good_answer_is_not_logged_with_its_amount(caplog):
    caplog.set_level(logging.DEBUG)

    assert await CreditCheck(lambda: read(lambda r: reply(limit("7.31")))).remaining() == 7.31

    assert "7.31" not in caplog.text and KEY.get_secret_value() not in caplog.text


# --- The answer is kept for a minute -----------------------------------------------------------


class Source:
    """Stands in for fetch_credit: gives these answers in turn (the last one repeats)."""

    def __init__(self, *answers):
        self.answers = list(answers)
        self.asked = 0
        self.release = asyncio.Event()
        self.release.set()

    async def __call__(self) -> float:
        answer = self.answers[min(self.asked, len(self.answers) - 1)]
        self.asked += 1
        await self.release.wait()
        if isinstance(answer, Exception):
            raise answer
        return answer


class Clock:
    def __init__(self):
        self.now = 0.0  # 0, as a monotonic clock may be just after a start

    def __call__(self) -> float:
        return self.now


@pytest.mark.parametrize("first", [5.0, CreditUnknown("HTTP 500")], ids=["worked", "failed"])
async def test_asked_again_within_a_minute(first):
    source, clock = Source(first, 4.0), Clock()
    check = CreditCheck(source, clock=clock)
    expected = None if isinstance(first, Exception) else first

    assert await check.remaining() == expected
    clock.now = 59.9
    assert await check.remaining() == expected
    assert source.asked == 1
    clock.now = 60.0
    assert await check.remaining() == 4.0
    assert source.asked == 2


async def test_visitors_asking_together_cause_one_request():
    source = Source(5.0)
    source.release.clear()
    check = CreditCheck(source)

    asking = [asyncio.create_task(check.remaining()) for _ in range(5)]
    await asyncio.sleep(0.01)
    source.release.set()

    assert await asyncio.gather(*asking) == [5.0] * 5
    assert source.asked == 1


async def test_a_fresh_check_always_asks_and_replaces_the_kept_answer():
    source = Source(5.0, 0.2)
    check = CreditCheck(source, clock=Clock())

    assert await check.remaining() == 5.0
    assert await check.remaining(fresh=True) == 0.2
    assert await check.remaining() == 0.2
    assert source.asked == 2


async def test_a_visitor_who_leaves_does_not_break_the_check():
    source = Source(5.0)
    source.release.clear()
    check = CreditCheck(source)
    leaving = asyncio.create_task(check.remaining())
    await asyncio.sleep(0.01)
    leaving.cancel()
    source.release.set()

    assert await check.remaining() == 5.0
