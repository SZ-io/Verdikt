"""Reading one answer: splitting it into sections and items, then checking it against its format.

parse() never raises on bad model text: it returns a ParseResult with the problems.
"""

import re
from functools import cache
from typing import Any

from pydantic import ValidationError

from verdikt.answers.results import ERROR_CODES, ParseResult, Problem, model_for
from verdikt.answers.text import word_count
from verdikt.outputs import OutputFormat, Section

_BOLD = r"(?:\*\*|__)"


@cache
def _label_patterns(fmt: OutputFormat) -> tuple[re.Pattern[str], re.Pattern[str]]:
    """Two ways a line starts a section: label and colon, or a label alone as a heading."""
    labels = sorted((section.label for section in fmt.sections), key=len, reverse=True)
    names = "|".join(re.escape(label) for label in labels)
    lead = rf"^\s*(?:#{{1,6}}\s*)?{_BOLD}?\s*(?:\(?\d+[.)]\s*)?{_BOLD}?\s*"
    with_colon = re.compile(
        rf"{lead}(?P<label>{names})\s*{_BOLD}?\s*:\s*{_BOLD}?\s*(?P<rest>.*)$", re.IGNORECASE
    )
    # Without a colon only when it is clearly a heading: "## Position" or "**Position**".
    alone = re.compile(
        rf"^\s*(?:#{{1,6}}\s*(?:\d+[.)]\s*)?{_BOLD}?\s*(?P<h>{names})\s*{_BOLD}?"
        rf"|(?:\d+[.)]\s*)?{_BOLD}\s*(?P<b>{names})\s*{_BOLD})\s*$",
        re.IGNORECASE,
    )
    return with_colon, alone


def _match_label(fmt: OutputFormat, line: str) -> tuple[Section, str] | None:
    with_colon, alone = _label_patterns(fmt)
    by_label = {section.label.lower(): section for section in fmt.sections}
    if match := with_colon.match(line):
        return by_label[match["label"].lower()], match["rest"]
    if match := alone.match(line):
        return by_label[(match["h"] or match["b"]).lower()], ""
    return None


def _paragraphs(lines: list[str]) -> str:
    """Lines joined with single spaces; paragraphs (blank-line breaks) kept apart."""
    paragraphs, current = [], []
    for line in lines:
        if line.strip():
            current.append(line.strip())
        elif current:
            paragraphs.append(" ".join(current))
            current = []
    if current:
        paragraphs.append(" ".join(current))
    return "\n\n".join(paragraphs)


_ITEM = re.compile(
    rf"^(?P<indent>\s*){_BOLD}?(?:(?P<num>\d+)[.)]|\((?P<pnum>\d+)\)|[-*•]){_BOLD}?\s+"
    r"(?P<text>.*)$"
)


# A line that starts with item 1 ("1." or "1)"): the only kind of line that may hold a whole list.
_STARTS_WITH_1 = re.compile(rf"\s*{_BOLD}?1[.)]{_BOLD}?\s")


def _split_inline(line: str) -> list[str]:
    """A list written on one line ("1. a 2. b 3. c") as one line per item, else the line alone.

    Only the next number in order is a marker, so "Season 8. Episode 5" or a gap in the numbers
    stays text. Every piece keeps the line's indentation.
    """
    if not _STARTS_WITH_1.match(line):
        return [line]
    indent = line[: len(line) - len(line.lstrip())]
    pieces, rest, number = [], line, 2
    while marker := re.search(rf"(?<=\s){_BOLD}?{number}[.)]{_BOLD}?\s+\S", rest):
        pieces.append(rest[: marker.start()])
        rest = indent + rest[marker.start() :]
        number += 1
    return [*pieces, rest]


def _items(section: Section, lines: list[str]) -> tuple[list[str], list[Problem], list[Problem]]:
    """The numbered or bulleted items of a list section, plus errors and warnings.

    lines[0] is what followed the label on its own line. First, a list written on one line is
    split into one line per item (_split_inline). Then the indentation decides. The reference
    indentation is the smallest indentation among markers that start their own line. The very
    first marker always starts an item (even on the label line); after it, a marker at the
    reference indentation or less starts a new item. A marker indented deeper (a sub-bullet
    under "2.") joins the current item, marker and all, so no text is lost and the count is not
    inflated.
    """
    lines = [piece for line in lines for piece in _split_inline(line)]
    errors: list[Problem] = []
    warnings: list[Problem] = []
    lead: list[str] = []
    items: list[list[str]] = []
    numbers: list[int] = []
    matches = [_ITEM.match(line.expandtabs(4)) for line in lines]
    own_line_indents = [len(m["indent"]) for m in matches[1:] if m]
    reference = min(own_line_indents, default=0)
    for line, match in zip(lines, matches, strict=True):
        if match and (not items or len(match["indent"]) <= reference):
            items.append([match["text"]])
            if number := match["num"] or match["pnum"]:
                numbers.append(int(number))
        elif line.strip():
            (items[-1] if items else lead).append(line)
    if not items:
        errors.append(
            Problem(
                section=section.key,
                code="no_items",
                message=f"{section.label} has no numbered items; number them 1, 2, 3.",
            )
        )
        return [], errors, warnings
    if lead:
        warnings.append(
            Problem(
                section=section.key,
                code="text_before_first_item",
                message=f"{section.label} has text before its first item; it was ignored.",
            )
        )
    if numbers and numbers != list(range(1, len(numbers) + 1)):
        warnings.append(
            Problem(
                section=section.key,
                code="numbering",
                message=f"{section.label} items are not numbered 1, 2, 3 in order.",
            )
        )
    texts = [_paragraphs(item) for item in items]
    for number, text in enumerate(texts, start=1):
        if not text:
            errors.append(
                Problem(
                    section=section.key,
                    code="empty_section",
                    message=f"{section.label} item {number} is empty.",
                )
            )
    return texts, errors, warnings


def _split(
    fmt: OutputFormat, text: str
) -> tuple[dict[str, list[str]], list[Problem], list[Problem]]:
    """Each section's lines by key, plus structure errors and warnings."""
    blocks: list[tuple[Section, list[str]]] = []
    before: list[str] = []
    for line in text.splitlines():
        if found := _match_label(fmt, line):
            section, rest = found
            blocks.append((section, [rest]))
        elif blocks:
            blocks[-1][1].append(line)
        else:
            before.append(line)

    errors: list[Problem] = []
    warnings: list[Problem] = []
    if any(line.strip() for line in before):
        warnings.append(
            Problem(
                section=None,
                code="text_before_first_label",
                message="There is text before the first label; it was ignored.",
            )
        )

    keys = [section.key for section, _ in blocks]
    order = [section.label for section in fmt.sections]
    for section in fmt.sections:
        seen = keys.count(section.key)
        if seen == 0:
            errors.append(
                Problem(
                    section=section.key,
                    code="missing_section",
                    message=f"The {section.label} section is missing.",
                )
            )
        elif seen > 1:
            errors.append(
                Problem(
                    section=section.key,
                    code="duplicate_section",
                    message=f"The {section.label} section appears {seen} times; write it once.",
                )
            )

    position = {section.key: index for index, section in enumerate(fmt.sections)}
    first_seen = list(dict.fromkeys(keys))
    for earlier, later in zip(first_seen, first_seen[1:], strict=False):
        if position[later] < position[earlier]:
            label = fmt.sections[position[later]].label
            errors.append(
                Problem(
                    section=later,
                    code="out_of_order",
                    message=f"The {label} section is out of order; the sections must come in "
                    f"this order: {', '.join(order)}.",
                )
            )

    lines_by_key: dict[str, list[str]] = {}
    for section, lines in blocks:
        lines_by_key.setdefault(section.key, lines)
        if keys.count(section.key) == 1 and not any(line.strip() for line in lines):
            errors.append(
                Problem(
                    section=section.key,
                    code="empty_section",
                    message=f"The {section.label} section is empty.",
                )
            )
    return lines_by_key, errors, warnings


def _guide_warnings(section: Section, value: str | list[str]) -> list[Problem]:
    """Warnings for our own limits: word guides and our upper count."""
    warnings: list[Problem] = []
    if section.choices:
        return warnings
    if isinstance(value, list):
        if section.max_count_is_ours and len(value) > section.max_count:
            warnings.append(
                Problem(
                    section=section.key,
                    code="over_count_guide",
                    message=f"{section.label} has {len(value)} items; the guide is at most "
                    f"{section.max_count}.",
                )
            )
        for number, item in enumerate(value, start=1):
            if word_count(item) > section.max_words:
                warnings.append(
                    Problem(
                        section=section.key,
                        code="over_word_guide",
                        message=f"{section.label} item {number} has {word_count(item)} words; "
                        f"the guide is {section.max_words}.",
                    )
                )
        return warnings
    words = word_count(value)
    over_hard = section.hard_max_words is not None and words > section.hard_max_words
    if words > section.max_words and not over_hard:
        warnings.append(
            Problem(
                section=section.key,
                code="over_word_guide",
                message=f"{section.label} has {words} words; the guide is {section.max_words}.",
            )
        )
    return warnings


def _problem_from(fmt: OutputFormat, error: Any) -> Problem:
    """One Pydantic validation error as a Problem with our code and a plain message."""
    key = str(error["loc"][0])
    if error["type"] == "literal_error":
        section = next(s for s in fmt.sections if s.key == key)
        return Problem(
            section=key,
            code="invalid_verdict",
            message=f"{section.label} must be exactly one of: {', '.join(section.choices)} "
            f"(it was {error['input']!r}).",
        )
    if error["type"] in ERROR_CODES:
        return Problem(section=key, code=error["type"], message=error["msg"])
    raise ValueError(f"Unexpected validation error for {key}: {error}")  # a bug, not bad text


def parse(fmt: OutputFormat, text: str) -> ParseResult:
    """Read an answer against its format. Never raises on bad model text."""
    lines_by_key, errors, warnings = _split(fmt, text)
    if errors:
        return ParseResult(format_name=fmt.name, errors=tuple(errors), warnings=tuple(warnings))

    values: dict[str, str | list[str]] = {}
    for section in fmt.sections:
        lines = lines_by_key[section.key]
        if section.is_list:
            items, item_errors, item_warnings = _items(section, lines)
            errors += item_errors
            warnings += item_warnings
            values[section.key] = items
        else:
            values[section.key] = _paragraphs(lines)
        warnings += _guide_warnings(section, values[section.key])
    if errors:
        return ParseResult(format_name=fmt.name, errors=tuple(errors), warnings=tuple(warnings))

    try:
        answer = model_for(fmt).model_validate(values)
    except ValidationError as exc:
        errors = [_problem_from(fmt, error) for error in exc.errors()]
        return ParseResult(format_name=fmt.name, errors=tuple(errors), warnings=tuple(warnings))
    return ParseResult(format_name=fmt.name, answer=answer, warnings=tuple(warnings))
