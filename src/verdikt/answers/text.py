"""Counting words and sentences, and tidying a verdict, the way the answer checks need them."""

import re
from typing import Any


def word_count(text: str) -> int:
    """Words separated by spaces: the same count the fake client and Usage use."""
    return len(text.split())


# Full stops that never end a sentence: common abbreviations and single-letter initials.
# Case-sensitive on purpose: "St." is an abbreviation, but "st." at the end of a sentence is an
# ordinary word (B35). "No." is the abbreviation for "number" only before a digit ("No. 5"); on
# its own it is the answer "No." and ends a sentence (B49).
_ABBREVIATIONS = re.compile(r"\b(?:e\.g|i\.e|etc|vs|Mr|Mrs|Ms|Dr|St)\.|\bNo\.(?=\s*\d)")
_INITIAL = re.compile(r"\b([A-Z])\.")
# A clear sentence end: . ! or ? (perhaps closing a quote or bracket), a space, then a capital
# letter, perhaps after an opening quote or bracket.
_SENTENCE_END = re.compile(r"[.!?]+[\"'”’)\]]*\s+(?=[\"'“‘(\[]?[A-Z])")


def sentence_count(text: str) -> int:
    """How many sentences the text clearly has. Lenient: only a clear second sentence counts.

    Abbreviations, initials ("D. B. Weiss"), decimals, colons, semicolons and a quoted question
    followed by a lower-case word never end a sentence. A final full stop is optional.
    """
    cleaned = _INITIAL.sub(r"\1", _ABBREVIATIONS.sub(lambda m: m.group(0)[:-1], text)).strip()
    if not cleaned:
        return 0
    return len(_SENTENCE_END.findall(cleaned)) + 1


def clean_verdict(value: Any) -> Any:
    """Forgive bold, spacing, one trailing period and letter case: '**not justified.**'."""
    if not isinstance(value, str):
        return value
    text = " ".join(re.sub(r"[*_]", "", value).split())
    return text.removesuffix(".").strip().upper()
