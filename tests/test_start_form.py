"""The two start forms on the home page (page and case specs, #76, #109). Fake client only, no
network.

The forms' behavior in the browser is tested in Node (tests/js/start/); here: the HTML the
server sends, the start data, the words and the CSS rule that hides the button.
"""

import json
import re
from dataclasses import asdict
from html.parser import HTMLParser
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from markupsafe import escape

from verdikt.case import CASE
from verdikt.config import Settings
from verdikt.labels import LABELS
from verdikt.main import app
from verdikt.page import build_start_data, initials_for

KINDS = ("real", "offline")
PAGE_CSS = Path(__file__).parents[1] / "src" / "verdikt" / "static" / "page.css"
PAGE_URL = re.compile(r"/hearings/[0-9a-f]{32}")
START_WORDS = [name for name in asdict(LABELS) if name.startswith("start_")] + [
    "starting",
    "noscript_start",
    "mode_multi_hint",
    "mode_single_hint",
    "real_checking",
    "real_open",
    "real_budget",
    "real_not_open",
    "real_unchecked",
    "offline_heading",
    "offline_text",
    "offline_button",
]
KEY = "sk-or-test-SECRET-1234567890"
# The line's text for each state, word for word from the page spec.
REAL_TEXTS = {
    "checking": "Checking whether real hearings are open…",
    "open": "Real AI models argue and judge this case, live. It can take a few minutes.",
    "budget": "The budget for real hearings is used up. You can still run an offline hearing.",
    "not_open": "Real hearings aren't open right now. You can still run an offline hearing.",
    "unchecked": "We can't check the budget right now. Try again later, or run an offline hearing.",
}


class Elements(HTMLParser):
    """Every start tag in order, with its attributes and the text directly inside it."""

    VOID = {"input", "meta", "link", "br", "img"}

    def __init__(self, html: str):
        super().__init__()
        self.tags: list[dict] = []
        self._open: list[dict] = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        element = {"tag": tag, "attrs": dict(attrs), "text": ""}
        self.tags.append(element)
        if tag not in self.VOID:
            self._open.append(element)

    def handle_endtag(self, tag):
        while self._open:
            if self._open.pop()["tag"] == tag:
                break

    def handle_data(self, data):
        if self._open:
            self._open[-1]["text"] += data

    def find(self, **attrs) -> list[dict]:
        return [e for e in self.tags if all(e["attrs"].get(k) == v for k, v in attrs.items())]

    def by_tag(self, tag: str) -> list[dict]:
        return [e for e in self.tags if e["tag"] == tag]

    def classes(self, element: dict) -> list[str]:
        return (element["attrs"].get("class") or "").split()


def home(monkeypatch=None, **env) -> str:
    """The home page's HTML, from a fresh app start with these settings in the environment."""
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    with TestClient(app) as client:
        response = client.get("/")
    assert response.status_code == 200
    return response.text


def form_html(page_html: str, kind: str) -> str:
    """One start form's own HTML."""
    (form,) = re.findall(rf'<form [^>]*data-start="{kind}".*?</form>', page_html, flags=re.S)
    return form


def button_of(page: Elements) -> dict:
    (button,) = page.find(**{"data-field": "button"})
    return button


# --- The words --------------------------------------------------------------------------------


def test_only_the_busy_sentence_takes_the_seconds():
    takes = [name for name in START_WORDS if "{seconds}" in getattr(LABELS, name)]
    assert takes == ["start_busy"]


def test_no_start_word_holds_a_fixed_number_of_seconds():
    # B101: the wait comes from Retry-After. "1 second" is the singular sentence, not a wait
    # chosen in advance, so it is the one digit allowed.
    for name in START_WORDS:
        text = getattr(LABELS, name).replace("in 1 second.", "")
        assert not re.search(r"\d", text), name


def test_the_unavailable_words_are_gone():
    assert "hearings_unavailable" not in asdict(LABELS)


# --- The start data ---------------------------------------------------------------------------


@pytest.mark.parametrize("mode", ["multi", "single"])
def test_start_data_follows_the_settings(mode):
    data = build_start_data(Settings(_env_file=None, hearing_mode=mode))

    assert data["default_mode"] == mode
    assert data["start_url"] == "/hearings"
    assert data["state_url"] == "/real-hearings"
    assert data["words"] == asdict(LABELS)
    assert data["modes"] == [
        {"value": "multi", "label": LABELS.mode_multi, "hint": LABELS.mode_multi_hint},
        {"value": "single", "label": LABELS.mode_single, "hint": LABELS.mode_single_hint},
    ]


def test_the_start_data_says_only_whether_a_key_is_missing():
    """No credit, limit or minimum: the browser gets a state from /real-hearings and no more."""
    minimum = {"min_credit_per_hearing_usd": 3.21}
    without = build_start_data(Settings(_env_file=None, **minimum))
    with_key = build_start_data(Settings(_env_file=None, openrouter_api_key=KEY, **minimum))

    assert without["real_not_open"] is True
    assert with_key == {**without, "real_not_open": False}
    assert set(without) == {
        "modes",
        "default_mode",
        "start_url",
        "state_url",
        "real_not_open",
        "words",
    }
    assert "3.21" not in json.dumps(with_key) and KEY not in json.dumps(with_key)


def test_the_data_block_matches_the_settings_and_the_words():
    page_html = home()
    match = re.search(r'<script type="application/json" id="page-data">(.*?)</script>', page_html)

    assert json.loads(match.group(1)) == build_start_data(Settings())


# --- The form ---------------------------------------------------------------------------------


@pytest.mark.parametrize("mode", ["multi", "single"])
def test_the_default_mode_is_checked(monkeypatch, mode):
    page = Elements(home(monkeypatch, HEARING_MODE=mode))
    radios = page.find(type="radio", name="mode")

    assert [r["attrs"]["value"] for r in radios] == ["multi", "single"]
    assert [r["attrs"]["value"] for r in radios if "checked" in r["attrs"]] == [mode]


def test_mode_only():
    page_html = home()
    page = Elements(form_html(page_html, "real"))
    settings = Settings()

    inputs = page.by_tag("input") + page.by_tag("select") + page.by_tag("textarea")
    assert [(i["attrs"].get("type"), i["attrs"].get("name")) for i in inputs] == [
        ("radio", "mode"),
        ("radio", "mode"),
    ]
    for model in (*settings.judge_models, *settings.representative_models, *settings.single_models):
        assert model not in page_html


def test_a_native_submission_goes_home():
    forms = Elements(home()).by_tag("form")

    assert [f["attrs"]["data-start"] for f in forms] == ["real", "offline"]
    for form in forms:
        assert form["attrs"]["action"] == "/"
        assert form["attrs"]["method"] == "get"


def test_the_browser_restores_no_form_state():
    # Firefox keeps a button's disabled flag on a reload unless autocomplete is off (B119).
    page = Elements(home())
    parts = page.by_tag("form") + page.find(**{"data-field": "button"})

    assert len(parts) == 4
    assert all(part["attrs"].get("autocomplete") == "off" for part in parts)


def test_the_notice_and_the_hidden_button():
    page_html = home()

    notice = escape(LABELS.noscript_start)
    assert f'<noscript><p class="notice">{notice}</p></noscript>' in page_html
    for kind in KINDS:
        page = Elements(form_html(page_html, kind))
        assert "js-reveal" in page.classes(button_of(page)), kind


@pytest.mark.parametrize(
    ("kind", "label"), [("real", LABELS.start_button), ("offline", LABELS.offline_button)]
)
def test_both_labels_are_in_the_button(kind, label):
    page = Elements(form_html(home(), kind))
    button = button_of(page)
    tags = page.tags
    inside = tags[tags.index(button) + 1 : tags.index(button) + 3]

    assert [(e["attrs"].get("data-field"), e["text"]) for e in inside] == [
        ("idle", label),
        ("busy", LABELS.starting),
    ]
    assert len(page.find(role="status")) == 1


@pytest.mark.parametrize("kind", KINDS)
def test_one_alert_region_there_from_the_start(kind):
    page = Elements(form_html(home(), kind))
    alerts = page.find(role="alert")

    assert len(alerts) == 1
    tags = page.tags
    start = tags.index(alerts[0])
    inside = tags[start + 1 : start + 3]
    assert [e["attrs"].get("data-field") for e in inside] == ["banner", "old-banner"]
    assert all(e["text"] == "" for e in [alerts[0], *inside])
    # The old banner's copy is never read out: only the live banner speaks (B122).
    assert inside[1]["attrs"].get("aria-hidden") == "true"


@pytest.mark.parametrize("kind", KINDS)
def test_the_banner_sits_right_under_the_button(kind):
    page = Elements(form_html(home(), kind))
    tags = page.tags
    button = button_of(page)
    after = tags[tags.index(button) + 3]  # past the button's two label spans

    assert after["attrs"].get("role") == "alert"


def test_the_page_loads_only_the_start_script():
    scripts = [s["attrs"].get("src") for s in Elements(home()).by_tag("script")]

    assert scripts == [None, "http://testserver/static/js/start/main.js"]


def test_the_servers_ids_fit_the_pattern():
    with TestClient(app) as client:
        response = client.post("/hearings", json={"kind": "offline"})

    assert response.status_code == 201
    assert PAGE_URL.fullmatch(response.json()["url"])


def test_the_hiding_class_keeps_the_space():
    css = PAGE_CSS.read_text()
    (rule,) = re.findall(r"\.js-reveal\s*\{([^}]*)\}", css)

    assert re.search(r"visibility:\s*hidden", rule)
    assert "display" not in rule


# --- The real box (#109) --------------------------------------------------------------------------


def real_line(page_html: str) -> dict[str, tuple[str, bool]]:
    """Each state's text in the line, and whether it is the one that shows."""
    page = Elements(page_html)
    texts = [e for e in page.tags if "data-real" in e["attrs"]]
    return {e["attrs"]["data-real"]: (e["text"], "is-shown" in page.classes(e)) for e in texts}


def closed_parts(page_html: str) -> list[bool]:
    """Whether the box is grey, its choices disabled and its button disabled."""
    page = Elements(page_html)
    (box,) = page.find(**{"data-field": "real-box"})
    (modes,) = page.find(**{"data-field": "modes"})
    button = button_of(Elements(form_html(page_html, "real")))
    return ["is-closed" in page.classes(box), *("disabled" in e["attrs"] for e in (modes, button))]


def test_without_a_key_the_box_is_sent_closed():
    page_html = home()

    assert closed_parts(page_html) == [True, True, True]
    assert real_line(page_html) == {
        name: (text, name == "not_open") for name, text in REAL_TEXTS.items()
    }


def test_with_a_key_the_box_is_sent_open_and_names_no_secret(monkeypatch):
    """The script asks afterwards. With JavaScript off this is what stays: no checking words."""
    page_html = home(monkeypatch, OPENROUTER_API_KEY=KEY, MIN_CREDIT_PER_HEARING_USD="3.21")

    assert closed_parts(page_html) == [False, False, False]
    assert real_line(page_html) == {
        name: (text, name == "open") for name, text in REAL_TEXTS.items()
    }
    assert KEY not in page_html and "3.21" not in page_html and "$" not in page_html


def test_the_reason_can_take_the_focus():
    (line,) = Elements(home()).find(**{"data-field": "real-line"})

    assert line["attrs"]["tabindex"] == "-1"


SHARED_CELL = {
    ".real-line": ("display", "grid"),
    ".real-text": ("grid-area", "1 / 1"),
    ".real-text.is-shown": ("visibility", "visible"),
}


def real_line_problems(css: str) -> list[str]:
    """Every text stays in the layout, in one cell, so the line is as tall as the longest."""
    rules = css_rules(css)
    problems = [
        f"{selector} lacks {name}: {value}"
        for selector, (name, value) in SHARED_CELL.items()
        if rules.get(selector, {}).get(name) != value
    ]
    if rules.get(".real-text", {}).get("visibility") != "hidden":
        problems.append("the other texts show")
    problems += [
        f"{selector} sets display"
        for selector, declarations in rules.items()
        if ".real-text" in selector and "display" in declarations
    ]
    return problems


def test_a_change_of_state_keeps_the_lines_height():
    css = PAGE_CSS.read_text()
    assert real_line_problems(css) == []
    for selector in SHARED_CELL:
        assert real_line_problems(drop_rule(css, selector)), selector
    assert real_line_problems(css + "\n.real-text { display: none; }")


CLOSED = ".start.is-closed "
# The only properties the closed box may set: none of them changes a size.
CLOSED_PROPERTIES = {"color", "background", "border-color", "cursor", "pointer-events"}


def closed_box_problems(css: str) -> list[str]:
    """Grey by color alone, for both tiles and the button, and the reason is left bright."""
    rules = {s: d for s, d in css_rules(css).items() if s.startswith(CLOSED.strip())}
    problems = [
        f"{selector} sets {name}"
        for selector, declarations in rules.items()
        for name in declarations
        if name not in CLOSED_PROPERTIES
    ]
    for part, background in ((".mode", "--color-panel"), (".start-button", "--color-off-bg")):
        colors = {k: rules.get(CLOSED + part, {}).get(k) for k in ("color", "background")}
        if colors != {"color": "var(--color-off-ink)", "background": f"var({background})"}:
            problems.append(f"{part} is not grey")
        if rules.get(CLOSED + part, {}).get("border-color") != "var(--color-off-line)":
            problems.append(f"{part} keeps its border")
    if rules.get(CLOSED + ".mode-hint", {}).get("color") != "var(--color-off-ink)":
        problems.append("the hint is not grey")
    problems += [f"{s} touches the reason" for s in rules if "real-" in s]
    return problems


def test_the_closed_box_is_grey_by_color_alone():
    css = PAGE_CSS.read_text()
    assert closed_box_problems(css) == []
    for part in (".mode", ".mode-hint", ".start-button"):
        assert closed_box_problems(drop_rule(css, CLOSED + part)), part
    assert closed_box_problems(css + "\n.start.is-closed { opacity: 0.5; }")
    assert closed_box_problems(css + "\n.start.is-closed .real-line { color: var(--color-ink); }")


# --- The offline box (#109) ----------------------------------------------------------------------


def offline_box(page_html: str) -> str:
    end = page_html.index("</section>", page_html.index('data-start="offline"'))
    return page_html[page_html.rindex("<section", 0, end) : end]


def test_the_offline_box():
    page_html = home()
    box = offline_box(page_html)
    page = Elements(box)

    assert LABELS.offline_heading == "Offline hearing"
    assert LABELS.offline_button == "Start an offline hearing"
    assert (
        LABELS.offline_text
        == "See how a hearing works, for free. No AI runs here. The text is ready-made."
    )
    assert [h["text"] for h in page.by_tag("h2")] == [LABELS.offline_heading]
    assert f"{LABELS.offline_text}</p>" in box
    assert page.by_tag("input") == []
    assert {"button-quiet", "button-outline"} <= set(page.classes(button_of(page)))
    # Right after the real box, before the past hearings card.
    real_end = page_html.index("</section>", page_html.index('data-start="real"'))
    assert page_html[real_end + len("</section>") :].lstrip().startswith("<section")
    assert page_html.index(box) == page_html.index("<section", real_end)


def test_the_offline_box_is_the_same_with_and_without_a_key(monkeypatch):
    without = offline_box(home())

    assert offline_box(home(monkeypatch, OPENROUTER_API_KEY=KEY)) == without
    assert "disabled" not in without


def test_the_offline_button_is_an_outline_and_keeps_its_label_swap():
    rules = css_rules(PAGE_CSS.read_text())

    assert rules[".button-quiet"]["background"] == "transparent"
    assert rules[".button-outline"] == {
        "color": "var(--color-brass)",
        "border-color": "var(--color-brass)",
    }
    # An entry card's buttons are flex, which would put the two labels side by side.
    assert rules[".entry-card .start-button"]["display"] == "inline-grid"


# --- The CSS the start form depends on (B120, B121, B122) ---------------------------------------


def css_rules(css: str) -> dict[str, dict[str, str]]:
    """Each selector's declarations, outside and inside @media, with comments dropped."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    rules: dict[str, dict[str, str]] = {}
    for selectors, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
        pairs = [d.split(":", 1) for d in body.split(";") if ":" in d]
        declarations = {name.strip(): " ".join(value.split()) for name, value in pairs}
        for selector in selectors.split(","):
            rules.setdefault(" ".join(selector.split()), {}).update(declarations)
    return rules


def drop_rule(css: str, selector: str) -> str:
    """The CSS, comments dropped, without the rule (or the selector, in a list) named this."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    out = css
    for selectors, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
        names = [" ".join(s.split()) for s in selectors.split(",")]
        if selector in names:
            kept = [n for n in names if n != selector]
            out = out.replace(
                selectors + "{" + body + "}", (", ".join(kept) + " {" + body + "}") if kept else ""
            )
    assert out != css, selector
    return out


EMPTY_BANNER = ".start-banner > .banner:empty"


def alert_region_problems(css: str) -> list[str]:
    """B120: the alert region stays in the accessibility tree and takes no space while empty."""
    rules = css_rules(css)
    problems = [
        f"{selector} uses display: none"
        for selector, declarations in rules.items()
        if "start-banner" in selector and declarations.get("display") == "none"
    ]
    region = rules.get(".start-banner", {})
    problems += [f".start-banner sets {p}" for p in ("margin", "padding", "border") if p in region]
    empty = rules.get(EMPTY_BANNER, {})
    problems += [
        f"{EMPTY_BANNER} keeps its {p}"
        for p in ("margin", "padding", "border")
        if empty.get(p) != "0"
    ]
    return problems


LABEL_SWAP = {
    ".start-button": ("display", "inline-grid"),
    ".start-label": ("grid-area", "1 / 1"),
    ".start-label-busy": ("visibility", "hidden"),
    ".start-button.is-busy .start-label:not(.start-label-busy)": ("visibility", "hidden"),
    ".start-button.is-busy .start-label-busy": ("visibility", "visible"),
}


def label_swap_problems(css: str) -> list[str]:
    """B121: both labels share one grid cell, and only the one in use is visible."""
    rules = css_rules(css)
    problems = [
        f"{selector} lacks {name}: {value}"
        for selector, (name, value) in LABEL_SWAP.items()
        if rules.get(selector, {}).get(name) != value
    ]
    # A label taken out of the layout would change the button's size or never show.
    problems += [
        f"{selector} sets display"
        for selector in list(LABEL_SWAP)[1:]
        if "display" in rules.get(selector, {})
    ]
    return problems


OLD_BANNER = {
    ".start-banner": ("display", "grid"),
    ".start-banner > .banner": ("grid-area", "1 / 1"),
    ".start-banner-old": ("visibility", "hidden"),
}


def old_banner_problems(css: str) -> list[str]:
    """B122: the old banner's copy is invisible but keeps its space, in the banner's own cell."""
    rules = css_rules(css)
    problems = [
        f"{selector} lacks {name}: {value}"
        for selector, (name, value) in OLD_BANNER.items()
        if rules.get(selector, {}).get(name) != value
    ]
    if "display" in rules.get(".start-banner-old", {}):
        problems.append(".start-banner-old sets display")
    # B123: a grid item stretches by default, so an empty banner would fill the copy's row.
    if rules.get(".start-banner > .banner", {}).get("align-self") != "start":
        problems.append(".start-banner > .banner lacks align-self: start")
    return problems


def test_the_empty_alert_region_takes_no_space_and_stays_in_the_tree():
    assert alert_region_problems(PAGE_CSS.read_text()) == []


ZERO_BOX = ".start-banner > .banner:empty { margin: 0; padding: 0; border: 0; }"


@pytest.mark.parametrize(
    "bad",
    [
        ".start-banner:empty { display: none; }",
        ".start-banner { display: none; }",
        ".start-banner { margin: 1rem 0 0; } " + ZERO_BOX,
        ".start-banner > .banner:empty { margin: 0; border: 0; }",
        ZERO_BOX + " .start-banner > .banner { display: none; }",
    ],
)
def test_the_alert_region_check_catches_bad_samples(bad):
    assert alert_region_problems(bad)


def test_the_label_swap_keeps_the_size():
    assert label_swap_problems(PAGE_CSS.read_text()) == []


@pytest.mark.parametrize("selector", list(LABEL_SWAP))
def test_the_label_swap_check_fails_without_each_rule(selector):
    assert label_swap_problems(drop_rule(PAGE_CSS.read_text(), selector))


@pytest.mark.parametrize(
    "bad",
    [
        ".start-button { display: inline-flex; }",
        ".start-label { grid-area: auto; }",
        ".start-label-busy { display: none; }",
    ],
)
def test_the_label_swap_check_catches_bad_samples(bad):
    # A later rule wins in CSS, so a bad rule added after the real ones must be caught.
    assert label_swap_problems(PAGE_CSS.read_text() + "\n" + bad)


def test_a_new_try_keeps_the_old_banners_space():
    assert old_banner_problems(PAGE_CSS.read_text()) == []


@pytest.mark.parametrize("selector", list(OLD_BANNER))
def test_the_old_banner_check_fails_without_each_rule(selector):
    assert old_banner_problems(drop_rule(PAGE_CSS.read_text(), selector))


def test_the_old_banner_check_catches_a_collapsing_copy():
    assert old_banner_problems(PAGE_CSS.read_text() + "\n.start-banner-old { display: none; }")


def test_the_old_banner_check_catches_a_stretched_banner():
    stretched = "\n.start-banner > .banner { align-self: stretch; }"
    assert old_banner_problems(PAGE_CSS.read_text() + stretched)


# --- The case spec's home page ----------------------------------------------------------------


def test_the_start_form_follows_the_charge_sheet():
    page_html = home()

    question = page_html.index(str(escape(CASE.charge_sheet.question)))
    assert page_html.index('<form class="start-form"') > question
    assert "Hearings are not available yet." not in page_html


# --- The entry card to the past hearings (#85) --------------------------------------------------


PAST_TITLE = f'<h2 class="entry-card-title">{LABELS.past_card_title}</h2>'


def test_the_home_page_has_the_past_hearings_card_after_the_form():
    # Cut from the Past hearings card's own title: since #93 the Characters card is the first
    # entry card on the page, above the case header.
    html = home()

    card = html[html.index(PAST_TITLE) :]
    assert html.index('<form class="start-form"') < html.index(PAST_TITLE)
    assert f"{escape(LABELS.past_card_home)}</p>" in card
    assert f'<a class="button button-quiet" href="/hearings">{LABELS.past_card_button}</a>' in card


def test_the_start_button_is_the_only_solid_button_on_the_home_page():
    page = Elements(home())

    solid = [
        e
        for e in page.tags
        if "button" in page.classes(e) and "button-quiet" not in page.classes(e)
    ]
    assert [e["text"].strip() for e in solid] == [""]  # its two labels are in spans
    assert button_of(Elements(form_html(home(), "real"))) in solid


# --- The Characters card at the top, with its row of portraits (#93) ----------------------------

CHARACTERS_TITLE = f'<h2 class="entry-card-title">{LABELS.characters_card_title}</h2>'


def characters_card(html: str) -> str:
    start = html.rindex('<section class="entry-card">', 0, html.index(CHARACTERS_TITLE))
    return html[start : html.index("</section>", start)]


def speakers_in_case_order() -> list[tuple[str, str]]:
    """(key, side) of every speaker: the advocates by seat, then the judges."""
    advocates = [(r.key, s.value) for s in CASE.seats for r in CASE.representatives_for(s)]
    return advocates + [(j.key, "judge") for j in CASE.judges]


def test_the_characters_card_is_first_above_the_case_header():
    html = home()
    card = characters_card(html)

    assert html.index(CHARACTERS_TITLE) < html.index('<header class="case-header">')
    assert html.index('<section class="entry-card">') == html.index(card)
    assert f'<p class="entry-card-text">{escape(LABELS.characters_card_text)}</p>' in card
    link = f'<a class="button button-quiet" href="/characters">{LABELS.characters_card_button}</a>'
    assert link in card
    assert html.index('<form class="start-form"') < html.index(PAST_TITLE)


def test_the_portrait_row_is_the_case_order_with_one_divider():
    row = Elements(characters_card(home()))

    parts = [e for e in row.tags if {"portrait", "portrait-divider"} & set(row.classes(e))]
    kinds = ["divider" if "portrait-divider" in row.classes(e) else "portrait" for e in parts]
    assert kinds == ["portrait"] * 4 + ["divider"] + ["portrait"] * 3
    # Two groups (the advocates, the judges), so a wrapped row keeps the three judges together.
    assert len([e for e in row.tags if "portrait-group" in row.classes(e)]) == 2
    html = characters_card(home())
    judges = html[html.index('class="portrait-divider"') :]
    assert judges.count('<span class="portrait-group">') == 1
    assert judges.count('class="portrait side-judge"') == 3
    portraits = [e for e in parts if "portrait" in row.classes(e)]
    images = row.by_tag("img")
    assert [img["attrs"]["src"] for img in images] == [
        f"/static/avatars/{key}.jpg" for key, _ in speakers_in_case_order()
    ]
    assert [row.classes(e)[1] for e in portraits] == [
        f"side-{side}" for _, side in speakers_in_case_order()
    ]


def test_the_portrait_row_is_decorative():
    row = Elements(characters_card(home()))

    (container,) = [e for e in row.tags if "portrait-row" in row.classes(e)]
    assert container["attrs"].get("aria-hidden") == "true"
    assert row.by_tag("img") and all(img["attrs"].get("alt") == "" for img in row.by_tag("img"))


def test_the_portrait_row_shows_initials_with_no_pictures(monkeypatch, tmp_path):
    import verdikt.main

    monkeypatch.setattr(verdikt.main, "AVATARS_DIR", tmp_path)
    row = Elements(characters_card(home()))

    assert row.by_tag("img") == []
    portraits = [e for e in row.tags if "portrait" in row.classes(e)]
    advocates = [r for s in CASE.seats for r in CASE.representatives_for(s)]
    expected = [initials_for(r.name) for r in advocates]
    expected += [initials_for(j.label, judge=True) for j in CASE.judges]
    assert [e["text"].strip() for e in portraits] == expected


def test_the_start_data_carries_no_speakers():
    """The portraits are drawn in the template only; the start script's JSON does not get them."""
    assert "speakers" not in build_start_data(Settings())


def test_the_portrait_row_wraps_and_uses_tokens():
    assert portrait_row_problems(PAGE_CSS.read_text()) == []


def portrait_row_problems(css: str) -> list[str]:
    """The row wraps on a phone, and its portraits are round and sized by a token."""
    rules = css_rules(css)
    problems = []
    if rules.get(".portrait-row", {}).get("flex-wrap") != "wrap":
        problems.append("the row does not wrap")
    portrait = rules.get(".portrait", {})
    if (
        portrait.get("width") != "var(--portrait-size)"
        or portrait.get("height") != "var(--portrait-size)"
    ):
        problems.append("the portrait size is not the token")
    if portrait.get("border-radius") != "50%":
        problems.append("the portrait is not round")
    return problems


def test_the_portrait_row_check_catches_bad_samples():
    good = PAGE_CSS.read_text()
    nowrap = good + "\n.portrait-row { flex-wrap: nowrap; }"
    assert portrait_row_problems(nowrap) == ["the row does not wrap"]
    assert portrait_row_problems(drop_rule(good, ".portrait-row")) == ["the row does not wrap"]
    sized = good + "\n.portrait { width: 40px; }"
    assert portrait_row_problems(sized) == ["the portrait size is not the token"]
    square = good + "\n.portrait { border-radius: var(--radius); }"
    assert portrait_row_problems(square) == ["the portrait is not round"]


# --- The mode tiles (#97) -------------------------------------------------------------------

TWO_TILES = "(min-width: 601px)"
CHOSEN = ".mode:has(input:checked)"
FOCUSED = ".mode:has(input:focus-visible)"
ONE_COLUMN = "minmax(0, 1fr)"
TWO_COLUMNS = "repeat(2, minmax(0, 1fr))"


def media_body(css: str, condition: str) -> str:
    """The bodies of every @media with this condition, joined (braces counted)."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    bodies = []
    for match in re.finditer(r"@media\s*([^{]+)\{", css):
        if " ".join(match.group(1).split()) != condition:
            continue
        depth, end = 1, match.end()
        while depth:
            depth += {"{": 1, "}": -1}.get(css[end], 0)
            end += 1
        bodies.append(css[match.end() : end - 1])
    return "\n".join(bodies)


def outside_media(css: str) -> str:
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    while (start := css.find("@media")) != -1:
        depth, end = 0, css.index("{", start)
        while True:
            depth += {"{": 1, "}": -1}.get(css[end], 0)
            end += 1
            if depth == 0:
                break
        css = css[:start] + css[end:]
    return css


def tile_problems(css: str) -> list[str]:
    """Stacked on a phone, two equal columns from 601 px; a tile's border is the same width
    chosen or not, and choosing changes only its colors; the radio is clipped, never removed;
    keyboard focus rings the whole tile."""
    rules = css_rules(outside_media(css))
    problems = []
    if rules.get(".modes", {}).get("grid-template-columns") != ONE_COLUMN:
        problems.append("the tiles are not one column on a phone")
    wide = css_rules(media_body(css, TWO_TILES)).get(".modes", {})
    if wide.get("grid-template-columns") != TWO_COLUMNS:
        problems.append(f"the tiles are not two equal columns inside {TWO_TILES}")
    tile = rules.get(".mode", {})
    if tile.get("border") != "var(--tile-border) solid var(--color-line)":
        problems.append("a tile's border is not --tile-border in the line color")
    if tile.get("position") != "relative":
        problems.append("a tile does not anchor its radio")
    chosen = rules.get(CHOSEN, {})
    if chosen != {"background": "var(--color-tile-chosen)", "border-color": "var(--color-brass)"}:
        problems.append(f"the chosen tile is not only a brass border and the tint: {chosen}")
    radio = rules.get(".mode input", {})
    if radio.get("clip-path") != "inset(50%)" or radio.get("position") != "absolute":
        problems.append("the radio is not clipped")
    hidden = {("display", "none"), ("visibility", "hidden")}
    for selector, declarations in css_rules(css).items():
        if "input" in selector and hidden & set(declarations.items()):
            problems.append(f"{selector} removes the radio")
    focus = rules.get(FOCUSED, {})
    ring = {
        "outline": "var(--focus-width) solid var(--focus-color)",
        "outline-offset": "var(--tile-focus-offset)",  # clear of the chosen border (#97)
    }
    if focus != ring:
        problems.append("keyboard focus does not ring the tile")
    return problems


def test_the_mode_tiles():
    assert tile_problems(PAGE_CSS.read_text()) == []


def assert_tile_check_catches_bad_samples(check) -> None:
    good = PAGE_CSS.read_text()
    assert check(good) == []
    assert check(good + "\n.modes { grid-template-columns: 1fr 1fr; }") == [
        "the tiles are not one column on a phone"
    ]
    assert check(good.replace(TWO_TILES, "(min-width: 9999px)")) == [
        f"the tiles are not two equal columns inside {TWO_TILES}"
    ]
    assert check(good + "\n.mode { border: 1px solid var(--color-line); }") == [
        "a tile's border is not --tile-border in the line color"
    ]
    thicker = good + f"\n{CHOSEN} {{ border-width: 3px; }}"
    assert len(check(thicker)) == 1 and "the chosen tile" in check(thicker)[0]
    assert check(good + "\n.mode input { display: none; }") == [".mode input removes the radio"]
    assert check(drop_rule(good, ".mode input")) == ["the radio is not clipped"]
    assert check(drop_rule(good, FOCUSED)) == ["keyboard focus does not ring the tile"]
    close = good.replace("var(--tile-focus-offset)", "var(--focus-offset)")
    assert check(close) == ["keyboard focus does not ring the tile"]


def test_the_tile_check_catches_bad_samples():
    assert_tile_check_catches_bad_samples(tile_problems)


def test_a_removed_tile_check_fails_the_test():
    with pytest.raises(AssertionError):
        assert_tile_check_catches_bad_samples(lambda css: [])


def test_no_tile_is_a_button():
    """The start button stays the only solid .button on the home page; a tile is a label."""
    page = Elements(home())
    tiles = [e for e in page.tags if "mode" in page.classes(e)]

    assert [e["tag"] for e in tiles] == ["label", "label"]
    assert all("button" not in page.classes(e) for e in tiles)
    buttons = [e for e in page.tags if "button" in page.classes(e)]
    assert [e["tag"] for e in buttons if "button-quiet" not in page.classes(e)] == ["button"]
