import asyncio
import hashlib
import json
import re
from collections import Counter
from dataclasses import replace

import pytest
from pydantic import SecretStr

from verdikt.answers import parse
from verdikt.case import CASE, Seat
from verdikt.config import HearingKind, Settings
from verdikt.llm import (
    SIMULATED_MARKER,
    Answer,
    DemoVoice,
    Fail,
    FailureKind,
    FakeClient,
    Hold,
    LLMError,
    Reply,
    Usage,
    get_client,
)
from verdikt.llm.fake_text import ADVOCATE_PASSAGES, JUDGE_SENTENCES, SPEECH_SENTENCES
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
    for sentence in SPEECH_SENTENCES:
        assert "other side" not in sentence.lower()
        assert "that point" not in sentence.lower()


def test_judge_sentences_take_no_side():
    for sentence in JUDGE_SENTENCES:
        assert "side" not in sentence.lower()


def test_every_pool_sentence_fits_every_section_it_can_be_used_in():
    # A sentence longer than a section's word guide (less one word for the simulated marker)
    # could never be chosen there, and a section with no fitting sentence says only "Simulated.".
    for fmt, pool in (
        (ADVOCATE_FORMAT, SPEECH_SENTENCES),
        (JUDGE_FORMAT, JUDGE_SENTENCES),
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


@pytest.mark.parametrize("key", [None, "sk-or-not-a-real-key"])
def test_offline_hearings_get_the_fake_client_with_or_without_a_key(key):
    settings = Settings(_env_file=None, openrouter_api_key=key)

    assert isinstance(get_client(HearingKind.OFFLINE, settings), FakeClient)


def test_an_empty_key_is_no_key():
    assert not Settings(_env_file=None, openrouter_api_key=None).has_key
    assert not Settings(_env_file=None, openrouter_api_key=SecretStr("")).has_key


# Recorded on the code of PR #102, before the demo voice (side-aware-demo-and-favicon, design D4):
# plain speech and arguments without a voice. These must keep giving exactly these replies: same
# text, same pieces, same usage.
VOICELESS_FINGERPRINT = "3f460ace5ad45e45bab3d0c1ab9cb589a75e02227e19417187641c41e21de302"


async def fingerprint(client, kinds) -> str:
    """One hash of the replies to three models for each (answer format, demo voice) in kinds."""
    messages = [
        {"role": "system", "content": "You are a test."},
        {"role": "user", "content": "Write your argument."},
    ]
    out = []
    for model in ("fake/a", "fake/b", "vendor/c"):
        for kwargs in kinds:
            items = [
                item
                async for item in client.stream(
                    model, messages, max_tokens=300, max_reasoning_tokens=0, **kwargs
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


async def voiceless_fingerprint(client) -> str:
    return await fingerprint(client, [{}, {"output_format": ADVOCATE_FORMAT}])


async def test_speech_and_voiceless_arguments_are_unchanged():
    assert await voiceless_fingerprint(FakeClient()) == VOICELESS_FINGERPRINT


# Recorded with the sentences of side-aware-demo-and-favicon: rulings, and an argument in each of
# the four demo voices.
VOICED_FINGERPRINT = "23f60dadc3eda5217e5b8e40b50f76464c2e8467165cc6b3a423f302fc12e2a2"


async def voiced_fingerprint(client) -> str:
    arguments = [{"output_format": ADVOCATE_FORMAT, "voice": voice} for voice in VOICES]
    return await fingerprint(client, [{"output_format": JUDGE_FORMAT}, *arguments])


async def test_rulings_and_voiced_arguments_are_unchanged():
    assert await voiced_fingerprint(FakeClient()) == VOICED_FINGERPRINT
    paced = FakeClient(pace_s=0.1, sleep=RecordingSleep())
    assert await voiced_fingerprint(paced) == VOICED_FINGERPRINT


# --- The demo voice: each side argues its own case (#103) -------------------------------------

VOICES = [DemoVoice(side=seat.value, place=place) for seat in Seat for place in (0, 1)]
MANY = 200  # different model names, so different draws


def sentences(text):
    """The sentences of a simulated text, which never holds an abbreviation."""
    return re.split(r"(?<=[.!?]) ", text)


def half(voice, section):
    """The passages one voice may use in a section, worked out apart from the code."""
    passages = ADVOCATE_PASSAGES[voice.side][section.key]
    return [p for number, p in enumerate(passages) if number % 2 == voice.place]


def free_texts(answer, fmt):
    """{section: [its texts]} of a read-back answer, without the marker and the verdict."""
    texts = {}
    for section in fmt.sections:
        if not section.choices:
            value = getattr(answer, section.key)
            values = value if section.is_list else [value]
            texts[section] = [text.removeprefix(f"{SIMULATED_MARKER} ") for text in values]
    return texts


def test_every_side_and_section_has_passages():
    assert set(ADVOCATE_PASSAGES) == {seat.value for seat in Seat}
    for passages in ADVOCATE_PASSAGES.values():
        assert list(passages) == [section.key for section in ADVOCATE_FORMAT.sections]


@pytest.mark.parametrize("voice", VOICES, ids=str)
def test_each_half_has_enough_passages_for_every_section(voice):
    for section in ADVOCATE_FORMAT.sections:
        assert len(half(voice, section)) >= section.max_count, section.key


def test_no_advocate_sentence_is_written_twice():
    # So the two halves of a side share none, and neither do the two sides.
    every = [
        sentence
        for passages in ADVOCATE_PASSAGES.values()
        for section in passages.values()
        for passage in section
        for sentence in sentences(passage)
    ]
    assert len(every) == 68  # 34 a side
    assert [s for s, times in Counter(every).items() if times > 1] == []


def test_every_passage_fits_its_section():
    for passages in ADVOCATE_PASSAGES.values():
        for section in ADVOCATE_FORMAT.sections:
            for passage in passages[section.key]:
                assert len(passage.split()) <= section.max_words - 1, passage  # room for the marker
                assert len(sentences(passage)) == (section.max_sentences or 2), passage


def test_the_position_says_each_sides_verdict():
    for passage in ADVOCATE_PASSAGES["defense"]["position"]:
        assert passage.startswith("The killing was justified, because ")
    for passage in ADVOCATE_PASSAGES["prosecution"]["position"]:
        assert passage.startswith("The killing was not justified, because ")


def test_the_sentences_name_nobody_from_the_case():
    people = [*(rep.name for rep in CASE.representatives), *(j.thinker for j in CASE.judges)]
    names = {word for name in people for word in re.findall(r"\w+", name)}
    passages = [
        passage
        for sections in ADVOCATE_PASSAGES.values()
        for section in sections.values()
        for passage in section
    ]
    for text in (*passages, *JUDGE_SENTENCES, *SPEECH_SENTENCES):
        assert not names & set(re.findall(r"\w+", text)), text


@pytest.mark.parametrize("voice", VOICES, ids=str)
async def test_an_argument_uses_only_its_own_passages_and_never_repeats(voice):
    for i in range(MANY):
        text, _ = await collect(
            FakeClient(), f"fake/m-{i}", MESSAGES, output_format=ADVOCATE_FORMAT, voice=voice
        )
        result = parse(ADVOCATE_FORMAT, text)
        assert result.ok and not result.warnings, result
        assert text.startswith(f"Position: {SIMULATED_MARKER} ")
        assert text.count(SIMULATED_MARKER) == 1

        used = []
        for section, texts in free_texts(result.answer, ADVOCATE_FORMAT).items():
            assert set(texts) <= set(half(voice, section)), section.key
            used += [s for passage in texts for s in sentences(passage)]
        assert len(used) == len(set(used)) == 13


async def test_the_side_comes_from_the_voice_never_from_the_messages():
    # The messages argue for the other side; the Position still follows the voice.
    messages = [{"role": "user", "content": "You argue for the prosecution: NOT JUSTIFIED."}]
    defense = DemoVoice(side="defense", place=0)

    text, _ = await collect(
        FakeClient(), "fake/a", messages, output_format=ADVOCATE_FORMAT, voice=defense
    )

    assert "The killing was justified, because " in text


def test_the_judges_pool_covers_the_longest_ruling():
    free = [section for section in JUDGE_FORMAT.sections if not section.choices]

    assert len(set(JUDGE_SENTENCES)) == len(JUDGE_SENTENCES)
    assert len(JUDGE_SENTENCES) >= 2 * sum(section.max_count for section in free)


async def test_a_ruling_never_repeats_a_sentence():
    verdicts = set()
    for i in range(MANY):
        text, _ = await collect(FakeClient(), f"fake/m-{i}", MESSAGES, output_format=JUDGE_FORMAT)
        result = parse(JUDGE_FORMAT, text)
        assert result.ok and not result.warnings, result
        assert text.count(SIMULATED_MARKER) == 1
        verdicts.add(result.answer.verdict)

        texts = free_texts(result.answer, JUDGE_FORMAT).values()
        used = [s for passages in texts for passage in passages for s in sentences(passage)]
        assert set(used) <= set(JUDGE_SENTENCES)
        assert len(used) == len(set(used))

    assert verdicts == {"JUSTIFIED", "NOT JUSTIFIED"}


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
    assert await voiceless_fingerprint(FakeClient(script={})) == VOICELESS_FINGERPRINT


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

    assert await voiceless_fingerprint(client) == VOICELESS_FINGERPRINT
