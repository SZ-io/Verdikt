"""The start form on the home page (page and case specs, #76). Fake client only, no network.

The form's behavior in the browser is tested in Node (tests/js/start/); here: the HTML the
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
from verdikt.page import build_start_data

PAGE_CSS = Path(__file__).parents[1] / "src" / "verdikt" / "static" / "page.css"
PAGE_URL = re.compile(r"/hearings/[0-9a-f]{32}")
START_WORDS = [name for name in asdict(LABELS) if name.startswith("start_")] + [
    "starting",
    "noscript_start",
    "mode_multi_hint",
    "mode_single_hint",
]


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
    assert data["words"] == asdict(LABELS)
    assert data["modes"] == [
        {"value": "multi", "label": LABELS.mode_multi, "hint": LABELS.mode_multi_hint},
        {"value": "single", "label": LABELS.mode_single, "hint": LABELS.mode_single_hint},
    ]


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
    page = Elements(page_html)
    settings = Settings()

    inputs = page.by_tag("input") + page.by_tag("select") + page.by_tag("textarea")
    assert [(i["attrs"].get("type"), i["attrs"].get("name")) for i in inputs] == [
        ("radio", "mode"),
        ("radio", "mode"),
    ]
    for model in (*settings.judge_models, *settings.representative_models, *settings.single_models):
        assert model not in page_html


def test_a_native_submission_goes_home():
    (form,) = Elements(home()).by_tag("form")

    assert form["attrs"]["action"] == "/"
    assert form["attrs"]["method"] == "get"


def test_the_browser_restores_no_form_state():
    # Firefox keeps a button's disabled flag on a reload unless autocomplete is off (B119).
    page = Elements(home())
    (form,) = page.by_tag("form")

    assert form["attrs"].get("autocomplete") == "off"
    assert button_of(page)["attrs"].get("autocomplete") == "off"


def test_the_notice_and_the_hidden_button():
    page_html = home()

    notice = escape(LABELS.noscript_start)
    assert f'<noscript><p class="notice">{notice}</p></noscript>' in page_html
    page = Elements(page_html)
    assert "js-reveal" in page.classes(button_of(page))


def test_both_labels_are_in_the_button():
    page = Elements(home())
    button = button_of(page)
    tags = page.tags
    inside = tags[tags.index(button) + 1 : tags.index(button) + 3]

    assert [(e["attrs"].get("data-field"), e["text"]) for e in inside] == [
        ("idle", LABELS.start_button),
        ("busy", LABELS.starting),
    ]
    assert len(page.find(role="status")) == 1


def test_one_alert_region_there_from_the_start():
    page = Elements(home())
    alerts = page.find(role="alert")

    assert len(alerts) == 1
    assert alerts[0]["text"] == ""


def test_the_banner_sits_right_under_the_button():
    page = Elements(home())
    tags = page.tags
    button = button_of(page)
    after = tags[tags.index(button) + 3]  # past the button's two label spans

    assert after["attrs"].get("role") == "alert"


def test_the_page_loads_only_the_start_script():
    scripts = [s["attrs"].get("src") for s in Elements(home()).by_tag("script")]

    assert scripts == [None, "http://testserver/static/js/start/main.js"]


def test_the_servers_ids_fit_the_pattern():
    with TestClient(app) as client:
        response = client.post("/hearings", json={"mode": "multi"})

    assert response.status_code == 201
    assert PAGE_URL.fullmatch(response.json()["url"])


def test_the_hiding_class_keeps_the_space():
    css = PAGE_CSS.read_text()
    (rule,) = re.findall(r"\.js-reveal\s*\{([^}]*)\}", css)

    assert re.search(r"visibility:\s*hidden", rule)
    assert "display" not in rule


# --- The case spec's home page ----------------------------------------------------------------


def test_the_start_form_follows_the_charge_sheet():
    page_html = home()

    question = page_html.index(str(escape(CASE.charge_sheet.question)))
    assert page_html.index('<form class="start-form"') > question
    assert "Hearings are not available yet." not in page_html
