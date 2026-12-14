"""The past hearings page (#85): the page check, each row's text, the page data, and the route.

The store's own list is tested in test_storage.py. Every database here is a SQLite file in
tmp_path; no test opens a Postgres connection.
"""

import json
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import pytest

from verdikt.answers import COUNT_LABEL, VerdictCount
from verdikt.case import CASE
from verdikt.labels import LABELS
from verdikt.page import (
    MAX_PAGE,
    PAGE_SIZE,
    PastKind,
    build_past_data,
    cost_text,
    count_text,
    money,
    page_url,
    parse_page,
    started_text,
)

STARTED = datetime(2026, 12, 13, 8, 15, 6, tzinfo=UTC)


@dataclass(frozen=True)
class Summary:
    """A stand-in for verdikt.storage.HearingSummary, with the fields the page reads."""

    id: str = "a" * 32
    created_at: datetime = STARTED
    state: str = "finished"
    mode: str = "multi"
    simulated: bool = False
    total_cost_usd: float | None = 0.0123
    cost_complete: bool | None = True
    counts: dict[str, int] | None = None
    not_given: int | None = None


# --- The page check (design D2) -----------------------------------------------------------------


def test_no_page_is_page_one():
    assert parse_page(None) == 1


@pytest.mark.parametrize("raw", ["1", "2", "20", "999", str(MAX_PAGE)])
def test_valid_page_numbers(raw):
    assert parse_page(raw) == int(raw)


@pytest.mark.parametrize(
    "raw",
    [
        "0",
        "-1",
        "+1",
        "abc",
        "1.5",
        "01",
        "",
        " 1",
        "1 ",
        "١",
        "1e3",
        "9" * 5000,
        str(MAX_PAGE + 1),
    ],
)
def test_anything_else_is_not_a_page(raw):
    assert parse_page(raw) is None


def test_the_cap_and_the_page_size():
    assert (PAGE_SIZE, MAX_PAGE) == (20, 1000)


def test_page_one_has_no_query():
    assert page_url(1) == "/hearings"
    assert page_url(2) == "/hearings?page=2"


# --- Row text (design D5, D6) -------------------------------------------------------------------


def test_the_count_follows_the_case_order_with_not_given():
    first, second = CASE.charge_sheet.allowed_verdicts

    text = count_text({second: 1, first: 2}, 0)

    assert text == f"2 {first.lower()}, 1 {second.lower()}, 0 {LABELS.count_not_given}"


def test_no_count():
    assert count_text(None, None) == "no count"


@pytest.mark.parametrize(
    ("usd", "text"),
    [(0, "$0.00"), (0.0042, "$0.0042"), (0.0123, "$0.01"), (0.125, "$0.13"), (1.5, "$1.50")],
)
def test_money_matches_the_hearing_pages_format(usd, text):
    assert money(usd) == text


def test_simulated_wins_over_a_total():
    assert cost_text(Summary(simulated=True, total_cost_usd=3.0)) == "simulated"


def test_a_complete_cost():
    assert cost_text(Summary()) == "$0.01"


def test_a_partial_cost():
    assert cost_text(Summary(cost_complete=False)) == "$0.01 (partial)"


def test_no_total():
    assert cost_text(Summary(total_cost_usd=None, cost_complete=None)) == "none recorded"


def test_the_start_time_in_utc():
    assert started_text(STARTED) == ("2026-12-13 08:15", "2026-12-13T08:15:06+00:00")


def test_a_start_time_in_another_zone_is_shown_in_utc():
    local = STARTED.astimezone(timezone(timedelta(hours=2)))

    assert started_text(local) == ("2026-12-13 08:15", "2026-12-13T08:15:06+00:00")


# --- The page data (design D4) ------------------------------------------------------------------


def test_a_list_row():
    first, second = CASE.charge_sheet.allowed_verdicts
    summary = Summary(state="crashed", mode="single", counts={first: 2, second: 1}, not_given=0)

    data = build_past_data(PastKind.LIST, rows=[summary])

    assert data["kind"] == "list"
    assert data["count_label"] == COUNT_LABEL
    assert data["message"] is None
    [row] = data["rows"]
    assert row == {
        "url": f"/hearings/{'a' * 32}",
        "started": "2026-12-13 08:15",
        "datetime": "2026-12-13T08:15:06+00:00",
        "open_label": "Open the hearing that started 2026-12-13 08:15 UTC",
        "mode": LABELS.mode_single,
        "state": "Crashed",
        "state_key": "crashed",
        "count": count_text({first: 2, second: 1}, 0),
        "cost": "$0.01",
    }


def test_paging_links():
    first = build_past_data(PastKind.LIST, rows=[Summary()], page=1, has_older=True)
    middle = build_past_data(PastKind.LIST, rows=[Summary()], page=2, has_older=True)
    last = build_past_data(PastKind.LIST, rows=[Summary()], page=3, has_older=False)

    assert (first["newer_url"], first["older_url"]) == (None, "/hearings?page=2")
    assert (middle["newer_url"], middle["older_url"]) == ("/hearings", "/hearings?page=3")
    assert (last["newer_url"], last["older_url"]) == ("/hearings?page=2", None)


@pytest.mark.parametrize(
    ("kind", "title", "link_url", "link_label"),
    [
        (PastKind.EMPTY, "No saved hearings yet", "/", LABELS.home),
        (PastKind.OUT_OF_RANGE, "No hearings on this page", "/hearings", LABELS.past_first_page),
        (PastKind.UNAVAILABLE, "Past hearings aren't available", "/", LABELS.home),
    ],
)
def test_each_message(kind, title, link_url, link_label):
    data = build_past_data(kind, rows=[Summary()], page=2, has_older=True)

    assert data["message"]["title"] == title
    assert (data["message"]["link_url"], data["message"]["link_label"]) == (link_url, link_label)
    assert data["rows"] == []
    assert data["newer_url"] is None and data["older_url"] is None


def test_the_data_holds_no_seed_or_model_and_is_plain_json():
    first, _ = CASE.charge_sheet.allowed_verdicts
    data = build_past_data(PastKind.LIST, rows=[Summary(counts={first: 3}, not_given=0)])

    text = json.dumps(data)
    [row] = data["rows"]

    assert "seed" not in text
    assert set(row) == {
        "url",
        "started",
        "datetime",
        "open_label",
        "mode",
        "state",
        "state_key",
    } | {
        "count",
        "cost",
    }
    assert row["mode"] == LABELS.mode_multi  # the mode's word, never a model id


# --- The shared wording fixture (design D5) -----------------------------------------------------

WORDING = json.loads(
    (Path(__file__).parent / "data" / "count-wording.json").read_text(encoding="utf-8")
)


def test_the_fixtures_verdicts_are_the_cases():
    assert tuple(WORDING["verdicts"]) == CASE.charge_sheet.allowed_verdicts


@pytest.mark.parametrize("case", WORDING["counts"], ids=lambda c: c["text"])
def test_the_server_writes_each_shared_count_as_the_hearing_page_does(case):
    assert count_text(case["counts"], case["not_given"]) == case["text"]
    assert str(VerdictCount(counts=case["counts"], not_given=case["not_given"])) == case["text"]


@pytest.mark.parametrize("case", WORDING["money"], ids=lambda c: c["text"])
def test_the_server_writes_each_shared_amount_as_the_hearing_page_does(case):
    assert money(case["usd"]) == case["text"]
