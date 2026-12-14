import dataclasses
import re
from collections.abc import Iterator
from enum import Enum
from pathlib import Path

import pytest

from verdikt.answers import sentence_count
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


# The one text in case.py that is not from the pack (#93): a short neutral description per
# speaker, for visitors. CLAUDE.md names this exception; no prompt reads it (test_prompts.py).
PUBLIC_FIELDS = frozenset({"description"})


def skips_pack_check(name: str) -> bool:
    """A field the pack-match check skips: a code-only key id, or a public description."""
    return name == "key" or name.endswith("_key") or name in PUBLIC_FIELDS


def canonical_texts(value: object, path: str = "CASE") -> Iterator[tuple[str, str]]:
    """Yield (path, text) for every string in the case, except the skipped fields."""
    if isinstance(value, str):
        yield path, value
    elif isinstance(value, tuple):
        for index, item in enumerate(value):
            yield from canonical_texts(item, f"{path}[{index}]")
    elif dataclasses.is_dataclass(value):
        for field in dataclasses.fields(value):
            if not skips_pack_check(field.name):
                yield from canonical_texts(getattr(value, field.name), f"{path}.{field.name}")
    elif not isinstance(value, Enum):
        raise TypeError(f"{path}: unexpected type {type(value).__name__}")


TEXTS = list(canonical_texts(CASE))


def pack_section(heading_end: str) -> str:
    """The pack text under the one heading that ends with `heading_end`, up to the next
    heading of the same or a higher level."""
    lines = PACK.splitlines()
    starts = [
        i for i, line in enumerate(lines) if line.startswith("#") and line.endswith(heading_end)
    ]
    assert len(starts) == 1, f"expected one heading ending with {heading_end!r}"
    start = starts[0]
    level = len(lines[start]) - len(lines[start].lstrip("#"))
    end = next(
        (
            i
            for i in range(start + 1, len(lines))
            if lines[i].startswith("#") and len(lines[i]) - len(lines[i].lstrip("#")) <= level
        ),
        len(lines),
    )
    return "\n".join(lines[start + 1 : end])


def assert_in_order(section: str, needles: list[str], where: str) -> None:
    """Each needle is found in the section, each one after the one before it."""
    position = -1
    for needle in needles:
        found = section.find(needle, position + 1)
        assert found != -1, f"{where}: not found after the previous item: {needle[:60]!r}"
        position = found


def numbered(items: tuple[str, ...]) -> list[str]:
    """The items as the pack writes them in a numbered list: '1. text', '2. text', ..."""
    return [f"{number}. {item}" for number, item in enumerate(items, start=1)]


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


@pytest.mark.parametrize(
    ("heading", "items"),
    [
        ("Agreed factual record", CASE.agreed_facts),
        ("Open questions", CASE.open_questions),
        ("Rules for using evidence", CASE.evidence_rules),
    ],
    ids=["agreed_facts", "open_questions", "evidence_rules"],
)
def test_numbered_lists_match_their_own_pack_section_in_order(heading, items):
    assert_in_order(pack_section(heading), numbered(items), heading)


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


ADVOCATE_LABELS = {
    "task": "Task",
    "background": "Background",
    "values": "Values",
    "key_evidence": "Key evidence to stress",
    "how_to_argue": "How to argue",
    "must_admit": "Must admit",
    "blind_spots": "Blind spots",
    "tone": "Tone",
    "must_not": "Must not",
}


@pytest.mark.parametrize("rep", CASE.representatives, ids=lambda rep: rep.key)
def test_every_advocate_part_follows_its_own_label_in_its_own_asset_section(rep):
    section = pack_section(f"Advocate profile: {rep.name}")

    assert f"*{rep.role_line}*" in section, f"{rep.key}.role_line"
    labelled = [f"**{label}** {getattr(rep, part)}" for part, label in ADVOCATE_LABELS.items()]
    assert_in_order(section, labelled, rep.key)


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


@pytest.mark.parametrize("judge", CASE.judges, ids=lambda judge: judge.key)
def test_every_judge_part_sits_in_its_own_asset_section_in_order(judge):
    section = pack_section(f"Judge profile: {judge.label}")

    rows = [
        line
        for line in section.splitlines()
        if line.startswith("| **") and not line.startswith("| **BOOK**")
    ]
    assert [[cell.strip() for cell in row.strip("|").split("|")] for row in rows] == [
        [f"**{book.title}**", book.takeaway] for book in judge.books
    ], f"{judge.key}.books"

    assert_in_order(section, numbered(judge.questions), f"{judge.key}.questions")
    assert_in_order(
        section,
        [
            f"**Main focus** {judge.main_focus}",
            f"**What matters most** {judge.what_matters_most}",
            f"**Limits** {judge.limits}",
            f"**Your ruling** {judge.ruling}",
        ],
        judge.key,
    )


# --- Public descriptions (#93) -------------------------------------------------------------

SPEAKERS = (*CASE.representatives, *CASE.judges)
# The advocate's lines written as instructions to the model; a description shares no wording.
INSTRUCTION_PARTS = ("must_admit", "blind_spots", "must_not")
RUN = 6  # consecutive words


def field_names(value: object) -> set[str]:
    """Every dataclass field name anywhere in the value."""
    if isinstance(value, tuple):
        return set().union(*(field_names(item) for item in value))
    if dataclasses.is_dataclass(value):
        names = {field.name for field in dataclasses.fields(value)}
        for field in dataclasses.fields(value):
            names |= field_names(getattr(value, field.name))
        return names
    return set()


def word_runs(text: str, size: int = RUN) -> set[tuple[str, ...]]:
    """Every run of `size` consecutive words, lowercased, punctuation dropped."""
    words = re.findall(r"[\w’']+", text.lower())
    return {tuple(words[i : i + size]) for i in range(len(words) - size + 1)}


def shared_wording(description: str, rep) -> list[str]:
    """The instruction parts that share a run of RUN words with the description."""
    return [
        part for part in INSTRUCTION_PARTS if word_runs(description) & word_runs(getattr(rep, part))
    ]


def test_only_the_key_ids_and_the_description_skip_the_pack_check():
    skipped = {name for name in field_names(CASE) if skips_pack_check(name)}

    assert skipped == {"key", "deceased_key", "description"}


def test_without_the_exemption_the_descriptions_fail_the_pack_check():
    # The exemption is what lets the descriptions in: none of them is pack text.
    assert all(speaker.description not in PACK for speaker in SPEAKERS)


@pytest.mark.parametrize("speaker", SPEAKERS, ids=lambda speaker: speaker.key)
def test_every_speaker_has_a_description_of_one_or_two_sentences(speaker):
    assert speaker.description.strip()
    assert 1 <= sentence_count(speaker.description) <= 2


@pytest.mark.parametrize("rep", CASE.representatives, ids=lambda rep: rep.key)
def test_a_description_shares_no_wording_with_the_instruction_lines(rep):
    assert shared_wording(rep.description, rep) == []


def test_the_wording_check_catches_a_copied_phrase():
    rep = CASE.representatives[0]
    copied = " ".join(rep.must_admit.split()[:RUN])

    assert shared_wording(f"{rep.description} {copied}.", rep) == ["must_admit"]
    assert shared_wording(" ".join(rep.must_admit.split()[: RUN - 1]), rep) == []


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
