import re
from dataclasses import replace
from pathlib import Path

import pytest
from pydantic import ValidationError

from verdikt.answers import (
    COUNT_LABEL,
    ERROR_CODES,
    WARNING_CODES,
    ParseResult,
    count_verdicts,
    parse,
    sentence_count,
    word_count,
)
from verdikt.llm import FakeClient
from verdikt.outputs import ADVOCATE_FORMAT, JUDGE_FORMAT

ARGUMENT = """\
Position: Jon was justified, because killing Daenerys was the only way left to stop more killing.
Argument:
1. The bells had rung and the city had surrendered, yet she kept burning it.
2. Her speech promised to free other lands in the same way.
3. She held Drogon and two armies, so no one could restrain her.
Strongest point against you: She was unarmed and had no trial. But no court could hold her.
Doubt: Whether she would really have attacked again is a guess.
Closing: I did not want this. I ask the court to judge me by what I saw.
"""

RULING = """\
Verdict: NOT JUSTIFIED
Main principle: No private person may execute another on his own authority.
Reasons:
1. Jon acted alone, with no public process.
2. The danger was grave but not shown to be immediate.
3. Other options, such as withdrawing support, were not tried.
Strongest objection: The institutions had collapsed. That does not give one man the right to kill.
Doubt: If an attack had been minutes away, this would be defence.
"""


def problems(result, code):
    return [p for p in result.errors + result.warnings if p.code == code]


def with_section(text, label, body):
    """Replace one section's body (up to the next label line) in an answer."""
    lines = text.splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith(f"{label}:"))
    end = next(
        (i for i in range(start + 1, len(lines)) if re.match(r"^[A-Z][a-z ]+:", lines[i])),
        len(lines),
    )
    return "\n".join([*lines[:start], f"{label}: {body}", *lines[end:]]) + "\n"


# --- Valid answers -------------------------------------------------------------------------


def test_valid_argument():
    result = parse(ADVOCATE_FORMAT, ARGUMENT)

    assert result.ok and result.errors == () and result.warnings == ()
    assert list(result.data) == [
        "position",
        "argument",
        "strongest_point_against",
        "doubt",
        "closing",
    ]
    assert len(result.data["argument"]) == 3
    assert result.data["argument"][0].startswith("The bells had rung")


def test_valid_ruling():
    result = parse(JUDGE_FORMAT, RULING)

    assert result.ok and result.errors == ()
    assert result.data["verdict"] == "NOT JUSTIFIED"
    assert len(result.data["reasons"]) == 3


def test_shape_follows_the_format_definition():
    renamed = tuple(
        replace(s, key="points", min_count=2, max_count=2) if s.key == "argument" else s
        for s in ADVOCATE_FORMAT.sections
    )
    changed = replace(ADVOCATE_FORMAT, sections=renamed)

    assert "points" in parse(changed, with_section(ARGUMENT, "Argument", "\n1. a\n2. b")).data
    assert problems(parse(changed, ARGUMENT), "wrong_count")


def test_checked_data_cannot_be_changed():
    result = parse(ADVOCATE_FORMAT, ARGUMENT)

    with pytest.raises(ValidationError):
        result.answer.position = "Changed."
    assert isinstance(result.answer.argument, tuple)
    with pytest.raises(ValidationError):
        result.warnings = ()


# --- Formatting noise ----------------------------------------------------------------------

NOISE = {
    "bold labels, colon inside": lambda t: re.sub(r"^([A-Z][^:\n]*):", r"**\1:**", t, flags=re.M),
    "bold labels, colon outside": lambda t: re.sub(r"^([A-Z][^:\n]*):", r"**\1**:", t, flags=re.M),
    "heading labels": lambda t: re.sub(r"^([A-Z][^:\n]*):\s*", r"## \1\n", t, flags=re.M),
    "lower-case labels": lambda t: re.sub(
        r"^([A-Z][^:\n]*):", lambda m: m[1].lower() + ":", t, flags=re.M
    ),
    "numbered sections": lambda t: "\n".join(
        f"{n}. {line}" if re.match(r"^[A-Z][^:\n]*:", line) else line
        for n, line in enumerate(t.splitlines(), start=1)
    ),
    "1) markers": lambda t: re.sub(r"^(\d)\. ", r"\1) ", t, flags=re.M),
    "(1) markers": lambda t: re.sub(r"^(\d)\. ", r"(\1) ", t, flags=re.M),
    "- markers": lambda t: re.sub(r"^\d\. ", "- ", t, flags=re.M),
    "• markers": lambda t: re.sub(r"^\d\. ", "• ", t, flags=re.M),
    "bold numbers": lambda t: re.sub(r"^(\d)\. ", r"**\1.** ", t, flags=re.M),
    "wrapped items": lambda t: re.sub(r"^(\d\. \S+ \S+) ", r"\1\n   ", t, flags=re.M),
    "extra blank lines": lambda t: t.replace("\n", "\n\n").replace(":\n\n1", ":\n\n\n1"),
    "trailing spaces": lambda t: t.replace("\n", "   \n"),
}


@pytest.mark.parametrize("noise", NOISE, ids=list(NOISE))
@pytest.mark.parametrize(
    ("fmt", "text"),
    [(ADVOCATE_FORMAT, ARGUMENT), (JUDGE_FORMAT, RULING)],
    ids=["argument", "ruling"],
)
def test_noisy_answer_reads_the_same_as_a_clean_one(noise, fmt, text):
    noisy = NOISE[noise](text)
    result = parse(fmt, noisy)

    assert result.errors == (), (noisy, result.errors)
    assert result.data == parse(fmt, text).data


def test_text_before_the_first_label_is_only_a_warning():
    result = parse(ADVOCATE_FORMAT, "Here is my argument.\n\n" + ARGUMENT)

    assert result.ok
    assert result.data == parse(ADVOCATE_FORMAT, ARGUMENT).data
    assert [p.code for p in result.warnings] == ["text_before_first_label"]


@pytest.mark.parametrize(
    "line",
    [
        "Verdict: **not justified.**",
        "Verdict: not justified",
        "Verdict: Not Justified.",
        "**Verdict:** NOT JUSTIFIED",
        "Verdict:   NOT   JUSTIFIED  ",
    ],
)
def test_verdict_written_loosely(line):
    result = parse(JUDGE_FORMAT, RULING.replace("Verdict: NOT JUSTIFIED", line))

    assert result.ok, result.errors
    assert result.data["verdict"] == "NOT JUSTIFIED"


def test_a_sentence_that_starts_with_a_label_word_is_not_a_label():
    text = with_section(
        ARGUMENT, "Strongest point against you", "She had no trial.\nDoubt remains about it."
    )

    result = parse(ADVOCATE_FORMAT, text)

    assert result.ok, result.errors
    assert result.data["strongest_point_against"] == "She had no trial. Doubt remains about it."
    assert result.data["doubt"].startswith("Whether she would")


# --- Sub-bullets (B34) --------------------------------------------------------------------


def test_sub_bullets_under_an_argument_point_stay_in_that_point():
    points = (
        "\n1. The city had surrendered.\n2. Her plans were clear:\n   - she promised more wars"
        "\n   - she named other lands\n3. No one could restrain her."
    )
    result = parse(ADVOCATE_FORMAT, with_section(ARGUMENT, "Argument", points))

    assert result.ok, result.errors
    assert len(result.data["argument"]) == 3
    assert "she promised more wars" in result.data["argument"][1]
    assert "she named other lands" in result.data["argument"][1]


def test_sub_bullets_under_reasons_keep_each_reason_whole():
    reasons = (
        "\n1. First reason, with facts:\n\t- fact one\n\t- fact two"
        "\n2. Second reason:\n    * fact three\n3. Third reason."
    )
    result = parse(JUDGE_FORMAT, with_section(RULING, "Reasons", reasons))

    assert result.ok, result.errors
    assert len(result.data["reasons"]) == 3
    assert "fact one" in result.data["reasons"][0] and "fact two" in result.data["reasons"][0]
    assert "fact three" in result.data["reasons"][1]


def test_first_item_on_the_label_line_then_indented_items():
    text = (
        ARGUMENT.replace(
            "Argument:\n1. The bells had rung",
            "Argument: 1. The bells had rung",
        )
        .replace("\n2. Her speech", "\n  2. Her speech")
        .replace("\n3. She held", "\n  3. She held")
    )
    assert "Argument: 1." in text and "\n  3. " in text

    result = parse(ADVOCATE_FORMAT, text)

    assert result.ok, result.errors
    assert result.data["argument"] == parse(ADVOCATE_FORMAT, ARGUMENT).data["argument"]


def test_first_item_indented_then_items_at_the_margin():
    text = ARGUMENT.replace("\n1. The bells had rung", "\n  1. The bells had rung")
    assert "\n  1. " in text and "\n2. " in text

    result = parse(ADVOCATE_FORMAT, text)

    assert result.ok, result.errors
    assert result.data["argument"] == parse(ADVOCATE_FORMAT, ARGUMENT).data["argument"]


def test_first_item_on_the_label_line_then_a_sub_bullet():
    text = ARGUMENT.replace(
        "Argument:\n1. The bells had rung and the city had surrendered, yet she kept burning it.",
        "Argument: 1. The bells had rung and the city had surrendered, yet she kept burning it."
        "\n   - the bells were the signal to stop",
    )
    assert "Argument: 1." in text and "\n   - the bells" in text and "\n2. " in text

    result = parse(ADVOCATE_FORMAT, text)

    assert result.ok, result.errors
    points = result.data["argument"]
    assert len(points) == 3
    assert points[0].startswith("The bells had rung") and "the bells were the signal" in points[0]
    assert points[1].startswith("Her speech promised")


def test_top_level_bullets_are_still_items():
    points = "\n- The city had surrendered.\n- She promised more wars.\n- No one could stop her."
    result = parse(ADVOCATE_FORMAT, with_section(ARGUMENT, "Argument", points))

    assert result.ok and len(result.data["argument"]) == 3


# --- A numbered list written on one line (#111) ---------------------------------------------

# The answer Amazon Nova Pro wrote for Grey Worm in the real hearing e1a074d0 (17 Dec 2026), its
# three points on the label line. Its repair was the same text, byte for byte. Only the answer's
# text is kept here.
REAL_INLINE_LIST = Path(__file__).parent / "data" / "real-answers" / "nova-pro-inline-list.txt"


@pytest.mark.parametrize(
    "body",
    [
        "1. First point. 2. Second point. 3. Third point.",
        "1) First point. 2) Second point. 3) Third point.",
        "**1.** First point. **2.** Second point. **3.** Third point.",
        "\n1. First point. 2. Second point. 3. Third point.",
        "\n   1. First point. 2. Second point. 3. Third point.",
        "1. First point. 2. Second point.\n3. Third point.",
    ],
    ids=["1.", "1)", "bold", "next line", "indented next line", "two on one line"],
)
def test_points_on_one_line_are_separate_points(body):
    result = parse(ADVOCATE_FORMAT, with_section(ARGUMENT, "Argument", body))

    assert result.errors == () and result.warnings == ()
    assert result.data["argument"] == ("First point.", "Second point.", "Third point.")


def test_a_real_answer_written_on_one_line():
    result = parse(ADVOCATE_FORMAT, REAL_INLINE_LIST.read_text(encoding="utf-8"))

    assert result.ok, result.errors
    points = result.data["argument"]
    assert len(points) == 3
    assert points[0].startswith("Jon swore loyalty")
    assert points[1].startswith("Daenerys was not attacking")
    assert points[2].startswith("Jon had alternatives")


def test_reasons_on_one_line_are_separate_reasons():
    body = "1. First reason. 2. Second reason."
    result = parse(JUDGE_FORMAT, with_section(RULING, "Reasons", body))

    assert result.errors == ()
    assert result.data["reasons"] == ("First reason.", "Second reason.")


def test_a_number_inside_the_text_is_not_a_marker():
    points = "\n1. In Season 8. Episode 5 she burns the city.\n2. Second.\n3. Third, in season 4. "
    result = parse(ADVOCATE_FORMAT, with_section(ARGUMENT, "Argument", points))

    assert result.ok, result.errors
    assert result.data["argument"] == (
        "In Season 8. Episode 5 she burns the city.",
        "Second.",
        "Third, in season 4.",
    )


def test_a_gap_in_the_numbers_stops_the_split():
    body = "1. First point. 3. Third point."
    result = parse(ADVOCATE_FORMAT, with_section(ARGUMENT, "Argument", body))

    assert [p.code for p in result.errors] == ["wrong_count"]
    assert "has 1 items" in result.errors[0].message


def test_the_staircase_layout_is_still_one_point():
    points = "\n1. First.\n  2. Second.\n    3. Third."
    result = parse(ADVOCATE_FORMAT, with_section(ARGUMENT, "Argument", points))

    assert [p.code for p in result.errors] == ["wrong_count"]
    assert "has 1 items" in result.errors[0].message


# --- The pack's rules are errors -----------------------------------------------------------


@pytest.mark.parametrize(
    ("change", "code", "section"),
    [
        (
            lambda t: with_section(t, "Doubt", "").replace("Doubt: \n", ""),
            "missing_section",
            "doubt",
        ),
        (lambda t: t + "Doubt: Another doubt.\n", "duplicate_section", "doubt"),
        (
            lambda t: (
                t.replace("Doubt:", "@@").replace("Closing:", "Doubt:").replace("@@", "Closing:")
            ),
            "out_of_order",
            "doubt",
        ),
        (lambda t: with_section(t, "Doubt", ""), "empty_section", "doubt"),
        (
            lambda t: with_section(t, "Argument", "\nThree points, unnumbered."),
            "no_items",
            "argument",
        ),
    ],
    ids=["missing", "duplicate", "out of order", "empty", "no items"],
)
def test_structure_errors(change, code, section):
    result = parse(ADVOCATE_FORMAT, change(ARGUMENT))

    assert not result.ok and result.data is None
    assert [(p.code, p.section) for p in result.errors if p.code == code] == [(code, section)]


CLOSING_121 = " ".join(["word"] * 120) + " more."


@pytest.mark.parametrize(
    ("change", "section", "code"),
    [
        (lambda t: with_section(t, "Argument", "\n1. a\n2. b"), "argument", "wrong_count"),
        (
            lambda t: with_section(t, "Argument", "\n1. a\n2. b\n3. c\n4. d"),
            "argument",
            "wrong_count",
        ),
        (lambda t: with_section(t, "Closing", CLOSING_121), "closing", "too_many_words"),
        (
            lambda t: with_section(t, "Position", "Jon was justified. He had no choice."),
            "position",
            "not_one_sentence",
        ),
    ],
    ids=["two points", "four points", "121-word closing", "two-sentence position"],
)
def test_advocate_pack_limits(change, section, code):
    result = parse(ADVOCATE_FORMAT, change(ARGUMENT))

    assert not result.ok
    assert [(p.section, p.code) for p in result.errors] == [(section, code)]


@pytest.mark.parametrize(
    ("change", "section", "code"),
    [
        (lambda t: with_section(t, "Reasons", "\n1. Only one reason."), "reasons", "wrong_count"),
        (
            lambda t: t.replace("NOT JUSTIFIED", "JUSTIFIED, with reservations"),
            "verdict",
            "invalid_verdict",
        ),
        (lambda t: t.replace("NOT JUSTIFIED", "MAYBE"), "verdict", "invalid_verdict"),
        (
            lambda t: t.replace("NOT JUSTIFIED", "JUSTIFIED NOT JUSTIFIED"),
            "verdict",
            "invalid_verdict",
        ),
    ],
    ids=["one reason", "extra words", "not a verdict", "both verdicts"],
)
def test_judge_pack_limits(change, section, code):
    result = parse(JUDGE_FORMAT, change(RULING))

    assert not result.ok
    assert [(p.section, p.code) for p in result.errors] == [(section, code)]


# --- Our limits only warn ------------------------------------------------------------------


def test_five_reasons_only_warn():
    five = "\n" + "\n".join(f"{n}. Reason {n}." for n in range(1, 6))
    result = parse(JUDGE_FORMAT, with_section(RULING, "Reasons", five))

    assert result.ok and result.errors == ()
    assert [p.code for p in result.warnings] == ["over_count_guide"]


def test_a_long_doubt_only_warns():
    result = parse(ADVOCATE_FORMAT, with_section(ARGUMENT, "Doubt", " ".join(["word"] * 61)))

    assert result.ok and result.errors == ()
    assert [(p.section, p.code) for p in result.warnings] == [("doubt", "over_word_guide")]


def test_a_long_list_item_only_warns():
    long_item = " ".join(["word"] * 81)
    argument = with_section(ARGUMENT, "Argument", f"\n1. a\n2. {long_item}\n3. c")
    result = parse(ADVOCATE_FORMAT, argument)

    assert result.ok and result.errors == ()
    assert [(p.section, p.code) for p in result.warnings] == [("argument", "over_word_guide")]
    assert "item 2 has 81 words; the guide is 80" in result.warnings[0].message


def test_list_numbers_out_of_order_only_warn():
    result = parse(ADVOCATE_FORMAT, with_section(ARGUMENT, "Argument", "\n1. a\n3. b\n2. c"))

    assert result.ok
    assert [p.code for p in result.warnings] == ["numbering"]


def test_text_before_the_first_item_only_warns():
    result = parse(
        ADVOCATE_FORMAT, with_section(ARGUMENT, "Argument", "My points:\n1. a\n2. b\n3. c")
    )

    assert result.ok and result.data["argument"] == ("a", "b", "c")
    assert [p.code for p in result.warnings] == ["text_before_first_item"]


# --- Counting sentences and words ----------------------------------------------------------


@pytest.mark.parametrize(
    "position",
    [
        "Jon was justified, e.g. because nothing else could stop her",
        "Jon was justified, as Mr. Lannister argued.",
        "The writers D. B. Weiss and David Benioff show a city that surrendered.",
        "Jon was not justified, because the question “Who decides?” was never answered.",
        "The risk was 3.5 times higher than any other option.",
        "Jon was justified; she had promised more war.",
        "Jon was justified: she had promised more war.",
        "Jon was justified because she had promised more war",
        "Jon was justified because she had promised more war.",
        "No. 5 on the list of agreed facts shows that Jon loved her.",
    ],
    ids=[
        "e.g.",
        "Mr.",
        "initials",
        "quoted question",
        "decimal",
        "semicolon",
        "colon",
        "no full stop",
        "full stop",
        "No. before a digit",
    ],
)
def test_lenient_sentence_check(position):
    assert sentence_count(position) == 1
    assert parse(ADVOCATE_FORMAT, with_section(ARGUMENT, "Position", position)).ok


@pytest.mark.parametrize(
    "position",
    [
        "Jon was justified. He had no other choice.",
        "Was Jon justified? He was.",
        "Jon was justified! Nothing else could stop her.",
        "Jon was justified. “Nothing else could stop her,” Tyrion said.",
        # B35: "no." and "st." are ordinary words here, not the abbreviations "No." and "St.".
        "Jon was justified, since the answer to any other way was no. "
        "She would have burned more cities.",
        "Jon met her where the road turns into the main st. She would have burned more cities.",
        # B49: "No." with no digit after it is the answer "No.", not the abbreviation.
        "No. Jon murdered his queen, who was unarmed and had no trial.",
    ],
)
def test_clear_second_sentence(position):
    assert sentence_count(position) == 2
    result = parse(ADVOCATE_FORMAT, with_section(ARGUMENT, "Position", position))
    assert [p.code for p in result.errors] == ["not_one_sentence"]


def test_words_are_counted_by_spaces():
    exactly = " ".join(["word"] * 120)

    assert word_count("King’s  Landing —  burned") == 4
    assert parse(ADVOCATE_FORMAT, with_section(ARGUMENT, "Closing", exactly)).ok
    assert not parse(ADVOCATE_FORMAT, with_section(ARGUMENT, "Closing", exactly + " more")).ok


# --- Problems ------------------------------------------------------------------------------


def test_problem_details():
    result = parse(ADVOCATE_FORMAT, with_section(ARGUMENT, "Argument", "\n1. a\n2. b"))

    [problem] = result.errors
    assert (problem.section, problem.code) == ("argument", "wrong_count")
    assert "Argument" in problem.message and "2" in problem.message and "3" in problem.message


def test_every_problem_code_is_from_the_fixed_list():
    texts = [
        (ADVOCATE_FORMAT, "Intro.\nPosition: A. B.\nDoubt: x\nArgument:\n3. a\n1. b\nDoubt: y"),
        (ADVOCATE_FORMAT, with_section(ARGUMENT, "Closing", CLOSING_121)),
        (JUDGE_FORMAT, RULING.replace("NOT JUSTIFIED", "MAYBE")),
        (
            JUDGE_FORMAT,
            with_section(RULING, "Reasons", "Lead.\n" + "\n".join(f"{n}. r" for n in range(1, 7))),
        ),
    ]
    codes = {
        p.code for fmt, text in texts for p in parse(fmt, text).errors + parse(fmt, text).warnings
    }

    assert codes and codes <= set(ERROR_CODES) | set(WARNING_CODES)
    assert not set(ERROR_CODES) & set(WARNING_CODES)


@pytest.mark.parametrize(
    "result",
    [
        parse(ADVOCATE_FORMAT, "Intro.\n" + ARGUMENT),
        parse(JUDGE_FORMAT, RULING),
        parse(JUDGE_FORMAT, RULING.replace("NOT JUSTIFIED", "MAYBE")),
        parse(ADVOCATE_FORMAT, "nothing here"),
    ],
    ids=["argument with a warning", "ruling", "invalid verdict", "no labels"],
)
def test_results_round_trip_for_storage(result):
    assert ParseResult.model_validate(result.model_dump()) == result
    assert ParseResult.model_validate_json(result.model_dump_json()) == result


@pytest.mark.parametrize(
    "result",
    [parse(ADVOCATE_FORMAT, ARGUMENT), parse(JUDGE_FORMAT, "Verdict: MAYBE")],
    ids=["with an answer", "failed, no answer"],
)
def test_loading_an_unknown_format_is_a_clear_error(result):
    stored = result.model_dump()
    stored["format_name"] = "speech"

    with pytest.raises(ValidationError, match="Unknown answer format 'speech'"):
        ParseResult.model_validate(stored)


# --- A result is the checked answer or the errors (B50) ------------------------------------


def stored(result, **changes):
    """A result as plain data, as storage would hold it, with some fields changed."""
    return {**result.model_dump(), **changes}


ERROR = {"section": "argument", "code": "wrong_count", "message": "Argument has 2 items."}
WARNING = {"section": None, "code": "text_before_first_label", "message": "Text before."}


@pytest.mark.parametrize(
    "result",
    [
        parse(ADVOCATE_FORMAT, ARGUMENT),
        parse(ADVOCATE_FORMAT, "Intro.\n" + ARGUMENT),
        parse(JUDGE_FORMAT, RULING),
        parse(JUDGE_FORMAT, RULING.replace("NOT JUSTIFIED", "MAYBE")),
        parse(ADVOCATE_FORMAT, "nothing here"),
    ],
    ids=["answer", "answer and a warning", "ruling", "errors", "errors, no labels"],
)
def test_the_valid_states_load(result):
    assert ParseResult.model_validate(stored(result)) == result


def test_errors_and_an_answer_together_are_refused():
    with pytest.raises(ValidationError, match="errors cannot also have an answer"):
        ParseResult.model_validate(stored(parse(ADVOCATE_FORMAT, ARGUMENT), errors=[ERROR]))


def test_no_errors_and_no_answer_is_refused():
    with pytest.raises(ValidationError, match="without errors must have an answer"):
        ParseResult.model_validate(stored(parse(JUDGE_FORMAT, "Verdict: MAYBE"), errors=[]))
    with pytest.raises(ValidationError, match="without errors must have an answer"):
        ParseResult(format_name="ruling")


def test_an_answer_in_the_other_format_is_refused():
    argument = parse(ADVOCATE_FORMAT, ARGUMENT)
    ruling = parse(JUDGE_FORMAT, RULING)

    with pytest.raises(ValidationError, match="in the 'argument' format"):
        ParseResult(format_name=ruling.format_name, answer=argument.answer)
    # As plain data, the answer is rebuilt with the named format, which refuses the other keys.
    with pytest.raises(ValidationError):
        ParseResult.model_validate(stored(ruling, answer=argument.data))


def test_a_code_in_the_wrong_list_is_refused():
    failed = parse(JUDGE_FORMAT, "Verdict: MAYBE")
    given = parse(ADVOCATE_FORMAT, ARGUMENT)

    with pytest.raises(ValidationError, match="is a warning code, not an error code"):
        ParseResult.model_validate(stored(failed, errors=[WARNING]))
    with pytest.raises(ValidationError, match="is an error code, not a warning code"):
        ParseResult.model_validate(stored(given, warnings=[ERROR]))


def test_parse_never_raises_on_bad_text():
    for text in ["", "   ", "Verdict:", "**", "1.", "Verdict: JUSTIFIED\nVerdict: JUSTIFIED"]:
        assert not parse(JUDGE_FORMAT, text).ok


# --- Counting verdicts ---------------------------------------------------------------------


def ruling(verdict):
    return parse(JUDGE_FORMAT, RULING.replace("NOT JUSTIFIED", verdict))


def test_plain_count():
    count = count_verdicts([ruling("JUSTIFIED"), ruling("JUSTIFIED"), ruling("NOT JUSTIFIED")])

    assert count.counts == {"JUSTIFIED": 2, "NOT JUSTIFIED": 1}
    assert count.not_given == 0
    assert str(count) == "2 justified, 1 not justified, 0 not given"


def test_failed_and_missing_rulings_are_not_dropped():
    count = count_verdicts([ruling("JUSTIFIED"), ruling("MAYBE"), None])

    assert count.counts == {"JUSTIFIED": 1, "NOT JUSTIFIED": 0}
    assert count.not_given == 2
    assert sum(count.counts.values()) + count.not_given == 3


def test_the_count_is_never_a_merged_verdict():
    count = count_verdicts([ruling("JUSTIFIED")])

    assert count.label == COUNT_LABEL == "Count of rulings (not the court's verdict)"
    assert not {"winner", "majority", "verdict"} & set(type(count).model_fields)
    assert not re.search(r"winner|majority", str(count) + count.label, re.IGNORECASE)


def test_only_rulings_can_be_counted():
    with pytest.raises(ValueError):
        count_verdicts([parse(ADVOCATE_FORMAT, ARGUMENT)])


# --- The fake client's answers always read back --------------------------------------------


async def fake_answer(model, fmt):
    pieces = [
        item
        async for item in FakeClient().stream(
            model,
            [{"role": "user", "content": "Write your answer."}],
            max_tokens=2000,
            max_reasoning_tokens=0,
            output_format=fmt,
        )
    ]
    return "".join(piece for piece in pieces if isinstance(piece, str))


@pytest.mark.parametrize("fmt", [ADVOCATE_FORMAT, JUDGE_FORMAT], ids=["argument", "ruling"])
async def test_fake_answers_always_read_back_cleanly(fmt):
    results = [parse(fmt, await fake_answer(f"fake/model-{i}", fmt)) for i in range(200)]

    for result in results:
        assert result.ok and result.errors == () and result.warnings == (), result
    if fmt is JUDGE_FORMAT:
        assert {result.data["verdict"] for result in results} == {"JUSTIFIED", "NOT JUSTIFIED"}


# --- List rules that no pack format reaches today ------------------------------------------


def test_an_empty_list_item_is_an_error():
    result = parse(ADVOCATE_FORMAT, with_section(ARGUMENT, "Argument", "\n1. a\n2. \n3. c"))

    assert not result.ok
    assert [(p.section, p.code) for p in result.errors] == [("argument", "empty_section")]
    assert result.errors[0].message == "Argument item 2 is empty."


def test_a_count_range_names_both_ends():
    # No pack section has a range set by the pack itself, so make one: 3 to 4 points.
    sections = tuple(
        replace(s, max_count=4) if s.key == "argument" else s for s in ADVOCATE_FORMAT.sections
    )
    fmt = replace(ADVOCATE_FORMAT, sections=sections)
    five = "\n" + "\n".join(f"{n}. Point {n}." for n in range(1, 6))
    result = parse(fmt, with_section(ARGUMENT, "Argument", five))

    assert [(p.section, p.code) for p in result.errors] == [("argument", "wrong_count")]
    assert result.errors[0].message == "Argument has 5 items; it needs between 3 and 4."
