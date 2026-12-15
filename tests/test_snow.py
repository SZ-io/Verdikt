"""Snow and button motion (#99).

The motion part: buttons, link buttons, the filter chips, the mode tiles and the snow button lift
1px on hover,
only where a pointer can hover, press in slightly on click, and fade their colors. A disabled or
busy button never moves. Transitions only, with the duration from a token: no keyframes on them.

Each check returns what it found, runs once on the real page.css and once on bad samples it must
catch, as in test_page_style.py.
"""

import re

import pytest
from test_hearing_page import css_rules_in_media, get
from test_page_style import HOME, SRC, colors_in_html, declarations, read, tokens
from test_stream import (
    serve,  # noqa: F401 (a fixture: a fresh runner on the app)
    start,
)

from verdikt.labels import LABELS

HOVER = "(hover: hover)"
MOVING = (".button", ".filter-button", ".mode", ".snow-toggle")  # what lifts and presses
BUTTONS = (".button", ".filter-button")  # of those, the ones that can be disabled
BUSY = ".button"  # the start button is a .button with .is-busy while it starts
STILL_WHEN_BUSY = (".start-button:disabled", ".start-button.is-busy")
DURATION = re.compile(r"(?<![\w-])\d*\.?\d+m?s\b")


def body_of(block: str) -> dict[str, str]:
    return {prop: " ".join(value.split()) for prop, value in declarations("{" + block + "}")}


def base_class(selector: str) -> str | None:
    """Which of MOVING a selector starts with (".button-quiet" counts as a .button rule only
    when it is written on a .button, which the templates always do)."""
    for name in MOVING:
        if re.match(re.escape(name) + r"(?![\w-])", selector):
            return name
    if selector.startswith(".button-quiet"):
        return ".button"
    return None


def motion_problems(css: str) -> list[str]:
    problems = []
    rules = css_rules_in_media(css)
    lifted, pressed, faded, still = set(), set(), set(), set()
    for media, selectors, block in rules:
        values = body_of(block)
        for selector in selectors:
            name = base_class(selector)
            transform = values.get("transform", "none").replace("!important", "").strip()
            moves = transform != "none"
            if name and moves and ":hover" in selector:
                if media != HOVER:
                    problems.append(f"a hover lift outside @media {HOVER}: {selector}")
                lifted.add(name)
            if name and moves and ":active" in selector:
                pressed.add(name)
            if name and moves and name in BUTTONS and ":not(:disabled)" not in selector:
                problems.append(f"{selector} moves while disabled")
            if name == BUSY and moves and ":not(.is-busy)" not in selector:
                problems.append(f"{selector} moves while busy")
            if name and ({"animation", "animation-name"} & set(values)):
                problems.append(f"{selector} has a keyframe animation")
            if name and selector == name and "transition" in values:
                parts = values["transition"].split(",")
                if DURATION.search(values["transition"]) or not all(
                    "var(--motion-fast)" in part for part in parts
                ):
                    problems.append(f"{selector}: a transition not timed by --motion-fast")
                else:
                    faded.add(name)
            if selector in STILL_WHEN_BUSY and values.get("transform") == "none":
                still.add(selector)
    problems += [f"{name} does not lift on hover" for name in MOVING if name not in lifted]
    problems += [f"{name} does not press in" for name in MOVING if name not in pressed]
    problems += [f"{name} has no color fade" for name in MOVING if name not in faded]
    problems += [f"{name} is not kept still" for name in STILL_WHEN_BUSY if name not in still]
    return problems


GOOD_MOTION = """
.button, .filter-button, .mode, .snow-toggle {
  transition: transform var(--motion-fast) ease-out, color var(--motion-fast);
}
@media (hover: hover) {
  .button:not(:disabled):not(.is-busy):hover,
  .filter-button:not(:disabled):hover,
  .mode:hover, .snow-toggle:hover { transform: translateY(var(--lift)); }
  .button-quiet:not(:disabled):not(.is-busy):hover { background: var(--color-panel-hover); }
}
.button:not(:disabled):not(.is-busy):active,
.filter-button:not(:disabled):active,
.mode:active, .snow-toggle:active { transform: scale(var(--press-scale)); }
.start-button:disabled, .start-button.is-busy { transform: none; }
"""


def assert_motion_check_catches_bad_samples(check) -> None:
    assert check(GOOD_MOTION) == []
    outside = GOOD_MOTION + "\n.mode:hover { transform: translateY(var(--lift)); }"
    assert check(outside) == [f"a hover lift outside @media {HOVER}: .mode:hover"]
    no_hover_media = GOOD_MOTION.replace("@media (hover: hover)", "@media (min-width: 1px)")
    assert len(check(no_hover_media)) == 4
    disabled = GOOD_MOTION.replace(".filter-button:not(:disabled):hover", ".filter-button:hover")
    assert check(disabled) == [".filter-button:hover moves while disabled"]
    busy = GOOD_MOTION.replace(":not(:disabled):not(.is-busy):active", ":not(:disabled):active")
    assert check(busy) == [".button:not(:disabled):active moves while busy"]
    springs = GOOD_MOTION.replace(", .start-button.is-busy {", " {")
    assert check(springs) == [".start-button.is-busy is not kept still"]
    bounce = GOOD_MOTION + "\n.mode { animation: bounce 1s infinite; }"
    assert check(bounce) == [".mode has a keyframe animation"]
    slow = GOOD_MOTION.replace("color var(--motion-fast)", "color 400ms")
    assert check(slow) == [
        f"{name}: a transition not timed by --motion-fast" for name in MOVING
    ] + [f"{name} has no color fade" for name in MOVING]
    no_press = GOOD_MOTION.replace(".mode:active", ".mode:focus")
    assert check(no_press) == [".mode does not press in"]


def test_buttons_move_calmly():
    assert motion_problems(read("static/page.css")) == []


def test_the_motion_check_catches_bad_samples():
    assert_motion_check_catches_bad_samples(motion_problems)


def test_a_removed_motion_check_fails_the_test():
    with pytest.raises(AssertionError):
        assert_motion_check_catches_bad_samples(lambda css: [])


# Gold means chosen: a hovered tile that is not chosen gets a brighter neutral border, never the
# brass; the chosen tile keeps its brass border on hover (no hover rule touches it).
UNCHOSEN_HOVER = ".mode:not(:has(input:checked)):hover"


def tile_hover_problems(css: str, token_css: str) -> list[str]:
    problems = []
    for _media, selectors, block in css_rules_in_media(css):
        border = body_of(block).get("border-color")
        for selector in selectors:
            if selector.startswith(".mode") and ":hover" in selector and border:
                if selector != UNCHOSEN_HOVER:
                    problems.append(f"{selector} changes the border of a chosen tile")
                elif border != "var(--color-line-hover)":
                    problems.append(f"a hovered unchosen tile's border is {border}")
    for theme in (HOME, "winter", "storm"):
        values = tokens(token_css, theme)
        if values.get("color-line-hover") in (None, values["color-brass"]):
            problems.append(f"no neutral hover border in {theme}")
    return problems


GOOD_TILE_HOVER = f"""
@media (hover: hover) {{
  {UNCHOSEN_HOVER} {{
    background: var(--color-panel-hover);
    border-color: var(--color-line-hover);
  }}
}}
"""
GOOD_TILE_TOKENS = """
:root { --color-brass: #d6b04f; --color-line-hover: #435468; }
.theme-winter { --color-brass: #e4ecf2; --color-line-hover: #657a90; }
.theme-storm { --color-brass: #d6b04f; --color-line-hover: #3a4654; }
"""


def assert_tile_hover_check_catches_bad_samples(check) -> None:
    assert check(GOOD_TILE_HOVER, GOOD_TILE_TOKENS) == []
    gold = GOOD_TILE_HOVER.replace("var(--color-line-hover)", "var(--color-brass)")
    assert check(gold, GOOD_TILE_TOKENS) == [
        "a hovered unchosen tile's border is var(--color-brass)"
    ]
    every_tile = GOOD_TILE_HOVER.replace(UNCHOSEN_HOVER, ".mode:hover")
    assert check(every_tile, GOOD_TILE_TOKENS) == [
        ".mode:hover changes the border of a chosen tile"
    ]
    brass = GOOD_TILE_TOKENS.replace("--color-line-hover: #3a4654", "--color-line-hover: #d6b04f")
    assert check(GOOD_TILE_HOVER, brass) == ["no neutral hover border in storm"]


def test_a_hovered_unchosen_tile_is_not_gold():
    assert tile_hover_problems(read("static/page.css"), read("static/tokens.css")) == []


def test_the_tile_hover_check_catches_bad_samples():
    assert_tile_hover_check_catches_bad_samples(tile_hover_problems)


def test_a_removed_tile_hover_check_fails_the_test():
    with pytest.raises(AssertionError):
        assert_tile_hover_check_catches_bad_samples(lambda css, token_css: [])


# --- The tiles (#99, design D3) ------------------------------------------------------------------
# Seven SVG files, used as plain background images. One flake color, written in each file and as
# --color-snow in tokens.css: every color in a tile must be that token's value. Each file's size
# is its tile token's, so a layer moves exactly one tile per loop.

SNOW_DIR = SRC / "static" / "snow"
TILE_SIZES = {  # file: (width token, height token)
    "light-far": ("snow-tile-light-far", "snow-tile-light-far"),
    "light-near": ("snow-tile-light-near", "snow-tile-light-near"),
    "haze": ("snow-tile-storm-w", "snow-tile-storm-h"),
    "far": ("snow-tile-storm-w", "snow-tile-storm-h"),
    "mid": ("snow-tile-storm-w", "snow-tile-storm-h"),
    "near": ("snow-tile-storm-w", "snow-tile-storm-h"),
    "wind": ("snow-tile-storm-w", "snow-tile-storm-h"),
}
SVG_SIZE = re.compile(r'<svg\b[^>]*\bwidth="(\d+)"[^>]*\bheight="(\d+)"')


def tile_problems(tiles: dict[str, str], token_css: str) -> list[str]:
    values = tokens(token_css)
    snow = values["color-snow"].lower()
    problems = []
    for name, (width, height) in TILE_SIZES.items():
        svg = tiles.get(name)
        if svg is None:
            problems.append(f"{name}.svg is missing")
            continue
        colors = colors_in_html(svg)
        if not colors:
            problems.append(f"{name}.svg has no color")
        problems += [f"{name}.svg: {c} is not --color-snow" for c in colors if c.lower() != snow]
        size = SVG_SIZE.search(svg)
        wanted = (values[width], values[height])
        if not size or tuple(f"{n}px" for n in size.groups()) != wanted:
            problems.append(f"{name}.svg is not {wanted[0]} by {wanted[1]}")
    return problems


def real_tiles() -> dict[str, str]:
    return {path.stem: path.read_text() for path in SNOW_DIR.glob("*.svg")}


def test_the_tiles_have_one_color_and_their_tokens_size():
    assert sorted(real_tiles()) == sorted(TILE_SIZES)
    assert tile_problems(real_tiles(), read("static/tokens.css")) == []


GOOD_TILE = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="600" height="400">'
    '<radialGradient id="g"><stop stop-color="#ecf3f9"/></radialGradient></svg>'
)
GOOD_TILE_SIZE_TOKENS = (
    ":root { --color-snow: #ecf3f9; --snow-tile-light-far: 600px; --snow-tile-light-near: 600px;"
    " --snow-tile-storm-w: 600px; --snow-tile-storm-h: 400px; }"
)


def assert_tile_check_catches_bad_samples(check) -> None:
    good = {name: GOOD_TILE for name in TILE_SIZES}
    square = GOOD_TILE.replace('height="400"', 'height="600"')
    good["light-far"] = good["light-near"] = square
    assert check(good, GOOD_TILE_SIZE_TOKENS) == []
    assert check(
        {**good, "far": GOOD_TILE.replace("#ecf3f9", "#ffffff")}, GOOD_TILE_SIZE_TOKENS
    ) == ["far.svg: #ffffff is not --color-snow"]
    assert check(
        {**good, "mid": GOOD_TILE.replace('width="600"', 'width="500"')}, GOOD_TILE_SIZE_TOKENS
    ) == ["mid.svg is not 600px by 400px"]
    assert check({k: v for k, v in good.items() if k != "wind"}, GOOD_TILE_SIZE_TOKENS) == [
        "wind.svg is missing"
    ]


def test_the_tile_check_catches_bad_samples():
    assert_tile_check_catches_bad_samples(tile_problems)


def test_a_removed_tile_check_fails_the_test():
    with pytest.raises(AssertionError):
        assert_tile_check_catches_bad_samples(lambda tiles, token_css: [])


# --- The snow layers' styles (#99, design D1, D2, D4) -------------------------------------------

LIGHT = (".snow-light-far", ".snow-light-near")
BLIZZARD = (".snow-haze", ".snow-far", ".snow-mid", ".snow-near")
SNOW_KEYFRAMES = ("flake-in", "flake-fall", "flake-blow", "flake-gust")
KEYFRAMES = re.compile(r"@keyframes\s+([\w-]+)\s*\{")
MOVES_ONLY = {"transform", "opacity"}


def keyframe_bodies(css: str) -> dict[str, str]:
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.DOTALL)
    found = {}
    for match in KEYFRAMES.finditer(css):
        depth, end = 1, match.end()
        while depth:
            depth += {"{": 1, "}": -1}.get(css[end], 0)
            end += 1
        found[match.group(1)] = css[match.end() : end - 1]
    return found


def snow_style_problems(css: str) -> list[str]:
    rules: dict[str, dict[str, str]] = {}
    for media, selectors, block in css_rules_in_media(css):
        if media is None:
            for selector in selectors:
                rules.setdefault(selector, {}).update(body_of(block))
    problems = []
    snow = rules.get(".snow", {})
    if snow.get("display") != "none":
        problems.append("the snow shows without .snow-on")
    if snow.get("pointer-events") != "none":
        problems.append("the snow catches clicks")
    if snow.get("position") != "fixed" or snow.get("overflow") != "hidden":
        problems.append("the snow is not fixed to the window and clipped to it")
    if rules.get(".snow-back", {}).get("z-index") != "-1":
        problems.append("the back snow is not behind the content")
    if rules.get(".snow-front", {}).get("z-index") != "1":
        problems.append("the front wind is not above the cards")
    back, front = rules.get(".snow-on .snow-back", {}), rules.get(".snow-on .snow-front", {})
    if back.get("display") != "block" or front.get("display") != "var(--snow-blizzard)":
        problems.append(".snow-on does not show the snow, or shows the front wind outside a storm")
    if not all("flake-in" in rule.get("animation", "") for rule in (back, front)):
        problems.append("the snow does not fade in")
    for selector in LIGHT:
        if rules.get(selector, {}).get("display") != "var(--snow-light)":
            problems.append(f"{selector} is not switched by --snow-light")
    for selector in BLIZZARD:
        if rules.get(selector, {}).get("display") != "var(--snow-blizzard)":
            problems.append(f"{selector} is not switched by --snow-blizzard")
    for selector, values in rules.items():
        if ".snow" not in selector:
            continue
        for prop in values:
            if prop == "filter" or prop.startswith("mask") or prop.startswith("-webkit-mask"):
                problems.append(f"{selector} uses {prop}")
        if "background-position" in values:
            problems.append(f"{selector} sets a background position")
    frames = keyframe_bodies(css)
    for name in SNOW_KEYFRAMES:
        if name not in frames:
            problems.append(f"no @keyframes {name}")
            continue
        changed = {prop for prop, _ in declarations(frames[name])}
        problems += [f"@keyframes {name} changes {prop}" for prop in sorted(changed - MOVES_ONLY)]
    return problems


def test_the_snow_layers_follow_the_rules():
    assert snow_style_problems(read("static/page.css")) == []


GOOD_SNOW = """
.snow { display: none; position: fixed; inset: 0; overflow: hidden; pointer-events: none; }
.snow-back { z-index: -1; }
.snow-front { z-index: 1; }
.snow-on .snow-back { display: block; animation: flake-in var(--snow-fade) ease-out both; }
.snow-on .snow-front { display: var(--snow-blizzard); animation: flake-in var(--snow-fade); }
.snow-light-far, .snow-light-near { display: var(--snow-light); }
.snow-haze, .snow-far, .snow-mid, .snow-near { display: var(--snow-blizzard); }
@keyframes flake-in { from { opacity: 0; } to { opacity: 1; } }
@keyframes flake-fall { to { transform: translate3d(0, var(--snow-tile-h), 0); } }
@keyframes flake-blow { to { transform: rotate(var(--snow-angle)); } }
@keyframes flake-gust { to { opacity: 1; transform: translateX(var(--snow-sway)); } }
"""


def assert_snow_style_check_catches_bad_samples(check) -> None:
    assert check(GOOD_SNOW) == []
    always = GOOD_SNOW.replace("{ display: none; position", "{ display: block; position")
    assert check(always) == ["the snow shows without .snow-on"]
    clicks = GOOD_SNOW.replace(" pointer-events: none;", "")
    assert check(clicks) == ["the snow catches clicks"]
    on_top = GOOD_SNOW.replace(".snow-back { z-index: -1; }", ".snow-back { z-index: 0; }")
    assert check(on_top) == ["the back snow is not behind the content"]
    no_fade = GOOD_SNOW.replace("animation: flake-in var(--snow-fade) ease-out both;", "")
    assert check(no_fade) == ["the snow does not fade in"]
    front_everywhere = GOOD_SNOW.replace(
        "display: var(--snow-blizzard); animation", "display: block; animation"
    )
    assert check(front_everywhere) == [
        ".snow-on does not show the snow, or shows the front wind outside a storm"
    ]
    fixed_light = GOOD_SNOW.replace("{ display: var(--snow-light); }", "{ display: block; }")
    assert check(fixed_light) == [f"{name} is not switched by --snow-light" for name in LIGHT]
    blurred = GOOD_SNOW + "\n.snow-far { filter: blur(1px); }"
    assert check(blurred) == [".snow-far uses filter"]
    masked = GOOD_SNOW + "\n.snow-mid { mask-image: var(--x); }"
    assert check(masked) == [".snow-mid uses mask-image"]
    slid = GOOD_SNOW.replace(
        "to { transform: rotate(var(--snow-angle)); }", "to { background-position: 0 0; }"
    )
    assert check(slid) == ["@keyframes flake-blow changes background-position"]
    missing = GOOD_SNOW.replace("@keyframes flake-gust", "@keyframes other-gust")
    assert check(missing) == ["no @keyframes flake-gust"]


def test_the_snow_style_check_catches_bad_samples():
    assert_snow_style_check_catches_bad_samples(snow_style_problems)


def test_a_removed_snow_style_check_fails_the_test():
    with pytest.raises(AssertionError):
        assert_snow_style_check_catches_bad_samples(lambda css: [])


def theme_snow_problems(token_css: str) -> list[str]:
    """The light snow on the home theme and the Characters page, the blizzard with its gusts and
    the front wind only on a hearing's page (storm)."""
    problems = []
    for theme in (HOME, "winter"):
        values = tokens(token_css, theme)
        if (values["snow-light"], values["snow-blizzard"], values["snow-gust"]) != (
            "block",
            "none",
            "none",
        ):
            problems.append(f"{theme} does not show the light snow alone, without gusts")
    storm = tokens(token_css, "storm")
    if (storm["snow-light"], storm["snow-blizzard"], storm["snow-gust"]) != (
        "none",
        "block",
        "flake-gust",
    ):
        problems.append("storm does not show the blizzard alone, with gusts")
    return problems


def test_each_theme_turns_on_its_snow():
    assert theme_snow_problems(read("static/tokens.css")) == []


GOOD_THEME_SNOW = (
    ":root { --snow-light: block; --snow-blizzard: none; --snow-gust: none; }\n"
    ".theme-winter { }\n"
    ".theme-storm { --snow-light: none; --snow-blizzard: block; --snow-gust: flake-gust; }"
)


def assert_theme_snow_check_catches_bad_samples(check) -> None:
    assert check(GOOD_THEME_SNOW) == []
    winter_storm = GOOD_THEME_SNOW.replace(
        ".theme-winter { }", ".theme-winter { --snow-blizzard: block; }"
    )
    assert check(winter_storm) == ["winter does not show the light snow alone, without gusts"]
    calm = GOOD_THEME_SNOW.replace("--snow-gust: flake-gust;", "")
    assert check(calm) == ["storm does not show the blizzard alone, with gusts"]


def test_the_theme_snow_check_catches_bad_samples():
    assert_theme_snow_check_catches_bad_samples(theme_snow_problems)


def test_a_removed_theme_snow_check_fails_the_test():
    with pytest.raises(AssertionError):
        assert_theme_snow_check_catches_bad_samples(lambda token_css: [])


# --- The markup on every page (#99, design D1, D7) ----------------------------------------------

SNOW_BOX = re.compile(
    r'<div class="snow snow-(back|front)" aria-hidden="true">(.*?)\n</div>', re.DOTALL
)
BUTTON = re.compile(r"<button\b([^>]*\bdata-snow-toggle\b[^>]*)>(.*?)</button>", re.DOTALL)


def snow_markup_problems(html: str) -> list[str]:
    problems = []
    main_start, main_end = html.index("<main"), html.index("</main>")
    boxes = list(SNOW_BOX.finditer(html))
    if sorted(box.group(1) for box in boxes) != ["back", "front"]:
        problems.append("not one back and one front snow box")
    for box in boxes:
        if main_start < box.start() < main_end:
            problems.append(f"the {box.group(1)} snow is inside <main>")
        if re.sub(r"<[^>]+>", "", box.group(2)).strip():
            problems.append(f"the {box.group(1)} snow has text")
    if html.count("snow-layer") != html.count('class="snow-layer'):
        problems.append("a snow layer outside its box")
    buttons = BUTTON.findall(html)
    if len(buttons) != 1:
        return problems + [f"{len(buttons)} snow buttons, not 1"]
    attributes, inside = buttons[0]
    if not html.index("data-snow-toggle") < main_start:
        problems.append("the snow button is not before <main>")
    for wanted in ('type="button"', 'aria-pressed="true"', " hidden"):
        if wanted not in attributes:
            problems.append(f"the snow button has no {wanted.strip()}")
    if re.search(r'class="button"|data-field', attributes):
        problems.append("the snow button looks like the solid button or a page field")
    shown = re.sub(r'<span[^>]*aria-hidden="true">.*?</span></span>', "", inside, flags=re.DOTALL)
    if re.sub(r"<[^>]+>|\s+", "", shown) != LABELS.snow:
        problems.append("the snow button's name is not the snow word")
    for word in (LABELS.snow_on, LABELS.snow_off):
        if f">{word}</span>" not in inside:
            problems.append(f"the snow button has no {word!r}")
    if re.search(r'type="checkbox"', html):
        problems.append("a checkbox on the page")
    return problems


async def every_page_kind() -> dict[str, str]:
    hearing_id = await start()
    pages = {}
    for name, path in {
        "home": "/",
        "past hearings": "/hearings",
        "a message page": "/hearings/no-such-hearing",
        "characters": "/characters",
        "a hearing": f"/hearings/{hearing_id}",
    }.items():
        _, _, pages[name] = await get(path)
    return pages


async def test_every_page_has_the_snow_and_its_button(serve):  # noqa: F811
    serve()
    pages = await every_page_kind()

    assert {name: snow_markup_problems(html) for name, html in pages.items()} == {
        name: [] for name in pages
    }


def good_page() -> str:
    snow = (
        '<div class="snow snow-{0}" aria-hidden="true">\n  <div class="snow-layer x"></div>\n</div>'
    )
    button = (
        '<button type="button" class="snow-toggle" aria-pressed="true" data-snow-toggle hidden>'
        f'<span class="snow-toggle-name">{LABELS.snow}</span>'
        '<span class="snow-toggle-state" aria-hidden="true">'
        f'<span class="snow-toggle-on">{LABELS.snow_on}</span>'
        f'<span class="snow-toggle-off">{LABELS.snow_off}</span></span></button>'
    )
    return f"<body>{snow.format('back')}{button}<main><p>x</p></main>{snow.format('front')}</body>"


def assert_markup_check_catches_bad_samples(check) -> None:
    good = good_page()
    assert check(good) == []
    inside = good.replace("<main><p>x</p></main>", "").replace("</body>", "<main></main></body>")
    inside = inside.replace('<div class="snow snow-back"', '<main><div class="snow snow-back"', 1)
    assert "the back snow is inside <main>" in check(inside.replace("<main></main>", "</main>"))
    texted = good.replace('<div class="snow-layer x"></div>', "Snowing", 1)
    assert check(texted) == ["the back snow has text"]
    shown = good.replace(" hidden>", ">")
    assert check(shown) == ["the snow button has no hidden"]
    no_state = good.replace('aria-pressed="true" ', "")
    assert check(no_state) == ['the snow button has no aria-pressed="true"']
    solid = good.replace('class="snow-toggle"', 'class="button"')
    assert check(solid) == ["the snow button looks like the solid button or a page field"]
    named = good.replace(
        '<span class="snow-toggle-state" aria-hidden="true">', '<span class="snow-toggle-state">'
    )
    assert check(named) == ["the snow button's name is not the snow word"]
    boxed = good.replace("<main>", '<main><input type="checkbox">')
    assert check(boxed) == ["a checkbox on the page"]
    after = good.replace("<main><p>x</p></main>", "").replace(
        "<body>", "<body><main><p>x</p></main>"
    )
    assert "the snow button is not before <main>" in check(after)
    two = good.replace(
        "</body>", good[good.index("<button") : good.index("</button>") + 9] + "</body>"
    )
    assert check(two) == ["2 snow buttons, not 1"]


def test_the_markup_check_catches_bad_samples():
    assert_markup_check_catches_bad_samples(snow_markup_problems)


def test_a_removed_markup_check_fails_the_test():
    with pytest.raises(AssertionError):
        assert_markup_check_catches_bad_samples(lambda html: [])


# --- The snow button's styles (#99, design D7) --------------------------------------------------


def button_style_problems(css: str, token_css: str) -> list[str]:
    rules: dict[str, dict[str, str]] = {}
    for media, selectors, block in css_rules_in_media(css):
        if media is None:
            for selector in selectors:
                rules.setdefault(selector, {}).update(body_of(block))
    problems = []
    button = rules.get(".snow-toggle", {})
    if button.get("min-height") != "var(--snow-button-h)":
        problems.append("the snow button's height is not --snow-button-h")
    height = tokens(token_css)["snow-button-h"]
    if not (height.endswith("rem") and float(height[:-3]) * 16 >= 40):
        problems.append(f"--snow-button-h is {height}, under 40px")
    if button.get("position") != "absolute" or int(button.get("z-index", "0")) <= 1:
        problems.append("the snow button is not placed above the front wind")
    if any("outline" in prop for prop in button):
        problems.append("the snow button changes the focus ring")
    on, off = ".snow-toggle-on", ".snow-toggle-off"
    if (
        rules.get(f"{on}", {}).get("grid-area") != "1 / 1"
        or rules.get(off, {}).get("grid-area") != "1 / 1"
    ):
        problems.append("the state words are not in one grid cell")
    hidden = [s for s, values in rules.items() if values.get("visibility") == "hidden"]
    if f'.snow-toggle[aria-pressed="true"] {off}' not in hidden or not any(on in s for s in hidden):
        problems.append("aria-pressed does not pick the state word")
    return problems


def test_the_snow_button_is_tall_above_the_wind_and_keeps_its_width():
    assert button_style_problems(read("static/page.css"), read("static/tokens.css")) == []


GOOD_BUTTON = """
.snow-toggle { position: absolute; z-index: 2; min-height: var(--snow-button-h); }
.snow-toggle-on, .snow-toggle-off { grid-area: 1 / 1; }
.snow-toggle[aria-pressed="true"] .snow-toggle-off,
.snow-toggle:not([aria-pressed="true"]) .snow-toggle-on { visibility: hidden; }
"""
GOOD_BUTTON_TOKENS = ":root { --snow-button-h: 2.5rem; }"


def assert_button_style_check_catches_bad_samples(check) -> None:
    assert check(GOOD_BUTTON, GOOD_BUTTON_TOKENS) == []
    short = GOOD_BUTTON_TOKENS.replace("2.5rem", "2rem")
    assert check(GOOD_BUTTON, short) == ["--snow-button-h is 2rem, under 40px"]
    under = GOOD_BUTTON.replace("z-index: 2;", "z-index: 1;")
    assert check(under, GOOD_BUTTON_TOKENS) == [
        "the snow button is not placed above the front wind"
    ]
    ringless = GOOD_BUTTON.replace("z-index: 2;", "z-index: 2; outline: none;")
    assert check(ringless, GOOD_BUTTON_TOKENS) == ["the snow button changes the focus ring"]
    apart = GOOD_BUTTON.replace(".snow-toggle-on, .snow-toggle-off {", ".snow-toggle-on {")
    assert check(apart, GOOD_BUTTON_TOKENS) == ["the state words are not in one grid cell"]
    both = GOOD_BUTTON.replace("visibility: hidden;", "")
    assert check(both, GOOD_BUTTON_TOKENS) == ["aria-pressed does not pick the state word"]


def test_the_button_style_check_catches_bad_samples():
    assert_button_style_check_catches_bad_samples(button_style_problems)


def test_a_removed_button_style_check_fails_the_test():
    with pytest.raises(AssertionError):
        assert_button_style_check_catches_bad_samples(lambda css, token_css: [])
