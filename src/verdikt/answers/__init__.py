"""Reading answers back: an advocate's argument or a judge's ruling, checked against its format.

The formats are defined once, in outputs.py. This package builds a frozen Pydantic model from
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

The package is split by job:

- text.py: counting words and sentences, and tidying a verdict.
- results.py: the problem codes, the models built from the formats, and ParseResult.
- parser.py: splitting an answer into sections and items, and parse().
- count.py: the plain count of the rulings (VerdictCount, count_verdicts).

Import from the package (`from verdikt.answers import parse`); the files are details.
"""

from verdikt.answers.count import (
    COUNT_LABEL,
    VerdictCount,
    count_verdicts,
)
from verdikt.answers.parser import parse
from verdikt.answers.results import (
    ARGUMENT_MODEL,
    ERROR_CODES,
    FORMATS,
    RULING_MODEL,
    WARNING_CODES,
    ErrorCode,
    ParseResult,
    Problem,
    WarningCode,
    model_for,
)
from verdikt.answers.text import (
    clean_verdict,
    sentence_count,
    word_count,
)

__all__ = [
    "ARGUMENT_MODEL",
    "COUNT_LABEL",
    "ERROR_CODES",
    "ErrorCode",
    "FORMATS",
    "ParseResult",
    "Problem",
    "RULING_MODEL",
    "VerdictCount",
    "WARNING_CODES",
    "WarningCode",
    "clean_verdict",
    "count_verdicts",
    "model_for",
    "parse",
    "sentence_count",
    "word_count",
]
