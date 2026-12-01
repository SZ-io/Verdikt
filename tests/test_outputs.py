from dataclasses import replace
from pathlib import Path

import pytest

from verdikt.case import CASE
from verdikt.outputs import ADVOCATE_FORMAT, JUDGE_FORMAT, Section

PACK = (Path(__file__).parents[1] / "docs" / "case-pack.md").read_text(encoding="utf-8")
FORMATS = [ADVOCATE_FORMAT, JUDGE_FORMAT]
SECTIONS = [section for fmt in FORMATS for section in fmt.sections]


def section(fmt, key):
    return next(s for s in fmt.sections if s.key == key)


def test_advocate_sections_in_the_pack_order():
    assert [s.label for s in ADVOCATE_FORMAT.sections] == [
        "Position",
        "Argument",
        "Strongest point against you",
        "Doubt",
        "Closing",
    ]
    argument = section(ADVOCATE_FORMAT, "argument")
    assert (argument.min_count, argument.max_count) == (3, 3)
    assert section(ADVOCATE_FORMAT, "closing").max_words == 120


def test_judge_sections_in_the_pack_order():
    assert [s.label for s in JUDGE_FORMAT.sections] == [
        "Verdict",
        "Main principle",
        "Reasons",
        "Strongest objection",
        "Doubt",
    ]
    reasons = section(JUDGE_FORMAT, "reasons")
    assert (reasons.min_count, reasons.max_count) == (2, 4)


def test_the_verdict_allows_exactly_the_case_verdicts():
    assert section(JUDGE_FORMAT, "verdict").choices == CASE.charge_sheet.allowed_verdicts
    assert all(not s.choices for s in SECTIONS if s.key != "verdict")


@pytest.mark.parametrize("sec", SECTIONS, ids=lambda s: s.label)
def test_label_and_instruction_appear_word_for_word_in_the_pack(sec):
    assert f"{sec.label}: {sec.instruction}" in PACK


def test_keys_are_unique_within_each_format():
    for fmt in FORMATS:
        keys = [s.key for s in fmt.sections]
        assert len(keys) == len(set(keys))


def test_total_word_limits():
    assert ADVOCATE_FORMAT.max_words == 560
    assert JUDGE_FORMAT.max_words == 662


def test_changing_a_section_limit_changes_the_total():
    longer = replace(section(ADVOCATE_FORMAT, "closing"), max_words=150)
    changed = replace(
        ADVOCATE_FORMAT,
        sections=tuple(longer if s.key == "closing" else s for s in ADVOCATE_FORMAT.sections),
    )

    assert changed.max_words == ADVOCATE_FORMAT.max_words + 30


@pytest.mark.parametrize(
    ("max_words", "min_count", "max_count"), [(0, 1, 1), (10, 0, 1), (10, 3, 2)]
)
def test_impossible_limits_are_refused(max_words, min_count, max_count):
    with pytest.raises(ValueError):
        Section("x", "X", "x.", max_words, min_count, max_count)


def test_the_pack_limits_are_marked():
    assert section(ADVOCATE_FORMAT, "position").max_sentences == 1
    assert section(ADVOCATE_FORMAT, "closing").hard_max_words == 120
    assert [s.key for s in SECTIONS if s.max_sentences is not None] == ["position"]
    assert [s.key for s in SECTIONS if s.hard_max_words is not None] == ["closing"]
    assert not section(ADVOCATE_FORMAT, "argument").max_count_is_ours
    assert section(JUDGE_FORMAT, "reasons").max_count_is_ours
    assert [s.key for s in SECTIONS if s.max_count_is_ours] == ["reasons"]


@pytest.mark.parametrize(
    "limits",
    [
        {"max_sentences": 0},
        {"hard_max_words": 0},
        {"hard_max_words": 11},
    ],
    ids=["no sentences", "no words", "hard limit above the guide"],
)
def test_impossible_pack_limits_are_refused(limits):
    with pytest.raises(ValueError):
        Section("x", "X", "x.", max_words=10, **limits)
