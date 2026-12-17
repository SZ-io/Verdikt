"""The real client against a fake network (httpx.MockTransport). Nothing leaves the machine."""

import asyncio
import json
import logging
import time

import httpx
import pytest
from pydantic import SecretStr

from verdikt.config import HearingKind, Settings
from verdikt.llm import DemoVoice, FailureKind, LLMError, OpenRouterClient, Usage, get_client
from verdikt.outputs import ADVOCATE_FORMAT, JUDGE_FORMAT

KEY = "sk-or-test-SECRET-1234567890"
MESSAGES = [{"role": "user", "content": "Write your argument."}]


USAGE = {"prompt_tokens": 12, "completion_tokens": 3, "cost": 0.00042}


def sse(*events: dict, done: bool = True) -> bytes:
    """Build a streamed reply the way OpenRouter sends it, including a keep-alive comment."""
    lines = [": OPENROUTER PROCESSING"]
    lines += [f"data: {json.dumps(event)}" for event in events]
    if done:
        lines.append("data: [DONE]")
    return ("\n\n".join(lines) + "\n\n").encode()


def ok_reply() -> httpx.Response:
    return httpx.Response(
        200,
        content=sse(
            {"choices": [{"delta": {"content": "Hello "}}]},
            {"choices": [{"delta": {"content": "court."}}]},
            {"choices": [{"delta": {}, "finish_reason": "stop"}], "usage": USAGE},
        ),
    )


class Sleeps:
    """Records the waits between retries instead of actually waiting."""

    def __init__(self):
        self.calls: list[float] = []

    async def __call__(self, seconds: float) -> None:
        self.calls.append(seconds)


def make_client(handler, sleeps=None) -> OpenRouterClient:
    return OpenRouterClient(KEY, transport=httpx.MockTransport(handler), sleep=sleeps or Sleeps())


async def collect(client, **kwargs):
    items = [
        item
        async for item in client.stream(
            "vendor/some-model", MESSAGES, max_tokens=300, max_reasoning_tokens=100, **kwargs
        )
    ]
    *pieces, usage = items
    assert isinstance(usage, Usage)
    return "".join(pieces), usage


async def test_streams_text_then_usage():
    requests = []

    def handler(request):
        requests.append(request)
        return ok_reply()

    text, usage = await collect(make_client(handler))

    assert text == "Hello court."
    assert usage.input_tokens == 12
    assert usage.output_tokens == 3
    assert usage.cost_usd == 0.00042
    assert usage.simulated is False
    assert usage.model == "vendor/some-model"

    body = json.loads(requests[0].content)
    assert body["model"] == "vendor/some-model"
    assert body["messages"] == MESSAGES
    assert body["max_tokens"] == 300
    assert body["reasoning"] == {"max_tokens": 100}
    assert body["stream"] is True
    assert body["usage"] == {"include": True}  # without it, tokens and cost are never reported
    assert "response_format" not in body
    assert requests[0].headers["authorization"] == f"Bearer {KEY}"


async def test_an_answer_format_is_not_sent_to_the_provider():
    requests = []

    def handler(request):
        requests.append(request)
        return ok_reply()

    await collect(make_client(handler), output_format=JUDGE_FORMAT)

    assert "response_format" not in json.loads(requests[0].content)


async def test_a_demo_voice_is_not_sent_to_the_provider():
    requests = []

    def handler(request):
        requests.append(request)
        return ok_reply()

    client = make_client(handler)
    await collect(client, output_format=ADVOCATE_FORMAT)
    voice = DemoVoice(side="defense", place=1)
    await collect(client, output_format=ADVOCATE_FORMAT, voice=voice)

    without, with_voice = requests
    assert with_voice.content == without.content
    assert with_voice.url == without.url


@pytest.mark.parametrize("status", [429, 500, 502, 503])
async def test_retries_rate_limits_and_server_errors(status):
    responses = [httpx.Response(status), ok_reply()]
    sleeps = Sleeps()

    text, _ = await collect(make_client(lambda request: responses.pop(0), sleeps))

    assert text == "Hello court."
    assert len(sleeps.calls) == 1


async def test_honors_retry_after_header():
    responses = [httpx.Response(429, headers={"Retry-After": "7"}), ok_reply()]
    sleeps = Sleeps()

    await collect(make_client(lambda request: responses.pop(0), sleeps))

    # 7 seconds from the server, plus at most half a second of jitter.
    assert 7 <= sleeps.calls[0] <= 7.5


async def test_backoff_grows_between_attempts():
    sleeps = Sleeps()

    with pytest.raises(LLMError, match="failed after 3 attempts"):
        await collect(make_client(lambda request: httpx.Response(503), sleeps))

    # 1s then 2s, each plus at most half a second of jitter.
    assert len(sleeps.calls) == 2
    assert 1 <= sleeps.calls[0] <= 1.5
    assert 2 <= sleeps.calls[1] <= 2.5


async def test_retries_after_a_timeout():
    calls = []

    def handler(request):
        calls.append(request)
        if len(calls) == 1:
            raise httpx.ReadTimeout("timed out", request=request)
        return ok_reply()

    text, _ = await collect(make_client(handler))

    assert text == "Hello court."
    assert len(calls) == 2


async def test_gives_up_when_every_attempt_times_out():
    def handler(request):
        raise httpx.ReadTimeout("timed out", request=request)

    with pytest.raises(LLMError, match="ReadTimeout"):
        await collect(make_client(handler))


async def test_client_errors_are_not_retried():
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(400, json={"error": {"message": "bad model name"}})

    with pytest.raises(LLMError, match="HTTP 400"):
        await collect(make_client(handler))

    assert len(calls) == 1


async def test_error_inside_the_stream_is_reported():
    def handler(request):
        return httpx.Response(200, content=sse({"error": {"message": "model overloaded"}}))

    with pytest.raises(LLMError, match="model overloaded"):
        await collect(make_client(handler))


async def test_an_error_given_as_plain_text_is_reported():
    def handler(request):
        return httpx.Response(200, content=sse({"error": "overloaded"}))

    with pytest.raises(LLMError, match="provider error: overloaded"):
        await collect(make_client(handler))


@pytest.mark.parametrize(
    ("payload", "kind"),
    [
        ("not json {", "not JSON"),
        ('["a", "list"]', "unexpected shape"),
        ('"just text"', "unexpected shape"),
        ("42", "unexpected shape"),
        ('{"error": 503}', "unexpected shape"),
        ('{"choices": {"delta": {"content": "Hi"}}}', "unexpected shape"),
        ('{"choices": ["Hi"]}', "unexpected shape"),
        ('{"choices": [{"delta": "Hi"}]}', "unexpected shape"),
        ('{"choices": [{"delta": {"content": 5}}]}', "unexpected shape"),
        ('{"usage": "free"}', "unexpected shape"),
    ],
)
async def test_an_unreadable_reply_becomes_an_llm_error(payload, kind):
    def handler(request):
        return httpx.Response(200, content=f"data: {payload}\n\ndata: [DONE]\n\n".encode())

    with pytest.raises(LLMError, match=rf"unreadable reply \({kind}\)"):
        await collect(make_client(handler))


async def test_keep_alive_comments_and_blank_lines_are_ignored():
    def handler(request):
        body = "\n".join(
            [
                ": OPENROUTER PROCESSING",
                "",
                ": OPENROUTER PROCESSING",
                'data: {"choices": [{"delta": {"content": "Hello "}}]}',
                "",
                "",
                ": OPENROUTER PROCESSING",
                'data: {"choices": [{"delta": {"content": "court."}}],'
                ' "usage": {"prompt_tokens": 12, "completion_tokens": 3, "cost": 0.00042}}',
                "",
                "data: [DONE]",
                "",
            ]
        )
        return httpx.Response(200, content=body.encode())

    text, usage = await collect(make_client(handler))

    assert text == "Hello court."
    assert usage.cost_usd == 0.00042


@pytest.mark.parametrize("usage", [None, {"cost": 0.00042}], ids=["no usage", "no token counts"])
async def test_a_reply_without_token_counts_is_a_failure(usage):
    final = {"choices": [{"delta": {"content": "court."}}]}
    if usage is not None:
        final["usage"] = usage

    def handler(request):
        return httpx.Response(200, content=sse(final))

    with pytest.raises(LLMError, match="did not report its token counts") as failure:
        await collect(make_client(handler))

    assert failure.value.usage is None


@pytest.mark.parametrize(
    ("events", "done", "reason"),
    [
        ([{"choices": [{"delta": {"content": "Hello"}}], "usage": USAGE}], False, "without"),
        (
            [{"choices": [{"delta": {"content": "Hello"}, "finish_reason": "length"}]}],
            True,
            "cut off at max_tokens",
        ),
        ([{"choices": [{"delta": {}, "finish_reason": "stop"}]}], True, "was empty"),
        ([{"choices": [{"delta": {"content": " \n "}}]}], True, "was empty"),
    ],
    ids=["no [DONE]", "cut off", "empty", "only whitespace"],
)
async def test_an_incomplete_reply_is_a_failure(events, done, reason):
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(200, content=sse(*events, {"usage": USAGE}, done=done))

    with pytest.raises(LLMError, match=reason):
        await collect(make_client(handler))

    assert len(calls) == 1  # not retried in the client: the hearing decides what to do


async def test_a_failed_reply_carries_the_cost_already_spent():
    def handler(request):
        cut_off = {"choices": [{"delta": {"content": "Hel"}, "finish_reason": "length"}]}
        return httpx.Response(200, content=sse(cut_off, {"usage": USAGE}))

    with pytest.raises(LLMError, match="cut off") as failure:
        await collect(make_client(handler))

    assert failure.value.usage is not None
    assert failure.value.usage.cost_usd == 0.00042
    assert failure.value.usage.output_tokens == 3


async def test_no_retry_once_text_has_been_sent():
    calls = []

    async def broken_stream():
        yield sse({"choices": [{"delta": {"content": "Hello "}}]}).split(b"data: [DONE]")[0]
        raise httpx.ReadError("connection lost")

    def handler(request):
        calls.append(request)
        return httpx.Response(200, content=broken_stream())

    with pytest.raises(LLMError, match="broke off midway"):
        await collect(make_client(handler))

    assert len(calls) == 1


async def test_key_never_appears_in_logs_or_errors(caplog):
    caplog.set_level(logging.DEBUG)

    def handler(request):
        # A badly behaved server that echoes the key back in its error text.
        return httpx.Response(401, json={"error": {"message": f"invalid key {KEY}"}})

    client = make_client(handler)
    with pytest.raises(LLMError) as error:
        await collect(client)

    assert KEY not in str(error.value)
    assert KEY not in repr(client)

    # Also exercise the retry path, which writes warnings to the log.
    with pytest.raises(LLMError) as error:
        await collect(make_client(lambda request: httpx.Response(503)))

    assert KEY not in str(error.value)
    assert caplog.text  # the retries were logged
    assert KEY not in caplog.text


def test_key_is_hidden_when_settings_are_printed():
    settings = Settings(_env_file=None, openrouter_api_key=SecretStr(KEY))

    assert settings.has_key
    assert KEY not in repr(settings)
    assert KEY not in str(settings)
    assert isinstance(get_client(HearingKind.REAL, settings), OpenRouterClient)


# --- Failure kinds (model-failures) ---------------------------------------------------------


def test_only_auth_and_credit_stop_a_hearing():
    stops = {kind for kind in FailureKind if kind.stops_hearing}

    assert stops == {FailureKind.AUTH, FailureKind.CREDIT}
    assert {kind for kind in FailureKind if not kind.stops_hearing} == {
        FailureKind.BAD_REQUEST,
        FailureKind.INCOMPLETE,
        FailureKind.TRANSIENT,
        FailureKind.PROVIDER,
    }


async def test_a_refused_key_has_kind_auth_and_status_401():
    def handler(request):
        return httpx.Response(401, json={"error": {"message": f"invalid key {KEY}"}})

    with pytest.raises(LLMError) as failure:
        await collect(make_client(handler))

    assert failure.value.kind is FailureKind.AUTH
    assert failure.value.status == 401
    assert "vendor/some-model" in str(failure.value)
    assert KEY not in str(failure.value)


async def test_no_status_when_the_response_was_200():
    def handler(request):
        cut_off = {"choices": [{"delta": {"content": "Hel"}, "finish_reason": "length"}]}
        return httpx.Response(200, content=sse(cut_off, {"usage": USAGE}))

    with pytest.raises(LLMError) as failure:
        await collect(make_client(handler))

    assert failure.value.kind is FailureKind.INCOMPLETE
    assert failure.value.status is None


@pytest.mark.parametrize(
    ("status", "kind"),
    [
        (401, FailureKind.AUTH),
        (402, FailureKind.CREDIT),
        (400, FailureKind.BAD_REQUEST),
        (413, FailureKind.BAD_REQUEST),
        (422, FailureKind.BAD_REQUEST),
        (403, FailureKind.PROVIDER),
        (404, FailureKind.PROVIDER),
        (418, FailureKind.PROVIDER),
    ],
)
async def test_statuses_that_are_not_retried_and_their_kinds(status, kind):
    calls = []
    sleeps = Sleeps()

    def handler(request):
        calls.append(request)
        return httpx.Response(status, json={"error": {"message": "no"}})

    with pytest.raises(LLMError) as failure:
        await collect(make_client(handler, sleeps))

    assert failure.value.kind is kind
    assert failure.value.status == status
    assert len(calls) == 1
    assert sleeps.calls == []


@pytest.mark.parametrize("status", [408, 429, 503])
async def test_transient_statuses_are_retried_then_reported(status):
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(status)

    with pytest.raises(LLMError, match="failed after 3 attempts") as failure:
        await collect(make_client(handler))

    assert len(calls) == 3
    assert failure.value.kind is FailureKind.TRANSIENT
    assert failure.value.status == status


async def test_a_408_is_retried_and_can_succeed():
    responses = [httpx.Response(408), ok_reply()]

    text, _ = await collect(make_client(lambda request: responses.pop(0)))

    assert text == "Hello court."


def ending(finish_reason):
    return httpx.Response(
        200,
        content=sse(
            {"choices": [{"delta": {"content": "Hello court."}}]},
            {"choices": [{"delta": {}, "finish_reason": finish_reason}], "usage": USAGE},
        ),
    )


async def test_a_content_filter_ending_is_incomplete():
    with pytest.raises(LLMError, match="content filter") as failure:
        await collect(make_client(lambda request: ending("content_filter")))

    assert failure.value.kind is FailureKind.INCOMPLETE


async def test_an_error_finish_reason_is_a_provider_failure():
    with pytest.raises(LLMError, match="ended the reply with an error") as failure:
        await collect(make_client(lambda request: ending("error")))

    assert failure.value.kind is FailureKind.PROVIDER


@pytest.mark.parametrize(
    ("events", "done"),
    [
        ([{"choices": [{"delta": {"content": "Hello"}}], "usage": USAGE}], False),
        ([{"choices": [{"delta": {"content": "Hi"}, "finish_reason": "length"}]}], True),
        ([{"choices": [{"delta": {}, "finish_reason": "stop"}]}], True),
    ],
    ids=["no [DONE]", "cut off", "empty"],
)
async def test_other_bad_endings_are_incomplete(events, done):
    def handler(request):
        return httpx.Response(200, content=sse(*events, {"usage": USAGE}, done=done))

    with pytest.raises(LLMError) as failure:
        await collect(make_client(handler))

    assert failure.value.kind is FailureKind.INCOMPLETE


async def test_no_usage_is_incomplete():
    def handler(request):
        return httpx.Response(200, content=sse({"choices": [{"delta": {"content": "Hi"}}]}))

    with pytest.raises(LLMError) as failure:
        await collect(make_client(handler))

    assert failure.value.kind is FailureKind.INCOMPLETE


@pytest.mark.parametrize(
    "payload",
    ['{"error": {"message": "model overloaded"}}', "not json {"],
    ids=["error chunk", "unreadable piece"],
)
async def test_an_error_chunk_or_unreadable_piece_is_a_provider_failure(payload):
    def handler(request):
        return httpx.Response(200, content=f"data: {payload}\n\ndata: [DONE]\n\n".encode())

    with pytest.raises(LLMError) as failure:
        await collect(make_client(handler))

    assert failure.value.kind is FailureKind.PROVIDER
    assert failure.value.status is None


# --- Usage kept on failure (B22), network and decoding errors (B24) -------------------------


async def test_usage_reported_before_an_error_chunk_is_kept():
    def handler(request):
        return httpx.Response(
            200,
            content=sse(
                {"choices": [{"delta": {"content": "Hello "}}], "usage": USAGE},
                {"error": {"message": "model overloaded"}},
            ),
        )

    with pytest.raises(LLMError, match="model overloaded") as failure:
        await collect(make_client(handler))

    assert failure.value.kind is FailureKind.PROVIDER
    assert failure.value.usage is not None
    assert failure.value.usage.cost_usd == 0.00042
    assert failure.value.usage.output_tokens == 3


async def test_usage_reported_before_the_connection_drops_is_kept():
    async def broken_stream():
        first = {"choices": [{"delta": {"content": "Hello "}}], "usage": USAGE}
        yield sse(first).split(b"data: [DONE]")[0]
        raise httpx.ReadError("connection lost")

    with pytest.raises(LLMError, match="broke off midway") as failure:
        await collect(make_client(lambda request: httpx.Response(200, content=broken_stream())))

    assert failure.value.kind is FailureKind.TRANSIENT
    assert failure.value.usage is not None
    assert failure.value.usage.cost_usd == 0.00042


async def test_usage_reported_before_an_unreadable_piece_is_kept():
    def handler(request):
        first = sse({"choices": [{"delta": {"content": "Hi"}}], "usage": USAGE}, done=False)
        return httpx.Response(200, content=first + b"data: not json {\n\n")

    with pytest.raises(LLMError, match="unreadable reply") as failure:
        await collect(make_client(handler))

    assert failure.value.kind is FailureKind.PROVIDER
    assert failure.value.usage is not None


async def test_no_usage_reported_means_no_usage_on_the_error():
    def handler(request):
        return httpx.Response(200, content=sse({"error": {"message": "model overloaded"}}))

    with pytest.raises(LLMError) as failure:
        await collect(make_client(handler))

    assert failure.value.usage is None


async def test_a_corrupt_compressed_reply_is_a_provider_failure():
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(200, headers={"content-encoding": "gzip"}, content=b"not gzip")

    with pytest.raises(LLMError, match="could not be decoded") as failure:
        await collect(make_client(handler))

    assert failure.value.kind is FailureKind.PROVIDER
    assert not isinstance(failure.value, httpx.DecodingError)
    assert len(calls) == 1


async def test_a_drop_after_text_is_transient_and_not_retried():
    calls = []

    async def broken_stream():
        yield sse({"choices": [{"delta": {"content": "Hello "}}]}).split(b"data: [DONE]")[0]
        raise httpx.ReadError("connection lost")

    def handler(request):
        calls.append(request)
        return httpx.Response(200, content=broken_stream())

    with pytest.raises(LLMError, match="broke off midway") as failure:
        await collect(make_client(handler))

    assert failure.value.kind is FailureKind.TRANSIENT
    assert failure.value.usage is None
    assert len(calls) == 1


# --- B23: a cost that can't be used is unknown, and the answer is kept --------------------------


def reply_with_usage(usage: str, finish_reason: str = "stop") -> httpx.Response:
    """A whole reply whose usage is this JSON text, exactly as it would arrive."""
    first = '{"choices": [{"delta": {"content": "Hello court."}}]}'
    last = (
        f'{{"choices": [{{"delta": {{}}, "finish_reason": "{finish_reason}"}}], "usage": {usage}}}'
    )
    return httpx.Response(200, content=f"data: {first}\n\ndata: {last}\n\ndata: [DONE]\n\n")


@pytest.mark.parametrize(("cost", "expected"), [("0", 0), ("1", 1), ("0.0123", 0.0123)])
async def test_a_good_cost_is_kept(cost, expected):
    usage = f'{{"prompt_tokens": 12, "completion_tokens": 3, "cost": {cost}}}'

    _, reported = await collect(make_client(lambda request: reply_with_usage(usage)))

    assert reported.cost_usd == expected


BAD_COSTS = [
    '"0.01"',
    "true",
    "false",
    "-0.01",
    "NaN",
    "Infinity",
    "-Infinity",
    "1e999",
    "null",
    "[]",
]


@pytest.mark.parametrize(
    "cost_field", [*(f', "cost": {cost}' for cost in BAD_COSTS), ""], ids=[*BAD_COSTS, "no cost"]
)
async def test_a_bad_cost_is_unknown_and_the_answer_is_kept(cost_field):
    calls = []

    def handler(request):
        calls.append(request)
        return reply_with_usage(f'{{"prompt_tokens": 12, "completion_tokens": 3{cost_field}}}')

    text, usage = await collect(make_client(handler))

    assert text == "Hello court."
    assert usage.cost_usd is None
    assert (usage.input_tokens, usage.output_tokens) == (12, 3)
    assert len(calls) == 1


async def test_a_bad_cost_on_a_failed_call_keeps_the_token_counts():
    usage = '{"prompt_tokens": 12, "completion_tokens": 3, "cost": -0.01}'

    with pytest.raises(LLMError, match="cut off at max_tokens") as failure:
        await collect(make_client(lambda request: reply_with_usage(usage, "length")))

    assert failure.value.kind is FailureKind.INCOMPLETE
    assert failure.value.usage.cost_usd is None
    assert failure.value.usage.output_tokens == 3


# --- One deadline per call (B25) -------------------------------------------------------------
# Timing asserts use safe margins only, so a slow CI runner cannot fail them.

KEEP_ALIVE = b": OPENROUTER PROCESSING\n\n"


async def keep_alives_forever():
    while True:
        yield KEEP_ALIVE
        await asyncio.sleep(0.01)


def timed_client(handler, sleeps=None, **kwargs) -> OpenRouterClient:
    return OpenRouterClient(
        KEY,
        transport=httpx.MockTransport(handler),
        sleep=sleeps or Sleeps(),
        timeout=httpx.Timeout(30.0),  # the wait-for-data limit, far longer than the deadline
        call_timeout_s=0.1,
        **kwargs,
    )


async def test_keep_alives_cannot_hold_a_call_open():
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(200, content=keep_alives_forever())

    began = time.monotonic()
    with pytest.raises(LLMError, match="no complete reply within 0.1 s") as failure:
        await collect(timed_client(handler))

    assert time.monotonic() - began < 1.0
    assert failure.value.kind is FailureKind.TRANSIENT
    assert failure.value.status is None
    assert len(calls) == 1


async def test_a_retry_does_not_get_a_fresh_deadline():
    calls = []

    async def keep_alives_then_drop():
        end = time.monotonic() + 0.5
        while time.monotonic() < end:
            yield KEEP_ALIVE
            await asyncio.sleep(0.01)
        raise httpx.ReadError("connection lost")

    def handler(request):
        calls.append(request)
        body = keep_alives_then_drop() if len(calls) == 1 else keep_alives_forever()
        return httpx.Response(200, content=body)

    # Wide margins (B68): a 1 s deadline and a first drop at about 0.5 s, so a stall on a slow
    # runner can neither end the first attempt early nor push the end past 1.25 s. No backoff,
    # so the pause fits before the deadline and a second attempt really starts.
    client = OpenRouterClient(
        KEY,
        transport=httpx.MockTransport(handler),
        sleep=Sleeps(),
        timeout=httpx.Timeout(30.0),
        call_timeout_s=1.0,
        base_delay_s=0,
    )
    began = time.monotonic()
    with pytest.raises(LLMError, match="no complete reply") as failure:
        await collect(client)
    elapsed = time.monotonic() - began

    assert len(calls) == 2
    assert failure.value.kind is FailureKind.TRANSIENT
    assert elapsed >= 1.0  # a call never ends before its deadline
    assert elapsed < 1.25  # a fresh deadline for the retry would end at about 1.5 s


async def test_no_pause_runs_past_the_deadline():
    calls = []
    sleeps = Sleeps()

    def handler(request):
        calls.append(request)
        return httpx.Response(429, headers={"Retry-After": "7"})

    with pytest.raises(LLMError, match="no complete reply within 0.1 s") as failure:
        await collect(timed_client(handler, sleeps))

    assert failure.value.kind is FailureKind.TRANSIENT
    assert failure.value.status == 429  # the last failure's status is kept (B69)
    assert sleeps.calls == []
    assert len(calls) == 1


async def test_a_deadline_during_the_pause_is_an_llm_error():
    # B67: the pause fits before the deadline when it starts, but a busy event loop makes the
    # pause's timer and the deadline due in the same pass, so the deadline cancels the pause.
    def handler(request):
        return httpx.Response(429, headers={"Retry-After": "0.05"})

    async def block_the_loop():
        await asyncio.sleep(0.01)  # let the call reach its pause first
        time.sleep(0.2)  # blocking on purpose, to stall the event loop

    client = OpenRouterClient(
        KEY,
        transport=httpx.MockTransport(handler),
        base_delay_s=0,
        call_timeout_s=0.1,  # the real asyncio.sleep, so the pause really waits
    )
    blocker = asyncio.create_task(block_the_loop())
    try:
        with pytest.raises(LLMError) as failure:
            await collect(client)
    finally:
        await blocker

    assert failure.value.kind is FailureKind.TRANSIENT
    assert failure.value.status == 429


# --- B12: latency of the attempt that answered, and the number of attempts ---------------------


class FakeClock:
    """A clock the test controls: only the fake sleep below moves it forward."""

    def __init__(self):
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


class ClockSleeps(Sleeps):
    """Records each wait and moves the fake clock forward by it, with no real waiting."""

    def __init__(self, clock: FakeClock):
        super().__init__()
        self.clock = clock

    async def __call__(self, seconds: float) -> None:
        await super().__call__(seconds)
        self.clock.now += seconds


def clocked_client(handler, clock: FakeClock) -> OpenRouterClient:
    return OpenRouterClient(
        KEY, transport=httpx.MockTransport(handler), sleep=ClockSleeps(clock), clock=clock
    )


async def test_usage_of_a_first_attempt_says_one_attempt():
    _, usage = await collect(clocked_client(lambda request: ok_reply(), FakeClock()))

    assert usage.client_attempts == 1
    assert usage.latency_s == 0.0  # the fake clock did not move


async def test_usage_latency_leaves_out_the_retry_wait():
    clock = FakeClock()
    responses = [httpx.Response(503, headers={"Retry-After": "5"}), ok_reply()]
    client = clocked_client(lambda request: responses.pop(0), clock)

    _, usage = await collect(client)

    assert client._sleep.calls[0] >= 5  # the client did wait 5 s (plus jitter) on the fake clock
    assert clock.now >= 1005.0
    assert usage.client_attempts == 2
    assert usage.latency_s < 5  # only the second attempt's time: 0 on the fake clock


async def test_usage_on_a_failure_after_a_retry_counts_from_that_attempt():
    clock = FakeClock()

    async def broken_stream():
        first = {"choices": [{"delta": {"content": "Hello "}}], "usage": USAGE}
        yield sse(first).split(b"data: [DONE]")[0]
        raise httpx.ReadError("connection lost")

    responses = [
        httpx.Response(503, headers={"Retry-After": "5"}),
        httpx.Response(200, content=broken_stream()),
    ]

    with pytest.raises(LLMError, match="broke off midway") as failure:
        await collect(clocked_client(lambda request: responses.pop(0), clock))

    assert failure.value.usage is not None
    assert failure.value.usage.client_attempts == 2
    assert failure.value.usage.latency_s < 5
