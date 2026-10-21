import json
import re

from pydantic import SecretStr

from verdikt.config import Settings
from verdikt.llm import (
    _FAKE_JUDGE_SENTENCES,
    _FAKE_SPEECH_SENTENCES,
    SIMULATED_MARKER,
    FakeClient,
    Usage,
    get_client,
)

MESSAGES = [{"role": "user", "content": "Give your opening statement."}]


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


async def test_fake_text_never_names_the_model():
    speech, _ = await collect(FakeClient(), "fake/speaker-a", MESSAGES)
    opinion, _ = await collect(FakeClient(), "fake/judge-a", MESSAGES, json_output=True)

    assert "fake/" not in speech
    assert "fake/" not in opinion


async def test_speech_answers_the_last_message():
    messages = [{"role": "user", "content": "Earlier speech said the threat was imminent."}]

    text, _ = await collect(FakeClient(), "fake/speaker-a", messages)

    assert "Earlier speech said the threat was imminent" in text


async def test_quoted_snippet_keeps_the_spaces_between_words():
    # Newlines and runs of spaces in the transcript become single spaces, never nothing.
    content = "The transcript so far:\nFirst  speech   ended\n\nhere. Now reply to it please now"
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
        opinion, _ = await collect(FakeClient(), f"fake/judge-{i}", MESSAGES, json_output=True)

        assert_no_glued_words(speech)
        assert_no_glued_words(json.loads(opinion)["reasons"])


def test_speech_sentences_do_not_refer_to_an_earlier_speaker():
    # An opening statement has no earlier speaker to refer to.
    for sentence in _FAKE_SPEECH_SENTENCES:
        assert "other side" not in sentence.lower()
        assert "that point" not in sentence.lower()


def test_judge_sentences_take_no_side():
    for sentence in _FAKE_JUDGE_SENTENCES:
        assert "side" not in sentence.lower()


async def test_judge_output_is_valid_json_on_its_own():
    text, usage = await collect(FakeClient(), "fake/judge-a", MESSAGES, json_output=True)

    opinion = json.loads(text)
    assert opinion["opinion"] in {"justified", "not_justified"}
    assert opinion["reasons"].startswith(SIMULATED_MARKER)
    assert usage.simulated is True


async def test_fake_judges_do_not_all_agree():
    # A fixed set of judge names, so the result is the same on every run.
    outcomes = set()
    for i in range(10):
        text, _ = await collect(FakeClient(), f"fake/judge-{i}", MESSAGES, json_output=True)
        outcomes.add(json.loads(text)["opinion"])

    assert outcomes == {"justified", "not_justified"}


def test_no_key_means_demo_mode_and_fake_client():
    settings = Settings(_env_file=None, openrouter_api_key=None)

    assert settings.demo_mode
    assert isinstance(get_client(settings), FakeClient)


def test_empty_key_means_demo_mode():
    settings = Settings(_env_file=None, openrouter_api_key=SecretStr(""))

    assert settings.demo_mode
