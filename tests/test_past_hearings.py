"""The past hearings page (#85): the page check, each row's text, the page data, and the route.

The store's own list is tested in test_storage.py. Every database here is a SQLite file in
tmp_path; no test opens a Postgres connection.
"""

import asyncio
import dataclasses
import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import pytest
from markupsafe import escape
from test_hearing_page import rules_in
from test_runner import settings
from test_storage import at, cut_hearing, failed_hearing, finished_hearing, save_many
from test_stream import (
    Request,
    edit_rows,
    held_judges,
    serve,  # noqa: F401 (a fixture: a fresh runner and storage state on the app)
    start,
    store,  # noqa: F401 (a fixture: a store on a SQLite file in tmp_path)
    store_url,  # noqa: F401 (a fixture: that store's URL)
)

from verdikt.answers import COUNT_LABEL, VerdictCount
from verdikt.case import CASE
from verdikt.labels import LABELS
from verdikt.main import RETRY_AFTER_S
from verdikt.page import (
    MAX_PAGE,
    PAGE_SIZE,
    PastKind,
    build_past_data,
    cost_text,
    count_text,
    kind_text,
    money,
    page_url,
    parse_page,
    started_text,
)
from verdikt.storage import StorageState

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


def test_an_offline_hearing_has_no_cost_whatever_its_total():
    assert cost_text(Summary(simulated=True, total_cost_usd=3.0)) == "no cost"


@pytest.mark.parametrize(
    ("summary", "text"),
    [
        (Summary(simulated=True), "Offline"),
        (Summary(simulated=True, mode="single"), "Offline"),
        (Summary(mode="multi"), "Real · Multi-model"),
        (Summary(mode="single"), "Real · Single-model"),
    ],
)
def test_the_kind_of_each_row(summary, text):
    assert kind_text(summary) == text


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
        "kind": "Real · Single-model",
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
        (PastKind.EMPTY, "No saved hearings yet", None, None),
        (PastKind.OUT_OF_RANGE, "No hearings on this page", "/hearings", LABELS.past_first_page),
        (PastKind.UNAVAILABLE, "Past hearings aren't available", None, None),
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
        "kind",
        "state",
        "state_key",
    } | {
        "count",
        "cost",
    }
    assert row["kind"] == "Real · Multi-model"  # the mode's word, never a model id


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


# --- The route (design D1, D2) ------------------------------------------------------------------


async def get(path: str) -> tuple[int, dict, str]:
    async with Request("GET", path) as reply:
        body = (await reply.body_bytes()).decode()
    return reply.status, reply.headers, body


def listed_ids(html: str) -> list[str]:
    """The hearing ids the table links to, in order."""
    return re.findall(r'<td class="past-open"[^>]*><a [^>]*href="/hearings/([0-9a-f]{32})"', html)


def message_of(html: str) -> str:
    [title] = re.findall(r"<h1>(.*?)</h1>", html)
    return title


class Spy:
    """Wraps a store's summaries to count the calls."""

    def __init__(self, watched):
        self.calls = 0
        self._summaries = watched.summaries

    def __call__(self, **kwargs):
        self.calls += 1
        return self._summaries(**kwargs)


@pytest.fixture
def spied(store, monkeypatch):  # noqa: F811
    spy = Spy(store)
    monkeypatch.setattr(store, "summaries", spy)
    return spy


async def test_saved_hearings_are_listed_newest_first(serve, store):  # noqa: F811
    serve(store=store)
    ids = await save_many(store, 3)

    status, headers, html = await get("/hearings")

    assert status == 200 and headers["content-type"].startswith("text/html")
    assert listed_ids(html) == ids[::-1]
    assert f"<h1>{LABELS.past_title}</h1>" in html
    assert f"<title>{LABELS.past_title} · {LABELS.site_name}</title>" in html


async def test_every_end_state_and_its_row_text(serve, store):  # noqa: F811
    serve(store=store)
    hearings = [
        await finished_hearing(),
        await failed_hearing(),
        await cut_hearing("crashed"),
        await cut_hearing("shutdown"),
    ]
    for minute, hearing in enumerate(hearings):
        store.save(dataclasses.replace(hearing, created_at=at(minute)))

    _, _, html = await get("/hearings")

    states = re.findall(r'<td class="past-state" role="cell">(.*?)</td>', html)
    assert states == ["Stopped", "Crashed", "Failed", "Finished"]
    counts = re.findall(r'<td class="past-count" role="cell">(.*?)</td>', html)
    finished = hearings[0].result.count
    assert counts == ["no count", "no count", "no count", count_text(finished.counts, 0)]
    assert re.findall(r'<td class="past-cost" role="cell">(.*?)</td>', html) == ["no cost"] * 4
    assert '<time datetime="2026-12-09T10:03:00+00:00">2026-12-09 10:03</time>' in html
    assert f">{escape(COUNT_LABEL)}</th>" in html


async def test_a_running_hearing_is_not_listed(serve, store):  # noqa: F811
    release = asyncio.Event()
    runner = serve(held_judges(release), store=store)
    running_id = await start()
    [saved_id] = await save_many(store, 1)

    _, _, html = await get("/hearings")

    assert listed_ids(html) == [saved_id]
    assert running_id not in html
    release.set()
    await runner.aclose()


async def test_two_pages(serve, store):  # noqa: F811
    serve(store=store)
    ids = await save_many(store, 21)

    _, _, first = await get("/hearings")
    _, _, second = await get("/hearings?page=2")

    assert listed_ids(first) == ids[1:][::-1]
    assert 'href="/hearings?page=2" rel="next"' in first
    assert 'rel="prev"' not in first
    assert listed_ids(second) == [ids[0]]
    assert 'href="/hearings" rel="prev"' in second
    assert 'rel="next"' not in second


async def test_exactly_one_page_has_no_paging_links(serve, store):  # noqa: F811
    serve(store=store)
    await save_many(store, PAGE_SIZE)

    _, _, html = await get("/hearings")

    assert len(listed_ids(html)) == PAGE_SIZE
    assert "past-pages" not in html


@pytest.mark.parametrize(
    "value",
    ["0", "-1", "abc", "1.5", "01", "", "%201", "9" * 5000, str(MAX_PAGE + 1), "%00"],
)
async def test_a_value_that_is_not_a_page_never_reaches_the_store(serve, store, spied, value):  # noqa: F811
    serve(store=store)
    await save_many(store, 1)

    status, _, html = await get(f"/hearings?page={value}")

    assert status == 200
    assert message_of(html) == LABELS.past_out_of_range_title
    assert f'href="/hearings">{LABELS.past_first_page}</a>' in html
    assert_back_to_the_case(html)
    assert spied.calls == 0
    assert "past-table" not in html


async def test_a_page_past_the_end(serve, store, spied):  # noqa: F811
    serve(store=store)
    await save_many(store, 3)

    status, _, html = await get("/hearings?page=2")

    assert status == 200
    assert message_of(html) == LABELS.past_out_of_range_title
    assert spied.calls == 1


BACK = f'<span aria-hidden="true">{LABELS.back_arrow}</span> {LABELS.home}</a>'


def assert_back_to_the_case(html: str) -> None:
    """Option 3: a quiet link above the heading and an outline button at the bottom, both to
    the case, the arrow hidden from screen readers; no solid button on the page."""
    assert f'<a class="back-link" href="/">{BACK}' in html
    assert f'<a class="button button-quiet past-home" href="/">{BACK}' in html
    assert html.index('class="back-link"') < html.index("<h1>") < html.index("past-home")
    assert not re.search(r'class="button"', html)


def unavailable(status: int, html: str) -> None:
    assert status == 200
    assert message_of(html) == escape(LABELS.past_unavailable_title)
    assert escape(LABELS.past_unavailable_body) in html
    assert_back_to_the_case(html)
    assert "past-table" not in html


async def test_storage_off_shows_the_shared_message(serve):  # noqa: F811
    serve()

    status, _, html = await get("/hearings")

    unavailable(status, html)
    async with Request("GET", "/healthz") as reply:
        assert json.loads(await reply.body_bytes())["storage"] == "off"


async def test_storage_error_shows_the_same_message_and_never_asks_the_store(serve, store, spied):  # noqa: F811
    serve(store=store, storage=StorageState.ERROR)

    status, _, html = await get("/hearings")

    unavailable(status, html)
    assert spied.calls == 0
    async with Request("GET", "/healthz") as reply:
        assert json.loads(await reply.body_bytes())["storage"] == "error"
    serve()  # storage off
    assert (await get("/hearings"))[2] == html  # off and error: the same page


async def test_nothing_saved_yet(serve, store):  # noqa: F811
    serve(store=store)

    status, _, html = await get("/hearings")

    assert status == 200
    assert message_of(html) == LABELS.past_empty_title
    assert LABELS.past_empty_body in html
    assert_back_to_the_case(html)


async def test_a_database_that_fails_while_listing_gets_the_503_page(serve, store, store_url):  # noqa: F811
    serve(store=store)
    edit_rows(store_url, "DROP TABLE hearings")

    status, headers, html = await get("/hearings")

    assert status == 503 and headers["content-type"].startswith("text/html")
    assert headers["retry-after"] == str(RETRY_AFTER_S)
    assert message_of(html) == escape(LABELS.reopen_unavailable_title)
    assert "Traceback" not in html and "sqlalchemy" not in html.lower()


async def test_an_offline_hearing_says_no_cost_whatever_the_settings_say_now(serve, store):  # noqa: F811
    serve(s=settings(openrouter_api_key="sk-or-" + "fake" * 4), store=store)
    await save_many(store, 1)

    _, _, html = await get("/hearings")

    assert re.findall(r'<td class="past-cost" role="cell">(.*?)</td>', html) == ["no cost"]


async def test_no_seed_model_id_or_database_url_in_the_page(serve, store, store_url):  # noqa: F811
    serve(store=store)
    # A fixed id: the page links each hearing by its id, and a random one holds "4242" by chance
    # about once in 2,000 runs (B162). The time is fixed too, so the whole page can be searched.
    hearing = dataclasses.replace(await finished_hearing(seed=4242), id="a" * 32)
    store.save(hearing)
    s = settings()

    _, _, html = await get("/hearings")

    assert hearing.seed == 4242 and f"/hearings/{hearing.id}" in html  # this hearing is listed
    assert "4242" not in html
    for model in {*s.judge_models, *s.representative_models, *s.single_models}:
        assert model not in html
    assert store_url not in html and "sqlite" not in html


async def test_the_other_hearings_routes_do_not_change(serve):  # noqa: F811
    serve()
    unknown = "0" * 32

    assert await start()  # POST /hearings still answers 201
    for path in (f"/hearings/{unknown}/events", f"/hearings/{unknown}/export.json", "/no-such"):
        status, headers, _ = await get(path)
        assert status == 404 and headers["content-type"] == "application/json", path
    status, headers, _ = await get("/hearings/")
    assert status in (307, 308)
    assert headers["location"].endswith("/hearings")


# --- The template (design D8) -------------------------------------------------------------------


async def test_the_table_keeps_its_roles_caption_and_times(serve, store):  # noqa: F811
    serve(store=store)
    await save_many(store, 2)

    _, _, html = await get("/hearings")

    assert '<table class="past-table" role="table">' in html
    assert f'<caption class="sr-only">{LABELS.past_caption}</caption>' in html
    assert html.count('role="columnheader"') == 6
    assert html.count('class="past-row" role="row"') == 2
    assert html.count('role="cell"') == 12
    assert html.count("<time datetime=") == 2
    assert '<main class="page page-list">' in html  # wide enough for a row's count


async def test_a_message_keeps_the_reading_width(serve):  # noqa: F811
    serve()

    _, _, html = await get("/hearings")

    assert '<main class="page">' in html


def test_the_phone_layout_stacks_each_row_and_keeps_the_headings_for_screen_readers():
    css = (Path(__file__).parents[1] / "src/verdikt/static/page.css").read_text(encoding="utf-8")
    phone = css[css.index("@media (max-width: 600px)") :]

    for rule in (".past-table thead", ".past-row {", ".past-row::before", ".past-table .past-open"):
        assert rule in phone, rule
    assert "display: none" not in phone[phone.index(".past-table thead") :].split("}")[0]


def row_part_problems(css: str) -> list[str]:
    """On a phone (#95) kind, count and cost are parted by a gap, not by "·": a dot drawn before
    a cell could start a wrapped line. Each part keeps its words on one line, so one that does
    not fit moves down whole; their order stays kind, count, cost."""
    outside = rules_in(css, None)
    phone = rules_in(css, "(max-width: 600px)")
    problems = []
    for cell in ("past-kind", "past-count", "past-cost"):
        if outside.get(f".{cell}", {}).get("white-space") != "nowrap":
            problems.append(f".{cell} wraps inside itself")
        for selector, values in phone.items():
            if f".{cell}::" in selector and "content" in values:
                problems.append(f"a separator drawn on {selector}")
        if phone.get(f".past-table .{cell}", {}).get("order") != "4":
            problems.append(f".{cell} is out of its place")
    gap = phone.get(".past-row", {}).get("column-gap", "")
    if not re.fullmatch(r"var\(--space-\d\)", gap):
        problems.append("the parts are not parted by a token gap")
    return problems


def test_on_a_phone_a_rows_parts_are_parted_by_a_gap_not_by_dots():
    css = (Path(__file__).parents[1] / "src/verdikt/static/page.css").read_text(encoding="utf-8")

    assert row_part_problems(css) == []


def test_the_row_part_check_catches_bad_samples():
    good = (
        ".past-kind, .past-state, .past-count, .past-cost { white-space: nowrap; }\n"
        "@media (max-width: 600px) { .past-row { display: flex; column-gap: var(--space-4); }\n"
        "  .past-table .past-kind, .past-table .past-count, .past-table .past-cost { order: 4; } }"
    )
    assert row_part_problems(good) == []
    dots = good.replace(
        "order: 4; }", 'order: 4; }\n  .past-table .past-cost::before { content: "·" / ""; }'
    )
    assert row_part_problems(dots) == ["a separator drawn on .past-table .past-cost::before"]
    assert row_part_problems(good.replace(".past-count, .past-cost {", ".past-cost {")) == [
        ".past-count wraps inside itself"
    ]
    assert row_part_problems(good.replace("var(--space-4)", "8px")) == [
        "the parts are not parted by a token gap"
    ]
    assert row_part_problems(good.replace(".past-table .past-count,", "")) == [
        ".past-count is out of its place"
    ]


async def test_the_list_links_back_to_the_case_at_the_top_and_the_bottom(serve, store):  # noqa: F811
    serve(store=store)
    await save_many(store, PAGE_SIZE + 1)

    _, _, html = await get("/hearings")

    assert_back_to_the_case(html)
    # The way back sits left of the paging links, in one row.
    actions = html[html.index('class="past-actions"') :]
    assert (
        actions.index("past-home")
        < actions.index('class="past-pages"')
        < actions.index('rel="next"')
    )


def test_the_back_link_is_quiet_brass_and_underlined_only_on_hover_and_focus():
    css = (Path(__file__).parents[1] / "src/verdikt/static/page.css").read_text(encoding="utf-8")

    def rule(selector: str) -> str:
        start = css.index(selector + " {") if selector + " {" in css else css.index(selector + ",")
        return css[start : css.index("}", start)]

    resting = rule(".back-link,\n.back-link:visited")
    assert "color: var(--color-brass)" in resting and "text-decoration: none" in resting
    assert "text-decoration: underline" in rule(".back-link:hover,\n.back-link:focus-visible")
    assert "flex-wrap: wrap-reverse" in rule(".past-actions")


# --- The home page's card never asks the store (design D9) --------------------------------------


async def test_the_home_page_shows_the_card_and_never_asks_the_store(serve, store, monkeypatch):  # noqa: F811
    serve(store=store)
    calls = []

    def refuse(**kwargs):
        calls.append(kwargs)
        raise AssertionError("the home page asked the store")

    monkeypatch.setattr(store, "summaries", refuse)

    status, _, html = await get("/")

    assert status == 200
    assert 'class="entry-card"' in html and 'href="/hearings"' in html
    assert calls == []
