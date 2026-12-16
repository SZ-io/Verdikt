"""Style rules for the pages, so the look stays in tokens.css and a restyle is a change of files.

- No inline styles: no style= in templates and no .style in JS. The JS (from #68) changes only
  text and classes; CSS decides the look.
- No CSS or JS written inside a template: no <style> element, and a <script> only loads a file
  (src) or holds JSON data for the page (type="application/json").
- No color values (hex, rgb() and the other color functions, named colors) and no font
  families outside tokens.css.
- No literal lengths outside tokens.css (px, rem, em, vh, vw), except 1px hairlines and the
  widths in @media conditions, where CSS variables do not work. 0, % and plain numbers are fine.
- Every declared text/background pair in tokens.css meets WCAG AA, in every theme (#97): :root
  is the home theme, and each .theme-<name> block is read over it. Text on the page's background
  also passes on its glow, and the focus ring is the theme's brass.
- The page's glow scrolls with it, and every card is lifted by one rule, on a solid background.

Each check is a function that returns what it found, run once on the real files and once on a
bad sample it must catch, so a broken check cannot pass silently.
"""

import re
from pathlib import Path

import pytest

SRC = Path(__file__).parents[1] / "src" / "verdikt"
STATIC = SRC / "static"
TEMPLATES = SRC / "templates"
TOKENS = STATIC / "tokens.css"
NAMED_COLORS = {
    line.strip()
    for line in (Path(__file__).parent / "data" / "css_named_colors.txt").read_text().splitlines()
    if line.strip() and not line.startswith("#")
}


def style_files(suffix: str, folder: Path | None = None) -> list[str]:
    """The page files with this suffix, in every subfolder, as paths under `folder`'s parent.

    By default the folder is templates/ for .html and static/ for the rest, and the paths are
    under src/verdikt ("static/js/hearing/main.js"). A test passes its own folder to prove a
    file two folders deep is found (#68).

    Avatars (static/avatars/, from #68) are left out on purpose: they are images, not styles,
    and an SVG avatar may carry its own fill colors. The name and speaker-id checks in
    test_prompts.py still read every .svg file.
    """
    if folder is None:
        folder = TEMPLATES if suffix == ".html" else STATIC
    return sorted(
        path.relative_to(folder.parent).as_posix()
        for path in folder.rglob(f"*{suffix}")
        if (folder / "avatars") not in path.parents
    )


CSS_FILES = style_files(".css")
CSS_FILES_BUT_TOKENS = [path for path in CSS_FILES if path != "static/tokens.css"]
HTML_FILES = style_files(".html")
JS_FILES = style_files(".js")
# The hearing page's modules (#68): the checks must read them, in their subfolder.
HEARING_MODULES = ("state", "handlers", "reducer", "view", "filter", "stream", "render", "main")
HEARING_JS = [f"static/js/hearing/{name}.js" for name in HEARING_MODULES]
# The start forms' modules on the home page (#76, #109).
START_JS = [f"static/js/start/{name}.js" for name in ("real", "reply", "main")]
# The snow button's modules (#99) and the site script that loads them on the other pages.
SNOW_JS = ["static/js/snow/preference.js", "static/js/snow/toggle.js"]
SITE_JS = ["static/js/site/main.js"]


def read(path: str) -> str:
    return (SRC / path).read_text()


# --- Reading CSS -----------------------------------------------------------------------------


def without_comments(css: str) -> str:
    return re.sub(r"/\*.*?\*/", "", css, flags=re.DOTALL)


def declarations(css: str) -> list[tuple[str, str]]:
    """Every (property, value) pair inside a rule's braces, comments removed. Selectors and
    @media conditions are never read as values."""
    pairs = []
    for block in re.findall(r"\{([^{}]*)\}", without_comments(css)):
        for item in block.split(";"):
            prop, colon, value = item.partition(":")
            if colon:
                pairs.append((prop.strip().lower(), value.strip()))
    return pairs


HEX_COLOR = re.compile(r"#[0-9a-fA-F]{3,8}\b")
COLOR_FUNCTION = re.compile(r"\b(?:rgba?|hsla?|hwb|lab|lch|oklab|oklch|color)\(", re.IGNORECASE)
CUSTOM_PROPERTY = re.compile(r"--[\w-]+")
COLOR_ATTRIBUTE = re.compile(
    r"\b(?:fill|stroke|color|bgcolor|stop-color)\s*=\s*[\"']([^\"']*)[\"']", re.IGNORECASE
)


def named_colors_in(value: str) -> list[str]:
    value = CUSTOM_PROPERTY.sub(" ", value)  # var(--color-ink): "ink" is a token name, not a color
    return [word for word in re.findall(r"[a-zA-Z]+", value) if word.lower() in NAMED_COLORS]


def colors_in_css(css: str) -> list[str]:
    found = []
    for _, value in declarations(css):
        found += HEX_COLOR.findall(value) + COLOR_FUNCTION.findall(value)
        found += named_colors_in(value)
    return found


def colors_in_html(html: str) -> list[str]:
    found = HEX_COLOR.findall(html) + COLOR_FUNCTION.findall(html)
    for value in COLOR_ATTRIBUTE.findall(html):
        found += named_colors_in(value)
    return found


def colors_in_js(js: str) -> list[str]:
    return HEX_COLOR.findall(js) + COLOR_FUNCTION.findall(js)


FONT_TOKEN = re.compile(r"var\(--font-[\w-]+\)")


def font_families_in_css(css: str) -> list[str]:
    """A font-family that is not one font token, or any font shorthand (it names a family)."""
    return [
        f"{prop}: {value}"
        for prop, value in declarations(css)
        if (prop == "font-family" and not FONT_TOKEN.fullmatch(value)) or prop == "font"
    ]


def font_families_in_html(html: str) -> list[str]:
    return re.findall(r"font-family|<font\b|\bface\s*=", html, flags=re.IGNORECASE)


# An optional minus sign, then the number. Custom property names ("--space-1") are removed
# first, so a "-" here is always a sign (B104). The match may not start after a letter, digit,
# ".", "-" or "#", so "#1e1e1e" is not a length and "-12px" is read once, sign included. \b after
# the unit, so "1pxs" is not one either.
LENGTH = re.compile(r"(?<![\w.#-])(-?\d*\.?\d+)(px|rem|em|vh|vw)\b", re.IGNORECASE)


def literal_lengths(css: str) -> list[str]:
    """Lengths with px, rem, em, vh or vw, except 1px and those inside @media conditions.
    Only a positive 1px is a hairline: -1px is refused like any other length."""
    css = re.sub(r"@media[^{]*", "@media", without_comments(css))
    css = CUSTOM_PROPERTY.sub(" ", css)
    return [
        number + unit for number, unit in LENGTH.findall(css) if (number + unit).lower() != "1px"
    ]


def inline_styles_in_html(html: str) -> list[str]:
    return re.findall(r"\sstyle\s*=", html, flags=re.IGNORECASE)


def inline_styles_in_js(js: str) -> list[str]:
    return re.findall(r"\.style\b", js)


SCRIPT = re.compile(r"<script\b([^>]*)>(.*?)</script\s*>", re.IGNORECASE | re.DOTALL)
JSON_TYPE = re.compile(r"""\btype\s*=\s*["']application/json["']""", re.IGNORECASE)
SRC_ATTRIBUTE = re.compile(r"\bsrc\s*=", re.IGNORECASE)


# Code in an attribute (B109): an event handler such as onclick="...", inside a tag, or a
# javascript: URL. Either would run code written in a template, outside static/ and its checks.
EVENT_HANDLER = re.compile(r"<[^>]*?\s(on[a-z]+)\s*=", re.IGNORECASE)
JAVASCRIPT_URL = re.compile(
    r"""\b(?:href|src|action|formaction|xlink:href)\s*=\s*["']?\s*(javascript:)""",
    re.IGNORECASE,
)


def inline_code_in_html(html: str) -> list[str]:
    """Event-handler attributes and javascript: URLs in a template (B109)."""
    found = [name.lower() + "=" for name in EVENT_HANDLER.findall(html)]
    return found + [url.lower() for url in JAVASCRIPT_URL.findall(html)]


# Ways a script could write HTML or run a string as code (#68). Model text must reach the page
# only as text (textContent), never as markup.
UNSAFE_JS = re.compile(
    r"\.(innerHTML|outerHTML)\b|\b(insertAdjacentHTML)\b|\b(document\.write(?:ln)?)\b"
    r"|\b(eval)\s*\(|\b(new\s+Function)\b"
)


def without_js_comments(js: str) -> str:
    """Block comments and line comments removed. A // only starts a comment at the start of a
    line or after a space, so a URL inside a string ("https://...") stays."""
    js = re.sub(r"/\*.*?\*/", "", js, flags=re.DOTALL)
    return re.sub(r"(^|\s)//.*", r"\1", js, flags=re.MULTILINE)


def unsafe_js(js: str) -> list[str]:
    """Every innerHTML, outerHTML, insertAdjacentHTML, document.write, eval( or new Function."""
    return [
        re.sub(r"\s+", " ", next(group for group in match if group))
        for match in UNSAFE_JS.findall(without_js_comments(js))
    ]


def style_and_script_blocks_in_html(html: str) -> list[str]:
    """CSS or JS written inside a template, which would escape the checks on static/ (B105).

    No <style> element at all. A <script> must load a file from static/ (src, with nothing
    inside) or hold data for the page (type="application/json", #68), never code.
    """
    found = ["<style>" for _ in re.finditer(r"<style\b", html, flags=re.IGNORECASE)]
    for attributes, body in SCRIPT.findall(html):
        if JSON_TYPE.search(attributes):
            continue
        if SRC_ATTRIBUTE.search(attributes) and not body.strip():
            continue
        found.append("inline <script>")
        found += inline_styles_in_js(body)
    return found


# --- The rules, on the real files ------------------------------------------------------------


def test_the_files_are_found():
    assert {"static/tokens.css", "static/page.css"} <= set(CSS_FILES)
    assert "templates/base.html" in HTML_FILES


@pytest.mark.parametrize("path", HTML_FILES)
def test_no_inline_styles_in_templates(path):
    assert inline_styles_in_html(read(path)) == []
    assert style_and_script_blocks_in_html(read(path)) == []
    assert inline_code_in_html(read(path)) == []


@pytest.mark.parametrize("path", CSS_FILES_BUT_TOKENS)
def test_no_colors_fonts_or_lengths_in_css_outside_tokens(path):
    css = read(path)

    assert colors_in_css(css) == []
    assert font_families_in_css(css) == []
    assert literal_lengths(css) == []


@pytest.mark.parametrize("path", HTML_FILES)
def test_no_colors_or_fonts_in_templates(path):
    html = read(path)

    assert colors_in_html(html) == []
    assert font_families_in_html(html) == []


def test_the_js_checks_read_the_page_modules():
    assert set(HEARING_JS) <= set(JS_FILES)
    assert set(START_JS) <= set(JS_FILES)
    assert set(SNOW_JS) <= set(JS_FILES)
    assert set(SITE_JS) <= set(JS_FILES)


def test_no_inline_styles_or_colors_in_js():
    for path in JS_FILES:
        assert inline_styles_in_js(read(path)) == [], path
        assert colors_in_js(read(path)) == [], path
        assert unsafe_js(read(path)) == [], path


def test_tokens_hold_the_colors_and_fonts():
    css = TOKENS.read_text()

    assert colors_in_css(css)  # the check reads tokens.css; it is only exempt from the rule
    assert any(prop == "--font-ui" for prop, _ in declarations(css))


# --- The checks catch bad samples ------------------------------------------------------------


def test_inline_style_checks_catch_bad_samples():
    assert inline_styles_in_html('<p style="color: red">') == [" style="]
    assert inline_styles_in_html('<p class="status" data-style-note="x">') == []
    assert inline_styles_in_js("card.style.color = x;") == [".style"]
    assert inline_styles_in_js("card.classList.add('done');") == []


def test_template_block_check_catches_bad_samples():
    assert style_and_script_blocks_in_html("<style>p { padding: 12px }</style>") == ["<style>"]
    assert style_and_script_blocks_in_html("<STYLE media='screen'></STYLE>") == ["<style>"]
    assert style_and_script_blocks_in_html("<script>start();</script>") == ["inline <script>"]
    assert style_and_script_blocks_in_html(
        '<script type="module">\n  el.style.color = x;\n</script>'
    ) == ["inline <script>", ".style"]
    assert style_and_script_blocks_in_html('<script src="/a.js">go();</script>') == [
        "inline <script>"
    ]


def test_template_block_check_lets_files_and_json_data_through():
    good = (
        "<script src=\"{{ url_for('static', path='page.js') }}\" defer></script>\n"
        '<script type="application/json" id="page-data">{"labels": {"done": "Done"}}</script>'
    )

    assert style_and_script_blocks_in_html(good) == []


def test_color_check_catches_bad_samples():
    bad = ".a { color: #fff; background: rgb(0 0 0); border-color: Red; --tint: hsl(0 0% 0%); }"

    assert colors_in_css(bad) == ["#fff", "rgb(", "Red", "hsl("]
    good = ".a { color: var(--color-ink); white-space: nowrap; border: 1px solid transparent; }"
    assert colors_in_css(good) == []
    assert colors_in_css(".tan:hover { color: var(--color-red-note); }") == []


def test_color_check_catches_bad_samples_in_html_and_js():
    assert colors_in_html('<svg><circle fill="#d6b04f"/><rect stroke="navy"/></svg>') == [
        "#d6b04f",
        "navy",
    ]
    assert colors_in_html("<p>A red sky and a white flag.</p>") == []  # words in text are fine
    assert colors_in_js("const c = 'rgba(0,0,0,.5)';") == ["rgba("]


def test_font_check_catches_bad_samples():
    bad = ".a { font-family: Georgia, serif; } .b { font: 600 1rem var(--font-ui); }"

    assert len(font_families_in_css(bad)) == 2
    assert font_families_in_css(".a { font-family: var(--font-serif); font-size: 1rem; }") == []
    assert font_families_in_html('<font face="Arial">x</font>') == ["<font", "face="]


def test_length_check_catches_bad_samples():
    bad = ".a { padding: 12px 1.5rem; margin: 2em 0; height: 50vh; width: 10vw; }"

    assert literal_lengths(bad) == ["12px", "1.5rem", "2em", "50vh", "10vw"]
    good = (
        "/* 24px in a comment */ .a { border: 1px solid var(--color-line); margin: 0;"
        " width: 100%; line-height: 1.6; padding: var(--space-1); }"
        " @media (max-width: 600px) { .a { padding: var(--space-4); } }"
    )
    assert literal_lengths(good) == []
    assert literal_lengths("@media (max-width: 600px) { .a { gap: 8px; } }") == ["8px"]


def test_length_check_catches_negative_lengths():
    bad = ".a { margin: -12px; text-indent: -0.5rem; margin-top: -1px; top: calc(1rem - 2px); }"

    assert literal_lengths(bad) == ["-12px", "-0.5rem", "-1px", "1rem", "2px"]
    assert literal_lengths(".a { margin: calc(-1 * var(--space-2)); --x-1px: 0; }") == []


# --- Code in templates (B109) and unsafe calls in scripts (#68) ------------------------------


def assert_inline_code_check_catches_bad_samples(check) -> None:
    assert check('<button onclick="go()">') == ["onclick="]
    assert check("<body ONLOAD = 'x'>") == ["onload="]
    assert check('<a href="javascript:go()">') == ["javascript:"]
    assert check('<a class="x" href=" JavaScript:go()">') == ["javascript:"]
    assert check('<p data-on="x" class="online"><a href="/hearings/1">on = off</a></p>') == []


def test_the_inline_code_check_catches_bad_samples():
    assert_inline_code_check_catches_bad_samples(inline_code_in_html)


def test_a_removed_inline_code_check_fails_the_test():
    with pytest.raises(AssertionError):
        assert_inline_code_check_catches_bad_samples(lambda html: [])


def assert_unsafe_js_check_catches_bad_samples(check) -> None:
    assert check("el.innerHTML = t;") == ["innerHTML"]
    assert check("el.outerHTML=t;") == ["outerHTML"]
    assert check("el.insertAdjacentHTML('beforeend', t);") == ["insertAdjacentHTML"]
    assert check("document.write(t); document.writeln(t);") == [
        "document.write",
        "document.writeln",
    ]
    assert check("eval(t); eval (t);") == ["eval", "eval"]
    assert check("const f = new  Function(t);") == ["new Function"]
    good = (
        "// el.innerHTML would be wrong here\n/* eval(x) */\n"
        "const p = document.createElement('p');\np.textContent = t;\n"
        "const url = 'https://example.org/a'; retrieval(x); medieval;\n"
    )
    assert check(good) == []


def test_the_unsafe_js_check_catches_bad_samples():
    assert_unsafe_js_check_catches_bad_samples(unsafe_js)


def test_a_removed_unsafe_js_check_fails_the_test():
    with pytest.raises(AssertionError):
        assert_unsafe_js_check_catches_bad_samples(lambda js: [])


def test_every_check_reads_files_in_subfolders(tmp_path):
    # A bad script two folders deep in a static folder, and a bad template in a subfolder of a
    # templates folder: every walker finds them, and every check reports them.
    from test_prompts import name_and_id_problems, page_text_files

    static = tmp_path / "static"
    (static / "js" / "hearing").mkdir(parents=True)
    (static / "js" / "hearing" / "bad.js").write_text(
        'el.innerHTML = t; el.style.color = "#fff"; const who = "judge_a";'
    )
    templates = tmp_path / "templates"
    (templates / "partials" / "sub").mkdir(parents=True)
    (templates / "partials" / "sub" / "bad.html").write_text('<button onclick="go()">x</button>')

    assert style_files(".js", static) == ["static/js/hearing/bad.js"]
    assert style_files(".html", templates) == ["templates/partials/sub/bad.html"]
    js = (static / "js" / "hearing" / "bad.js").read_text()
    assert unsafe_js(js) == ["innerHTML"]
    assert inline_styles_in_js(js) == [".style"]
    assert colors_in_js(js) == ["#fff"]
    html = (templates / "partials" / "sub" / "bad.html").read_text()
    assert inline_code_in_html(html) == ["onclick="]

    found = page_text_files([static, templates])
    assert sorted(path.name for path in found) == ["bad.html", "bad.js"]
    assert name_and_id_problems(js) == ["a speaker id: judge_a"]


# --- Reduced motion: one global rule in page.css (#68) --------------------------------------

REDUCED_MOTION = re.compile(r"@media\s*\(\s*prefers-reduced-motion\s*:\s*reduce\s*\)\s*\{")
# What the one rule must turn off, everywhere: (property, the values that count as off).
MOTION_OFF = {
    "animation": ("none",),
    "transition": ("none",),
    "scroll-behavior": ("auto",),
}
# What the rule keeps still on hover and press (#99): only these, by name. A universal selector
# must not reset transforms, so the bubbles' tails keep theirs.
KEPT_STILL = (".button", ".filter-button", ".mode", ".snow-toggle")
# What the rule hides (#99): the snow and its button.
HIDDEN_WHEN_STILL = (".snow", ".snow-toggle")
TRANSFORMS = ("transform", "translate", "rotate", "scale")


def reduced_motion_rules(css: str) -> list[str]:
    """The body of every prefers-reduced-motion rule, found by counting braces."""
    css = without_comments(css)
    bodies = []
    for found in REDUCED_MOTION.finditer(css):
        depth, end = 1, found.end()
        while depth and end < len(css):
            depth += {"{": 1, "}": -1}.get(css[end], 0)
            end += 1
        bodies.append(css[found.end() : end - 1])
    return bodies


def reduced_motion_problems(sheets: dict[str, str]) -> list[str]:
    """Exactly one reduced-motion rule, in page.css, turning every kind of motion off."""
    problems = []
    for path, css in sheets.items():
        rules = reduced_motion_rules(css)
        if path != "static/page.css" and rules:
            problems.append(f"{path}: a reduced-motion rule outside page.css")
        if path == "static/page.css" and len(rules) != 1:
            problems.append(f"{path}: {len(rules)} reduced-motion rules, not 1")
        for body in rules if path == "static/page.css" else ():
            pairs = declarations(body)  # the rule's own blocks, such as "*, *::after { ... }"
            set_to = {prop: value.replace("!important", "").strip() for prop, value in pairs}
            for prop, off in MOTION_OFF.items():
                if set_to.get(prop) not in off:
                    problems.append(f"{path}: the reduced-motion rule does not turn {prop} off")
            problems += kept_still_problems(path, body)
    return problems


def kept_still_problems(path: str, body: str) -> list[str]:
    """Inside the reduced-motion rule: each of KEPT_STILL gets transform: none, and no
    universal selector touches a transform."""
    problems, still = [], set()
    for selectors, block in re.findall(r"([^{}]+)\{([^{}]*)\}", body):
        names = [" ".join(s.split()) for s in selectors.split(",")]
        pairs = dict(declarations("{" + block + "}"))
        if pairs.get("transform", "").replace("!important", "").strip() == "none":
            still.update(names)
        if any(name.startswith("*") for name in names) and set(pairs) & set(TRANSFORMS):
            problems.append(f"{path}: the reduced-motion rule resets transforms everywhere")
    problems += [
        f"{path}: the reduced-motion rule does not keep {name} still"
        for name in KEPT_STILL
        if name not in still
    ]
    hidden = set()
    for selectors, block in re.findall(r"([^{}]+)\{([^{}]*)\}", body):
        pairs = dict(declarations("{" + block + "}"))
        if pairs.get("display", "").replace("!important", "").strip() == "none":
            hidden.update(" ".join(s.split()) for s in selectors.split(","))
    problems += [
        f"{path}: the reduced-motion rule does not hide {name}"
        for name in HIDDEN_WHEN_STILL
        if name not in hidden
    ]
    return problems


def test_one_reduced_motion_rule_turns_all_motion_off():
    assert reduced_motion_problems({path: read(path) for path in CSS_FILES}) == []


GOOD_MOTION = (
    ".a { animation: spin 1s; }\n"
    "@media (prefers-reduced-motion: reduce) {\n"
    "  *, *::after { animation: none !important; transition: none !important;"
    " scroll-behavior: auto !important; }\n"
    "  .button, .filter-button, .mode, .snow-toggle { transform: none !important; }\n"
    "  .snow, .snow-toggle { display: none !important; }\n}"
)


def assert_motion_check_catches_bad_samples(check) -> None:
    page = "static/page.css"
    assert check({page: GOOD_MOTION}) == []
    assert check({page: ".a { color: var(--color-ink); }"}) == [
        f"{page}: 0 reduced-motion rules, not 1"
    ]
    no_animation = GOOD_MOTION.replace("animation: none !important;", "")
    assert check({page: no_animation}) == [
        f"{page}: the reduced-motion rule does not turn animation off"
    ]
    assert check({page: GOOD_MOTION, "static/other.css": GOOD_MOTION}) == [
        "static/other.css: a reduced-motion rule outside page.css"
    ]
    assert check({page: GOOD_MOTION + GOOD_MOTION}) == [f"{page}: 2 reduced-motion rules, not 1"]
    snowing = GOOD_MOTION.replace(".snow, .snow-toggle { display", ".snow-toggle { display")
    assert check({page: snowing}) == [f"{page}: the reduced-motion rule does not hide .snow"]
    button_shown = GOOD_MOTION.replace(".snow, .snow-toggle { display", ".snow { display")
    assert check({page: button_shown}) == [
        f"{page}: the reduced-motion rule does not hide .snow-toggle"
    ]
    moving_tiles = GOOD_MOTION.replace(", .mode, .snow-toggle {", ", .snow-toggle {")
    assert check({page: moving_tiles}) == [
        f"{page}: the reduced-motion rule does not keep .mode still"
    ]
    no_still = GOOD_MOTION.replace("transform: none !important;", "")
    assert check({page: no_still}) == [
        f"{page}: the reduced-motion rule does not keep {name} still" for name in KEPT_STILL
    ]
    everywhere = GOOD_MOTION.replace("auto !important;", "auto !important; rotate: none;")
    assert check({page: everywhere}) == [
        f"{page}: the reduced-motion rule resets transforms everywhere"
    ]


def test_the_motion_check_catches_bad_samples():
    assert_motion_check_catches_bad_samples(reduced_motion_problems)


def test_a_removed_motion_check_fails_the_test():
    with pytest.raises(AssertionError):
        assert_motion_check_catches_bad_samples(lambda sheets: [])


# --- Contrast (WCAG AA) ----------------------------------------------------------------------

TEXT = 4.5  # normal-size text
NON_TEXT = 3.0  # the focus ring and other parts of the interface

# Every text color the pages use, on every background they use it on, and the focus ring on
# every background it can sit on (panels from #68). A text color brass would need 4.5, not 3.
PAIRS = [
    ("color-ink", "color-bg", TEXT),
    ("color-muted", "color-bg", TEXT),
    ("color-ink", "color-panel", TEXT),
    ("color-muted", "color-panel", TEXT),
    ("focus-color", "color-bg", NON_TEXT),
    ("focus-color", "color-panel", NON_TEXT),
    # The hearing page (#68). Spoken text, the state labels and the verdict on a card:
    ("color-text", "color-panel", TEXT),
    ("color-ok", "color-panel", TEXT),
    ("color-warn", "color-panel", TEXT),
    ("color-fail", "color-panel", TEXT),
    ("color-brass", "color-panel", TEXT),  # the verdict and "Show all" are text, so 4.5
    # Notes, banners and notices, on their own backgrounds (the quiet button is ink):
    ("color-note-ink", "color-note-bg", TEXT),
    ("color-ink", "color-note-bg", TEXT),
    ("color-fail-ink", "color-fail-bg", TEXT),
    ("color-demo-ink", "color-demo-bg", TEXT),
    # Initials on each side's color, and a brass button's text:
    ("color-avatar-ink", "color-defense", TEXT),
    ("color-avatar-ink", "color-prosecution", TEXT),
    ("color-avatar-ink", "color-brass", TEXT),
    # The download link (#84, B145), on the page's background:
    ("color-brass", "color-bg", TEXT),
    # The count band:
    ("color-ink", "color-bg-2", TEXT),
    ("color-muted", "color-bg-2", TEXT),
    # The focus ring on every background something focusable sits on:
    ("focus-color", "color-note-bg", NON_TEXT),
    ("focus-color", "color-fail-bg", NON_TEXT),
    ("focus-color", "color-bg-2", NON_TEXT),
    # The chosen mode tile (#97): its name and hint on the warm tint, and its brass border:
    ("color-ink", "color-tile-chosen", TEXT),
    ("color-muted", "color-tile-chosen", TEXT),
    ("color-brass", "color-tile-chosen", NON_TEXT),
    # Hover (#99): a quiet button, a chip or an unchosen tile, and the solid button:
    ("color-ink", "color-panel-hover", TEXT),
    ("color-muted", "color-panel-hover", TEXT),
    ("color-avatar-ink", "color-brass-hover", TEXT),
    # The offline hearing's outline button (#109), on hover:
    ("color-brass", "color-panel-hover", TEXT),
    # The real box while real hearings are not possible (#109): its tiles and its button. They are
    # disabled, so AA asks nothing of them, but they are still read.
    ("color-off-ink", "color-panel", TEXT),
    ("color-off-ink", "color-off-bg", TEXT),
]
TEXT_COLORS = {fg for fg, _, minimum in PAIRS if minimum == TEXT}

# An advocate's labeled parts (#101) have their labels in --accent, which in a bubble is its
# side's color. Bubbles are only on a hearing's page, whose theme is storm, so these pairs are
# checked in storm only (on the winter panel prosecution would be 3.73). That --accent is a text
# color only inside .chat is checked in tests/test_hearing_page.py.
ACCENT = "accent"
ACCENT_COLORS = ("color-defense", "color-prosecution")
STORM_PAIRS = [(color, "color-panel", TEXT) for color in ACCENT_COLORS]


# --- Themes (#97) ----------------------------------------------------------------------------
# tokens.css holds :root (the home theme) and one .theme-<name> block per other theme, which
# overrides some tokens. A page names its theme on <body>, from base.html's "theme" block.

TOKEN_BLOCK = re.compile(r"([^{}]+)\{([^{}]*)\}")
THEME_BLOCK_IN_TEMPLATE = re.compile(r"\{%-?\s*block\s+theme\s*-?%\}\s*([\w-]*)\s*\{%")
VAR = re.compile(r"var\(--([\w-]+)\)")
HOME = "home"  # base.html's default theme: :root itself, with no block of its own


def token_blocks(css: str) -> dict[str, dict[str, str]]:
    """Each block of a tokens sheet (":root", ".theme-winter"), with its custom properties by
    name without "--", as written."""
    return {
        selector.strip(): {
            prop[2:]: value
            for prop, value in declarations("{" + body + "}")
            if prop.startswith("--")
        }
        for selector, body in TOKEN_BLOCK.findall(without_comments(css))
    }


def resolved(values: dict[str, str], inherited: dict[str, str] | None = None) -> dict[str, str]:
    """A block's tokens with var() resolved as the browser does: a var() takes the block's own
    value if the block sets that token, else the value inherited from :root, already resolved
    there. So a token :root defines as var(--color-brass) keeps the home theme's brass inside a
    theme block unless the block restates it."""
    inherited = inherited or {}

    def resolve(value: str) -> str:
        found = VAR.fullmatch(value)
        if not found:
            return value
        name = found.group(1)
        return resolve(values[name]) if name in values else inherited[name]

    return {**inherited, **{name: resolve(value) for name, value in values.items()}}


def tokens(css: str, theme: str = HOME) -> dict[str, str]:
    """The tokens a page in this theme sees: :root, with the theme's block over it."""
    blocks = token_blocks(css)
    root = resolved(blocks[":root"])
    return root if theme == HOME else resolved(blocks[f".theme-{theme}"], root)


def theme_blocks(css: str) -> set[str]:
    """The theme names that have a block in a tokens sheet."""
    return {
        selector.removeprefix(".theme-")
        for selector in token_blocks(css)
        if selector.startswith(".theme-")
    }


def themes_named(templates: dict[str, str]) -> set[str]:
    """Every theme a template names in its "theme" block (base.html's default included)."""
    return {name for html in templates.values() for name in THEME_BLOCK_IN_TEMPLATE.findall(html)}


def theme_problems(templates: dict[str, str], css: str) -> list[str]:
    """base.html names the theme on <body> with "home" as its default; every theme a template
    names has a block, and every block is named by a template. Home is :root and has no block."""
    problems = []
    if '<body class="theme-{% block theme %}home{% endblock %}">' not in templates.get(
        "templates/base.html", ""
    ):
        problems.append("base.html does not name the theme on <body>, home by default")
    named, blocks = themes_named(templates), theme_blocks(css)
    if HOME in blocks:
        problems.append("the home theme is :root, not a block")
    problems += [f"no block for the theme {name}" for name in sorted(named - blocks - {HOME})]
    problems += [f"no template names the theme {name}" for name in sorted(blocks - named)]
    return problems


TOKENS_CSS = TOKENS.read_text()
THEMES = [HOME, *sorted(theme_blocks(TOKENS_CSS))]


def luminance(hex_color: str) -> float:
    digits = hex_color.lstrip("#")
    if len(digits) == 3:
        digits = "".join(d * 2 for d in digits)
    channels = [int(digits[i : i + 2], 16) / 255 for i in (0, 2, 4)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast(first: str, second: str) -> float:
    light, dark = sorted((luminance(first), luminance(second)), reverse=True)
    return (light + 0.05) / (dark + 0.05)


# Text that sits on the page's background also sits on its glow (#97), which fades from
# --color-glow at its center into --color-bg: both ends must pass.
GLOW_PAIRS = [(fg, "color-glow", minimum) for fg, bg, minimum in PAIRS if bg == "color-bg"]
OPAQUE_HEX = re.compile(r"#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})")


def contrast_failures(css: str, pairs, theme: str = HOME) -> list[str]:
    values = tokens(css, theme)
    failures = [
        f"{name}: {values[name]} is not an opaque hex color"
        for name in sorted({token for pair in pairs for token in pair[:2]})
        if not OPAQUE_HEX.fullmatch(values[name])
    ]
    if failures:
        return failures
    return [
        f"{fg} on {bg}: {contrast(values[fg], values[bg]):.2f} < {minimum}"
        for fg, bg, minimum in pairs
        if contrast(values[fg], values[bg]) < minimum
    ]


def focus_problems(css: str, theme: str = HOME) -> list[str]:
    """The focus ring is the theme's brass, and brass reads as text on the theme's background."""
    values = tokens(css, theme)
    problems = []
    if values["focus-color"] != values["color-brass"]:
        problems.append(f"the focus ring {values['focus-color']} is not brass")
    if contrast(values["color-brass"], values["color-bg"]) < TEXT:
        problems.append("brass on the background is below 4.5")
    return problems


def text_colors_in(css: str) -> set[str]:
    """The tokens used as a text color (the color property)."""
    return {
        name
        for prop, value in declarations(css)
        if prop == "color"
        for name in re.findall(r"var\(--([\w-]+)\)", value)
    }


@pytest.mark.parametrize("theme", THEMES)
def test_declared_pairs_meet_wcag_aa(theme):
    assert contrast_failures(TOKENS_CSS, PAIRS, theme) == []


@pytest.mark.parametrize("theme", THEMES)
def test_text_on_the_page_background_also_reads_on_its_glow(theme):
    assert GLOW_PAIRS  # the check sees the background's pairs
    assert contrast_failures(TOKENS_CSS, GLOW_PAIRS, theme) == []


# The front wind (#99, design D6): one faint layer of snow passes in front of the cards on a
# hearing's page (storm). At its brightest (the layer's opacity times the gust's peak, 1), a
# streak's center mixes the snow color into both the text and its background; every storm text
# pair must still reach 3:1. The mode tile pairs are left out: the tiles are only on home.
WIND_MINIMUM = 3.0
GUST_PEAK = 1.0
WIND_PAIRS = [(fg, bg, m) for fg, bg, m in PAIRS if m == TEXT and bg != "color-tile-chosen"]


def mixed(color: str, snow: str, amount: float) -> str:
    """The color seen through snow of this opacity (sRGB, as the browser composites)."""
    a, b = color.lstrip("#"), snow.lstrip("#")
    return "#" + "".join(
        f"{round(int(a[i : i + 2], 16) * (1 - amount) + int(b[i : i + 2], 16) * amount):02x}"
        for i in (0, 2, 4)
    )


def wind_contrasts(css: str, pairs) -> dict[str, float]:
    values = tokens(css, "storm")
    amount = float(values["snow-wind-opacity"]) * GUST_PEAK
    snow = values["color-snow"]
    return {
        f"{fg} on {bg}": contrast(mixed(values[fg], snow, amount), mixed(values[bg], snow, amount))
        for fg, bg, _ in pairs
    }


def wind_failures(css: str, pairs) -> list[str]:
    return [
        f"{pair} under the wind: {ratio:.2f} < {WIND_MINIMUM}"
        for pair, ratio in wind_contrasts(css, pairs).items()
        if ratio < WIND_MINIMUM
    ]


def test_the_front_wind_keeps_storm_text_readable():
    assert WIND_PAIRS and all(bg != "color-tile-chosen" for _, bg, _ in WIND_PAIRS)
    assert wind_failures(TOKENS_CSS, WIND_PAIRS) == []


def test_the_advocates_labels_meet_aa_on_the_storm_panel():
    assert contrast_failures(TOKENS_CSS, STORM_PAIRS, "storm") == []


def test_the_advocates_labels_stay_readable_under_the_wind():
    assert wind_failures(TOKENS_CSS, STORM_PAIRS) == []


def test_the_storm_label_check_catches_a_darker_side_color():
    darker = TOKENS_CSS.replace("--color-prosecution: #d9798a;", "--color-prosecution: #8a3a48;")
    assert darker != TOKENS_CSS
    assert contrast_failures(darker, STORM_PAIRS, "storm") == [
        "color-prosecution on color-panel: 2.36 < 4.5"
    ]


def test_the_wind_check_catches_a_brighter_wind():
    bright = TOKENS_CSS.replace("--snow-wind-opacity: 0.26;", "--snow-wind-opacity: 0.5;")
    assert bright != TOKENS_CSS
    assert wind_failures(bright, WIND_PAIRS)
    assert mixed("#000000", "#ffffff", 0.5) == "#808080"


@pytest.mark.parametrize("theme", THEMES)
def test_the_focus_ring_is_brass(theme):
    assert focus_problems(TOKENS_CSS, theme) == []


def test_every_theme_a_template_names_has_a_block_and_the_reverse():
    templates = {path: read(path) for path in HTML_FILES}

    assert themes_named(templates) == {HOME, "winter", "storm"}
    assert theme_problems(templates, TOKENS_CSS) == []


def test_every_text_color_in_the_pages_has_a_declared_text_pair():
    used = set().union(*(text_colors_in(read(path)) for path in CSS_FILES_BUT_TOKENS))

    assert used  # the check sees real color declarations
    # --accent stands for the side colors, whose pairs are STORM_PAIRS (#101).
    assert {fg for fg, _, _ in STORM_PAIRS} == set(ACCENT_COLORS)
    assert used <= TEXT_COLORS | {ACCENT}


def test_contrast_matches_known_values():
    assert contrast("#000", "#fff") == pytest.approx(21)
    assert contrast("#777777", "#ffffff") == pytest.approx(4.48, abs=0.01)


def test_contrast_check_catches_a_bad_pair():
    bad = ":root { --color-bg: #14100d; --dim: #5a4d3e; --alias: var(--dim); }"

    assert contrast_failures(bad, [("alias", "color-bg", TEXT)]) == [
        "alias on color-bg: 2.31 < 4.5"
    ]
    assert contrast_failures(bad, [("alias", "color-bg", 2.0)]) == []


THEME_SAMPLE = (
    ":root { --color-bg: #0e141b; --color-glow: #2a3847; --color-ink: #e9eef2;"
    " --color-brass: #d6b04f; --focus-color: var(--color-brass); }\n"
    ".theme-x { --color-bg: #26323f; --color-glow: #435365; --color-brass: #bcd6e8;"
    " --focus-color: var(--color-brass); }"
)
SAMPLE_PAIRS = [("color-ink", "color-bg", TEXT), ("color-brass", "color-bg", TEXT)]
SAMPLE_GLOW = [(fg, "color-glow", minimum) for fg, _, minimum in SAMPLE_PAIRS]
SAMPLE_TEMPLATES = {
    "templates/base.html": '<body class="theme-{% block theme %}home{% endblock %}">',
    "templates/x.html": "{% block theme %}x{% endblock %}",
}


def assert_theme_checks_catch_bad_samples(failures, focus, problems) -> None:
    good = THEME_SAMPLE
    assert failures(good, SAMPLE_PAIRS, HOME) == []
    assert failures(good, SAMPLE_PAIRS + SAMPLE_GLOW, "x") == []
    assert focus(good, "x") == []
    assert problems(SAMPLE_TEMPLATES, good) == []
    # A theme's ink, too dim for its lighter background, fails in that theme only:
    dim = good.replace("--color-glow: #435365;", "--color-glow: #435365; --color-ink: #6d7a87;")
    assert failures(dim, SAMPLE_PAIRS, HOME) == []
    assert failures(dim, SAMPLE_PAIRS, "x") == ["color-ink on color-bg: 2.97 < 4.5"]
    # Text that passes on the background but not at the glow's center:
    glow = good.replace("--color-glow: #435365;", "--color-glow: #8d9cad;")
    assert failures(glow, SAMPLE_PAIRS, "x") == []
    assert failures(glow, SAMPLE_GLOW, "x") == [
        "color-ink on color-glow: 2.40 < 4.5",
        "color-brass on color-glow: 1.86 < 4.5",
    ]
    # A theme that changes brass without restating the ring keeps :root's brass ring:
    stale = good.rsplit(" --focus-color: var(--color-brass);", 1)[0] + " }"
    assert focus(stale, "x") == ["the focus ring #d6b04f is not brass"]
    dark = good.replace("--color-brass: #bcd6e8;", "--color-brass: #4d6074;")
    assert focus(dark, "x") == ["brass on the background is below 4.5"]
    # A see-through pair token is refused, as luminance() reads hex only:
    clear = good.replace("--color-bg: #26323f;", "--color-bg: rgba(0, 0, 0, 0.5);")
    assert failures(clear, SAMPLE_PAIRS, "x") == [
        "color-bg: rgba(0, 0, 0, 0.5) is not an opaque hex color"
    ]
    # A theme named with no block, a block no template names, and no theme on <body>:
    named = {**SAMPLE_TEMPLATES, "templates/y.html": "{% block theme %}y{% endblock %}"}
    assert problems(named, good) == ["no block for the theme y"]
    assert problems(SAMPLE_TEMPLATES, good + "\n.theme-z { --color-bg: #000000; }") == [
        "no template names the theme z"
    ]
    assert problems({**SAMPLE_TEMPLATES, "templates/base.html": "<body>"}, good) == [
        "base.html does not name the theme on <body>, home by default"
    ]
    assert problems(SAMPLE_TEMPLATES, good + "\n.theme-home { --color-bg: #000000; }") == [
        "the home theme is :root, not a block"
    ]


def test_the_theme_checks_catch_bad_samples():
    assert_theme_checks_catch_bad_samples(contrast_failures, focus_problems, theme_problems)


def test_a_removed_theme_check_fails_the_test():
    with pytest.raises(AssertionError):
        assert_theme_checks_catch_bad_samples(
            lambda css, pairs, theme: [], focus_problems, theme_problems
        )
    with pytest.raises(AssertionError):
        assert_theme_checks_catch_bad_samples(
            contrast_failures, lambda css, theme: [], theme_problems
        )
    with pytest.raises(AssertionError):
        assert_theme_checks_catch_bad_samples(
            contrast_failures, focus_problems, lambda templates, css: []
        )


def test_a_theme_block_never_overwrites_the_home_theme():
    # Before #97 every declaration was read into one dict, so a later block won silently.
    assert tokens(THEME_SAMPLE)["color-bg"] == "#0e141b"
    assert tokens(THEME_SAMPLE, "x")["color-bg"] == "#26323f"
    assert tokens(THEME_SAMPLE, "x")["color-ink"] == "#e9eef2"  # inherited from :root
    assert tokens(TOKENS_CSS)["color-bg"] != tokens(TOKENS_CSS, "winter")["color-bg"]


def test_text_color_check_catches_an_undeclared_text_color():
    # The defense color is only ever a background (a card's top line, the initials circle), so
    # it has no declared text pair. (This sample used brass until #68 declared brass as text.)
    css = ".a { color: var(--color-defense); } .b { color: var(--color-ink); }"

    assert text_colors_in(css) - TEXT_COLORS == {"color-defense"}


# --- Long words wrap inside a card (B117) ----------------------------------------------------

CARD_RULE = re.compile(r"(?:^|\})\s*\.card\s*\{([^{}]*)\}")


def card_wrap_problems(css: str) -> list[str]:
    """The .card rule must set overflow-wrap: anywhere, which every piece of model text in a card
    inherits; no rule may turn wrapping back off."""
    css = without_comments(css)
    problems = []
    cards = CARD_RULE.findall(css)
    if not any(("overflow-wrap", "anywhere") in declarations("{" + body + "}") for body in cards):
        problems.append(".card does not set overflow-wrap: anywhere")
    for prop, value in declarations(css):
        if prop in ("overflow-wrap", "word-wrap") and value != "anywhere":
            problems.append(f"{prop}: {value}")
        if prop == "word-break" and value == "keep-all":
            problems.append(f"{prop}: {value}")
    return problems


def assert_card_wrap_check_catches_bad_samples(check) -> None:
    good = ".card {\n  display: grid;\n  overflow-wrap: anywhere;\n}\n.text-box { color: x; }"
    assert check(good) == []
    assert check(".card { display: grid; }") == [".card does not set overflow-wrap: anywhere"]
    assert check(".card-head { overflow-wrap: anywhere; }") == [
        ".card does not set overflow-wrap: anywhere"
    ]
    assert check(good + "\n.sections dd { overflow-wrap: normal; }") == ["overflow-wrap: normal"]
    assert check(good + "\n.meta { word-break: keep-all; }") == ["word-break: keep-all"]


def test_long_words_wrap_inside_every_card():
    assert card_wrap_problems(read("static/page.css")) == []


def test_the_card_wrap_check_catches_bad_samples():
    assert_card_wrap_check_catches_bad_samples(card_wrap_problems)


def test_a_removed_card_wrap_check_fails_the_test():
    with pytest.raises(AssertionError):
        assert_card_wrap_check_catches_bad_samples(lambda css: [])


# --- The download link (#84, B145) -------------------------------------------------------------


def rule_for(css: str, selector: str) -> dict[str, str]:
    """The declarations of every rule whose selector list holds this selector exactly."""
    found: dict[str, str] = {}
    for selectors, block in re.findall(r"([^{}]+)\{([^{}]*)\}", without_comments(css)):
        if selector in [s.strip() for s in selectors.split(",")]:
            found.update(declarations("{" + block + "}"))
    return found


def test_the_download_link_has_the_sites_colors_even_once_visited():
    css = read("static/page.css")
    colors = tokens(TOKENS_CSS)

    for selector in (".export a", ".export a:visited"):
        rule = rule_for(css, selector)
        assert rule.get("color") == "var(--color-brass)", selector
        assert rule.get("text-decoration") == "underline", selector
        assert "outline" not in rule, selector  # the global focus ring stays
    assert contrast(colors["color-brass"], colors["color-bg"]) >= TEXT


def test_the_rule_reader_finds_a_selector_in_a_list():
    css = "/* x */ .a b,\n.a b:visited { color: red; }\n.c { color: blue; }"

    assert rule_for(css, ".a b:visited") == {"color": "red"}
    assert rule_for(css, ".c") == {"color": "blue"}
    assert rule_for(css, ".a") == {}


# --- The page's glow and the lifted cards (#97) -----------------------------------------------


def glow_problems(css: str) -> list[str]:
    """The body's background: the theme's color as a fallback, and a radial glow from the glow
    tokens on top, that scrolls with the page. background-attachment: fixed is broken on iOS
    Safari, so no rule may use it. The glow is sized to the root box, so the root is at least
    the window's height, or a page shorter than the window cuts it off in a hard line (B158)."""
    body = rule_for(css, "body")
    problems = []
    if rule_for(css, "html").get("min-height") != "100%":
        problems.append("html has no min-height: 100%, so the glow stops on a short page")
    if body.get("background-color") != "var(--color-bg)":
        problems.append("body has no background-color: var(--color-bg)")
    image = re.sub(r"\s+", " ", body.get("background-image", ""))
    for part in ("radial-gradient(", "var(--glow-size)", "var(--glow-at)", "var(--color-glow)"):
        if part not in image:
            problems.append(f"the body's background-image has no {part}")
    if body.get("background-repeat") != "no-repeat":
        problems.append("the glow repeats")
    for prop, value in declarations(css):
        if prop in ("background", "background-attachment") and "fixed" in value.split():
            problems.append(f"{prop}: {value}")
    return problems


GOOD_GLOW = (
    "html {\n  min-height: 100%;\n}\n"
    "body {\n  margin: 0;\n  background-color: var(--color-bg);\n"
    "  background-image: radial-gradient(\n    var(--glow-size) at var(--glow-at),\n"
    "    var(--color-glow),\n    transparent\n  );\n  background-repeat: no-repeat;\n}"
)


def assert_glow_check_catches_bad_samples(check) -> None:
    assert check(GOOD_GLOW) == []
    assert check(GOOD_GLOW.replace("background-color: var(--color-bg);", "")) == [
        "body has no background-color: var(--color-bg)"
    ]
    assert check(GOOD_GLOW.replace("var(--color-glow)", "var(--color-panel)")) == [
        "the body's background-image has no var(--color-glow)"
    ]
    assert check(GOOD_GLOW.replace("no-repeat", "repeat")) == ["the glow repeats"]
    short = "html, body { margin: 0; }\n" + GOOD_GLOW.replace("min-height: 100%;", "")
    assert check(short) == ["html has no min-height: 100%, so the glow stops on a short page"]
    assert check(GOOD_GLOW.replace("100%", "50%")) == [
        "html has no min-height: 100%, so the glow stops on a short page"
    ]
    fixed = GOOD_GLOW + "\n.page { background-attachment: fixed; }"
    assert check(fixed) == ["background-attachment: fixed"]


def test_the_page_has_a_glow_that_scrolls_with_it():
    assert glow_problems(read("static/page.css")) == []
    for theme in THEMES:
        values = tokens(TOKENS_CSS, theme)
        assert {"color-glow", "glow-size", "glow-at"} <= set(values), theme


def test_the_glow_check_catches_bad_samples():
    assert_glow_check_catches_bad_samples(glow_problems)


def test_a_removed_glow_check_fails_the_test():
    with pytest.raises(AssertionError):
        assert_glow_check_catches_bad_samples(lambda css: [])


# Every card on the pages: the case file's panels, a speaker's card, the count band, an entry card
# a Characters card and a mode tile (unchosen). Each has one solid background token.
LIFTED = {
    ".panel": "var(--color-panel)",
    ".card": "var(--color-panel)",
    ".count": "var(--color-bg-2)",
    ".entry-card": "var(--color-panel)",
    ".character-card": "var(--color-panel)",
    ".mode": "var(--color-panel)",  # a mode tile, unchosen
}
LIFT_RULE = re.compile(r"([^{}]+)\{([^{}]*)\}")


def lift_problems(css: str, token_css: str) -> list[str]:
    """One grouped rule gives every card the card radius and shadow; no other rule sets either
    on a card. Each card's background is its one solid token, in every theme, and a bubble's tail
    is the bubble's own color, so it has no seam."""
    problems = []
    groups = [
        [s.strip() for s in selectors.split(",")]
        for selectors, block in LIFT_RULE.findall(without_comments(css))
        if ("box-shadow", "var(--shadow-card)") in declarations("{" + block + "}")
    ]
    if not any(set(LIFTED) <= set(group) for group in groups):
        problems.append("no one rule lifts every card")
    for selector, background in LIFTED.items():
        rule = rule_for(css, selector)
        if rule.get("box-shadow") != "var(--shadow-card)":
            problems.append(f"{selector} has no card shadow")
        if rule.get("border-radius") != "var(--radius)":
            problems.append(f"{selector} has no card radius")
        if rule.get("background") != background:
            problems.append(f"{selector}: background {rule.get('background')}")
    if rule_for(css, ".chat .card::before").get("background") != LIFTED[".card"]:
        problems.append("the tail is not the bubble's color")
    for theme in [HOME, *sorted(theme_blocks(token_css))]:
        values = tokens(token_css, theme)
        for name in sorted({VAR.fullmatch(b).group(1) for b in LIFTED.values()}):
            if not OPAQUE_HEX.fullmatch(values[name]):
                problems.append(f"{theme}: {name} is {values[name]}, not solid")
        radius = re.fullmatch(r"(\d+)px", values["radius"])
        if not radius or not 10 <= int(radius.group(1)) <= 14:
            problems.append(f"{theme}: the card radius is {values['radius']}")
        if not values.get("shadow-card"):
            problems.append(f"{theme}: no card shadow token")
    return problems


GOOD_LIFT = (
    ".panel, .card, .count, .entry-card, .character-card, .mode {"
    " border-radius: var(--radius); box-shadow: var(--shadow-card); }\n"
    ".panel { background: var(--color-panel); }\n.card { background: var(--color-panel); }\n"
    ".count { background: var(--color-bg-2); }\n.entry-card { background: var(--color-panel); }\n"
    ".character-card { background: var(--color-panel); }\n"
    ".mode { background: var(--color-panel); }\n"
    ".chat .card::before { background: var(--color-panel); }"
)
GOOD_LIFT_TOKENS = (
    ":root { --color-panel: #18202a; --color-bg-2: #131a22; --radius: 12px;"
    " --shadow-card: 0 8px 20px rgba(0, 0, 0, 0.45); }\n.theme-x { --color-panel: #2f3d4c; }"
)


def assert_lift_check_catches_bad_samples(check) -> None:
    assert check(GOOD_LIFT, GOOD_LIFT_TOKENS) == []
    assert check(GOOD_LIFT.replace(".count, ", ""), GOOD_LIFT_TOKENS) == [
        "no one rule lifts every card",
        ".count has no card shadow",
        ".count has no card radius",
    ]
    assert check(GOOD_LIFT + "\n.card { box-shadow: none; }", GOOD_LIFT_TOKENS) == [
        ".card has no card shadow"
    ]
    gradient = GOOD_LIFT + "\n.entry-card { background: linear-gradient(var(--color-panel), 0); }"
    assert check(gradient, GOOD_LIFT_TOKENS) == [
        ".entry-card: background linear-gradient(var(--color-panel), 0)"
    ]
    tail = GOOD_LIFT.replace("::before { background: var(--color-panel)", "::before { color: x")
    assert check(tail, GOOD_LIFT_TOKENS) == ["the tail is not the bubble's color"]
    see_through = GOOD_LIFT_TOKENS.replace("#2f3d4c", "rgba(47, 61, 76, 0.8)")
    assert check(GOOD_LIFT, see_through) == ["x: color-panel is rgba(47, 61, 76, 0.8), not solid"]
    square = GOOD_LIFT_TOKENS.replace("--radius: 12px;", "--radius: 2px;")
    assert check(GOOD_LIFT, square) == [
        "home: the card radius is 2px",
        "x: the card radius is 2px",
    ]


def test_every_card_is_lifted_and_solid():
    assert lift_problems(read("static/page.css"), TOKENS_CSS) == []


def test_the_lift_check_catches_bad_samples():
    assert_lift_check_catches_bad_samples(lift_problems)


def test_a_removed_lift_check_fails_the_test():
    with pytest.raises(AssertionError):
        assert_lift_check_catches_bad_samples(lambda css, token_css: [])


# --- The halo (#99) ----------------------------------------------------------------------------
# The larger text on a hearing page's background and the back link get a dark halo, so snow never
# runs straight through them. The halo is a token: none in :root, on in the storm theme, in that
# theme's own background color. (The small muted lines get a strip: test_hearing_page.py.)
HALO_SELECTORS = (".past-back", ".case-header h1", ".hearing-part > h2")
HALO = "var(--text-halo)"


def halo_problems(css: str, token_css: str) -> list[str]:
    problems = [
        f"{selector} has no halo"
        for selector in HALO_SELECTORS
        if rule_for(css, selector).get("text-shadow") != HALO
    ]
    blocks = token_blocks(token_css)
    if blocks[":root"].get("text-halo") != "none":
        problems.append("the halo is on outside a hearing's page")
    storm = blocks.get(".theme-storm", {}).get("text-halo", "")
    if "var(--color-bg)" not in storm:
        problems.append("the storm theme's halo is not its background color")
    return problems


GOOD_HALO = f"{', '.join(HALO_SELECTORS)} {{ text-shadow: {HALO}; }}"
GOOD_HALO_TOKENS = (
    ":root { --text-halo: none; }\n"
    ".theme-storm { --text-halo: 0 0 var(--halo-blur) var(--color-bg); }"
)


def assert_halo_check_catches_bad_samples(check) -> None:
    assert check(GOOD_HALO, GOOD_HALO_TOKENS) == []
    missing = GOOD_HALO.replace(".case-header h1, ", "")
    assert check(missing, GOOD_HALO_TOKENS) == [".case-header h1 has no halo"]
    always_on = GOOD_HALO_TOKENS.replace("--text-halo: none", "--text-halo: 0 0 2px var(--x)")
    assert check(GOOD_HALO, always_on) == ["the halo is on outside a hearing's page"]
    light = GOOD_HALO_TOKENS.replace("var(--color-bg)", "var(--color-ink)")
    assert check(GOOD_HALO, light) == ["the storm theme's halo is not its background color"]


def test_larger_text_on_a_hearings_page_has_a_halo():
    assert halo_problems(read("static/page.css"), TOKENS_CSS) == []


def test_the_halo_check_catches_bad_samples():
    assert_halo_check_catches_bad_samples(halo_problems)


def test_a_removed_halo_check_fails_the_test():
    with pytest.raises(AssertionError):
        assert_halo_check_catches_bad_samples(lambda css, token_css: [])
