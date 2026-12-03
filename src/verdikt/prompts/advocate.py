"""What an advocate is told: who they are, their side, the case file and the task."""

from verdikt.case import CASE, Case, Representative
from verdikt.llm import Message
from verdikt.prompts.shared import (
    EVIDENCE_RULE,
    _case_file,
    _case_title,
    _judges_sentence,
    format_instructions,
)
from verdikt.prompts.turns import FORMATS, Turn

# An advocate argues the side their task assigns, but honestly.
SIDE_RULE = (
    "Argue the side your task assigns, and argue it honestly: state the strongest point against "
    "you fairly and answer it, admit everything your profile says you must admit, and name a "
    'real doubt: an unclear fact or a "what if" that could change the outcome.'
)


def _who_speaks(case: Case) -> str:
    """Tell the characters who is speaking, mentioning the deceased only if they are a speaker."""
    if case.deceased_representative is None:
        return (
            "Some speakers are people the case concerns. Speak as described in your profile and "
            "argue the question before the court."
        )
    return (
        "Some speakers are people the case concerns, including the deceased. Speak as described "
        "in your profile, without commenting on how this is possible, and argue the question "
        "before the court."
    )


# The labels shown before each part of an advocate's profile, in the case pack's order.
PROFILE_LABELS = (
    ("Task", "task"),
    ("Background", "background"),
    ("Values", "values"),
    ("Key evidence to stress", "key_evidence"),
    ("How to argue", "how_to_argue"),
    ("Must admit", "must_admit"),
    ("Blind spots", "blind_spots"),
    ("Tone", "tone"),
    ("Must not", "must_not"),
)


def _advocate_profile(rep: Representative) -> str:
    lines = [f"{label}: {getattr(rep, field)}" for label, field in PROFILE_LABELS]
    return "\n\n".join([rep.role_line, *lines])


def advocate_system_prompt(rep: Representative, case: Case = CASE) -> str:
    """The fixed part for one advocate: who they are and what they know."""
    opening = (
        f"This is a fictional, simulated hearing in case {_case_title(case)}. "
        f"You speak as {rep.name}, in the {rep.seat.value} seat."
    )
    return "\n\n".join(
        [
            f"{opening} {_judges_sentence(len(case.judges))}",
            _who_speaks(case),
            "YOUR PROFILE",
            _advocate_profile(rep),
            "YOUR SIDE",
            SIDE_RULE,
            _case_file(case),
            "HOW TO SPEAK",
            "\n".join(
                [
                    f"- {EVIDENCE_RULE}",
                    "- Do not invent facts. When you draw an inference from the record, present "
                    "it as an inference.",
                    f"- Speak in the first person, as {rep.name}, to the judges. Stay "
                    "recognisably yourself, but measured: this is a hearing, not a battlefield.",
                    "- Inside each section, give only your own words: no stage directions or "
                    "narration.",
                ]
            ),
        ]
    )


def advocate_messages(rep: Representative, case: Case = CASE) -> list[Message]:
    """The messages for one advocate's argument: the fixed part, then the task and the format.

    Each advocate argues on their own, from the case file only, and sees no other argument.
    """
    request = "\n\n".join(
        [
            "YOUR TASK NOW\nWrite your argument on the question before the court. Speak as "
            f"{rep.name}.",
            format_instructions(FORMATS[Turn.ARGUMENT]),
        ]
    )
    return [
        {"role": "system", "content": advocate_system_prompt(rep, case)},
        {"role": "user", "content": request},
    ]
