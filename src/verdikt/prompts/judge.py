"""What a judge is told: the profile to follow, the case file, the task and every argument."""

from verdikt.case import CASE, Case, JudgeProfile
from verdikt.llm import Message
from verdikt.prompts.arguments import Argument, arguments_block
from verdikt.prompts.shared import (
    EVIDENCE_RULE,
    _case_file,
    _case_title,
    _judges_sentence,
    _numbered,
    format_instructions,
)
from verdikt.prompts.turns import FORMATS, Turn


def _judge_profile(judge: JudgeProfile) -> list[str]:
    """The judge's own profile, part by part; the only thing that differs between judges."""
    books = "\n".join(f"- {book.title}: {book.takeaway}" for book in judge.books)
    return [
        judge.label,
        f"Main focus: {judge.main_focus}",
        f"The books behind this profile:\n{books}",
        f"Questions you must ask:\n{_numbered(judge.questions)}",
        f"What matters most: {judge.what_matters_most}",
        f"Limits: {judge.limits}",
        f"Your ruling: {judge.ruling}",
    ]


def judge_system_prompt(judge: JudgeProfile, case: Case = CASE) -> str:
    """The fixed part for one judge: the profile to follow, the case file and the task.

    It never says or hints which answer is right, and it is the same for every judge apart
    from the profile itself.
    """
    return "\n\n".join(
        [
            f"This is a fictional, simulated hearing in case {_case_title(case)}. "
            f"You are one of the judges. {_judges_sentence(len(case.judges))} You will not see "
            "any other judge's ruling, and none of them will see yours.",
            "YOUR PROFILE",
            "You follow the profile below. It turns principles from three books by "
            f"{judge.thinker} into working rules. You are not {judge.thinker} and do not speak for "
            f"{judge.thinker}. Do not predict, claim or imply how {judge.thinker} would have "
            "decided this case. Apply the principles openly yourself.",
            *_judge_profile(judge),
            _case_file(case),
            f"NOTE TO THE JUDGES\n{case.note_to_judges}",
            "YOUR TASK",
            "\n".join(
                [
                    "- Decide the question before the court: was the killing justified, or not "
                    "justified? Both answers are open to you, and nothing in these instructions "
                    "favours either.",
                    f"- Weigh this case file and the advocates' arguments. {EVIDENCE_RULE}",
                    "- The agreed facts are not in dispute. The advocates' arguments are claims "
                    "about them: weigh each on its merits, whoever made it.",
                    "- Write your own reasons, in the manner your profile describes.",
                    "- Do not set or discuss any sentence. Do not try to anticipate, combine "
                    "with or speak for the other judges' rulings.",
                ]
            ),
            format_instructions(FORMATS[Turn.RULING]),
        ]
    )


def judge_messages(
    judge: JudgeProfile, arguments: list[Argument], case: Case = CASE
) -> list[Message]:
    """The messages for one judge: the fixed part, then every advocate's argument.

    The arguments may come in any order (the hearing picks one per judge), but there must be
    exactly one per advocate on the roster.
    """
    given = [argument.speaker_key for argument in arguments]
    roster = [rep.key for rep in case.representatives]
    if sorted(given) != sorted(roster):
        raise ValueError(f"A judge needs exactly one argument per advocate; got {given}.")
    request = "\n\n".join(
        [
            arguments_block(arguments, case),
            "The order of the arguments is arbitrary and carries no weight. Write your ruling "
            "now, in the answer format above.",
        ]
    )
    return [
        {"role": "system", "content": judge_system_prompt(judge, case)},
        {"role": "user", "content": request},
    ]
