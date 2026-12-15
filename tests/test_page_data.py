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
    build_characters_data,
    build_message_data,
    build_not_found_data,
    build_page_data,
    build_speakers,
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


def test_the_page_word_for_the_strongest_point_against(data):
    """#101: the page labels this part with its own word; the headings keep the format's."""
    labels = {h["key"]: h["label"] for h in data["headings"]["argument"]}
    assert labels["strongest_point_against"] == "Strongest point against you"
    assert data["words"]["section_strongest_point_against"] == "Strongest objection"
    page_words = {k for k in data["words"] if k.startswith("section_")}
    assert page_words == {"section_strongest_point_against"}  # no judge heading is renamed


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


def test_avatar_files_are_used_svg_then_png_then_jpeg(tmp_path):
    keys = [s["key"] for s in build_page_data("x", Settings())["speakers"]]
    (tmp_path / f"{keys[0]}.svg").write_text("<svg/>")
    (tmp_path / f"{keys[1]}.png").write_bytes(b"png")
    (tmp_path / f"{keys[2]}.png").write_bytes(b"png")
    (tmp_path / f"{keys[2]}.svg").write_text("<svg/>")
    (tmp_path / f"{keys[3]}.jpg").write_bytes(b"jpg")
    (tmp_path / f"{keys[4]}.jpg").write_bytes(b"jpg")
    (tmp_path / f"{keys[4]}.png").write_bytes(b"png")

    avatars = {
        s["key"]: s["avatar"]
        for s in build_page_data("x", Settings(), avatars_dir=tmp_path)["speakers"]
    }
    assert avatars[keys[0]] == f"/static/avatars/{keys[0]}.svg"
    assert avatars[keys[1]] == f"/static/avatars/{keys[1]}.png"
    assert avatars[keys[2]] == f"/static/avatars/{keys[2]}.svg"  # SVG wins
    assert avatars[keys[3]] == f"/static/avatars/{keys[3]}.jpg"  # JPEG alone
    assert avatars[keys[4]] == f"/static/avatars/{keys[4]}.png"  # PNG before JPEG
    assert sum(value is not None for value in avatars.values()) == 5


def test_a_folder_named_like_an_avatar_is_not_one(tmp_path):
    (tmp_path / "judge.svg").mkdir()
    assert find_avatar("judge", tmp_path) is None


# --- The committed pictures (#93) ---------------------------------------------------------------

# The segments a committed JPEG may hold before its image data: start of image, JFIF (APP0), the
# quantization and Huffman tables, the frame header (baseline or progressive) and the restart
# interval. Everything else is refused, above all metadata: EXIF and XMP (APP1), C2PA/JUMBF
# content credentials (APP11), IPTC (APP13), comments (COM) and every other APPn.
SOI, SOS = 0xD8, 0xDA
SOF = (0xC0, 0xC2)
ALLOWED_SEGMENTS = {0xE0, 0xDB, 0xC4, 0xDD, *SOF}
PICTURE_SIZE = 512


def jpeg_segments(data: bytes) -> list[tuple[int, bytes]]:
    """Each (marker, body) before start-of-scan, which is the last one listed."""
    assert data[:2] == bytes([0xFF, SOI]), "not a JPEG"
    found, i = [], 2
    while True:
        assert data[i] == 0xFF, f"no marker at byte {i}"
        marker = data[i + 1]
        length = int.from_bytes(data[i + 2 : i + 4], "big")
        found.append((marker, data[i + 4 : i + 2 + length]))
        if marker == SOS:
            return found
        i += 2 + length


def picture_problems(data: bytes) -> list[str]:
    """What makes a committed picture wrong: a forbidden segment, or not 512x512."""
    segments = jpeg_segments(data)
    problems = [
        f"segment {marker:02X}" for marker, _ in segments[:-1] if marker not in ALLOWED_SEGMENTS
    ]
    frames = [body for marker, body in segments if marker in SOF]
    if len(frames) != 1:
        return [*problems, "no single frame header"]
    height = int.from_bytes(frames[0][1:3], "big")
    width = int.from_bytes(frames[0][3:5], "big")
    if (width, height) != (PICTURE_SIZE, PICTURE_SIZE):
        problems.append(f"{width}x{height}")
    return problems


def sample_jpeg(*extra: tuple[int, bytes], width: int = PICTURE_SIZE) -> bytes:
    """A JPEG's segments up to start-of-scan, with extra segments after JFIF."""

    def segment(marker: int, body: bytes) -> bytes:
        return bytes([0xFF, marker]) + (len(body) + 2).to_bytes(2, "big") + body

    frame = bytes([8]) + PICTURE_SIZE.to_bytes(2, "big") + width.to_bytes(2, "big") + bytes([1])
    parts = [segment(0xE0, b"JFIF\x00"), *(segment(m, b) for m, b in extra)]
    parts += [segment(0xDB, b"\x00" * 65), segment(0xC0, frame), segment(SOS, b"\x00" * 8)]
    return bytes([0xFF, SOI]) + b"".join(parts)


def test_the_committed_avatars_are_the_seven_speakers_jpegs():
    keys = {rep.key for rep in CASE.representatives} | {judge.key for judge in CASE.judges}

    assert sorted(
        path.name for path in AVATARS_DIR.iterdir() if path.name != ".DS_Store"
    ) == sorted(f"{key}.jpg" for key in keys)


@pytest.mark.parametrize("path", sorted(AVATARS_DIR.glob("*.jpg")), ids=lambda path: path.stem)
def test_a_committed_picture_is_512_square_with_no_metadata(path):
    assert picture_problems(path.read_bytes()) == []


def test_the_picture_check_refuses_metadata_and_a_wrong_size():
    assert picture_problems(sample_jpeg()) == []
    assert picture_problems(sample_jpeg((0xE1, b"Exif\x00\x00"))) == ["segment E1"]
    assert picture_problems(sample_jpeg((0xEB, b"JP\x00\x00jumb"))) == ["segment EB"]
    assert picture_problems(sample_jpeg((0xED, b"Photoshop 3.0"))) == ["segment ED"]
    assert picture_problems(sample_jpeg((0xFE, b"a prompt"))) == ["segment FE"]
    assert picture_problems(sample_jpeg(width=1024)) == ["1024x512"]


def test_the_hearing_page_shows_every_committed_picture(data):
    for speaker in data["speakers"]:
        assert speaker["avatar"] == f"/static/avatars/{speaker['key']}.jpg"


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
    assert LABELS.typing == "typing"


# --- The shared speaker list and the Characters page's data (#93) --------------------------------

SPEAKER_FIELDS = {"key", "name", "side", "role_line", "initials", "avatar"}


def test_the_hearing_pages_speakers_keep_exactly_their_six_fields(data):
    for speaker in json.loads(json.dumps(data))["speakers"]:
        assert set(speaker) == SPEAKER_FIELDS  # no description on the hearing page


def test_the_hearing_page_uses_the_shared_speaker_list(data):
    assert data["speakers"] == build_speakers()


def test_the_characters_groups_are_each_seat_then_the_judges():
    groups = build_characters_data()["groups"]

    seats = [seat.value for seat in CASE.seats]
    assert [g["side"] for g in groups] == [*seats, "judge"]
    assert [g["words_key"] for g in groups] == [f"filter_{s}" for s in seats] + ["filter_judges"]
    assert [g["heading"] for g in groups] == [
        LABELS.filter_defense,
        LABELS.filter_prosecution,
        LABELS.filter_judges,
    ]
    assert [len(g["speakers"]) for g in groups] == [2, 2, 3]


def test_the_characters_speakers_are_the_shared_list_plus_a_description():
    groups = build_characters_data()["groups"]
    speakers = [speaker for group in groups for speaker in group["speakers"]]
    descriptions = {rep.key: rep.description for rep in CASE.representatives}
    descriptions |= {judge.key: judge.description for judge in CASE.judges}

    assert [{k: s[k] for k in SPEAKER_FIELDS} for s in speakers] == build_speakers()
    for speaker in speakers:
        assert set(speaker) == SPEAKER_FIELDS | {"description"}
        assert speaker["description"] == descriptions[speaker["key"]]


def test_a_judges_character_has_its_label_and_the_thinker_line():
    judges = build_characters_data()["groups"][-1]["speakers"]
    for judge, speaker in zip(CASE.judges, judges, strict=True):
        assert speaker["name"] == judge.label
        assert speaker["role_line"] == f"Judge profile based on {judge.thinker}"


def test_the_characters_page_with_no_pictures_has_initials(tmp_path):
    groups = build_characters_data(avatars_dir=tmp_path)["groups"]
    for speaker in (s for group in groups for s in group["speakers"]):
        assert speaker["avatar"] is None and speaker["initials"]


def test_the_owners_characters_words_are_exact():
    assert LABELS.characters_title == "Characters"
    assert LABELS.characters_card_title == "Characters"
    assert LABELS.characters_card_text == (
        "Meet the four advocates and the three judges before you start a hearing."
    )
    assert LABELS.characters_card_button == "Meet the characters"
