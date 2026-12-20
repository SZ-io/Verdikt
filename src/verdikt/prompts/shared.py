"""The parts every prompt shares: the case file, the answer format and the evidence rule."""

from verdikt.case import Case
from verdikt.outputs import OutputFormat


def _case_title(case: Case) -> str:
    """The case ID and title, e.g. "<case id>: <title>"."""
    return f"{case.charge_sheet.case_id}: {case.charge_sheet.title}"


def _case_file(case: Case) -> str:
    """Charge, facts, question, open questions and evidence rules, word for word from the case."""
    sheet = case.charge_sheet
    return "\n\n".join(
        [
            "THE CHARGE",
            f"Case {_case_title(case)}\nSource: {sheet.source}\nDefendant: {sheet.defendant}\n"
            f"Deceased: {sheet.deceased}\nWhat happened: {sheet.what_happened}",
            "AGREED FACTS\nThese facts are agreed by everyone in the hearing. Do not dispute "
            "them and do not add facts of your own.",
            "\n".join(f"- {fact}" for fact in case.agreed_facts),
            "THE QUESTION BEFORE THE COURT",
            sheet.question,
            "OPEN QUESTIONS",
            "\n".join(f"- {question}" for question in case.open_questions),
            "EVIDENCE",
            case.evidence_basis,
            _numbered(case.evidence_rules),
            f"Not allowed as evidence: {case.not_allowed_as_evidence}",
        ]
    )


def _numbered(items: tuple[str, ...]) -> str:
    return "\n".join(f"{number}. {item}" for number, item in enumerate(items, start=1))


def format_instructions(fmt: OutputFormat) -> str:
    """The answer format as the model reads it: every section, in order, with its limits."""
    lines = [
        "ANSWER FORMAT",
        "Write exactly these sections, in this order. Start each one on a new line with its label "
        "and a colon. Write nothing before the first label or after the last section.",
    ]
    for section in fmt.sections:
        line = f"{section.label}: {section.instruction}"
        if section.choices:
            line += f" Write exactly one of: {', '.join(section.choices)}."
        elif section.is_list:
            if section.min_count == section.max_count:
                line += f" Number them 1 to {section.max_count}, each on its own line."
            else:
                line += (
                    f" Number them 1, 2 and so on, each on its own line: at least "
                    f"{section.min_count}, at most {section.max_count}."
                )
            line += f" (At most {section.max_words} words each.)"
        else:
            line += f" (At most {section.max_words} words.)"
        lines.append(line)
    return "\n".join(lines)


def _judges_sentence(count: int) -> str:
    if count == 1:
        return "One judge will write a ruling."
    return f"{count} judges will each write a separate ruling."


# The general evidence rule. The case-specific details (which source, up to which point, what is
# not allowed) reach the model through the case file, so this module never names the case.
EVIDENCE_RULE = (
    "Use only the evidence the case file allows: the agreed facts and the source named in the "
    "charge, up to the point it names. Judge the decision by what could be known at that "
    'moment. Label every guess or "what if" clearly as a guess.'
)
