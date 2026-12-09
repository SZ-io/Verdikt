"""What a checked answer is: the problem codes, the models built from the formats, ParseResult.

Each format gets a frozen Pydantic model with exactly its keys and limits, so there is no second
definition to keep in step with outputs.py (B10).
"""

from collections.abc import Callable
from functools import cache
from typing import Annotated, Any, Literal, get_args

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    SerializeAsAny,
    create_model,
    field_validator,
    model_validator,
)
from pydantic_core import PydanticCustomError

from verdikt.answers.text import clean_verdict, sentence_count, word_count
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

    It converts to plain data and back (model_dump / model_validate) for storage. A result that
    breaks that rule (both, neither, an answer of another format, or a code in the wrong list) is
    refused (B50).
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

    @model_validator(mode="after")
    def _one_state_only(self) -> "ParseResult":
        """The checked answer or the errors, never both or neither (B50).

        parse() only builds such results; this guards results loaded from storage.
        """
        if self.errors and self.answer is not None:
            raise ValueError("A result with errors cannot also have an answer.")
        if not self.errors and self.answer is None:
            raise ValueError("A result without errors must have an answer.")
        # An answer in another known format is refused. A format built in a test with a known
        # name gets its own model class, so this checks the other formats, not "is this class".
        for name, fmt in FORMATS.items():
            if name != self.format_name and isinstance(self.answer, model_for(fmt)):
                raise ValueError(
                    f"The answer is in the {name!r} format, but the result names "
                    f"{self.format_name!r}."
                )
        for problem in self.errors:
            if problem.code not in ERROR_CODES:
                raise ValueError(f"{problem.code!r} is a warning code, not an error code.")
        for problem in self.warnings:
            if problem.code not in WARNING_CODES:
                raise ValueError(f"{problem.code!r} is an error code, not a warning code.")
        return self

    @property
    def ok(self) -> bool:
        return self.answer is not None

    @property
    def data(self) -> dict[str, Any] | None:
        """The checked answer as {section key: text or tuple of items}, or None."""
        return self.answer.model_dump() if self.answer is not None else None
