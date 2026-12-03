"""Everything each speaker is told: the prompts, their token ceilings and their version.

The flow follows the case pack: each advocate writes one argument on their own, without seeing
any other argument; then each judge reads every argument and writes one ruling. The answer
formats come from outputs.py. An answer that cannot be read back (verdikt.answers) gets one repair
request.

Prompts are built by looping over the case, so this package never names a character or judge.
They never mention a model either: a model only ever sees the names from the case.

The package is split by job:

- turns.py: the two turns, the answer format of each and their token ceilings.
- shared.py: the case file, the answer format instructions and the evidence rule.
- advocate.py: the advocate's prompt.
- arguments.py: the advocates' arguments, rebuilt and fenced off for the judges.
- judge.py: the judge's prompt.
- repair.py: the repair request.

PROMPT_VERSION is set here. Import from the package (`from verdikt.prompts import
advocate_messages`); the files are details.
"""

from verdikt.prompts.advocate import (
    PROFILE_LABELS,
    SIDE_RULE,
    advocate_messages,
    advocate_system_prompt,
)
from verdikt.prompts.arguments import (
    ARGUMENTS_WARNING,
    NEUTRAL_LT,
    Argument,
    argument_from,
    arguments_block,
)
from verdikt.prompts.judge import judge_messages, judge_system_prompt
from verdikt.prompts.repair import repair_messages
from verdikt.prompts.shared import EVIDENCE_RULE, format_instructions
from verdikt.prompts.turns import (
    FORMAT_EXTRA_TOKENS,
    FORMATS,
    LIMITS,
    SAFETY_MARGIN,
    TOKENS_PER_WORD,
    Turn,
    TurnLimits,
)

# Recorded with every hearing, so we know which prompts produced it. Change it whenever the
# text of any prompt changes (tests/test_prompts.py fails as a reminder).
PROMPT_VERSION = "v6"

__all__ = [
    "ARGUMENTS_WARNING",
    "Argument",
    "EVIDENCE_RULE",
    "FORMATS",
    "FORMAT_EXTRA_TOKENS",
    "LIMITS",
    "NEUTRAL_LT",
    "PROFILE_LABELS",
    "PROMPT_VERSION",
    "SAFETY_MARGIN",
    "SIDE_RULE",
    "TOKENS_PER_WORD",
    "Turn",
    "TurnLimits",
    "advocate_messages",
    "advocate_system_prompt",
    "argument_from",
    "arguments_block",
    "format_instructions",
    "judge_messages",
    "judge_system_prompt",
    "repair_messages",
]
