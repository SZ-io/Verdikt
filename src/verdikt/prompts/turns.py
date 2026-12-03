"""The two turns (an argument, a ruling): the answer format and token ceilings of each."""

import math
from dataclasses import dataclass
from enum import Enum

from verdikt.outputs import ADVOCATE_FORMAT, JUDGE_FORMAT


class Turn(Enum):
    ARGUMENT = "argument"  # an advocate's one argument
    RULING = "ruling"  # a judge's one ruling


# A rough number of tokens per English word, and extra room on top so that an answer that runs a
# little long is not cut off mid-sentence.
TOKENS_PER_WORD = 1.4
SAFETY_MARGIN = 1.5


@dataclass(frozen=True)
class TurnLimits:
    max_words: int  # the longest answer the turn's format allows
    # Cap on hidden "thinking" before the answer. Verify in step 13: some models reject 0, and
    # some count thinking against max_tokens, which could cut the answer short.
    max_reasoning_tokens: int
    extra_tokens: int = 0  # room for anything around the words, such as labels and numbers

    @property
    def answer_tokens(self) -> int:
        """Room for the answer itself, worked out from the word limit."""
        return math.ceil(self.max_words * TOKENS_PER_WORD * SAFETY_MARGIN) + self.extra_tokens

    @property
    def max_tokens(self) -> int:
        """The hard ceiling sent with the request: room for the answer plus the thinking cap.

        Some models count their thinking inside max_tokens. Adding the cap on top means the
        thinking can never use up the room meant for the answer.
        """
        return self.answer_tokens + self.max_reasoning_tokens


# The answer format of each turn. Its section limits set the word limit below.
FORMATS = {Turn.ARGUMENT: ADVOCATE_FORMAT, Turn.RULING: JUDGE_FORMAT}

# Labels and item numbers take a few tokens on top of the words.
FORMAT_EXTRA_TOKENS = 40

# Token ceilings, worked out from the formats: change a section limit in outputs.py, not here.
LIMITS = {
    Turn.ARGUMENT: TurnLimits(
        max_words=ADVOCATE_FORMAT.max_words,
        max_reasoning_tokens=0,
        extra_tokens=FORMAT_EXTRA_TOKENS,
    ),
    Turn.RULING: TurnLimits(
        max_words=JUDGE_FORMAT.max_words,
        max_reasoning_tokens=1000,
        extra_tokens=FORMAT_EXTRA_TOKENS,
    ),
}
