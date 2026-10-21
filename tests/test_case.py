import dataclasses
from collections.abc import Iterator
from enum import Enum
from pathlib import Path

import pytest

from verdikt.case import CASE, Seat

DOSSIER = (Path(__file__).parents[1] / "docs" / "case-dossier.md").read_text(encoding="utf-8")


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


def test_the_case_has_texts_to_check():
    assert len(TEXTS) > 30


@pytest.mark.parametrize(("path", "text"), TEXTS, ids=[path for path, _ in TEXTS])
def test_text_appears_word_for_word_in_the_dossier(path, text):
    assert text, f"{path} is empty"
    assert text in DOSSIER, f"{path} does not match the dossier"


def test_roster_has_four_representatives_two_per_seat():
    assert len(CASE.representatives) == 4
    assert set(CASE.seats) == {Seat.PROSECUTION, Seat.DEFENSE}
    for seat in CASE.seats:
        assert len(CASE.representatives_for(seat)) == 2


def test_roster_has_three_judges():
    assert len(CASE.judges) == 3


def test_there_are_five_agreed_facts():
    assert len(CASE.agreed_facts) == 5


def test_keys_are_unique():
    keys = [rep.key for rep in CASE.representatives] + [judge.key for judge in CASE.judges]
    assert len(keys) == len(set(keys))


def test_case_data_is_immutable():
    with pytest.raises(dataclasses.FrozenInstanceError):
        CASE.issue = "changed"  # type: ignore[misc]
    assert isinstance(CASE.agreed_facts, tuple)


def test_judge_name_is_spelled_as_we_author_it():
    """The dossier's heading says "Aaron"; the name we use everywhere else is "Aharon"."""
    names = [judge.name for judge in CASE.judges]
    assert "Aharon Barak" in names
    assert not any("Aaron" in name for name in names)


def test_the_deceased_is_recorded_by_key_and_matches_the_dossier():
    deceased = CASE.deceased_representative

    assert deceased is not None
    assert deceased.key == CASE.charge_sheet.deceased_key
    assert deceased.name == CASE.charge_sheet.deceased  # the charge sheet copies the dossier


def test_no_deceased_representative_when_they_are_not_on_the_roster():
    deceased = CASE.deceased_representative
    without = dataclasses.replace(
        CASE, representatives=tuple(r for r in CASE.representatives if r != deceased)
    )

    assert without.deceased_representative is None
