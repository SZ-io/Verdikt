"""The hearing page route and its HTML (page spec, #68). Fake client only, no network.

The page is plain HTML, read whole; the requests reuse the stream tests' helper, so the
runner's hearings and the requests share one event loop.
"""

import asyncio
import json
import re
from html.parser import HTMLParser
from pathlib import Path

import pytest
from markupsafe import escape
from test_page_style import PAIRS, TEXT, tokens
from test_runner import CrashingClient, settings, wait_for_saves
from test_storage import contradictory
from test_stream import (
    Request,
    edit_rows,
    finished,
    held_judges,
    serve,  # noqa: F401 (a fixture, used through app_runner below)
    start,
    store,  # noqa: F401 (a fixture: a store on a SQLite file in tmp_path)
    store_url,  # noqa: F401 (a fixture: that store's URL)
)

from verdikt.case import CASE
from verdikt.config import HearingKind
from verdikt.labels import LABELS
from verdikt.llm import Fail, FailureKind, FakeClient
from verdikt.main import RETRY_AFTER_S, app, templates
from verdikt.page import build_page_data
from verdikt.runner import KEEP_FINISHED_HEARINGS
from verdikt.storage import StorageState

# The API's 404 message before #68, word for word: moving it into labels.py changed nothing.
OLD_NOT_FOUND_DETAIL = (
    "No hearing with that id. Hearings are kept in memory only, so it may have been dropped "
    "or lost when the site restarted."
)


@pytest.fixture
def app_runner(serve):  # noqa: F811 (the stream tests' fixture: a fresh runner on the app)
    return serve


class Page(HTMLParser):
    """The parts of a page the tests look at: cards, labels, live regions, scripts, links."""

    def __init__(self, html: str):
        super().__init__()
        self.cards: list[dict] = []  # each: key, classes, label, name, role
        self.live: list[str] = []  # aria-live values
        self.scripts: list[dict] = []  # attrs of every <script>
        self.links: list[str] = []
        self.noscript = ""
        self.data_text = ""
        self._field = None
        self._role = ""
        self._in = None
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "article" and "data-key" in a:
            self.cards.append({"key": a["data-key"], "classes": a["class"].split()})
        if "aria-live" in a:
            self.live.append(a["aria-live"])
        if tag == "script":
            self.scripts.append(a)
            self._in = "data" if a.get("id") == "page-data" else None
        if tag == "a":
            self.links.append(a.get("href", ""))
        if tag == "noscript":
            self._in = "noscript"
        if self.cards and a.get("data-field") == "label":
            self._field = "label"
        if self.cards and tag == "h3":
            self._field = "name"
        if self.cards and a.get("class") == "role":
            self._field, self._role = "role", ""

    def handle_endtag(self, tag):
        if tag in ("script", "noscript"):
            self._in = None
        if self._field == "role" and tag == "p":  # the role line's parts, read as one text (B155)
            self.cards[-1]["role"] = self._role.strip()
            self._field = None

    def handle_data(self, data):
        if self._in == "data":
            self.data_text += data
        elif self._in == "noscript":
            self.noscript += data
        if self._field == "role":
            self._role += data
        elif self._field and data.strip():
            self.cards[-1][self._field] = data.strip()
            self._field = None


async def get(path: str) -> tuple[int, str, str]:
    async with Request("GET", path) as reply:
        body = (await reply.body_bytes()).decode()
    return reply.status, reply.headers["content-type"], body


def expected_cast() -> list[dict]:
    advocates = [rep for seat in CASE.seats for rep in CASE.representatives_for(seat)]
    return [{"key": r.key, "name": r.name, "role": r.role_line} for r in advocates] + [
        {"key": j.key, "name": j.label, "role": f"{LABELS.judge_subtitle} {j.thinker}"}
        for j in CASE.judges
    ]


def assert_waiting_page(html: str) -> Page:
    page = Page(html)
    assert [{k: c[k] for k in ("key", "name", "role")} for c in page.cards] == expected_cast()
    for card in page.cards:
        assert card["label"] == LABELS.state_waiting
        assert "s-waiting" in card["classes"]
    assert CASE.charge_sheet.case_id in html
    return page


# The quiet link back to the case (#90): the same partial as the past hearings page's top link.
BACK_LINK = (
    f'<p class="past-back"><a class="back-link" href="/"><span aria-hidden="true">'
    f"{LABELS.back_arrow}</span> {LABELS.home}</a></p>"
)


def assert_back_link_first(html: str) -> None:
    """The link is the page's first part, before any notice and the case title, once, with its
    arrow hidden from screen readers and no hook the page's script looks up."""
    assert html.count(BACK_LINK) == 1
    main = html.index('<main class="page')
    content = html[html.index(">", main) + 1 :].lstrip()
    assert content.startswith(BACK_LINK)
    assert html.index(BACK_LINK) < html.index("<h1>")
    assert "data-" not in BACK_LINK and "js-reveal" not in BACK_LINK


# --- A known hearing has its own page ----------------------------------------------------------


async def test_a_running_hearings_page(app_runner):
    release = asyncio.Event()
    app_runner(held_judges(release))
    hearing_id = await start()

    status, content_type, html = await get(f"/hearings/{hearing_id}")
    release.set()

    assert status == 200 and content_type.startswith("text/html")
    assert_waiting_page(html)


async def test_an_ended_hearings_page(app_runner):
    runner = app_runner()
    hearing_id, _ = await finished(runner)

    status, _, html = await get(f"/hearings/{hearing_id}")

    assert status == 200
    assert_waiting_page(html)


async def test_no_model_id_in_the_page(app_runner):
    runner = app_runner()
    hearing_id, events = await finished(runner)
    s = app.state.settings
    models = set(events[0].models.values()) | {
        *s.judge_models,
        *s.representative_models,
        *s.single_models,
    }

    _, _, html = await get(f"/hearings/{hearing_id}")

    assert models and not [model for model in models if model in html]


async def test_javascript_off_and_offline_notices(app_runner):
    app_runner()
    hearing_id = await start()

    _, _, html = await get(f"/hearings/{hearing_id}")
    page = Page(html)

    assert page.noscript.strip() == LABELS.noscript_notice
    assert LABELS.offline_notice in html


async def test_one_polite_live_region(app_runner):
    app_runner()
    hearing_id = await start()

    _, _, html = await get(f"/hearings/{hearing_id}")

    assert Page(html).live == ["polite"]


async def test_the_data_block_equals_the_page_data(app_runner):
    app_runner()
    hearing_id = await start()

    _, _, html = await get(f"/hearings/{hearing_id}")

    data = json.loads(Page(html).data_text)
    assert data == build_page_data(hearing_id, HearingKind.OFFLINE)
    assert data["events_url"] == f"/hearings/{hearing_id}/events"


async def test_the_page_loads_only_the_entry_module(app_runner):
    app_runner()
    hearing_id = await start()

    _, _, html = await get(f"/hearings/{hearing_id}")

    with_src = [s for s in Page(html).scripts if "src" in s]
    assert len(with_src) == 1
    assert with_src[0]["src"].endswith("/static/js/hearing/main.js")
    assert with_src[0].get("type") == "module"


def test_the_data_block_cannot_end_early():
    text = "</script><b>&'"
    html = templates.env.from_string("{{ data | tojson }}").render(data={"x": text})

    assert "</script>" not in html and "<b>" not in html
    assert json.loads(html) == {"x": text}


# --- An unknown hearing gets an HTML not-found page; the API's 404s do not change -------------


# Exception class and library names that must never reach a message page.
EXCEPTION_NAMES = (
    "UnreadableHearing",
    "StorageUnavailable",
    "HearingNotFound",
    "UnknownHearing",
    "ValidationError",
    "OperationalError",
    "ProgrammingError",
    "ValueError",
    "RuntimeError",
    "sqlalchemy",
    "sqlite3",
    "psycopg",
    "pydantic",
)


def assert_message_page(html: str, title: str, body: str) -> None:
    title, body = escape(title), escape(body)  # as the template writes them ("'" is &#39;)
    assert f"<h1>{title}</h1>" in html
    assert f"<title>{title} · {LABELS.site_name}</title>" in html
    assert body in html
    assert "/" in Page(html).links
    assert "data-key" not in html
    assert "Traceback" not in html
    for name in EXCEPTION_NAMES:
        assert name not in html, name


def assert_not_found_page(
    status: int, content_type: str, html: str, body: str = LABELS.not_found_body
) -> None:
    assert status == 404 and content_type.startswith("text/html")
    assert_message_page(html, LABELS.not_found_title, body)


async def test_an_id_that_was_never_started_gets_the_not_found_page(app_runner):
    app_runner()

    assert_not_found_page(*await get("/hearings/does-not-exist"))


async def test_a_dropped_hearing_gets_the_not_found_page(app_runner):
    runner = app_runner()
    first_id, _ = await finished(runner)
    for _ in range(KEEP_FINISHED_HEARINGS):
        await finished(runner)

    assert_not_found_page(*await get(f"/hearings/{first_id}"))


async def test_the_events_route_keeps_its_json_404(app_runner):
    app_runner()

    status, content_type, body = await get("/hearings/does-not-exist/events")

    assert status == 404 and content_type == "application/json"
    assert json.loads(body) == {"detail": OLD_NOT_FOUND_DETAIL}


async def test_an_unknown_id_with_storage_on_gets_the_saved_text(app_runner, store):  # noqa: F811
    app_runner(store=store)

    status, content_type, html = await get("/hearings/does-not-exist")

    assert_not_found_page(status, content_type, html, LABELS.not_found_body_saved)
    assert "memory" not in html
    assert LABELS.not_found_body not in html


async def test_an_unknown_id_when_the_database_could_not_be_opened(app_runner):
    app_runner(storage=StorageState.ERROR)

    assert_not_found_page(*await get("/hearings/does-not-exist"))


async def test_the_events_404_has_the_pages_text_for_each_storage_state(app_runner, store):  # noqa: F811
    for kwargs, text in (
        ({}, LABELS.not_found_body),
        ({"storage": StorageState.ERROR}, LABELS.not_found_body),
        ({"store": store}, LABELS.not_found_body_saved),
    ):
        app_runner(**kwargs)
        _, _, html = await get("/hearings/does-not-exist")
        status, content_type, body = await get("/hearings/does-not-exist/events")

        assert status == 404 and content_type == "application/json"
        assert json.loads(body) == {"detail": text}
        assert text in html


async def test_an_unknown_path_keeps_its_json_404(app_runner):
    app_runner()

    status, content_type, body = await get("/no-such-page")

    assert status == 404 and content_type == "application/json"
    assert "detail" in json.loads(body)


# --- The speaker filter (#73) ---------------------------------------------------------------


class Outline(HTMLParser):
    """The page's filter hooks in document order: the group, its buttons, banners, sides, parts."""

    def __init__(self, html: str):
        super().__init__()
        self.order: list[tuple[str, dict]] = []  # (what, attrs) for each hook, in order
        self.groups: list[dict] = []
        self.buttons: list[dict] = []  # each: attrs plus "text"
        self._button = None
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get("role") == "group":
            self.groups.append(a)
            self.order.append(("group", a))
        if tag == "button" and "data-filter" in a:
            self._button = {**a, "text": ""}
            self.buttons.append(self._button)
        if "data-banner" in a:
            self.order.append(("banner", a))
        if "data-seat" in a:
            self.order.append(("seat", a))
        if "data-part" in a:
            self.order.append(("part", a))

    def handle_endtag(self, tag):
        if tag == "button":
            self._button = None

    def handle_data(self, data):
        if self._button is not None:
            self._button["text"] += data.strip()


async def page_outline(app_runner) -> Outline:
    app_runner()
    hearing_id = await start()
    _, _, html = await get(f"/hearings/{hearing_id}")
    return Outline(html)


async def test_four_filter_buttons_in_order_everyone_pressed(app_runner):
    outline = await page_outline(app_runner)
    seats = [seat.value for seat in CASE.seats]

    assert len(outline.groups) == 1
    assert outline.groups[0]["aria-label"] == LABELS.filter_label
    assert [b["data-filter"] for b in outline.buttons] == ["everyone", *seats, "judges"]
    assert [b["text"] for b in outline.buttons] == [
        LABELS.filter_everyone,
        *(getattr(LABELS, f"filter_{seat}") for seat in seats),
        LABELS.filter_judges,
    ]
    assert all(b.get("type") == "button" for b in outline.buttons)
    assert [b["aria-pressed"] for b in outline.buttons] == ["true", "false", "false", "false"]


async def test_the_filter_is_hidden_without_javascript_and_nothing_else_is(app_runner):
    outline = await page_outline(app_runner)

    assert "js-reveal" in outline.groups[0]["class"].split()
    for what, attrs in outline.order:
        if what in ("seat", "part"):
            assert "hidden" not in attrs, attrs
            assert "is-filtered-out" not in attrs.get("class", "").split(), attrs


async def test_every_seat_has_its_column_and_both_parts_their_hook(app_runner):
    outline = await page_outline(app_runner)

    seats = [a["data-seat"] for what, a in outline.order if what == "seat"]
    parts = [a["data-part"] for what, a in outline.order if what == "part"]
    assert seats == [seat.value for seat in CASE.seats]
    assert parts == ["arguments", "rulings"]


async def test_the_filter_sits_after_the_banners_and_before_the_arguments(app_runner):
    outline = await page_outline(app_runner)
    order = [what for what, _ in outline.order]

    group = order.index("group")
    assert order[:group] == ["banner", "banner", "banner"]
    assert order[group + 1] == "part"
    assert outline.order[group + 1][1]["data-part"] == "arguments"


# The filter's hiding rule must outweigh each part's own display (B128): `.side` is a grid, so a
# bare `.is-filtered-out` (one class, like `.side`) loses to it when it comes first in the file.
PAGE_CSS = Path(__file__).parents[1] / "src" / "verdikt" / "static" / "page.css"
FILTERED_PARTS = (".side", ".hearing-part")


def css_rules(css: str) -> list[tuple[list[str], str]]:
    """(selectors, body) of every innermost rule, comments removed; @media blocks are entered."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.DOTALL)
    return [
        ([s.strip() for s in selectors.split(",")], body)
        for selectors, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css)
    ]


def filtered_out_problems(css: str) -> list[str]:
    problems = []
    for selectors, _body in css_rules(css):
        if any(s == ".is-filtered-out" for s in selectors):
            problems.append("a bare .is-filtered-out rule depends on its place in the file")
    for part in FILTERED_PARTS:
        wanted = f"{part}.is-filtered-out"
        hiding = [
            body
            for selectors, body in css_rules(css)
            if wanted in selectors and re.search(r"display\s*:\s*none", body)
        ]
        if not hiding:
            problems.append(f"no {wanted} {{ display: none }} rule")
    return problems


def test_the_filters_hiding_rule_outweighs_each_parts_display():
    assert filtered_out_problems(PAGE_CSS.read_text()) == []


def test_the_hiding_rule_check_catches_bad_samples():
    bare = ".is-filtered-out { display: none; }\n.side { display: grid; }"
    assert filtered_out_problems(bare) != []
    one_part = ".side.is-filtered-out { display: none; }"
    assert filtered_out_problems(one_part) == [
        "no .hearing-part.is-filtered-out { display: none } rule"
    ]
    hidden_differently = ".side.is-filtered-out, .hearing-part.is-filtered-out { opacity: 0; }"
    assert len(filtered_out_problems(hidden_differently)) == 2


def css_rules_in_media(css: str) -> list[tuple[str | None, list[str], str]]:
    """(media condition or None, selectors, body) of every rule, entering @media blocks once.
    Any other block with nested braces (@keyframes) is skipped whole: its steps are not rules,
    and the rule after it is still read with its own selectors."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.DOTALL)
    found, i = [], 0
    while (start := css.find("{", i)) != -1:
        head = css[i:start].strip()
        if head.startswith("@"):
            depth, j = 1, start + 1
            while depth:
                depth += {"{": 1, "}": -1}.get(css[j], 0)
                j += 1
            if head.startswith("@media"):
                condition = re.sub(r"\s+", " ", head[len("@media") :].strip())
                inner = css_rules_in_media(css[start + 1 : j - 1])
                found += [(condition, s, b) for _, s, b in inner]
            i = j
        else:
            end = css.index("}", start)
            found.append((None, [s.strip() for s in head.split(",")], css[start + 1 : end]))
            i = end + 1
    return found


def test_the_media_reader_skips_keyframes_and_reads_the_rule_after():
    """A @keyframes block (nested braces) before a rule once ended at its first step's "}", so
    the next rule's selector came out as "} .after" or its steps as rules."""
    sample = (
        "@keyframes blink { 0% { opacity: 0; } 50% { opacity: 1; } }\n"
        ".after { color: red; }\n"
        "@media (min-width: 761px) { .wide { gap: 0; } }"
    )
    assert css_rules_in_media(sample) == [
        (None, [".after"], " color: red; "),
        ("(min-width: 761px)", [".wide"], " gap: 0; "),
    ]


def declared(body: str) -> dict[str, str]:
    pairs = (item.partition(":") for item in body.split(";"))
    return {p.strip(): v.strip() for p, colon, v in pairs if colon}


PIN = ".sides > .side:nth-child(2)"
WIDE = "(min-width: 761px)"


def pin_problems(css: str) -> list[str]:
    """Decision 8: the right column's pin exists, and only inside the wide-screen query."""
    pins = [(media, declared(body)) for media, sels, body in css_rules_in_media(css) if PIN in sels]
    problems = [f"the pin is outside {WIDE}: {media}" for media, _ in pins if media != WIDE]
    if not any(media == WIDE and d.get("grid-column") == "2" for media, d in pins):
        problems.append(f"no {PIN} {{ grid-column: 2 }} inside {WIDE}")
    return problems


def test_the_right_column_is_pinned_only_on_a_wide_screen():
    assert pin_problems(PAGE_CSS.read_text()) == []


def test_the_pin_check_catches_bad_samples():
    outside = f"{PIN} {{ grid-column: 2; }}"
    assert pin_problems(outside) == [
        f"the pin is outside {WIDE}: None",
        f"no {PIN} {{ grid-column: 2 }} inside {WIDE}",
    ]
    in_the_phone_query = f"@media (max-width: 760px) {{ {PIN} {{ grid-column: 2; }} }}"
    assert len(pin_problems(in_the_phone_query)) == 2
    both = f"@media {WIDE} {{ {PIN} {{ grid-column: 2; }} }}\n{PIN} {{ grid-column: 2; }}"
    assert pin_problems(both) == [f"the pin is outside {WIDE}: None"]
    assert pin_problems(f"@media {WIDE} {{ {PIN} {{ grid-column: 2; }} }}") == []


def filter_look_problems(css: str) -> list[str]:
    """The filter: a wrapping row, 44 px buttons, filled brass when pressed (a declared pair)."""
    top = {}
    for media, sels, body in css_rules_in_media(css):
        if media is None:
            for s in sels:
                top.setdefault(s, {}).update(declared(body))
    problems = []
    if top.get(".filter", {}).get("flex-wrap") != "wrap":
        problems.append(".filter does not wrap")
    if top.get(".filter-button", {}).get("min-height") != "var(--tap-min)":
        problems.append(".filter-button is not --tap-min tall")
    pressed = top.get('.filter-button[aria-pressed="true"]', {})
    fill, text = pressed.get("background"), pressed.get("color")
    if fill != "var(--color-brass)" or text != "var(--color-avatar-ink)":
        problems.append("the pressed button is not filled brass with dark text")
    elif ("color-avatar-ink", "color-brass", TEXT) not in PAIRS:
        problems.append("the pressed button's colors are not a declared pair")
    return problems


def test_the_filters_look():
    assert filter_look_problems(PAGE_CSS.read_text()) == []


def test_the_filter_look_check_catches_bad_samples():
    good = (
        ".filter { flex-wrap: wrap; }\n.filter-button { min-height: var(--tap-min); }\n"
        '.filter-button[aria-pressed="true"] { color: var(--color-avatar-ink);'
        " background: var(--color-brass); }"
    )
    assert filter_look_problems(good) == []
    assert filter_look_problems(good.replace("wrap;", "nowrap;")) == [".filter does not wrap"]
    assert filter_look_problems(good.replace("var(--tap-min)", "auto")) != []
    outlined = good.replace("background: var(--color-brass);", "border-color: var(--color-brass);")
    assert filter_look_problems(outlined) == [
        "the pressed button is not filled brass with dark text"
    ]


# --- The bubble lanes (group-chat-layout, #90) ----------------------------------------------------


def lanes_container(html: str) -> str:
    """The arguments' lanes container, from its opening tag to the end of the arguments part."""
    start = html.index('<div class="sides chat">')
    return html[start : html.index("</section>", start)]


async def test_the_seat_columns_are_the_chats_two_lanes(app_runner):
    app_runner()
    hearing_id = await start()

    _, _, html = await get(f"/hearings/{hearing_id}")

    assert html.count('<div class="sides chat">') == 1
    lanes = lanes_container(html)
    seats = [seat.value for seat in CASE.seats]
    assert re.findall(r'<div class="side" data-seat="([^"]+)">', lanes) == seats
    assert lanes.count("data-seat=") == 2
    for seat in seats:  # each lane holds its seat's advocates only
        lane = lanes.split(f'data-seat="{seat}"')[1].split("data-seat=")[0]
        assert re.findall(r'<article class="card side-(\w+)', lane) == [seat, seat]


async def test_the_count_the_totals_and_the_download_are_outside_the_chat(app_runner):
    app_runner()
    hearing_id = await start()

    _, _, html = await get(f"/hearings/{hearing_id}")

    lanes = lanes_container(html)
    for hook in ('data-field="count"', 'data-field="totals"', 'data-field="export"'):
        assert html.count(hook) == 1 and hook not in lanes, hook
    assert 'class="judges"' not in lanes


TOKENS_CSS = PAGE_CSS.with_name("tokens.css")
TAIL = ".chat .card::before"
TAIL_RIGHT = ".chat .side-prosecution::before"
BUBBLE = ".chat .card"
BUBBLE_RIGHT = ".chat .side-prosecution"
AVATAR = ".chat .avatar"
AVATAR_RIGHT = ".chat .side-prosecution .avatar"
GUTTER = "calc(var(--bubble-avatar) + var(--space-2) + var(--tail-size))"
OUTSIDE = "calc(-1 * var(--bubble-gutter))"


def token_rem(tokens: str, name: str) -> float | None:
    found = re.search(rf"{re.escape(name)}:\s*([\d.]+)rem;", tokens)
    return float(found.group(1)) if found else None


def lane_problems(css: str, tokens: str) -> list[str]:
    """The lanes (#90, design D3-D4): each seat's tail side, avatar side and lean, outside any
    query so the phone keeps them; the right lane's offset only inside the wide query, on the
    pinned rule; no tail and no moved avatar outside .chat (the judges' cards); token lengths,
    the lean at least the tail."""
    top: dict[str, dict[str, str]] = {}
    problems = []
    for media, sels, body in css_rules_in_media(css):
        d = declared(body)
        for s in sels:
            if media is None:
                top.setdefault(s, {}).update(d)
            elif s in (BUBBLE, BUBBLE_RIGHT) and any(p.startswith("margin") for p in d):
                problems.append(f"{s} changes its lean inside {media}")
            if (
                s.endswith("::before")
                and ("card" in s or "side-" in s)
                and not s.startswith(".chat ")
            ):
                problems.append(f"a tail outside the chat: {s}")
            if s.endswith(".avatar") and not s.startswith(".chat ") and "position" in d:
                problems.append(f"an avatar moved outside the chat: {s}")
        offsets = [s for s in sels if d.get("padding-block-start") == "var(--lane-offset)"]
        if offsets and (media != WIDE or offsets != [PIN]):
            problems.append(f"the lane offset is on {offsets} in {media}")
    if top.get(TAIL, {}).get("inset-inline-start") != "0":
        problems.append("the first seat's tail is not on the left")
    if not (
        top.get(TAIL, {}).get("width") == top.get(TAIL, {}).get("height") == "var(--tail-size)"
    ):
        problems.append("the tail is not --tail-size")
    if top.get(TAIL_RIGHT, {}).get("inset-inline") != "auto 0":
        problems.append("the second seat's tail is not on the right")
    if top.get(BUBBLE, {}).get("--bubble-gutter") != GUTTER:
        problems.append("the gutter does not hold the avatar and the tail")
    if top.get(BUBBLE, {}).get("margin-inline") != "var(--bubble-gutter) var(--bubble-lean)":
        problems.append("the first seat's bubbles do not lean left")
    if top.get(BUBBLE_RIGHT, {}).get("margin-inline") != "var(--bubble-lean) var(--bubble-gutter)":
        problems.append("the second seat's bubbles do not lean right")
    avatar = top.get(AVATAR, {})
    if avatar.get("position") != "absolute" or avatar.get("inset-inline-start") != OUTSIDE:
        problems.append("the first seat's avatar is not outside its bubble on the left")
    if top.get(AVATAR_RIGHT, {}).get("inset-inline") != f"auto {OUTSIDE}":
        problems.append("the second seat's avatar is not outside its bubble on the right")
    pinned = [
        d
        for m, sels, b in css_rules_in_media(css)
        if m == WIDE and PIN in sels
        for d in [declared(b)]
    ]
    if not any(d.get("padding-block-start") == "var(--lane-offset)" for d in pinned):
        problems.append(f"no lane offset on {PIN} inside {WIDE}")
    lean, tail = token_rem(tokens, "--bubble-lean"), token_rem(tokens, "--tail-size")
    if token_rem(tokens, "--lane-offset") is None or lean is None or tail is None:
        problems.append("a lane token is missing")
    elif lean < tail:
        problems.append("--bubble-lean is narrower than --tail-size")
    if top.get(".judges", {}).get("grid-template-columns") != "repeat(3, minmax(0, 1fr))":
        problems.append("the judges are not three columns")
    return problems


def test_the_lanes_tails_lean_and_offset():
    assert lane_problems(PAGE_CSS.read_text(), TOKENS_CSS.read_text()) == []


def test_the_lane_check_catches_bad_samples():
    tokens = ":root { --tail-size: 0.75rem; --bubble-lean: 2rem; --lane-offset: 3rem; }"
    good = (
        ".judges { grid-template-columns: repeat(3, minmax(0, 1fr)); }\n"
        f"{BUBBLE} {{ --bubble-gutter: {GUTTER}; }}\n"
        f"{BUBBLE} {{ margin-inline: var(--bubble-gutter) var(--bubble-lean); }}\n"
        f"{BUBBLE_RIGHT} {{ margin-inline: var(--bubble-lean) var(--bubble-gutter); }}\n"
        f"{AVATAR} {{ position: absolute; inset-inline-start: {OUTSIDE}; }}\n"
        f"{AVATAR_RIGHT} {{ inset-inline: auto {OUTSIDE}; }}\n"
        f"{TAIL} {{ inset-inline-start: 0; width: var(--tail-size); height: var(--tail-size); }}\n"
        f"{TAIL_RIGHT} {{ inset-inline: auto 0; }}\n"
        f"@media {WIDE} {{ {PIN} {{ grid-column: 2; padding-block-start: var(--lane-offset); }} }}"
    )
    assert lane_problems(good, tokens) == []
    flipped = good.replace("inset-inline: auto 0", "inset-inline: 0 auto")
    assert lane_problems(flipped, tokens) == ["the second seat's tail is not on the right"]
    no_left = good.replace("inset-inline-start: 0;", "")
    assert lane_problems(no_left, tokens) == ["the first seat's tail is not on the left"]
    same_lean = good.replace(
        "margin-inline: var(--bubble-lean) var(--bubble-gutter)",
        "margin-inline: var(--bubble-gutter) var(--bubble-lean)",
    )
    assert lane_problems(same_lean, tokens) == ["the second seat's bubbles do not lean right"]
    literal = good.replace("var(--bubble-gutter) var(--bubble-lean)", "12px 32px")
    assert lane_problems(literal, tokens) == ["the first seat's bubbles do not lean left"]
    no_avatar_room = good.replace(GUTTER, "var(--tail-size)")
    assert lane_problems(no_avatar_room, tokens) == [
        "the gutter does not hold the avatar and the tail"
    ]
    avatar_inside = good.replace(f"inset-inline-start: {OUTSIDE}", "inset-inline-start: 0")
    assert lane_problems(avatar_inside, tokens) == [
        "the first seat's avatar is not outside its bubble on the left"
    ]
    avatar_in_flow = good.replace("position: absolute;", "")
    assert lane_problems(avatar_in_flow, tokens) == [
        "the first seat's avatar is not outside its bubble on the left"
    ]
    avatar_same_side = good.replace(
        f"inset-inline: auto {OUTSIDE}", f"inset-inline: {OUTSIDE} auto"
    )
    assert lane_problems(avatar_same_side, tokens) == [
        "the second seat's avatar is not outside its bubble on the right"
    ]
    judges_avatar = good + "\n.judges .avatar { position: absolute; }"
    assert lane_problems(judges_avatar, tokens) == [
        "an avatar moved outside the chat: .judges .avatar"
    ]
    wide_only_lean = good + f"\n@media (max-width: 760px) {{ {BUBBLE} {{ margin-inline: 0; }} }}"
    assert lane_problems(wide_only_lean, tokens) == [
        f"{BUBBLE} changes its lean inside (max-width: 760px)"
    ]
    offset_everywhere = good + f"\n{PIN} {{ padding-block-start: var(--lane-offset); }}"
    assert lane_problems(offset_everywhere, tokens) == [f"the lane offset is on {[PIN]} in None"]
    no_offset = good.replace(" padding-block-start: var(--lane-offset);", "")
    assert lane_problems(no_offset, tokens) == [f"no lane offset on {PIN} inside {WIDE}"]
    judges_tail = good + "\n.judges .card::before { content: ''; }"
    assert lane_problems(judges_tail, tokens) == ["a tail outside the chat: .judges .card::before"]
    any_card_tail = good + "\n.card::before { content: ''; }"
    assert lane_problems(any_card_tail, tokens) == ["a tail outside the chat: .card::before"]
    wide_tail = tokens.replace("--bubble-lean: 2rem", "--bubble-lean: 0.5rem")
    assert lane_problems(good, wide_tail) == ["--bubble-lean is narrower than --tail-size"]
    assert lane_problems(good, ":root { --tail-size: 0.75rem; }") == ["a lane token is missing"]
    two_columns = good.replace("repeat(3,", "repeat(2,")
    assert lane_problems(two_columns, tokens) == ["the judges are not three columns"]


PHONE = "(max-width: 600px)"
PHONE_USAGE = ".chat .meta.keep-space"


def phone_bubble_problems(css: str) -> list[str]:
    """On a phone (#90, B150) a bubble's avatar is the smaller token and its usage line keeps two
    lines from the start, so the card never grows when its speaker finishes."""
    phone: dict[str, dict[str, str]] = {}
    for media, sels, body in css_rules_in_media(css):
        if media == PHONE:
            for s in sels:
                phone.setdefault(s, {}).update(declared(body))
    problems = []
    if phone.get(BUBBLE, {}).get("--bubble-avatar") != "var(--avatar-size-phone)":
        problems.append("the phone's avatar is not --avatar-size-phone")
    if phone.get(PHONE_USAGE, {}).get("min-height") != "calc(2 * var(--one-line))":
        problems.append("the phone's usage line does not keep two lines")
    return problems


def test_a_phone_bubble_has_a_smaller_avatar_and_room_for_its_usage():
    assert phone_bubble_problems(PAGE_CSS.read_text()) == []


def test_the_phone_bubble_check_catches_bad_samples():
    good = (
        f"@media {PHONE} {{ {BUBBLE} {{ --bubble-avatar: var(--avatar-size-phone); }}\n"
        f"  {PHONE_USAGE} {{ min-height: calc(2 * var(--one-line)); }} }}"
    )
    assert phone_bubble_problems(good) == []
    one_line = good.replace("calc(2 * var(--one-line))", "var(--one-line)")
    assert phone_bubble_problems(one_line) == ["the phone's usage line does not keep two lines"]
    everywhere = good.replace(f"@media {PHONE} {{", "").rstrip("} ") + "}"
    assert phone_bubble_problems(everywhere) == [
        "the phone's avatar is not --avatar-size-phone",
        "the phone's usage line does not keep two lines",
    ]


# --- A model's name stays whole, and moves nothing on a phone (B152) ------------------------------


def model_line_problems(css: str) -> list[str]:
    """A word of the model line is its own box, so a line breaks between names, not inside one;
    on a phone a real hearing's model line keeps two lines from the start."""
    word: dict[str, str] = {}
    phone: dict[str, str] = {}
    for media, sels, body in css_rules_in_media(css):
        if media is None and ".model-word" in sels:
            word.update(declared(body))
        if media == PHONE and ".model-real" in sels:
            phone.update(declared(body))
    problems = []
    if (word.get("display"), word.get("max-width")) != ("inline-block", "100%"):
        problems.append("a model's name can break in its middle, or widen the card")
    if phone.get("min-height") != "calc(2 * var(--one-line))":
        problems.append("the phone's model line does not keep two lines")
    return problems


def test_a_models_name_stays_whole_and_has_room_on_a_phone():
    assert model_line_problems(PAGE_CSS.read_text()) == []


def test_the_model_line_check_catches_bad_samples():
    word = ".model-word { display: inline-block; max-width: 100%; }\n"
    room = f"@media {PHONE} {{ .model-real {{ min-height: calc(2 * var(--one-line)); }} }}"
    broken_name = "a model's name can break in its middle, or widen the card"
    no_room = "the phone's model line does not keep two lines"

    assert model_line_problems(word + room) == []
    assert model_line_problems(room) == [broken_name]
    assert model_line_problems(word.replace(" max-width: 100%;", "") + room) == [broken_name]
    assert model_line_problems(word) == [no_room]
    assert model_line_problems(word + room.replace("2 * ", "1 * ")) == [no_room]


@pytest.mark.parametrize("kind", HearingKind)
def test_only_a_real_hearings_model_lines_keep_that_room(kind):
    data = build_page_data("a" * 32, kind)
    card = templates.env.get_template("partials/speaker_card.html")

    for speaker in data["speakers"]:
        html = card.render(speaker=speaker, data=data)

        [classes] = re.findall(r'<p class="([^"]*)" data-field="model">', html)
        assert ("model-real" in classes.split()) == (kind is HearingKind.REAL)


# --- The link back to the case (group-chat-layout, #90) -------------------------------------------


async def test_a_running_hearings_page_links_back_to_the_case_first(app_runner):
    release = asyncio.Event()
    app_runner(held_judges(release))
    hearing_id = await start()

    _, _, html = await get(f"/hearings/{hearing_id}")
    release.set()

    assert_back_link_first(html)
    assert html.index(BACK_LINK) < html.index(
        LABELS.offline_notice
    )  # before the offline notice too


async def test_an_ended_hearings_page_links_back_to_the_case_first(app_runner):
    runner = app_runner()
    hearing_id, _ = await finished(runner)

    _, _, html = await get(f"/hearings/{hearing_id}")

    assert_back_link_first(html)


async def test_the_back_link_is_the_past_hearings_pages_top_link(app_runner):
    """One partial on both pages: the hearing page's link is the list page's, character for
    character, so the same .back-link rules (brass, underlined on hover and focus) apply."""
    runner = app_runner()
    hearing_id, _ = await finished(runner)

    _, _, hearing_html = await get(f"/hearings/{hearing_id}")
    _, _, list_html = await get("/hearings")

    assert BACK_LINK in list_html and BACK_LINK in hearing_html


async def test_the_back_link_shows_without_javascript(app_runner):
    """Drawn by the server, outside <noscript> and with no hiding class: it shows with
    JavaScript off."""
    app_runner()
    hearing_id = await start()

    _, _, html = await get(f"/hearings/{hearing_id}")

    before_link = html[: html.index(BACK_LINK)]
    assert before_link.count("<noscript") == before_link.count("</noscript>")
    # No hiding attribute or class (aria-hidden on the arrow only hides it from screen readers):
    assert not re.search(r"\shidden[\s>]|js-reveal|sr-only", BACK_LINK)


# --- "typing" on every card (group-chat-layout, #90) -------------------------------------------

TYPING = (
    f'<span class="typing" data-field="typing" aria-hidden="true" hidden>{escape(LABELS.typing)}'
    "</span>"
)


async def test_every_card_has_one_hidden_typing_word_beside_its_text_box(app_runner):
    """One per card, judges included: hidden until the page's script shows it, worded from the
    page words, hidden from screen readers, and in the text box's wrapper (the same grid cell)
    rather than inside the box, whose text the script may rewrite whole."""
    app_runner()
    hearing_id = await start()

    _, _, html = await get(f"/hearings/{hearing_id}")

    cards = re.findall(r"<article .*?</article>", html, flags=re.DOTALL)
    assert len(cards) == len(Page(html).cards) == 7
    for card in cards:
        assert card.count('data-field="typing"') == 1
        area = re.search(r'<div class="text-area">(.*?)\n  </div>', card, flags=re.DOTALL)
        assert area, "the box and the word in one wrapper"
        box = re.search(r'<div class="text-box" data-field="text"[^>]*></div>', area.group(1))
        assert box and TYPING in area.group(1)
        assert area.group(1).index(box.group(0)) < area.group(1).index(TYPING)  # painted over it
    assert html.count(TYPING) == 7


async def test_the_typing_word_is_outside_the_live_region(app_runner):
    app_runner()
    hearing_id = await start()

    _, _, html = await get(f"/hearings/{hearing_id}")

    live = re.search(r'<p class="sr-only" data-field="announce" aria-live="polite"></p>', html)
    assert live, "the one live region is empty in the HTML"
    assert Page(html).live == ["polite"]


def typing_problems(css: str) -> list[str]:
    """ "typing" moves nothing (#90): the box and the word share one grid cell in .text-area,
    the box keeps its fixed height, and the dots are a CSS keyframe animation."""
    rules: dict[str, dict[str, str]] = {}
    for selectors, body in css_rules(css):
        for s in selectors:
            rules.setdefault(s, {}).update(declared(body))
    problems = []
    if rules.get(".text-area", {}).get("display") != "grid":
        problems.append(".text-area is not a grid")
    for child in (".text-box", ".typing"):
        if rules.get(f".text-area > {child}", {}).get("grid-area") != "1 / 1":
            problems.append(f"{child} is not in the text area's one cell")
    if rules.get(".text-box", {}).get("height") != "var(--box-height)":
        problems.append(".text-box has no fixed height")
    animation = rules.get(".typing::after", {}).get("animation", "")
    name = animation.split()[0] if animation else ""
    if not name or not re.search(rf"@keyframes\s+{re.escape(name)}\s*\{{", css):
        problems.append("the dots are not a keyframe animation")
    if rules.get(".text-area:has(> .text-box[hidden])", {}).get("display") != "none":
        problems.append("the wrapper stays when the box is hidden")  # B149
    return problems


def test_typing_moves_nothing_and_its_dots_are_a_css_animation():
    assert typing_problems(PAGE_CSS.read_text()) == []


def test_the_typing_check_catches_bad_samples():
    good = (
        ".text-area { display: grid; }\n"
        ".text-area > .text-box,\n.text-area > .typing { grid-area: 1 / 1; }\n"
        ".text-box { height: var(--box-height); }\n"
        ".typing::after { animation: dots 1s steps(1) infinite; }\n"
        "@keyframes dots { 50% { opacity: 0; } }\n"
        ".text-area:has(> .text-box[hidden]) { display: none; }"
    )
    assert typing_problems(good) == []
    kept = good.replace(".text-area:has(> .text-box[hidden]) { display: none; }", "")
    assert typing_problems(kept) == ["the wrapper stays when the box is hidden"]
    assert typing_problems(good.replace("display: grid", "display: block")) == [
        ".text-area is not a grid"
    ]
    beside = good.replace(",\n.text-area > .typing", "")
    assert typing_problems(beside) == [".typing is not in the text area's one cell"]
    growing = good.replace("height: var(--box-height)", "min-height: var(--box-height)")
    assert typing_problems(growing) == [".text-box has no fixed height"]
    no_keyframes = good.replace("@keyframes dots", "@keyframes other")
    assert typing_problems(no_keyframes) == ["the dots are not a keyframe animation"]
    still = good.replace("animation: dots 1s steps(1) infinite;", "")
    assert typing_problems(still) == ["the dots are not a keyframe animation"]


def still_dots_problems(css: str) -> list[str]:
    """Under reduced motion the animation is off, so the dots' own rule is what shows (#90,
    owner's decision): all three dots painted in the text color, still, never blank. Only the
    keyframe steps may make a dot transparent; css_rules_in_media skips them (B147)."""
    own: dict[str, str] = {}
    for media, sels, body in css_rules_in_media(css):
        if media is None and ".typing::after" in sels:
            own.update(declared(body))
    problems = []
    if own.get("background") != "currentColor":
        problems.append("the first dot is not painted in the text color")
    shadows = own.get("box-shadow", "")
    if shadows.count("currentColor") != 2 or "transparent" in shadows:
        problems.append("the second and third dots are not both painted in the text color")
    if own.get("width") != "var(--typing-dot)" or own.get("height") != "var(--typing-dot)":
        problems.append("the dots are not --typing-dot wide and tall")
    if any(own.get(p) for p in ("opacity", "visibility")):
        problems.append("the dots' own rule hides them")
    return problems


def test_with_the_animation_off_all_three_dots_show():
    assert still_dots_problems(PAGE_CSS.read_text()) == []


def test_the_still_dots_check_catches_bad_samples():
    two = "calc(2 * var(--typing-dot)) 0 currentColor, calc(4 * var(--typing-dot)) 0 currentColor"
    good = (
        ".typing::after { width: var(--typing-dot); height: var(--typing-dot);"
        f" background: currentColor; box-shadow: {two}; animation: dots 1s infinite; }}\n"
        "@keyframes dots { 0% { box-shadow: 0 0 transparent; } }\n"
        "@media (prefers-reduced-motion: reduce) { * { animation: none !important; } }"
    )
    assert still_dots_problems(good) == []
    blank_start = good.replace(f"box-shadow: {two}", "box-shadow: 0 0 transparent, 0 0 transparent")
    assert still_dots_problems(blank_start) == [
        "the second and third dots are not both painted in the text color"
    ]
    no_fill = good.replace("background: currentColor;", "")
    assert still_dots_problems(no_fill) == ["the first dot is not painted in the text color"]
    faded = good.replace("animation:", "opacity: 0; animation:")
    assert still_dots_problems(faded) == ["the dots' own rule hides them"]
    assert still_dots_problems(good.replace("width: var(--typing-dot)", "width: 0")) == [
        "the dots are not --typing-dot wide and tall"
    ]


# --- A saved hearing reopens on its page (reopen-hearings, #84) ---------------------------------


async def test_a_saved_hearings_page_after_a_restart_in_every_end_state(app_runner, store):  # noqa: F811
    s = settings()
    auth = FakeClient({m: [Fail(FailureKind.AUTH, status=401)] for m in s.representative_models})
    pages, runners = {}, []
    for client in (None, auth, CrashingClient()):
        runner = app_runner(client, store=store)
        hearing_id, _ = await finished(runner)
        runners.append(runner)
        pages[hearing_id] = await get(f"/hearings/{hearing_id}")
    stopped_runner = app_runner(held_judges(asyncio.Event()), store=store)
    stopped_id = await start()
    pages[stopped_id] = await get(f"/hearings/{stopped_id}")
    await stopped_runner.aclose()  # stopped at shutdown, and saved
    for runner in runners:
        await wait_for_saves(runner)

    app_runner(store=store)  # the restart
    for hearing_id, before in pages.items():
        assert await get(f"/hearings/{hearing_id}") == before
        assert before[0] == 200
        assert_back_link_first(before[2])  # the way back, in every end state (#90)


async def test_a_dropped_hearing_that_was_saved_gets_its_page(app_runner, store):  # noqa: F811
    runner = app_runner(store=store)
    first_id, _ = await finished(runner)
    for _ in range(KEEP_FINISHED_HEARINGS):
        await finished(runner)
    await wait_for_saves(runner)

    status, _, html = await get(f"/hearings/{first_id}")

    assert status == 200
    assert len(Page(html).cards) == 7


async def test_a_row_that_fails_validation_gets_the_500_page(app_runner, store, store_url):  # noqa: F811
    runner = app_runner(store=store)
    hearing_id, _ = await finished(runner)
    await wait_for_saves(runner)
    broken = contradictory(store.load(hearing_id).result.model_dump_json())
    edit_rows(store_url, "UPDATE hearings SET result = :r", r=broken)
    app_runner(store=store)  # the restart

    status, content_type, html = await get(f"/hearings/{hearing_id}")

    assert status == 500 and content_type.startswith("text/html")
    assert_message_page(html, LABELS.reopen_unreadable_title, LABELS.reopen_unreadable_body)


async def test_a_database_that_fails_while_loading_gets_the_503_page(app_runner, store, store_url):  # noqa: F811
    app_runner(store=store)
    edit_rows(store_url, "DROP TABLE hearings")

    async with Request("GET", f"/hearings/{'0' * 32}") as reply:
        html = (await reply.body_bytes()).decode()

    assert reply.status == 503 and reply.headers["content-type"].startswith("text/html")
    assert reply.headers["retry-after"] == str(RETRY_AFTER_S)
    assert_message_page(html, LABELS.reopen_unavailable_title, LABELS.reopen_unavailable_body)


# --- The download link (reopen-hearings, #84) ---------------------------------------------------


async def test_the_download_link_is_in_the_page_hidden(app_runner):
    runner = app_runner()
    hearing_id, _ = await finished(runner)

    status, _, html = await get(f"/hearings/{hearing_id}")

    assert status == 200
    url = f"/hearings/{hearing_id}/export.json"
    assert html.count(f'href="{url}"') == 1
    match = re.search(
        r"<div ([^>]*)>\s*<p class=\"export\"><a href=\""
        + re.escape(url)
        + r"\" download>([^<]*)</a>",
        html,
    )
    assert match, "the link, with download, first in the block shown after the end"
    assert 'data-field="export"' in match.group(1) and "hidden" in match.group(1)
    assert match.group(2) == LABELS.export_link


# --- The entry card to the past hearings, after the end (#85) -----------------------------------


async def test_the_past_hearings_card_is_inside_the_block_shown_after_the_end(app_runner):
    """The block is hidden in the HTML, and the page's script shows it only once a final event
    is applied (view.js exportShown; its Node tests cover finished, failed, stopped, before the
    end and a lost connection). So the card is hidden until the end, with the download link."""
    runner = app_runner()
    hearing_id, _ = await finished(runner)

    _, _, html = await get(f"/hearings/{hearing_id}")

    start = html.index('<div class="after-end" data-field="export" hidden>')
    block = html[start : html.index("</div>", start)]
    assert '<section class="entry-card">' in block
    assert f"{escape(LABELS.past_card_hearing)}</p>" in block
    assert f'<a class="button button-quiet" href="/hearings">{LABELS.past_card_button}</a>' in block
    card = block[block.index('<section class="entry-card">') :]
    for attribute in ("data-field", "data-banner", "data-filter"):
        assert attribute not in card  # the page's script looks these up page-wide
    assert html.count('class="entry-card"') == 1


# --- Layout fixes (#95) ---------------------------------------------------------------------------


def rules_in(css: str, media: str | None) -> dict[str, dict[str, str]]:
    """Every selector's declarations inside one @media condition (None: outside every @media),
    merged in file order, each value with its whitespace collapsed (a calc() may span lines)."""
    found: dict[str, dict[str, str]] = {}
    for condition, selectors, body in css_rules_in_media(css):
        if condition == media:
            for selector in selectors:
                values = {p: " ".join(v.split()) for p, v in declared(body).items()}
                found.setdefault(" ".join(selector.split()), {}).update(values)
    return found


TWO_LINES = "calc(2 * var(--one-line))"

CHIP_ROW = "var(--chip-row)"
NARROW = "(max-width: 760px)"  # where the status text takes its own row (#97)


def status_line_problems(css: str, tokens: str) -> list[str]:
    """B148 (#95): the status line keeps its chips' room from the start, so nothing below it
    moves when the mode and seed chips arrive. One chip row on a wide screen; on a phone the
    status text takes the first row and the line keeps two chip rows under it (the two chips do
    not fit side by side at 375 px). The chip row is a token. #97: up to 760 px the status text
    takes the first row too and the line keeps one chip row under it, since with the longest
    status text the text and both chips do not fit one row below about 680 px (the cards moved
    40 px there)."""
    problems = []
    if "--chip-row:" not in tokens:
        problems.append("no --chip-row token")
    if rules_in(css, None).get(".status-line", {}).get("min-height") != CHIP_ROW:
        problems.append("the status line does not keep one chip row")
    phone = rules_in(css, PHONE)
    if f"2 * {CHIP_ROW}" not in phone.get(".status-line", {}).get("min-height", ""):
        problems.append("on a phone the status line does not keep two chip rows")
    narrow = rules_in(css, NARROW)
    if narrow.get(".status-text", {}).get("flex-basis") != "100%":
        problems.append(f"inside {NARROW} the status text does not take the first row")
    if CHIP_ROW not in narrow.get(".status-line", {}).get("min-height", ""):
        problems.append(f"inside {NARROW} the status line does not keep a chip row")
    return problems


def test_the_status_line_keeps_the_chips_room_from_the_start():
    assert status_line_problems(PAGE_CSS.read_text(), TOKENS_CSS.read_text()) == []


def test_the_status_line_check_catches_bad_samples():
    tokens = ":root { --chip-row: calc(var(--text-sm) * var(--leading) + 2px); }"
    good = (
        f".status-line {{ display: flex; min-height: {CHIP_ROW}; }}\n"
        f"@media {PHONE} {{ .status-line {{ min-height: calc(\n"
        f"    var(--text-base) * var(--leading) + 2 * var(--space-2) + 2 * {CHIP_ROW}\n  ); }}\n"
        "}\n"
        f"@media {NARROW} {{ .status-line {{ min-height: calc(\n"
        f"    var(--text-base) * var(--leading) + var(--space-2) + {CHIP_ROW}\n  ); }}\n"
        "  .status-text { flex-basis: 100%; } }"
    )
    assert status_line_problems(good, tokens) == []
    assert status_line_problems(good, ":root { --one-line: 1lh; }") == ["no --chip-row token"]
    no_wide = good.replace(f"display: flex; min-height: {CHIP_ROW};", "display: flex;")
    assert status_line_problems(no_wide, tokens) == ["the status line does not keep one chip row"]
    one_row = good.replace(f"2 * {CHIP_ROW}", "var(--space-1)")
    assert status_line_problems(one_row, tokens) == [
        "on a phone the status line does not keep two chip rows"
    ]
    beside = good.replace("flex-basis: 100%", "flex-basis: auto")
    assert status_line_problems(beside, tokens) == [
        f"inside {NARROW} the status text does not take the first row"
    ]
    only_phone = good.replace(NARROW, PHONE)
    assert status_line_problems(only_phone, tokens) == [
        "on a phone the status line does not keep two chip rows",  # the 760 rule came after it
        f"inside {NARROW} the status text does not take the first row",
        f"inside {NARROW} the status line does not keep a chip row",
    ]


# Readable over the snow (#99): the status line and the small muted lines on the page's background
# sit on a solid strip, painted by a spread shadow so no box changes size. The strip's color is a
# token, the panel on a hearing's page and transparent elsewhere (home shows the case header too).
STRIPPED = (
    ".status-line",
    ".case-number",
    ".case-header .note",
    ".part-note",
    ".totals",
    ".export",
)
STRIP = "var(--strip-color)"
STRIP_SHADOW = f"0 0 0 var(--space-2) {STRIP}"
# Once the download block shows, the totals' strip runs on over the download line under it, so
# the two make one rectangle, not steps: an ::after behind the text, the totals' own strip off.
SHARED = ".totals:has(+ .after-end:not([hidden]))"
# The status line's reserved heights (B148, #97), exactly as they were before the strip.
STATUS_HEIGHTS = {
    None: CHIP_ROW,
    NARROW: f"calc(var(--text-base) * var(--leading) + var(--space-2) + {CHIP_ROW})",
    PHONE: f"calc( var(--text-base) * var(--leading) + 2 * var(--space-2) + 2 * {CHIP_ROW} )",
}


def strip_problems(css: str, token_css: str) -> list[str]:
    problems = []
    rules = {media: rules_in(css, media) for media in STATUS_HEIGHTS}
    for selector in STRIPPED:
        rule = rules[None].get(selector, {})
        if rule.get("background") != STRIP or rule.get("box-shadow") != STRIP_SHADOW:
            problems.append(f"{selector} has no strip")
        if any("padding" in prop for r in rules.values() for prop in r.get(selector, {})):
            problems.append(f"{selector} has padding, so the strip changes its size")
    shared, own = rules[None].get(SHARED + "::after", {}), rules[None].get(SHARED, {})
    if shared.get("background") != STRIP or shared.get("box-shadow") != STRIP_SHADOW:
        problems.append("the totals and the download line have no shared strip")
    if shared.get("z-index") != "-1" or own.get("box-shadow") != "none":
        problems.append("the shared strip is drawn over the download line")
    for media, height in STATUS_HEIGHTS.items():
        if rules[media].get(".status-line", {}).get("min-height") != height:
            problems.append(f"the status line's height changed ({media})")
    if tokens(token_css)["strip-color"] != "transparent":
        problems.append("the strip shows outside a hearing's page")
    storm = tokens(token_css, "storm")
    if storm["strip-color"] != storm["color-panel"]:
        problems.append("the strip is not the panel color on a hearing's page")
    return problems


def test_small_text_on_a_hearings_page_sits_on_a_strip():
    assert strip_problems(PAGE_CSS.read_text(), TOKENS_CSS.read_text()) == []


GOOD_STRIP = (
    f"{', '.join(STRIPPED)} {{ background: {STRIP}; box-shadow: {STRIP_SHADOW}; }}\n"
    f"{SHARED} {{ position: relative; background: none; box-shadow: none; }}\n"
    f"{SHARED}::after {{ z-index: -1; background: {STRIP}; box-shadow: {STRIP_SHADOW}; }}\n"
    f".status-line {{ min-height: {STATUS_HEIGHTS[None]}; }}\n"
    f"@media {NARROW} {{ .status-line {{ min-height: {STATUS_HEIGHTS[NARROW]}; }} }}\n"
    f"@media {PHONE} {{ .status-line {{ min-height: {STATUS_HEIGHTS[PHONE]}; }} }}"
)
GOOD_STRIP_TOKENS = (
    ":root { --color-panel: #18202a; --strip-color: transparent; }\n"
    ".theme-storm { --color-panel: #121820; --strip-color: var(--color-panel); }"
)


def assert_strip_check_catches_bad_samples(check) -> None:
    assert check(GOOD_STRIP, GOOD_STRIP_TOKENS) == []
    padded = GOOD_STRIP + "\n.status-line { padding: var(--space-2); }"
    assert check(padded, GOOD_STRIP_TOKENS) == [
        ".status-line has padding, so the strip changes its size"
    ]
    missing = GOOD_STRIP.replace(".totals, ", "")
    assert check(missing, GOOD_STRIP_TOKENS) == [".totals has no strip"]
    stepped = GOOD_STRIP.replace(f"{SHARED}::after", ".totals::before")
    assert check(stepped, GOOD_STRIP_TOKENS) == [
        "the totals and the download line have no shared strip",
        "the shared strip is drawn over the download line",
    ]
    on_top = GOOD_STRIP.replace("z-index: -1; ", "")
    assert check(on_top, GOOD_STRIP_TOKENS) == ["the shared strip is drawn over the download line"]
    taller = GOOD_STRIP.replace(
        f"min-height: {CHIP_ROW};", "min-height: calc(2 * var(--chip-row));"
    )
    assert check(taller, GOOD_STRIP_TOKENS) == ["the status line's height changed (None)"]
    everywhere = GOOD_STRIP_TOKENS.replace("transparent", "var(--color-panel)")
    assert check(GOOD_STRIP, everywhere) == ["the strip shows outside a hearing's page"]
    see_through = GOOD_STRIP_TOKENS.replace(
        "--strip-color: var(--color-panel)", "--strip-color: transparent"
    )
    assert check(GOOD_STRIP, see_through) == [
        "the strip is not the panel color on a hearing's page"
    ]


async def test_the_download_line_comes_right_after_the_totals(app_runner):
    """The shared strip's selector (SHARED) needs the download block right after the totals,
    and the download line first in it, right under the totals."""
    app_runner()
    hearing_id = await start()

    _, _, html = await get(f"/hearings/{hearing_id}")

    after_totals = html[html.index('class="totals"') :]
    block = after_totals[after_totals.index("</p>") + len("</p>") :].lstrip()
    assert block.startswith('<div class="after-end"')
    assert block[block.index(">") + 1 :].lstrip().startswith('<p class="export">')


def test_the_strip_check_catches_bad_samples():
    assert_strip_check_catches_bad_samples(strip_problems)


def test_a_removed_strip_check_fails_the_test():
    with pytest.raises(AssertionError):
        assert_strip_check_catches_bad_samples(lambda css, token_css: [])


ROLE_LINE = ".chat .role"


def role_line_problems(css: str) -> list[str]:
    """A bubble's role line keeps two lines at every width (#95), so every bubble's head is the
    same height whether its line wraps or not."""
    if rules_in(css, None).get(ROLE_LINE, {}).get("min-height") != TWO_LINES:
        return ["a bubble's role line does not keep two lines"]
    return []


def test_a_bubbles_role_line_keeps_two_lines():
    assert role_line_problems(PAGE_CSS.read_text()) == []


def test_the_role_line_check_catches_bad_samples():
    good = f"{ROLE_LINE} {{ min-height: {TWO_LINES}; line-height: var(--leading-snug); }}"
    assert role_line_problems(good) == []
    assert role_line_problems(good.replace(TWO_LINES, "var(--one-line)")) != []
    assert role_line_problems(f"@media {PHONE} {{ {good} }}") != []  # at every width
    assert role_line_problems(good.replace(ROLE_LINE, ".role")) != []


JUDGES_ONE_COLUMN = "(max-width: 900px)"
JUDGES_SIDE_BY_SIDE = "(min-width: 901px)"
JUDGE_HEAD = ".judges .card-head"


def judge_head_problems(css: str) -> list[str]:
    """Where the three judges sit side by side, a judge's state label wraps under the name, so
    the name and the role line get the card's width (#95): Judge C's role line wrapped beside
    the label and its text sat lower than the other judges'. The query starts where the judges'
    one-column query ends."""
    problems = []
    if rules_in(css, JUDGES_ONE_COLUMN).get(".judges", {}).get("grid-template-columns") is None:
        problems.append(f"the judges are not one column inside {JUDGES_ONE_COLUMN}")
    wide = rules_in(css, JUDGES_SIDE_BY_SIDE)
    if wide.get(JUDGE_HEAD, {}).get("flex-wrap") != "wrap":
        problems.append("a judge's head does not wrap")
    if "100%" not in wide.get(f"{JUDGE_HEAD} .who", {}).get("flex", ""):
        problems.append("a judge's name does not fill the head's first row")
    if "var(--avatar-size)" not in wide.get(f"{JUDGE_HEAD} .pill", {}).get("margin-left", ""):
        problems.append("a judge's state label is not under the name")
    return problems


def test_a_judges_state_label_sits_under_the_name_where_the_judges_are_side_by_side():
    assert judge_head_problems(PAGE_CSS.read_text()) == []


def test_the_judge_head_check_catches_bad_samples():
    good = (
        f"@media {JUDGES_ONE_COLUMN} {{ .judges {{ grid-template-columns: minmax(0, 1fr); }} }}\n"
        f"@media {JUDGES_SIDE_BY_SIDE} {{ {JUDGE_HEAD} {{ flex-wrap: wrap; }}\n"
        f"  {JUDGE_HEAD} .who {{ flex: 1 1 calc(100% - var(--avatar-size)); }}\n"
        f"  {JUDGE_HEAD} .pill {{ margin-left: calc(var(--avatar-size) + var(--space-3)); }} }}"
    )
    assert judge_head_problems(good) == []
    assert judge_head_problems(good.replace("flex-wrap: wrap", "flex-wrap: nowrap")) == [
        "a judge's head does not wrap"
    ]
    assert judge_head_problems(good.replace("calc(100% - var(--avatar-size))", "1")) == [
        "a judge's name does not fill the head's first row"
    ]
    assert judge_head_problems(good.replace("margin-left", "margin-right")) == [
        "a judge's state label is not under the name"
    ]
    other_query = good.replace(JUDGES_SIDE_BY_SIDE, "(min-width: 761px)")
    assert len(judge_head_problems(other_query)) == 3
    assert judge_head_problems(good.replace(JUDGES_ONE_COLUMN, "(max-width: 760px)")) == [
        f"the judges are not one column inside {JUDGES_ONE_COLUMN}"
    ]


# --- A bubble's state label under the name where the lanes are narrow (#97, B155) ---------------

NARROW_LANES = "(min-width: 761px) and (max-width: 1040px)"
BUBBLE_HEAD = ".chat .card-head"


def bubble_head_problems(css: str) -> list[str]:
    """Between 761 and 1040 px the two lanes sit side by side but are narrow: beside the state
    label a role line's longer part wrapped at every width from 761 to 988 px (measured), so the
    head wraps and the name and role line fill its first row, putting the label under them."""
    narrow = rules_in(css, NARROW_LANES)
    problems = []
    if narrow.get(BUBBLE_HEAD, {}).get("flex-wrap") != "wrap":
        problems.append(f"a bubble's head does not wrap inside {NARROW_LANES}")
    if narrow.get(f"{BUBBLE_HEAD} .who", {}).get("flex") != "1 1 100%":
        problems.append(
            f"a bubble's name and role line do not fill the first row inside {NARROW_LANES}"
        )
    return problems


def test_a_bubbles_state_label_sits_under_the_name_where_the_lanes_are_narrow():
    assert bubble_head_problems(PAGE_CSS.read_text()) == []


def assert_bubble_head_check_catches_bad_samples(check) -> None:
    good = (
        f"@media {NARROW_LANES} {{ {BUBBLE_HEAD} {{ flex-wrap: wrap; }}\n"
        f"  {BUBBLE_HEAD} .who {{ flex: 1 1 100%; }} }}"
    )
    assert check(good) == []
    assert check(good.replace("flex-wrap: wrap", "flex-wrap: nowrap")) == [
        f"a bubble's head does not wrap inside {NARROW_LANES}"
    ]
    assert check(good.replace("1 1 100%", "1")) == [
        f"a bubble's name and role line do not fill the first row inside {NARROW_LANES}"
    ]
    assert len(check(good.replace(NARROW_LANES, "(min-width: 761px)"))) == 2
    assert len(check(PAGE_CSS.read_text().replace(NARROW_LANES, "(min-width: 9999px)"))) == 2


def test_the_bubble_head_check_catches_bad_samples():
    assert_bubble_head_check_catches_bad_samples(bubble_head_problems)


def test_a_removed_bubble_head_check_fails_the_test():
    with pytest.raises(AssertionError):
        assert_bubble_head_check_catches_bad_samples(lambda css: [])


# --- An advocate's argument in labeled parts (#101) ------------------------------------------

# One padding, not two (B163): with both, a following box's top edge sat 4 px above a line's start
# and showed the line above's descenders.
LINES = "calc({n} * var(--text-md) * var(--leading) + var(--space-1))"
LABELED = ".chat .sections"


def box_height_problems(token_css: str) -> list[str]:
    """Each text box is a whole number of lines plus one padding (7 for an argument, 9 for a
    ruling), so a box that follows its newest line has its top edge on a line's start."""
    problems = []
    for name, lines in (("box-height", 7), ("box-height-judge", 9)):
        found = re.search(rf"--{name}:\s*([^;]+);", token_css)
        if not found or " ".join(found.group(1).split()) != LINES.format(n=lines):
            problems.append(f"--{name} is not {lines} lines plus one padding")
    if not re.search(r"--fade-height:\s*[\d.]+rem;", token_css):
        problems.append("no --fade-height")
    return problems


def labeled_box_problems(css: str) -> list[str]:
    """The advocates' labeled list: the text box's height, closed with no scrolling and a fade,
    opened to its own height; labels in the side color right above their text; a hairline
    between parts; the judges' list unchanged; and --accent as text only inside the lanes."""
    rules = rules_in(css, None)
    want = {
        LABELED: {
            "position": "relative",
            "gap": "0",
            "height": "var(--box-height)",
            "padding": "var(--space-1) 0",
            "overflow": "hidden",
        },
        f"{LABELED} dt": {"color": "var(--accent)"},
        f"{LABELED} dt:not(:first-of-type)": {
            "margin-top": "var(--space-3)",
            "padding-top": "var(--space-3)",
            "border-top": "1px solid var(--color-line)",
        },
        f"{LABELED}::after": {
            "position": "absolute",
            "inset-block-end": "0",
            "height": "var(--fade-height)",
            "background": "linear-gradient(transparent, var(--color-panel))",
            "pointer-events": "none",
        },
        f"{LABELED}.is-open": {"height": "auto"},
        f"{LABELED}.is-open::after": {"display": "none"},
        ".sections": {"gap": "var(--space-3)"},  # the judges keep their gap
        ".text-area:has(> .text-box[hidden])": {"display": "none"},  # no space under the list
    }
    problems = [
        f"{selector} {{ {prop}: {value} }} is missing"
        for selector, props in want.items()
        for prop, value in props.items()
        if rules.get(selector, {}).get(prop) != value
    ]
    for _media, selectors, body in css_rules_in_media(css):
        values = declared(body)
        outside = [s for s in selectors if not s.startswith(".chat ")]
        if outside and "var(--accent)" in values.get("color", ""):
            problems.append(f"--accent is a text color outside the lanes: {', '.join(outside)}")
        if any(".sections" in s for s in outside) and "border-top" in values:
            problems.append(f"a line on the judges' sections: {', '.join(outside)}")
    return problems


def test_each_text_box_holds_whole_lines():
    assert box_height_problems(TOKENS_CSS.read_text()) == []


def test_the_box_height_check_catches_bad_samples():
    good = (
        f"--box-height: {LINES.format(n=7)};\n--box-height-judge: {LINES.format(n=9)};\n"
        "--fade-height: 2.75rem;"
    )
    assert box_height_problems(good) == []
    assert box_height_problems(good.replace(LINES.format(n=7), "12.5rem")) == [
        "--box-height is not 7 lines plus one padding"
    ]
    two_paddings = good.replace("+ var(--space-1))", "+ 2 * var(--space-1))")
    assert box_height_problems(two_paddings) == [
        "--box-height is not 7 lines plus one padding",
        "--box-height-judge is not 9 lines plus one padding",
    ]
    assert box_height_problems(good.replace("9 *", "8 *")) == [
        "--box-height-judge is not 9 lines plus one padding"
    ]
    assert box_height_problems(good.replace("--fade-height: 2.75rem;", "")) == ["no --fade-height"]


def test_the_labeled_box_is_closed_faded_and_opens_to_its_own_height():
    assert labeled_box_problems(PAGE_CSS.read_text()) == []


def test_the_labeled_box_check_catches_bad_samples():
    css = PAGE_CSS.read_text()
    assert labeled_box_problems(css) == []
    closed_end = "  overflow: hidden;\n}\n\n.chat .sections dt {"
    scrolling = css.replace(closed_end, "}\n\n.chat .sections dt {")
    assert labeled_box_problems(scrolling) == [".chat .sections { overflow: hidden } is missing"]
    no_fade = css.replace("height: var(--fade-height);", "")
    assert labeled_box_problems(no_fade) == [
        ".chat .sections::after { height: var(--fade-height) } is missing"
    ]
    spaced = css.replace("  gap: 0; /* a label", "  gap: var(--space-3); /* a label")
    assert labeled_box_problems(spaced) == [".chat .sections { gap: 0 } is missing"]
    judges = css + "\n.sections dt { color: var(--accent); border-top: 1px solid red; }"
    assert labeled_box_problems(judges) == [
        "--accent is a text color outside the lanes: .sections dt",
        "a line on the judges' sections: .sections dt",
    ]
    wrapper = ".text-area:has(> .text-box[hidden]) {\n  display: none;"
    kept = css.replace(wrapper, ".x {\n  display: none;")
    assert labeled_box_problems(kept) == [
        ".text-area:has(> .text-box[hidden]) { display: none } is missing"
    ]


async def test_every_card_has_one_hidden_sections_list_before_its_text(app_runner):
    """#101: the advocates' cards have the list too, in the judges' place, hidden until filled."""
    runner = app_runner()
    hearing_id, _ = await finished(runner)

    _, _, html = await get(f"/hearings/{hearing_id}")

    cards = re.findall(r'<article class="card[^"]*" id="card-([\w-]+)".*?</article>', html, re.S)
    assert len(cards) == len(expected_cast())
    for key, card in zip(cards, re.findall(r"<article .*?</article>", html, re.S), strict=True):
        assert card.count('data-field="sections"') == 1, key
        assert '<dl class="sections" data-field="sections" hidden></dl>' in card, key
        assert card.index('data-field="sections"') < card.index('data-field="text"'), key
