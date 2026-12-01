"""The answer formats: the one definition of what an advocate and a judge must write.

Each format is an ordered list of labeled sections. The prompts tell the models these sections,
the token ceilings are worked out from their word limits, and the fake client answers in them.
Step 7 adds the checker that reads an answer back against the same definition.

Labels and instructions are the case pack's wording, word for word (tests/test_outputs.py checks
this against docs/case-pack.md). The word limits and the upper count for reasons are ours.
"""

from dataclasses import dataclass

from verdikt.case import CASE


@dataclass(frozen=True)
class Section:
    key: str  # stable id for code, e.g. "position"
    label: str  # the label the model writes, e.g. "Position"
    instruction: str  # the case pack's instruction for this section
    max_words: int  # per item when the section holds several items
    min_count: int = 1  # how many items (numbered points); 1 for a plain section
    max_count: int = 1
    choices: tuple[str, ...] = ()  # the only allowed values, if any (the verdict)

    def __post_init__(self) -> None:
        if self.max_words < 1 or not 1 <= self.min_count <= self.max_count:
            raise ValueError(f"Section {self.key!r} has impossible limits.")

    @property
    def is_list(self) -> bool:
        """True when the section holds numbered items rather than one block of text."""
        return self.max_count > 1


@dataclass(frozen=True)
class OutputFormat:
    name: str
    sections: tuple[Section, ...]

    @property
    def max_words(self) -> int:
        """The longest answer the format allows, counting every item of every section."""
        return sum(section.max_words * section.max_count for section in self.sections)


ADVOCATE_FORMAT = OutputFormat(
    name="argument",
    sections=(
        Section(
            key="position",
            label="Position",
            instruction="one sentence that says whether the killing was justified, and why.",
            max_words=40,
        ),
        Section(
            key="argument",
            label="Argument",
            instruction="three points, each backed by facts from the charge sheet.",
            max_words=80,
            min_count=3,
            max_count=3,
        ),
        Section(
            key="strongest_point_against",
            label="Strongest point against you",
            instruction="state it fairly, then answer it.",
            max_words=100,
        ),
        Section(
            key="doubt",
            label="Doubt",
            instruction=("name one unclear fact, or one “what if”, that could change the outcome."),
            max_words=60,
        ),
        Section(
            key="closing",
            label="Closing",
            instruction=(
                "120 words or fewer. Argue your side and leave the verdict to the judges."
            ),
            max_words=120,
        ),
    ),
)

JUDGE_FORMAT = OutputFormat(
    name="ruling",
    sections=(
        Section(
            key="verdict",
            label="Verdict",
            instruction="JUSTIFIED or NOT JUSTIFIED, and nothing else.",
            max_words=2,
            choices=CASE.charge_sheet.allowed_verdicts,
        ),
        Section(
            key="main_principle",
            label="Main principle",
            instruction=(
                "name the principle from your profile that matters most to your decision."
            ),
            max_words=60,
        ),
        Section(
            key="reasons",
            label="Reasons",
            instruction="at least two, each based on facts.",
            max_words=100,
            min_count=2,
            max_count=4,
        ),
        Section(
            key="strongest_objection",
            label="Strongest objection",
            instruction="state it, then answer it.",
            max_words=120,
        ),
        Section(
            key="doubt",
            label="Doubt",
            instruction=(
                "name the assumption that would most likely flip your verdict if it were wrong."
            ),
            max_words=80,
        ),
    ),
)
