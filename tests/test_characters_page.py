"""The Characters page (#93): GET /characters, drawn on the server from the one speaker list and
the case's descriptions, with no script, and never asking the store. Its data is tested in
test_page_data.py, the home page's card in test_start_form.py."""

import re
from html import unescape
from pathlib import Path

import pytest
from test_hearing_page import BACK_LINK
from test_start_form import Elements
from test_stream import (
    Request,
    serve,  # noqa: F401 (a fixture: a fresh runner and storage state on the app)
    start,
)

import verdikt.main
from verdikt.case import CASE
from verdikt.config import HearingKind
from verdikt.labels import LABELS
from verdikt.page import build_page_data, initials_for


async def get(path: str) -> tuple[int, str, str]:
    async with Request("GET", path) as reply:
        body = (await reply.body_bytes()).decode()
    return reply.status, reply.headers["content-type"], body


def expected_groups() -> list[tuple[str, list[dict]]]:
    """Each group's heading and its speakers' name, role line and description, in order."""
    words = {"defense": LABELS.filter_defense, "prosecution": LABELS.filter_prosecution}
    groups = [
        (
            words[seat.value],
            [
                {"name": r.name, "role": r.role_line, "description": r.description}
                for r in CASE.representatives_for(seat)
            ],
        )
        for seat in CASE.seats
    ]
    judges = [
        {
            "name": j.label,
            "role": f"{LABELS.judge_subtitle} {j.thinker}",
            "description": j.description,
        }
        for j in CASE.judges
    ]
    return [*groups, (LABELS.filter_judges, judges)]


def groups_in(html: str) -> list[tuple[str, list[dict]]]:
    """The page's groups as drawn: each <h2> and its cards' name, role line and description."""
    found = []
    for section in re.findall(r'<section class="character-group">(.*?)</section>', html, re.S):
        [heading] = re.findall(r"<h2>(.*?)</h2>", section)
        cards = [
            {
                "name": unescape(name),
                "role": unescape(re.sub(r"<[^>]+>", "", role)),  # its parts' text (B155)
                "description": unescape(description),
            }
            for name, role, description in re.findall(
                r'<div class="character-head">\s*<h3>(.*?)</h3>\s*<p class="role">(.*?)</p>'
                r'\s*</div>\s*<p class="character-description">(.*?)</p>',
                section,
                re.S,
            )
        ]
        found.append((unescape(heading), cards))
    return found


def pictures(html: str) -> list[dict]:
    page = Elements(html)
    return [e for e in page.tags if "character-picture" in page.classes(e)]


# --- A Characters page lists the seven speakers -------------------------------------------------


async def test_seven_cards_in_three_groups(serve):  # noqa: F811
    serve()
    status, content_type, html = await get("/characters")

    assert status == 200 and content_type.startswith("text/html")
    assert re.findall(r"<h1>(.*?)</h1>", html) == [LABELS.characters_title]
    assert f"<title>{LABELS.characters_title} · {LABELS.site_name}</title>" in html
    assert groups_in(html) == expected_groups()
    assert [len(cards) for _, cards in groups_in(html)] == [2, 2, 3]


async def test_a_judges_card_has_its_label_and_the_thinker(serve):  # noqa: F811
    serve()
    _, _, html = await get("/characters")

    _, judges = groups_in(html)[-1]
    for judge, card in zip(CASE.judges, judges, strict=True):
        assert card["name"] == judge.label
        assert card["role"] == f"Judge profile based on {judge.thinker}"


async def test_the_pictures_are_decorative_and_on_top(serve):  # noqa: F811
    serve()
    _, _, html = await get("/characters")

    boxes = pictures(html)
    assert len(boxes) == 7
    assert all(box["attrs"].get("aria-hidden") == "true" for box in boxes)
    images = Elements(html).by_tag("img")
    assert len(images) == 7 and all(img["attrs"].get("alt") == "" for img in images)
    for card in re.findall(r'<article class="character-card[^"]*">(.*?)</article>', html, re.S):
        assert card.index("character-picture") < card.index("<h3>")


async def test_the_pages_pictures_are_the_committed_files(serve):  # noqa: F811
    serve()
    _, _, html = await get("/characters")

    advocates = [r.key for seat in CASE.seats for r in CASE.representatives_for(seat)]
    keys = advocates + [j.key for j in CASE.judges]
    srcs = [img["attrs"]["src"] for img in Elements(html).by_tag("img")]
    assert srcs == [f"/static/avatars/{key}.jpg" for key in keys]


async def test_initials_with_an_empty_avatars_folder(serve, monkeypatch, tmp_path):  # noqa: F811
    serve()
    monkeypatch.setattr(verdikt.main, "AVATARS_DIR", tmp_path)
    _, _, html = await get("/characters")

    assert Elements(html).by_tag("img") == []
    advocates = [r for seat in CASE.seats for r in CASE.representatives_for(seat)]
    expected = [initials_for(r.name) for r in advocates]
    expected += [initials_for(j.label, judge=True) for j in CASE.judges]
    assert [box["text"].strip() for box in pictures(html)] == expected


# --- The Characters page links back to the case at the top --------------------------------------


async def test_the_back_link_comes_first_as_on_the_past_hearings_page(serve):  # noqa: F811
    serve()
    _, _, html = await get("/characters")
    _, _, list_html = await get("/hearings")

    assert BACK_LINK in list_html
    assert html.count(BACK_LINK) == 1
    main = html.index('<main class="page')
    assert html[html.index(">", main) + 1 :].lstrip().startswith(BACK_LINK)
    assert html.index(BACK_LINK) < html.index("<h1>")


# --- The Characters page follows the page rules -------------------------------------------------


SITE_SCRIPT = '<script type="module" src="http://test/static/js/site/main.js"></script>'


async def test_only_the_site_script_and_no_inline_handler(serve):  # noqa: F811
    """The page's only script is the site module, for the snow button (#99): no inline code."""
    serve()
    _, _, html = await get("/characters")

    assert re.findall(r"<script\b[^>]*>.*?</script>", html, flags=re.DOTALL) == [SITE_SCRIPT]
    assert not re.search(r"\son[a-z]+\s*=", html)


class RefusingStore:
    """A store whose every call fails, and records that it was made."""

    def __init__(self):
        self.calls: list[str] = []

    def _refuse(self, name):
        def call(*args, **kwargs):
            self.calls.append(name)
            raise AssertionError(f"the Characters page called the store's {name}")

        return call

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        return self._refuse(name)


async def test_the_store_is_never_asked(serve):  # noqa: F811
    store = RefusingStore()
    serve(store=store)

    status, _, _ = await get("/characters")

    assert status == 200
    assert store.calls == []


@pytest.mark.parametrize("calls", [["summaries"], ["load", "find"]])
def test_the_refusing_store_records_each_call(calls):
    store = RefusingStore()
    for name in calls:
        with pytest.raises(AssertionError):
            getattr(store, name)()
    assert store.calls == calls


# --- One speaker list on every page -------------------------------------------------------------


async def test_the_same_speakers_on_every_page(serve):  # noqa: F811
    serve()
    _, _, characters_html = await get("/characters")
    _, _, home_html = await get("/")
    speakers = build_page_data("x", HearingKind.OFFLINE)["speakers"]

    avatars = [s["avatar"] for s in speakers]
    home_row = home_html[home_html.index('<div class="portrait-row"') :]
    home_row = home_row[: home_row.index("</div>")]
    assert [i["attrs"]["src"] for i in Elements(home_row).by_tag("img")] == avatars
    assert [i["attrs"]["src"] for i in Elements(characters_html).by_tag("img")] == avatars
    drawn = [card for _, cards in groups_in(characters_html) for card in cards]
    assert [(c["name"], c["role"]) for c in drawn] == [
        (s["name"], s["role_line"]) for s in speakers
    ]


# --- The layout (design D6) ---------------------------------------------------------------------

PAGE_CSS = Path(__file__).parents[1] / "src" / "verdikt" / "static" / "page.css"
PHONE = "(max-width: 760px)"
THREE = "repeat(3, minmax(0, 1fr))"
ONE = "minmax(0, 1fr)"


def media_blocks(css: str) -> tuple[str, dict[str, str]]:
    """The CSS outside any @media, and each @media condition's body."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    inside: dict[str, str] = {}
    outside, i = [], 0
    for match in re.finditer(r"@media\s*([^{]+)\{", css):
        if match.start() < i:
            continue
        depth, j = 1, match.end()
        while depth:
            depth += {"{": 1, "}": -1}.get(css[j], 0)
            j += 1
        outside.append(css[i : match.start()])
        condition = " ".join(match.group(1).split())
        inside[condition] = inside.get(condition, "") + css[match.end() : j - 1]
        i = j
    outside.append(css[i:])
    return "".join(outside), inside


def declarations_of(css: str, selector: str) -> dict[str, str]:
    found: dict[str, str] = {}
    for selectors, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
        if selector in [" ".join(s.split()) for s in selectors.split(",")]:
            for name, value in (d.split(":", 1) for d in body.split(";") if ":" in d):
                found[name.strip()] = " ".join(value.split())
    return found


def layout_problems(css: str) -> list[str]:
    """Three columns on a wide screen, one on a phone, the width limited by a token."""
    outside, inside = media_blocks(css)
    problems = []
    if declarations_of(outside, ".character-grid").get("grid-template-columns") != THREE:
        problems.append("not three columns on a wide screen")
    phone = declarations_of(inside.get(PHONE, ""), ".character-grid")
    if phone.get("grid-template-columns") != ONE:
        problems.append("not one column on a phone")
    width = declarations_of(outside, ".page-characters").get("max-width", "")
    if not re.fullmatch(r"var\(--[a-z-]+\)", width):
        problems.append("the width is not a token")
    return problems


def test_three_columns_one_on_a_phone_and_a_token_width():
    assert layout_problems(PAGE_CSS.read_text()) == []


def test_the_layout_check_catches_bad_samples():
    good = PAGE_CSS.read_text()
    two = good.replace(f"grid-template-columns: {THREE};", "grid-template-columns: 1fr 1fr;")
    assert layout_problems(two) == ["not three columns on a wide screen"]
    no_phone = (
        good + f"\n@media {PHONE} {{ .character-grid {{ grid-template-columns: {THREE}; }} }}"
    )
    assert layout_problems(no_phone) == ["not one column on a phone"]
    literal = good + "\n.page-characters { max-width: 960px; }"
    assert layout_problems(literal) == ["the width is not a token"]


# --- The portrait row's divider on a phone (#93) ------------------------------------------------

PHONE_NARROW = "(max-width: 600px)"


def divider_problems(css: str) -> list[str]:
    """The divider shows on a wide screen and is hidden inside the phone query, where the
    advocates and the judges wrap onto separate lines."""
    outside, inside = media_blocks(css)
    problems = []
    if declarations_of(outside, ".portrait-divider").get("display") == "none":
        problems.append("the divider is hidden on a wide screen")
    if declarations_of(inside.get(PHONE_NARROW, ""), ".portrait-divider").get("display") != "none":
        problems.append("the divider shows on a phone")
    return problems


def test_the_divider_is_hidden_on_a_phone_only():
    assert divider_problems(PAGE_CSS.read_text()) == []


def test_the_divider_check_catches_bad_samples():
    good = PAGE_CSS.read_text()
    rule = ".portrait-divider {\n    display: none;\n  }"
    assert rule in good
    assert divider_problems(good.replace(rule, "")) == ["the divider shows on a phone"]
    hidden = good + "\n.portrait-divider { display: none; }"
    assert divider_problems(hidden) == ["the divider is hidden on a wide screen"]


# --- The judges' text lines up (#95) ------------------------------------------------------------

SIDE_BY_SIDE = "(min-width: 761px)"
JUDGE_HEAD = ".character-card.side-judge .character-head"
NAME_LINE = "var(--text-lg) * var(--leading-tight)"
ROLE_LINE = "var(--text-xs) * var(--leading-snug)"  # #97: the role line is --text-xs
# The name's top margin, two lines of the name, the gap, one line of the role.
HEAD_ROOM = f"calc( var(--space-2) + 2 * {NAME_LINE} + var(--space-2) + {ROLE_LINE} )"


def judge_name_problems(css: str) -> list[str]:
    """Where the three judges sit side by side (above the one-column query), each judge's head
    block (the name and the role line) keeps the room of a two-line name and a one-line role
    line, so Judge C's name, which wraps, does not push its description below the other
    judges', and the role line stays right under every name (#95). The name itself keeps no
    room: that left an empty line between a one-line name and its role line. Selected by side,
    never by a speaker key."""
    outside, inside = media_blocks(css)
    wide = inside.get(SIDE_BY_SIDE, "")
    problems = []
    if (
        declarations_of(inside.get(PHONE, ""), ".character-grid").get("grid-template-columns")
        != ONE
    ):
        problems.append(f"the cards are not one column inside {PHONE}")
    if " ".join(declarations_of(wide, JUDGE_HEAD).get("min-height", "").split()) != HEAD_ROOM:
        problems.append("a judge's head does not keep a two-line name's room")
    if "min-height" in declarations_of(outside, JUDGE_HEAD):
        problems.append("a judge's head keeps the room on a phone too")
    for css_part in (outside, wide):
        if "min-height" in declarations_of(css_part, ".character-card.side-judge h3"):
            problems.append("a judge's name keeps room of its own, apart from its role line")
    return problems


def test_the_judges_heads_keep_a_two_line_names_room_where_they_sit_side_by_side():
    assert judge_name_problems(PAGE_CSS.read_text()) == []


def test_the_judge_head_check_catches_bad_samples():
    room = (
        "calc(\n      var(--space-2) + 2 * var(--text-lg) * var(--leading-tight) + var(--space-2) +"
        "\n        var(--text-xs) * var(--leading-snug)\n    )"
    )
    good = (
        f"@media {PHONE} {{ .character-grid {{ grid-template-columns: {ONE}; }} }}\n"
        f"@media {SIDE_BY_SIDE} {{ {JUDGE_HEAD} {{ min-height: {room}; }} }}"
    )
    assert judge_name_problems(good) == []
    missing = "a judge's head does not keep a two-line name's room"
    one_line = good.replace("2 * var(--text-lg)", "var(--text-lg)")
    assert judge_name_problems(one_line) == [missing]
    assert judge_name_problems(good.replace(SIDE_BY_SIDE, "(min-width: 901px)")) == [missing]
    everywhere = good + f"\n{JUDGE_HEAD} {{ min-height: {room}; }}"
    assert judge_name_problems(everywhere) == ["a judge's head keeps the room on a phone too"]
    old_rule = (
        good + f"\n@media {SIDE_BY_SIDE} {{ .character-card.side-judge h3 {{ min-height: 2lh; }} }}"
    )
    assert judge_name_problems(old_rule) == [
        "a judge's name keeps room of its own, apart from its role line"
    ]


# --- The role line in two fixed lines (#97, B155) ---------------------------------------------

SEPARATOR = " · "
MEDIUM = "(min-width: 761px) and (max-width: 880px)"
TWO = "repeat(2, minmax(0, 1fr))"
ROLE = re.compile(r'<p class="role">(.*?)</p>', re.S)


def role_lines_in(html: str) -> list[str]:
    return ROLE.findall(html)


def expected_role_html(role_line: str) -> str:
    """An advocate's role line: its two parts as blocks, the separator kept for screen readers
    only; a judge's (no separator) as plain text."""
    side, found, tagline = role_line.partition(SEPARATOR)
    if not found:
        return role_line
    return (
        f'<span class="role-part">{side}</span><span class="sr-only">{SEPARATOR}</span>'
        f'<span class="role-part">{tagline}</span>'
    )


@pytest.mark.parametrize("path", ["/characters", "/hearings/{id}"])
async def test_each_role_line_shows_its_two_parts_and_keeps_its_whole_text(serve, path):  # noqa: F811
    serve()
    if "{id}" in path:
        path = path.format(id=await start())
    _, _, html = await get(path)
    advocates = [r.role_line for seat in CASE.seats for r in CASE.representatives_for(seat)]
    judges = [f"{LABELS.judge_subtitle} {j.thinker}" for j in CASE.judges]

    assert all(SEPARATOR in line for line in advocates)  # the case data has the separator
    found = [unescape(line) for line in role_lines_in(html)]
    assert found == [expected_role_html(line) for line in advocates + judges]
    assert [re.sub(r"<[^>]+>", "", line) for line in found] == advocates + judges


def role_css_problems(css: str) -> list[str]:
    """Each part is a block at --text-xs (a bubble's and a Characters card's role line); the
    separator is clipped by .sr-only, never display: none; the Characters grid has two columns
    between the phone query and 880 px."""
    outside, inside = media_blocks(css)
    problems = []
    if declarations_of(outside, ".role-part").get("display") != "block":
        problems.append("a role line's parts are not blocks")
    for selector in (".role", ".character-card .role"):
        if declarations_of(outside, selector).get("font-size") != "var(--text-xs)":
            problems.append(f"{selector} is not --text-xs")
    sr_only = declarations_of(outside, ".sr-only")
    if sr_only.get("clip-path") != "inset(50%)" or sr_only.get("display") == "none":
        problems.append(".sr-only does not clip")
    if (
        declarations_of(inside.get(MEDIUM, ""), ".character-grid").get("grid-template-columns")
        != TWO
    ):
        problems.append(f"the Characters grid is not two columns inside {MEDIUM}")
    return problems


def test_the_role_lines_parts_are_blocks_at_the_small_size():
    assert role_css_problems(PAGE_CSS.read_text()) == []


GOOD_ROLE_CSS = (
    ".role { font-size: var(--text-xs); }\n.role-part { display: block; }\n"
    ".character-card .role { font-size: var(--text-xs); }\n"
    ".sr-only { position: absolute; clip-path: inset(50%); }\n"
    f"@media {MEDIUM} {{ .character-grid {{ grid-template-columns: {TWO}; }} }}"
)


def assert_role_css_check_catches_bad_samples(check) -> None:
    assert check(GOOD_ROLE_CSS) == []
    assert check(GOOD_ROLE_CSS.replace("display: block", "display: inline")) == [
        "a role line's parts are not blocks"
    ]
    assert check(GOOD_ROLE_CSS.replace(".role { font-size: var(--text-xs)", ".role { x: y", 1)) == [
        ".role is not --text-xs"
    ]
    assert check(GOOD_ROLE_CSS.replace("clip-path: inset(50%)", "display: none")) == [
        ".sr-only does not clip"
    ]
    assert check(GOOD_ROLE_CSS.replace(MEDIUM, "(min-width: 761px)")) == [
        f"the Characters grid is not two columns inside {MEDIUM}"
    ]


def test_the_role_css_check_catches_bad_samples():
    assert_role_css_check_catches_bad_samples(role_css_problems)


def test_a_removed_role_css_check_fails_the_test():
    with pytest.raises(AssertionError):
        assert_role_css_check_catches_bad_samples(lambda css: [])
