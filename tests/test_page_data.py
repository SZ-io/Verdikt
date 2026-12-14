"""The hearing page's data (verdikt.page) and its words (labels.py), from the page spec (#68)."""

import json
from dataclasses import asdict, fields

import pytest

import verdikt.page
from verdikt.answers import COUNT_LABEL
from verdikt.case import CASE
from verdikt.config import Settings
from verdikt.labels import LABELS
from verdikt.outputs import ADVOCATE_FORMAT, JUDGE_FORMAT
from verdikt.page import (
    AVATARS_DIR,
    build_message_data,
    build_not_found_data,
    build_page_data,
    initials_for,
    not_found_text,
)
from verdikt.page.avatars import find_avatar


@pytest.fixture
def data():
    return build_page_data("abc123", Settings())


def advocates_in_case_order():
    return [rep for seat in CASE.seats for rep in CASE.representatives_for(seat)]


# --- Words --------------------------------------------------------------------------------------


def test_the_connection_lost_words_never_claim_a_restart():
    # The page cannot know why a stream closed for good, so it must not say the site restarted.
    words = " ".join(
        [
            LABELS.banner_connection_title,
            LABELS.banner_connection_body,
            LABELS.status_connection_lost,
        ]
    ).lower()
    assert "restart" not in words
    assert LABELS.announce_connection_lost.lower().count("restart") == 0


def test_every_word_is_a_non_empty_string():
    for field in fields(LABELS):
        value = getattr(LABELS, field.name)
        assert isinstance(value, str) and value.strip(), field.name


def test_the_seven_state_labels_are_different():
    states = [getattr(LABELS, f"state_{name}") for name in STATES]
    assert len(set(states)) == 7


STATES = ("waiting", "speaking", "retrying", "done", "failed", "not_given", "stopped")


# --- The page data ------------------------------------------------------------------------------


def test_the_public_names_import_from_the_package():
    for name in ("build_page_data", "build_not_found_data", "find_avatar", "initials_for"):
        assert hasattr(verdikt.page, name)


def test_speakers_follow_the_case_order_advocates_by_seat_then_judges(data):
    expected = [rep.key for rep in advocates_in_case_order()] + [j.key for j in CASE.judges]
    assert [s["key"] for s in data["speakers"]] == expected
    assert data["seats"] == [seat.value for seat in CASE.seats]


def test_advocates_carry_their_case_data(data):
    by_key = {s["key"]: s for s in data["speakers"]}
    for rep in CASE.representatives:
        speaker = by_key[rep.key]
        assert speaker["name"] == rep.name
        assert speaker["side"] == rep.seat.value
        assert speaker["role_line"] == rep.role_line


def test_judges_carry_their_label_and_a_subtitle_from_the_thinker(data):
    by_key = {s["key"]: s for s in data["speakers"]}
    for judge in CASE.judges:
        speaker = by_key[judge.key]
        assert speaker["name"] == judge.label
        assert speaker["side"] == "judge"
        assert speaker["role_line"] == f"{LABELS.judge_subtitle} {judge.thinker}"


def test_headings_equal_the_output_formats(data):
    for name, fmt in (("argument", ADVOCATE_FORMAT), ("ruling", JUDGE_FORMAT)):
        assert data["headings"][name] == [
            {"key": s.key, "label": s.label, "is_list": s.is_list} for s in fmt.sections
        ]
    assert [h["is_list"] for h in data["headings"]["ruling"]].count(True) == 1  # the reasons


def test_the_count_label(data):
    assert data["count_label"] == COUNT_LABEL == "Count of rulings (not the court's verdict)"


def test_demo_flag_and_events_url(data, monkeypatch):
    assert data["demo"] is True
    assert data["events_url"] == "/hearings/abc123/events"
    monkeypatch.setenv("OPENROUTER_API_KEY", "a-key")
    assert build_page_data("abc123", Settings())["demo"] is False


def test_the_words_are_every_label(data):
    assert data["words"] == asdict(LABELS)


def test_every_seat_has_its_filter_word():
    # The speaker filter (#73) draws one button per entry in "filters", worded filter_<key>.
    names = {field.name for field in fields(LABELS)}
    for seat in CASE.seats:
        assert f"filter_{seat.value}" in names, seat
    assert {"filter_label", "filter_everyone", "filter_judges"} <= names


def test_the_filters_are_everyone_each_seat_then_judges(data):
    assert data["filters"] == ["everyone", *(seat.value for seat in CASE.seats), "judges"]


def test_every_filter_has_a_word(data):
    for key in data["filters"]:
        assert data["words"][f"filter_{key}"], key


def test_the_data_is_plain_json(data):
    assert json.loads(json.dumps(data)) == data


def test_the_not_found_data_follows_the_storage_state():
    # storage off or error: saved=False; storage on: saved=True (design D4, B135)
    assert build_not_found_data(saved=False) == {
        "title": LABELS.not_found_title,
        "body": LABELS.not_found_body,
        "home_url": "/",
    }
    assert build_not_found_data(saved=True) == {
        "title": LABELS.not_found_title,
        "body": LABELS.not_found_body_saved,
        "home_url": "/",
    }
    assert not_found_text(saved=True) == LABELS.not_found_body_saved
    assert not_found_text(saved=False) == LABELS.not_found_body


def test_the_saved_not_found_text_does_not_say_memory():
    assert "memory" not in LABELS.not_found_body_saved.lower()
    assert "restart" not in LABELS.not_found_body_saved.lower()


def test_the_in_memory_not_found_text_is_unchanged():
    # A guard: with storage off the site says exactly what it said before #84.
    assert LABELS.not_found_body == (
        "No hearing with that id. Hearings are kept in memory only, so it may have been "
        "dropped or lost when the site restarted."
    )


def test_the_message_data():
    assert build_message_data("T", "B") == {"title": "T", "body": "B", "home_url": "/"}


# --- Avatars and initials -----------------------------------------------------------------------


def test_initials_two_letters_per_advocate_one_per_judge(data):
    by_key = {s["key"]: s for s in data["speakers"]}
    for rep in CASE.representatives:
        words = rep.name.split()
        assert by_key[rep.key]["initials"] == (words[0][0] + words[-1][0]).upper()
        assert len(by_key[rep.key]["initials"]) == 2
    for judge in CASE.judges:
        initials = by_key[judge.key]["initials"]
        assert len(initials) == 1 and initials.isupper()
        assert judge.label.split("—")[0].split()[1] == initials


def test_initials_of_a_one_word_name():
    assert initials_for("plato") == "P"


def test_no_avatar_files_means_initials(tmp_path):
    data = build_page_data("x", Settings(), avatars_dir=tmp_path)
    assert all(speaker["avatar"] is None for speaker in data["speakers"])


def test_avatar_files_are_used_svg_before_png(tmp_path):
    first, second, third = (s["key"] for s in build_page_data("x", Settings())["speakers"][:3])
    (tmp_path / f"{first}.svg").write_text("<svg/>")
    (tmp_path / f"{second}.png").write_bytes(b"png")
    (tmp_path / f"{third}.png").write_bytes(b"png")
    (tmp_path / f"{third}.svg").write_text("<svg/>")

    avatars = {
        s["key"]: s["avatar"]
        for s in build_page_data("x", Settings(), avatars_dir=tmp_path)["speakers"]
    }
    assert avatars[first] == f"/static/avatars/{first}.svg"
    assert avatars[second] == f"/static/avatars/{second}.png"
    assert avatars[third] == f"/static/avatars/{third}.svg"  # SVG wins
    assert sum(value is not None for value in avatars.values()) == 3


def test_a_folder_named_like_an_avatar_is_not_one(tmp_path):
    (tmp_path / "judge.svg").mkdir()
    assert find_avatar("judge", tmp_path) is None


def test_no_avatar_folder_is_committed():
    # Added by the owner later; an empty folder would need a placeholder file the page-file
    # checks refuse. Delete this test when the first avatar is added.
    assert not AVATARS_DIR.exists()


def test_the_export_url(data):
    assert data["export_url"] == "/hearings/abc123/export.json"
    assert data["words"]["export_link"] == LABELS.export_link


# --- The past hearings page's words (#85) ------------------------------------------------------


def test_every_end_state_has_a_word_and_crashed_is_one():
    from verdikt.runner import RunState

    words = asdict(LABELS)
    for state in RunState:
        if state is RunState.RUNNING:
            assert f"run_state_{state.value}" not in words
        else:
            assert words[f"run_state_{state.value}"]
    assert LABELS.run_state_crashed == "Crashed"


def test_the_owners_texts_for_the_past_hearings_are_exact():
    assert LABELS.past_unavailable_title == "Past hearings aren't available"
    assert LABELS.past_unavailable_body == (
        "The database isn't available at the moment, so past hearings can't be shown. "
        "You can still start a new hearing."
    )
    assert LABELS.past_card_title == "Past hearings"
    assert LABELS.past_card_home == (
        "Open a hearing that already ran: read its arguments and rulings, or download it."
    )
    assert LABELS.past_card_hearing == "See this hearing next to the others that ran on this site."
    assert LABELS.past_card_button == "Browse past hearings"
    assert LABELS.past_out_of_range_title == "No hearings on this page"
    assert LABELS.past_empty_title == "No saved hearings yet"
    assert LABELS.past_no_count == "no count"


def test_the_typing_word_is_exact():
    """The owner's word for a speaker that has started but written nothing yet (#90)."""
    assert LABELS.typing == "typing…"
