import asyncio
import hashlib
import json
import re
from dataclasses import replace

import pytest
from pydantic import SecretStr

from verdikt.config import Settings
from verdikt.llm import (
    SIMULATED_MARKER,
    Answer,
    Fail,
    FailureKind,
    FakeClient,
    Hold,
    LLMError,
    Reply,
    Usage,
    get_client,
)
from verdikt.llm.fake import _FAKE_JUDGE_SENTENCES, _FAKE_SPEECH_SENTENCES
from verdikt.outputs import ADVOCATE_FORMAT, JUDGE_FORMAT

MESSAGES = [{"role": "user", "content": "Write your argument."}]


async def collect(client, model, messages, **kwargs):
    """Run one call and return (full text, usage record)."""
    items = [
        item
        async for item in client.stream(
            model, messages, max_tokens=300, max_reasoning_tokens=0, **kwargs
        )
    ]
    *pieces, usage = items
    assert all(isinstance(piece, str) for piece in pieces)
    assert isinstance(usage, Usage)
    return "".join(pieces), usage


async def test_same_input_gives_same_reply():
    first, _ = await collect(FakeClient(), "fake/speaker-a", MESSAGES)
    second, _ = await collect(FakeClient(), "fake/speaker-a", MESSAGES)

    assert first == second


async def test_different_model_gives_different_reply():
    first, _ = await collect(FakeClient(), "fake/speaker-a", MESSAGES)
    second, _ = await collect(FakeClient(), "fake/speaker-b", MESSAGES)

    assert first != second


async def test_speech_is_marked_simulated_and_free():
    text, usage = await collect(FakeClient(), "fake/speaker-a", MESSAGES)

    assert text.startswith(SIMULATED_MARKER)
    assert usage.simulated is True
    assert usage.cost_usd == 0.0
    assert usage.model == "fake/speaker-a"
    assert usage.output_tokens > 0


async def test_fake_usage_says_one_attempt():
    _, usage = await collect(FakeClient(), "fake/model-a", MESSAGES)

    assert usage.client_attempts == 1


async def test_fake_text_never_names_the_model():
    speech, _ = await collect(FakeClient(), "fake/speaker-a", MESSAGES)
    argument, _ = await collect(
        FakeClient(), "fake/speaker-a", MESSAGES, output_format=ADVOCATE_FORMAT
    )
    ruling, _ = await collect(FakeClient(), "fake/judge-a", MESSAGES, output_format=JUDGE_FORMAT)

    for text in (speech, argument, ruling):
        assert "fake/" not in text


async def test_speech_answers_the_last_message():
    messages = [{"role": "user", "content": "Earlier speech said the threat was imminent."}]

    text, _ = await collect(FakeClient(), "fake/speaker-a", messages)

    assert "Earlier speech said the threat was imminent" in text


async def test_quoted_snippet_keeps_the_spaces_between_words():
    # Newlines and runs of spaces in the messages become single spaces, never nothing.
    content = "The arguments so far:\nFirst  speech   ended\n\nhere. Now reply to it please now"
    messages = [{"role": "user", "content": content}]

    text, _ = await collect(FakeClient(), "fake/speaker-a", messages)

    expected = " ".join(content.split()[:12]).rstrip(".")
    assert f'began: "{expected}"' in text


def assert_no_glued_words(text):
    assert text == " ".join(text.split()), "double spaces or line breaks in the text"
    assert not re.search(r"[.!?;][A-Za-z]", text), "a sentence starts right after the last one"


async def test_sentences_are_joined_with_single_spaces():
    for i in range(20):
        speech, _ = await collect(FakeClient(), f"fake/speaker-{i}", MESSAGES)
        ruling, _ = await collect(
            FakeClient(), f"fake/judge-{i}", MESSAGES, output_format=JUDGE_FORMAT
        )

        assert_no_glued_words(speech)
        for line in ruling.splitlines():
            assert_no_glued_words(line)


def test_speech_sentences_do_not_refer_to_an_earlier_speaker():
    # An argument is written alone: there is no earlier speaker to refer to.
    for sentence in _FAKE_SPEECH_SENTENCES:
        assert "other side" not in sentence.lower()
        assert "that point" not in sentence.lower()


def test_judge_sentences_take_no_side():
    for sentence in _FAKE_JUDGE_SENTENCES:
        assert "side" not in sentence.lower()


def test_every_pool_sentence_fits_every_section_it_can_be_used_in():
    # A sentence longer than a section's word guide (less one word for the simulated marker)
    # could never be chosen there, and a section with no fitting sentence says only "Simulated.".
    for fmt, pool in (
        (ADVOCATE_FORMAT, _FAKE_SPEECH_SENTENCES),
        (JUDGE_FORMAT, _FAKE_JUDGE_SENTENCES),
    ):
        smallest = min(s.max_words for s in fmt.sections if not s.choices)
        for sentence in pool:
            assert len(sentence.split()) <= smallest - 1, sentence


def sections_of(text, fmt):
    """Split a formatted answer into {label: body}, checking the labels start lines in order."""
    labels = [section.label for section in fmt.sections]
    pattern = "|".join(re.escape(label) for label in labels)
    found = re.findall(rf"^({pattern}):", text, flags=re.MULTILINE)
    assert found == labels, found
    parts = re.split(rf"^(?:{pattern}):", text, flags=re.MULTILINE)[1:]
    return dict(zip(labels, (part.strip() for part in parts), strict=True))


def numbered_items(body):
    items = re.findall(r"^(\d+)\. (.+)$", body, flags=re.MULTILINE)
    assert [int(n) for n, _ in items] == list(range(1, len(items) + 1))
    return [item for _, item in items]


async def test_fake_advocate_answer_follows_the_advocate_format():
    for i in range(10):
        text, usage = await collect(
            FakeClient(), f"fake/speaker-{i}", MESSAGES, output_format=ADVOCATE_FORMAT
        )
        sections = sections_of(text, ADVOCATE_FORMAT)

        assert len(re.findall(r"[.!?](?:\s|$)", sections["Position"])) == 1, "one sentence"
        assert len(numbered_items(sections["Argument"])) == 3
        assert len(sections["Closing"].split()) <= 120
        for section in ADVOCATE_FORMAT.sections:
            if not section.is_list:
                assert len(sections[section.label].split()) <= section.max_words
        assert SIMULATED_MARKER in text
        assert usage.simulated is True


async def test_fake_judge_answer_follows_the_judge_format():
    verdict = next(s for s in JUDGE_FORMAT.sections if s.key == "verdict")
    for i in range(10):
        text, _ = await collect(
            FakeClient(), f"fake/judge-{i}", MESSAGES, output_format=JUDGE_FORMAT
        )
        sections = sections_of(text, JUDGE_FORMAT)

        assert text.splitlines()[0] in {f"Verdict: {choice}" for choice in verdict.choices}
        assert 2 <= len(numbered_items(sections["Reasons"])) <= 4
        assert SIMULATED_MARKER in text


async def test_fake_judges_do_not_all_agree():
    # A fixed set of judge names, so the result is the same on every run.
    outcomes = set()
    for i in range(10):
        text, _ = await collect(
            FakeClient(), f"fake/judge-{i}", MESSAGES, output_format=JUDGE_FORMAT
        )
        outcomes.add(text.splitlines()[0].removeprefix("Verdict: "))

    assert outcomes == {"JUSTIFIED", "NOT JUSTIFIED"}


def test_no_key_means_demo_mode_and_fake_client():
    settings = Settings(_env_file=None, openrouter_api_key=None)

    assert settings.demo_mode
    assert isinstance(get_client(settings), FakeClient)


def test_empty_key_means_demo_mode():
    settings = Settings(_env_file=None, openrouter_api_key=SecretStr(""))

    assert settings.demo_mode


# Recorded from the fake client before scripts were added (model-failures, task 1.1). An unscripted
# fake client must keep giving exactly these replies: same text, same pieces, same usage.
UNSCRIPTED_FINGERPRINT = "6532b85371fe45bd1545323e69e79fe4bf6f4e827a34e3bf6351a2662bf8f6ea"


async def unscripted_fingerprint(client) -> str:
    messages = [
        {"role": "system", "content": "You are a test."},
        {"role": "user", "content": "Write your argument."},
    ]
    out = []
    for model in ("fake/a", "fake/b", "vendor/c"):
        for fmt in (None, ADVOCATE_FORMAT, JUDGE_FORMAT):
            items = [
                item
                async for item in client.stream(
                    model, messages, max_tokens=300, max_reasoning_tokens=0, output_format=fmt
                )
            ]
            *pieces, usage = items
            out.append(
                [
                    "".join(pieces),
                    pieces,
                    usage.model,
                    usage.input_tokens,
                    usage.output_tokens,
                    usage.cost_usd,
                    usage.simulated,
                ]
            )
    return hashlib.sha256(json.dumps(out).encode()).hexdigest()


async def test_unscripted_fake_client_is_unchanged():
    assert await unscripted_fingerprint(FakeClient()) == UNSCRIPTED_FINGERPRINT


# --- Scripted fake client (B48) -------------------------------------------------------------

SPENT = Usage(
    model="fake/a", input_tokens=10, output_tokens=4, cost_usd=0.01, latency_s=0.1, simulated=True
)


async def test_steps_are_used_in_order_then_the_normal_answer():
    client = FakeClient(script={"fake/a": [Reply("Exact text."), Fail(FailureKind.TRANSIENT)]})

    text, usage = await collect(client, "fake/a", MESSAGES, output_format=ADVOCATE_FORMAT)
    assert text == "Exact text."
    assert usage.simulated is True
    assert usage.cost_usd == 0.0

    with pytest.raises(LLMError) as failure:
        await collect(client, "fake/a", MESSAGES, output_format=ADVOCATE_FORMAT)
    assert failure.value.kind is FailureKind.TRANSIENT

    third = await collect(client, "fake/a", MESSAGES, output_format=ADVOCATE_FORMAT)
    normal = await collect(FakeClient(), "fake/a", MESSAGES, output_format=ADVOCATE_FORMAT)
    assert third[0] == normal[0]


async def test_answer_step_is_the_normal_answer():
    client = FakeClient(script={"fake/a": [Answer()]})

    scripted = await collect(client, "fake/a", MESSAGES, output_format=JUDGE_FORMAT)
    normal = await collect(FakeClient(), "fake/a", MESSAGES, output_format=JUDGE_FORMAT)

    assert scripted[0] == normal[0]


async def test_a_failure_after_some_text():
    client = FakeClient(
        script={
            "fake/a": [
                Fail(FailureKind.PROVIDER, status=404, usage=SPENT, after_text="Half an ans")
            ]
        }
    )
    pieces = []

    with pytest.raises(LLMError) as failure:
        async for item in client.stream("fake/a", MESSAGES, max_tokens=300, max_reasoning_tokens=0):
            pieces.append(item)

    assert "".join(pieces) == "Half an ans"
    assert failure.value.kind is FailureKind.PROVIDER
    assert failure.value.status == 404
    assert failure.value.usage == SPENT


async def first_item(client, model):
    stream = client.stream(model, MESSAGES, max_tokens=300, max_reasoning_tokens=0)
    try:
        return await anext(stream)
    finally:
        await stream.aclose()


async def test_a_hold_waits_for_its_event():
    event = asyncio.Event()
    client = FakeClient(script={"fake/a": [Hold(event)]})

    waiting = asyncio.create_task(first_item(client, "fake/a"))
    await asyncio.sleep(0.02)
    assert not waiting.done()

    event.set()
    assert isinstance(await waiting, str)


async def test_a_hold_can_then_fail():
    event = asyncio.Event()
    event.set()
    client = FakeClient(script={"fake/a": [Hold(event, then=Fail(FailureKind.CREDIT, 402))]})

    with pytest.raises(LLMError) as failure:
        await collect(client, "fake/a", MESSAGES)

    assert failure.value.kind is FailureKind.CREDIT
    assert failure.value.status == 402


async def test_scripts_are_kept_apart_per_model():
    client = FakeClient(script={"fake/a": [Reply("For A.")], "fake/b": [Reply("For B.")]})

    b, _ = await collect(client, "fake/b", MESSAGES)
    a, _ = await collect(client, "fake/a", MESSAGES)
    c, _ = await collect(client, "fake/c", MESSAGES)

    assert (a, b) == ("For A.", "For B.")
    assert c == (await collect(FakeClient(), "fake/c", MESSAGES))[0]


async def test_the_callers_script_is_not_changed():
    steps = [Reply("Once.")]
    client = FakeClient(script={"fake/a": steps})

    await collect(client, "fake/a", MESSAGES)

    assert steps == [Reply("Once.")]


async def test_a_scripted_client_records_every_call_in_order():
    client = FakeClient(script={"fake/a": [Reply("Scripted.")]})
    first = [{"role": "user", "content": "First."}]
    second = [{"role": "user", "content": "Second."}]

    await collect(client, "fake/a", first)
    await collect(client, "fake/b", second)
    first[0]["content"] = "Changed after the call."

    assert client.calls == [
        ("fake/a", [{"role": "user", "content": "First."}]),
        ("fake/b", [{"role": "user", "content": "Second."}]),
    ]


async def test_an_empty_script_still_records_calls():
    client = FakeClient(script={})

    await collect(client, "fake/a", MESSAGES)

    assert [model for model, _ in client.calls] == ["fake/a"]


async def test_an_unscripted_client_records_nothing():
    client = FakeClient()

    await collect(client, "fake/a", MESSAGES)

    assert client.calls == []


async def test_a_scripted_client_without_steps_is_unchanged():
    assert await unscripted_fingerprint(FakeClient(script={})) == UNSCRIPTED_FINGERPRINT


# --- The pace (demo-pace) ---------------------------------------------------------------------


class RecordingSleep:
    """A sleep that returns at once and records what it was asked to wait: no timing."""

    def __init__(self):
        self.calls: list[float] = []

    async def __call__(self, seconds: float) -> None:
        self.calls.append(seconds)


async def pieces_of(client, model="fake/a", **kwargs):
    """Every item one call hands out: the text pieces, then the usage."""
    return [
        item
        async for item in client.stream(
            model, MESSAGES, max_tokens=300, max_reasoning_tokens=0, **kwargs
        )
    ]


async def test_pauses_between_pieces():
    sleep = RecordingSleep()
    client = FakeClient(pace_s=0.1, sleep=sleep)

    *pieces, usage = await pieces_of(client, output_format=ADVOCATE_FORMAT)

    assert len(pieces) > 2
    assert sleep.calls == [0.1] * (len(pieces) - 1)
    assert isinstance(usage, Usage)


async def test_no_pause_at_pace_0():
    sleep = RecordingSleep()

    await pieces_of(FakeClient(sleep=sleep), output_format=JUDGE_FORMAT)

    assert sleep.calls == []


async def test_scripted_text_is_paced_too():
    sleep = RecordingSleep()
    reply = "x" * 40  # three pieces of at most 16 characters
    client = FakeClient(
        script={"fake/a": [Reply(reply), Fail(FailureKind.PROVIDER, after_text="y" * 33)]},
        pace_s=0.1,
        sleep=sleep,
    )

    *pieces, _ = await pieces_of(client)
    assert "".join(pieces) == reply
    assert sleep.calls == [0.1, 0.1]

    sleep.calls.clear()
    with pytest.raises(LLMError) as raised:
        await pieces_of(client)
    assert raised.value.kind is FailureKind.PROVIDER
    assert sleep.calls == [0.1, 0.1]


@pytest.mark.parametrize("pace", [-1, float("inf"), float("nan")])
def test_a_bad_pace_is_refused(pace):
    with pytest.raises(ValueError, match="pace_s"):
        FakeClient(pace_s=pace)


async def test_same_reply_at_any_pace():
    *plain, plain_usage = await pieces_of(FakeClient(), output_format=ADVOCATE_FORMAT)
    *paced, paced_usage = await pieces_of(
        FakeClient(pace_s=0.1, sleep=RecordingSleep()), output_format=ADVOCATE_FORMAT
    )

    assert paced == plain
    assert replace(paced_usage, latency_s=0) == replace(plain_usage, latency_s=0)


async def test_a_paced_unscripted_client_keeps_its_fingerprint():
    client = FakeClient(pace_s=0.1, sleep=RecordingSleep())

    assert await unscripted_fingerprint(client) == UNSCRIPTED_FINGERPRINT
