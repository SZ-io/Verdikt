import math
from dataclasses import replace

from verdikt.prompts import LIMITS, PROMPT_VERSION, SAFETY_MARGIN, TOKENS_PER_WORD, Turn


def test_version_is_present():
    assert isinstance(PROMPT_VERSION, str)
    assert PROMPT_VERSION.strip()


def test_every_turn_has_limits():
    assert set(LIMITS) == set(Turn)


def test_word_targets_match_the_plan():
    assert LIMITS[Turn.OPENING].length_text == "about 250 words"
    assert LIMITS[Turn.REPLY].length_text == "150 to 200 words"
    assert LIMITS[Turn.CLOSING].length_text == "about 200 words"
    assert LIMITS[Turn.OPINION].length_text == "300 to 500 words"


def test_max_tokens_follows_the_word_target():
    for limits in LIMITS.values():
        expected = math.ceil(limits.max_words * TOKENS_PER_WORD * SAFETY_MARGIN)
        assert limits.max_tokens == expected + limits.extra_tokens
        assert limits.max_tokens > limits.max_words  # always room for every word


def test_changing_the_word_target_changes_both_text_and_ceiling():
    longer = replace(LIMITS[Turn.OPENING], min_words=400, max_words=400)

    assert longer.length_text == "about 400 words"
    assert longer.max_tokens > LIMITS[Turn.OPENING].max_tokens


def test_judges_get_room_for_the_json_around_their_reasons():
    assert LIMITS[Turn.OPINION].extra_tokens > 0
