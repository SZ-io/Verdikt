"""Reading answers back: an advocate's argument or a judge's ruling, checked against its format.

The formats are defined once, in outputs.py. This module builds a frozen Pydantic model from
each format's sections, so the checked data has exactly the format's keys and limits, with no
second definition to keep in step (B10).

Reading is forgiving about layout and strict about the case pack:
- Forgiven: bold labels, Markdown headings, any label case, section numbers ("1. Position:"),
  list markers "1." "1)" "(1)" "-" "*" "•", items wrapped over lines, blank lines, and text
  before the first label (a warning). A verdict in any case, in bold or with a trailing period.
- Errors (the pack's rules): a section missing, repeated, out of order or empty; a list with no
  items; a broken pack limit (one sentence, a hard word limit, a pack count); a verdict that is
  not exactly one allowed value. An answer with any error has no checked data.
- Warnings (our own limits and layout slips): over a word guide, over our upper count for
  reasons, text before the first item of a list, list numbers that do not run 1, 2, 3.

parse() never raises on bad model text: it returns a ParseResult with the problems, written as
plain sentences a model can act on (prompts.repair_messages shows them to the model).
"""

import re
from collections.abc import Callable, Iterable
from functools import cache
from typing import Annotated, Any, Literal, get_args

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    SerializeAsAny,
    ValidationError,
    create_model,
    field_validator,
    model_validator,
)
from pydantic_core import PydanticCustomError

from verdikt.outputs import ADVOCATE_FORMAT, JUDGE_FORMAT, OutputFormat, Section

ErrorCode = Literal[
    "missing_section",
    "duplicate_section",
    "out_of_order",
    "empty_section",
    "no_items",
    "wrong_count",
    "too_many_words",
    "not_one_sentence",
    "invalid_verdict",
]
WarningCode = Literal[
    "text_before_first_label",
    "text_before_first_item",
    "numbering",
    "over_word_guide",
    "over_count_guide",
]
ERROR_CODES: tuple[str, ...] = get_args(ErrorCode)
WARNING_CODES: tuple[str, ...] = get_args(WarningCode)

FORMATS = {fmt.name: fmt for fmt in (ADVOCATE_FORMAT, JUDGE_FORMAT)}


class Problem(BaseModel):
    """One thing wrong with an answer: which section (if any), a stable code, a plain message."""

    model_config = ConfigDict(frozen=True)

    section: str | None
    code: ErrorCode | WarningCode
    message: str


# --- Counting words and sentences ----------------------------------------------------------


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


# --- The models, built from the formats ----------------------------------------------------


def _count_rule(section: Section, count: int) -> None:
    upper = None if section.max_count_is_ours else section.max_count
    if section.min_count <= count and (upper is None or count <= upper):
        return
    if upper == section.min_count:
        needed = f"exactly {upper}"
    elif upper is None:
        needed = f"at least {section.min_count}"
    else:
        needed = f"between {section.min_count} and {upper}"
    raise PydanticCustomError(
        "wrong_count", f"{section.label} has {count} items; it needs {needed}."
    )


def _text_rules(section: Section) -> Callable[[str], str]:
    def check(text: str) -> str:
        if section.max_sentences is not None:
            sentences = sentence_count(text)
            if sentences > section.max_sentences:
                needed = (
                    "one sentence"
                    if section.max_sentences == 1
                    else f"at most {section.max_sentences} sentences"
                )
                raise PydanticCustomError(
                    "not_one_sentence",
                    f"{section.label} has {sentences} sentences; it must be {needed}.",
                )
        if section.hard_max_words is not None:
            words = word_count(text)
            if words > section.hard_max_words:
                raise PydanticCustomError(
                    "too_many_words",
                    f"{section.label} has {words} words; it must have "
                    f"{section.hard_max_words} or fewer.",
                )
        return text

    return check


def _list_rules(section: Section) -> Callable[[tuple[str, ...]], tuple[str, ...]]:
    def check(items: tuple[str, ...]) -> tuple[str, ...]:
        _count_rule(section, len(items))
        for item in items:
            _text_rules(section)(item)
        return items

    return check


@cache
def model_for(fmt: OutputFormat) -> type[BaseModel]:
    """A frozen Pydantic model with one field per section, named by its key, in order."""
    fields: dict[str, Any] = {}
    for section in fmt.sections:
        if section.choices:
            kind: Any = Annotated[Literal[section.choices], BeforeValidator(clean_verdict)]
        elif section.is_list:
            kind = Annotated[tuple[str, ...], AfterValidator(_list_rules(section))]
        else:
            kind = Annotated[str, AfterValidator(_text_rules(section))]
        fields[section.key] = (kind, ...)
    return create_model(
        f"{fmt.name.title()}Answer",
        __config__=ConfigDict(frozen=True, extra="forbid"),
        **fields,
    )


ARGUMENT_MODEL = model_for(ADVOCATE_FORMAT)
RULING_MODEL = model_for(JUDGE_FORMAT)


class ParseResult(BaseModel):
    """What reading one answer gave: the checked answer, or the errors; and any warnings.

    It converts to plain data and back (model_dump / model_validate) for storage.
    """

    model_config = ConfigDict(frozen=True)

    format_name: str
    answer: SerializeAsAny[BaseModel] | None = None
    errors: tuple[Problem, ...] = ()
    warnings: tuple[Problem, ...] = ()

    @model_validator(mode="before")
    @classmethod
    def _rebuild_answer(cls, values: Any) -> Any:
        """Stored plain data: turn the answer back into its format's model."""
        if isinstance(values, dict) and isinstance(values.get("answer"), dict):
            name = values.get("format_name")
            if name in FORMATS:  # an unknown name is refused by _known_format below
                model = model_for(FORMATS[name])
                values = {**values, "answer": model.model_validate(values["answer"])}
        return values

    @field_validator("format_name")
    @classmethod
    def _known_format(cls, name: str) -> str:
        """Every result, with or without an answer, must name a known format (B38)."""
        if name not in FORMATS:
            raise ValueError(
                f"Unknown answer format {name!r}; expected one of: {', '.join(FORMATS)}."
            )
        return name

    @property
    def ok(self) -> bool:
        return self.answer is not None

    @property
    def data(self) -> dict[str, Any] | None:
        """The checked answer as {section key: text or tuple of items}, or None."""
        return self.answer.model_dump() if self.answer is not None else None


# --- Splitting an answer into sections -----------------------------------------------------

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


def _items(section: Section, lines: list[str]) -> tuple[list[str], list[Problem], list[Problem]]:
    """The numbered or bulleted items of a list section, plus errors and warnings.

    lines[0] is what followed the label on its own line. The reference indentation is the
    smallest indentation among markers that start their own line. The very first marker always
    starts an item (even on the label line); after it, a marker at the reference indentation or
    less starts a new item. A marker indented deeper (a sub-bullet under "2.") joins the current
    item, marker and all, so no text is lost and the count is not inflated.
    """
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


# --- Reading one answer --------------------------------------------------------------------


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


# --- Counting verdicts ---------------------------------------------------------------------

COUNT_LABEL = "Count of rulings (not the court's verdict)"


class VerdictCount(BaseModel):
    """How many rulings gave each verdict. A plain count: never a merged or majority verdict."""

    model_config = ConfigDict(frozen=True)

    counts: dict[str, int]  # every allowed verdict, in the case's order, zeros included
    not_given: int  # rulings that failed to read, or never came
    label: str = COUNT_LABEL

    def __str__(self) -> str:
        parts = [f"{number} {choice.lower()}" for choice, number in self.counts.items()]
        return ", ".join([*parts, f"{self.not_given} not given"])


def count_verdicts(results: Iterable[ParseResult | None]) -> VerdictCount:
    """Count rulings per allowed verdict. A failed or missing (None) ruling is not given."""
    choice_section = next(section for section in JUDGE_FORMAT.sections if section.choices)
    counts = dict.fromkeys(choice_section.choices, 0)
    not_given = 0
    for result in results:
        if result is not None and result.format_name != JUDGE_FORMAT.name:
            raise ValueError(f"Only rulings can be counted, not {result.format_name!r}.")
        if result is None or result.answer is None:
            not_given += 1
        else:
            counts[getattr(result.answer, choice_section.key)] += 1
    return VerdictCount(counts=counts, not_given=not_given)
