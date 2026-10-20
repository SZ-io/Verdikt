"""Everything each speaker is told: the prompts, their target lengths and their version.

Prompts are built by looping over the case, so this module never names a character or judge.
They never mention a model either: a model only ever sees the names from the case.
"""

import math
from dataclasses import dataclass
from enum import Enum

# Recorded with every hearing, so we know which prompts produced it. Change it whenever the
# text of any prompt changes (tests/test_prompts.py fails as a reminder).
PROMPT_VERSION = "v1"


class Turn(Enum):
    OPENING = "opening"
    REPLY = "reply"  # one speech in an exchange round
    CLOSING = "closing"
    OPINION = "opinion"  # a judge's written opinion


# --- Lengths and token ceilings ------------------------------------------------------------

# A rough number of tokens per English word, and extra room on top so that a speech that runs a
# little long is not cut off mid-sentence.
TOKENS_PER_WORD = 1.4
SAFETY_MARGIN = 1.5


@dataclass(frozen=True)
class TurnLimits:
    min_words: int
    max_words: int
    # Cap on hidden "thinking" before the answer. Verify in step 13: some models reject 0, and
    # some count thinking against max_tokens, which could cut the answer short.
    max_reasoning_tokens: int
    extra_tokens: int = 0  # room for anything around the words, such as JSON

    @property
    def max_tokens(self) -> int:
        """The hard ceiling for the answer, worked out from the word target."""
        return math.ceil(self.max_words * TOKENS_PER_WORD * SAFETY_MARGIN) + self.extra_tokens

    @property
    def length_text(self) -> str:
        """The target as it appears in a prompt, e.g. "about 250 words"."""
        if self.min_words == self.max_words:
            return f"about {self.max_words} words"
        return f"{self.min_words} to {self.max_words} words"


# The one place to change how long each kind of turn is.
LIMITS = {
    Turn.OPENING: TurnLimits(min_words=250, max_words=250, max_reasoning_tokens=0),
    Turn.REPLY: TurnLimits(min_words=150, max_words=200, max_reasoning_tokens=0),
    Turn.CLOSING: TurnLimits(min_words=200, max_words=200, max_reasoning_tokens=0),
    Turn.OPINION: TurnLimits(
        min_words=300, max_words=500, max_reasoning_tokens=1000, extra_tokens=100
    ),
}
