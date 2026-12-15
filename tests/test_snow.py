"""Snow and button motion (#99).

The motion part: buttons, link buttons, the filter chips and the mode tiles lift 1px on hover,
only where a pointer can hover, press in slightly on click, and fade their colors. A disabled or
busy button never moves. Transitions only, with the duration from a token: no keyframes on them.

Each check returns what it found, runs once on the real page.css and once on bad samples it must
catch, as in test_page_style.py.
"""

import re

import pytest
from test_hearing_page import css_rules_in_media
from test_page_style import HOME, declarations, read, tokens

HOVER = "(hover: hover)"
MOVING = (".button", ".filter-button", ".mode")  # what lifts and presses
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
.button, .filter-button, .mode {
  transition: transform var(--motion-fast) ease-out, color var(--motion-fast);
}
@media (hover: hover) {
  .button:not(:disabled):not(.is-busy):hover,
  .filter-button:not(:disabled):hover,
  .mode:hover { transform: translateY(var(--lift)); }
  .button-quiet:not(:disabled):not(.is-busy):hover { background: var(--color-panel-hover); }
}
.button:not(:disabled):not(.is-busy):active,
.filter-button:not(:disabled):active,
.mode:active { transform: scale(var(--press-scale)); }
.start-button:disabled, .start-button.is-busy { transform: none; }
"""


def assert_motion_check_catches_bad_samples(check) -> None:
    assert check(GOOD_MOTION) == []
    outside = GOOD_MOTION + "\n.mode:hover { transform: translateY(var(--lift)); }"
    assert check(outside) == [f"a hover lift outside @media {HOVER}: .mode:hover"]
    no_hover_media = GOOD_MOTION.replace("@media (hover: hover)", "@media (min-width: 1px)")
    assert len(check(no_hover_media)) == 3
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
