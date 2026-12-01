import dataclasses
from collections.abc import Iterator
from enum import Enum
from pathlib import Path

import pytest

from verdikt.case import CASE, Seat

DOCS = Path(__file__).parents[1] / "docs"
PACK = (DOCS / "case-pack.md").read_text(encoding="utf-8")

PROFILE_PARTS = (
    "role_line",
    "task",
    "background",
    "values",
    "key_evidence",
    "how_to_argue",
    "must_admit",
    "blind_spots",
    "tone",
    "must_not",
)


def canonical_texts(value: object, path: str = "CASE") -> Iterator[tuple[str, str]]:
    """Yield (path, text) for every string in the case, except the code-only key ids."""
    if isinstance(value, str):
        yield path, value
    elif isinstance(value, tuple):
        for index, item in enumerate(value):
            yield from canonical_texts(item, f"{path}[{index}]")
    elif dataclasses.is_dataclass(value):
        for field in dataclasses.fields(value):
            if field.name != "key" and not field.name.endswith("_key"):
                yield from canonical_texts(getattr(value, field.name), f"{path}.{field.name}")
    elif not isinstance(value, Enum):
        raise TypeError(f"{path}: unexpected type {type(value).__name__}")


TEXTS = list(canonical_texts(CASE))


# --- The pack is the only source -----------------------------------------------------------


def test_the_case_has_texts_to_check():
    assert len(TEXTS) > 100


@pytest.mark.parametrize(("path", "text"), TEXTS, ids=[path for path, _ in TEXTS])
def test_text_appears_word_for_word_in_the_pack(path, text):
    assert text, f"{path} is empty"
    assert text in PACK, f"{path} does not match the case pack"


def test_the_draft_dossier_is_gone():
    assert not (DOCS / "case-dossier.md").exists()


@pytest.mark.parametrize(
    "reserved",
    [
        "Tribunal",
        "Run each of the four advocates separately",
        "Required advocate output",
        "Required judge output",
    ],
)
def test_texts_reserved_for_later_changes_are_not_stored(reserved):
    assert not any(reserved in text for _, text in TEXTS)


# --- Charge sheet, facts and rules ---------------------------------------------------------


def test_charge_sheet_values():
    sheet = CASE.charge_sheet

    assert sheet.case_id == "TRB-JS-001"
    assert sheet.title == "The killing of Daenerys Targaryen"
    assert sheet.defendant == "Jon Snow (Aegon Targaryen)"
    assert sheet.deceased == "Daenerys Targaryen"


def test_exactly_two_allowed_verdicts():
    assert CASE.charge_sheet.allowed_verdicts == ("JUSTIFIED", "NOT JUSTIFIED")


def test_eight_agreed_facts_in_the_pack_order():
    facts = CASE.agreed_facts

    assert len(facts) == 8
    assert facts[0].startswith("Daenerys had claimed the Iron Throne")
    assert facts[-1].startswith("Earlier, Daenerys had freed enslaved people")


def test_six_open_questions_and_five_evidence_rules():
    assert len(CASE.open_questions) == 6
    assert len(CASE.evidence_rules) == 5


def test_evidence_texts_are_present():
    for text in (CASE.note_to_judges, CASE.not_allowed_as_evidence, CASE.evidence_basis):
        assert text and text in PACK


def test_about_the_judges_replaces_the_disclaimer():
    assert CASE.about_the_judges.startswith(
        "Each judge profile turns ideas from specific books into working rules"
    )
    assert not hasattr(CASE, "disclaimer")


# --- Advocates -----------------------------------------------------------------------------


def test_roster_has_four_advocates_two_per_seat_in_the_pack_order():
    assert [rep.name for rep in CASE.representatives] == [
        "Jon Snow",
        "Tyrion Lannister",
        "Daenerys Targaryen",
        "Grey Worm",
    ]
    assert set(CASE.seats) == {Seat.PROSECUTION, Seat.DEFENSE}
    for seat in CASE.seats:
        assert len(CASE.representatives_for(seat)) == 2


@pytest.mark.parametrize("rep", CASE.representatives, ids=lambda rep: rep.key)
def test_every_advocate_profile_part_is_filled(rep):
    for part in PROFILE_PARTS:
        assert getattr(rep, part).strip(), f"{rep.key}.{part} is empty"


def test_the_deceased_is_recorded_by_key_and_matches_the_charge_sheet():
    deceased = CASE.deceased_representative

    assert deceased is not None
    assert deceased.key == CASE.charge_sheet.deceased_key
    assert deceased.name == CASE.charge_sheet.deceased


def test_no_deceased_representative_when_they_are_not_on_the_roster():
    deceased = CASE.deceased_representative
    without = dataclasses.replace(
        CASE, representatives=tuple(r for r in CASE.representatives if r != deceased)
    )

    assert without.deceased_representative is None


# --- Judges --------------------------------------------------------------------------------


def test_three_judges_with_their_labels_and_thinkers_in_order():
    assert [(judge.label, judge.thinker) for judge in CASE.judges] == [
        ("Judge A — Duty and Right", "Kant"),
        ("Judge B — Harm and Liberty", "Mill"),
        ("Judge C — Power and Responsibility", "Arendt"),
    ]


@pytest.mark.parametrize("judge", CASE.judges, ids=lambda judge: judge.key)
def test_each_judge_has_three_books_and_five_questions(judge):
    assert len(judge.books) == 3
    for book in judge.books:
        assert book.title.strip() and book.takeaway.strip()
    assert len(judge.questions) == 5


# --- Shape ---------------------------------------------------------------------------------


def test_keys_are_unique():
    keys = [rep.key for rep in CASE.representatives] + [judge.key for judge in CASE.judges]
    assert len(keys) == len(set(keys))


def test_case_data_is_immutable():
    with pytest.raises(dataclasses.FrozenInstanceError):
        CASE.agreed_facts = ()  # type: ignore[misc]
    with pytest.raises(dataclasses.FrozenInstanceError):
        CASE.charge_sheet.question = "changed"  # type: ignore[misc]
    for value in (CASE.agreed_facts, CASE.open_questions, CASE.evidence_rules, CASE.judges):
        assert isinstance(value, tuple)
