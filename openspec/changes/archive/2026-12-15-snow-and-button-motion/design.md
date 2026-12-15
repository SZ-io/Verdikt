# Design

## Context

See proposal.md (Why). What exists today, on main at 3672ce2:

- **Background.** `page.css:14-31`: `html { min-height: 100% }`, and `body` has the theme color plus a radial glow. `html` has no background, so the body's background is painted on the canvas, behind everything.
  - Nothing is fixed or sticky, there is no `z-index` anywhere, and `body::before` and `body::after` are unused.
  - `base.html` has nothing outside `<main>`. The theme class is on `<body>` (`theme-home`, `theme-winter`, `theme-storm`), so theme tokens reach everything inside `<body>`.
- **Page padding.** `.page` has `padding: var(--space-7) var(--space-4)` (48 px on top). On a phone (≤600 px) the top and bottom padding is `var(--space-5)` (24 px) (`page.css:1269`).
  - The back link (`partials/back_link.html`, `.past-back`) is the first thing in `<main>` on a hearing's page, `/hearings` and `/characters`. `test_hearing_page.py:135` and `test_characters_page.py:151` require that.
  - The home page and the message pages have no back link.
- **Scripts.** Home loads `js/start/main.js`, guarded by `typeof document`. A hearing's page loads `js/hearing/main.js`, which runs at once. Each tag sits inside the `content` block.
  - Characters, `/hearings` and the message pages load no script.
  - The tests pin the script lists: `test_start_form.py:214`, `test_hearing_page.py:220` and `test_characters_page.py:159`.
- **Reduced motion.** There is one rule, `page.css:1403-1413`: `*, *::before, *::after { animation: none; transition: none; scroll-behavior: auto }`, all `!important`. `test_page_style.py:428-501` checks it.
  - Its parser merges every declaration in the rule, so extra blocks inside it are allowed.
  - Today the only animations are the caret and the typing dots, and there are no transitions.
- **Interactive elements today.**
  - `.button` and `.button-quiet` (`:236-256`) have no hover and no transition.
  - `.filter-button` has a hover border (`:290`).
  - `.mode` is a tile that holds a clipped radio (`:1055-1090`), with `:has(input:checked)` and `:has(input:focus-visible)`.
  - `.start-button` has `:disabled` (`cursor: progress`) and `.is-busy`.
  - `[hidden] { display: none !important }` (`:146`).
- **Status line** (`:184-204`, `:1186`, `:1323`): a flex row with a reserved `min-height` (one chip row wide, two on a phone). `test_hearing_page.py:1134-1170` pins those values (B148, the "0 px" result).
- **What the style checks allow** (`test_page_style.py`):
  - **Which files are scanned.** The color, font and length checks read only `.css` (except `tokens.css`), `.html` templates and `.js`. SVG files are not scanned for colors. `test_prompts.py:617` scans them for names and speaker ids.
  - **Lengths.** `px`, `rem`, `em`, `vh` and `vw` are refused outside `tokens.css`, except a positive `1px`. So `-1px` is refused too, and `ms`, `s`, `deg`, `%` and plain numbers are fine.
  - **`tokens.css`** is parsed as flat blocks (`TOKEN_BLOCK`). It may hold only `:root` and `.theme-*` blocks: a `@keyframes` or `@media` there would confuse the parser. Inside a theme block any custom property is allowed. Only names used in `PAIRS` must resolve to opaque hex, and a compound value (such as a shadow with a `var()`) is fine. Every `.theme-*` block must be named by a template.
  - **The glow check** requires the body's background rules to stay as they are.
  - **The lift check** requires `.mode`'s `background` to stay `var(--color-panel)`, and one grouped rule to give the cards their shadow.

## Goals / Non-Goals

**Goals:**
- Snow costs nothing when it is off, when JavaScript is off, under reduced motion, and in layers a theme does not use (`display: none`).
- Every color stays in `tokens.css`, every length is a token, and every word is in `labels.py`.
- The tests that pin today's layout stay green unchanged: the back link first, the status line's 0 px, one script per page on home and hearing, two radios, one solid button.

**Non-Goals:**
- Pausing in hidden tabs: browsers already throttle animations there (owner decision 8).
- A fade-out when the snow is turned off. It disappears at once, because the button gives immediate feedback.
- Snow in print, and per-page snow choices.

## Decisions

**D1. Layers are empty `<div>`s in two partials, included by `base.html` outside `<main>`.**

```
<body class="theme-…">
  {% include "partials/snow.html" %}          back layers, fixed, z-index -1
  {% include "partials/snow_toggle.html" %}   the button, absolute, top right
  <main class="page…">…</main>
  {% with front = true %}{% include "partials/snow.html" %}{% endwith %}   front wind, fixed, z-index 1
  {% block scripts %}<script type="module" src="…/js/site/main.js"></script>{% endblock %}
</body>
```

- **The two containers.** The back container is `<div class="snow snow-back" aria-hidden="true">` and the front one is `<div class="snow snow-front" aria-hidden="true">`. Both are `position: fixed; inset: 0; overflow: hidden; pointer-events: none`.
  - Inside each is a gust group, `.snow-gust`, which holds the moving layers, `.snow-layer.snow-<name>`.
  - The back container holds `light-far`, `light-near`, `haze`, `far`, `mid` and `near`; the front holds `wind`. The front partial is the same file with a `front` flag, so there is one partial.
- **Why `z-index: -1` is enough.** `body` has no position and no z-index, so the back container's `z-index: -1` puts it in the root stacking context. It is drawn after the canvas (the color and the glow) and before every in-flow block in `<main>`. No `z-index` on `<main>` is needed.
  - It does not touch the glow or `html { min-height: 100% }`, because the glow is on the canvas and the layer is fixed to the window.
  - The front container's `z-index: 1` puts it above the cards. Today's positioned descendants, the bubbles and their avatars, have `z-index: auto`.
- **Alternative rejected:** `body::before`/`::after`. That gives only two layers, and the blizzard needs five.

**D2. Which layers each theme shows is a token.**
- `:root` sets `--snow-light: block; --snow-blizzard: none`; `.theme-storm` flips both.
- `page.css` uses `display: var(--snow-light)` on the two light layers, and `display: var(--snow-blizzard)` on the four blizzard layers and the front container.
- Theme blocks stay tokens-only, so the theme check is unchanged. The light layers and the haze/far/mid/near layers are in the same back gust group; only the visible ones are displayed.
- **Alternative rejected:** `.theme-storm .snow-light { display: none }` in `page.css`. It works, but then theme knowledge is spread over two files.

**D3. The flake pictures are SVG tiles used as plain background images; one flake color, `#ecf3f9`.**
- **Seven tiles.** `static/snow/light-far.svg` (600×600) and `light-near.svg` (460×460), and `haze.svg`, `far.svg`, `mid.svg`, `near.svg` and `wind.svg` (600×400). The two light tiles differ in size on purpose, so the pattern doesn't visibly repeat.
- **Each tile has one color.** It has one `<radialGradient>` with `stop-color="#ecf3f9"` (stop-opacity 1 → 0) and its dots or ellipses, `fill="url(#g)"` with a `fill-opacity` per shape.
  - Shapes that cross an edge are also drawn shifted by one tile, so the tile repeats with no seam.
  - Streaks are horizontal ellipses; the layer's rotation tilts them (D4).
- **How a layer uses its tile:** `background-image: url(/static/snow/<name>.svg)`, `background-size: var(--snow-tile-w) var(--snow-tile-h)` and `background-repeat: repeat`. No CSS masks: five big moving masked layers are extra work for the browser on every frame, and phones matter.
  - **The color is written twice, and a test ties them:** in the SVG files and as `--color-snow: #ecf3f9` in `tokens.css` `:root` (the front-wind contrast check, D6, reads the token). A small check in `test_snow.py` runs the existing `colors_in_html` on every `static/snow/*.svg` and requires every color found to equal `--color-snow`'s value. A bad sample with another color fails. The name and id check in `test_prompts.py` already reads `.svg`.
- **No generator in the repo.** The seven tiles are made once, in Half B, by a throwaway script in `~/verdikt-scratch/snow/`, from the counts and size ranges in D5. Only the SVG files are committed. There is no regenerate-and-compare test: the tiles are art, reviewed by eye, and the color check is what must hold.
- **Compared with radial gradients in percentages (rejected):**
  1. About 160 `radial-gradient(…)` lines in `page.css` can't be read or reviewed. Every flake's place and size would be a percentage of the tile, written out by hand or pasted from a script.
  2. A radial gradient can't make a soft ellipse tilted along the wind unless the whole layer rotates, which the tiles need too. Wrapping at the edges would mean duplicate gradients.
- **Rejected: CSS masks with the color in a token.** It keeps the color in one place, but costs a mask on five large moving layers every frame.

**D4. Movement: one rotated mover per layer, translated by exactly one tile.**
- **Light snow.** The mover is `width: 100%`, `height: calc(100lvh + var(--snow-tile-h))` and `top: calc(-1 * var(--snow-tile-h))`. Its keyframes go `translate3d(0, 0, 0)` → `translate3d(0, var(--snow-tile-h), 0)`, linear and infinite: straight down, one tile per loop, with no visible jump.
- **Blizzard.** Each mover is centered (`left: 50%; top: 50%`). Its keyframes go `translate(-50%, -50%) rotate(var(--snow-angle)) translateX(calc(var(--snow-tile-w) / 2))` → the same with `translateX(calc(var(--snow-tile-w) / -2))`. Each layer sets `--snow-angle` from its own angle token, so one set of keyframes serves every layer.
  - The movement is exactly one tile along the layer's own x axis, so the loop is seamless.
  - Each layer has its own angle; small differences between the layers make the storm wilder. Haze, near and the front wind are about 13° below horizontal, mid 16°, far 20°. Tokens: `--snow-angle-haze: -13deg`, `--snow-angle-far: -20deg`, `--snow-angle-mid: -16deg`, `--snow-angle-near: -13deg`, `--snow-angle-wind: -13deg`. Rotating by −θ turns the layer's −x direction to "left and down", which is the wind: right to left, θ below horizontal.
- **Each mover is sized for its own angle: the window's projection, the travel and the sway.** For a window W×H and angle θ, the mover must be at least W·cos θ + H·sin θ + tile + 2·sway along the wind and W·sin θ + H·cos θ + 2·sway across. Using W and H for cos (≤ 1) and rounding sin up:
  - **13° (haze, near, wind; sin ≈ 0.225):** `--snow-span-x-13: calc(100vw + 23lvh + var(--snow-tile-w) + 2 * var(--snow-sway))`, `--snow-span-y-13: calc(100lvh + 23vw + 2 * var(--snow-sway))`.
  - **16° (mid; sin ≈ 0.276):** the same with 28.
  - **20° (far; sin ≈ 0.342):** the same with 35.
  - At 1920×1080 and 20°: 1920 + 378 + 600 + 100 = 2998 ≥ 1804 + 369 + 700. At 390×844 (a tall phone) and 20°: 390 + 295 + 700 = 1385 ≥ 366 + 289 + 700.
  - A layer reads its spans from its own `--snow-span-x`/`--snow-span-y`, set per layer in `page.css` from the angle's tokens.
  - `lvh` is the largest viewport height (mobile URL bar hidden), so no strip shows when the bar slides away.
  - These sizes are tokens; `vw`, `lvh` and `px` are allowed only there.
- **Gusts.** `.snow-gust` animates `opacity: var(--snow-gust-low)` ↔ `1` and `translateX(0)` ↔ `translateX(var(--snow-sway))`, in a `var(--snow-gust-time)` ease-in-out infinite alternate loop (4.5 s). The front container's group uses the same keyframes, so the front and the back gust together.
  - On light-snow pages the gust is turned off: `--snow-gust: none` is used as `animation-name`.
- **Fade-in.** `.snow-on .snow { display: block; animation: snow-in var(--snow-fade) ease-out both }`, with `--snow-fade: 0.5s`. Without the class, `.snow { display: none }`. A keyframe animation starts each time the element goes from `none` to displayed, which works in every current browser. `@starting-style` was rejected: Safari 17.5+ only.
- Only `transform` and `opacity` are animated. There is no `filter`, no animated `background-position`, no mask and no canvas.
- Each mover gets `will-change: transform`, the gust groups `will-change: transform, opacity`.

**D5. Starting numbers, all tokens, tuned in the owner's Safari check.**

| layer | per tile | size (half length × half thickness, or radius) | opacity | time per tile |
|---|---|---|---|---|
| light-far (600×600) | about 22 dots | r 1.1–1.8 px | 0.5 | 37 s |
| light-near (460×460) | about 6 dots | r 1.8–2.9 px | 0.75 | 18 s |
| haze (600×400) | 6 clouds | 200–290 × 50–95 px | 0.16 | 1.7 s |
| far | 85 streaks | 6–13 × 1–1.5 px | 0.6 | 0.95 s |
| mid | 55 streaks | 14–30 × 1.2–2.1 px | 0.8 | 0.55 s |
| near | 18 streaks | 28–55 × 1.9–3.2 px | 0.75 | 0.36 s |
| wind (front) | 12 streaks | 35–75 × 1.3–2.2 px | 0.26 | 0.4 s |

- The gust goes from opacity 0.5 to 1, with a 50 px sway, over 4.5 s.
- All numbers, the light snow's included, are from the approved mockup. (A first guess of 40 + 14 dots per 400 px tile was about four times too dense.)
- The light snow is the same on home and Characters; winter could override the opacities later.
- `--color-snow: #ecf3f9` in `:root`, the one flake color (D3). It is not overridden by a theme: the SVG files hold the same value.

**D6. The front wind's contrast (calculated, white at the layer's peak).**
- **What was calculated.** Each storm text pair was mixed with the snow color at opacity *a* over both its text and its background (`test_page_style.PAIRS` in `tokens(…, "storm")`). This is the worst case: a streak's center at full gust, and per-streak `fill-opacity` 1.
- **Results:**
  - At *a* = 0.26 with pure white, the worst pair actually on the storm page is `color-avatar-ink` on `color-prosecution` at **3.83:1**. With the chosen `#ecf3f9` it is 3.87:1.
    - `color-muted` on `color-tile-chosen` is 3.41 (3.46 with `#ecf3f9`), but the mode tiles never appear on a hearing's page.
  - The highest opacity that passes 3:1 is **0.35** (0.36 with `#ecf3f9`). 0.26 passes with room to spare.
  - Behind the cards, at the far and mid layers' 0.6–0.8, text with no protection would drop to about 1.2–2.3:1. That is why D8 adds the strip and the halo.
- **The test.** `test_page_style.py` gets a check that mixes `--color-snow` at `--snow-wind-opacity` × the gust's peak (1) over every storm `TEXT` pair, and requires ≥ 3.0. A bad sample (opacity 0.5) must fail.
  - The tile pairs are left out by name, because the tiles only appear on home. The check documents that.

**D7. The snow button: an absolutely placed `<button>` before `<main>`; the state words are swapped by CSS.**

```
<button type="button" class="snow-toggle" aria-pressed="true" data-snow-toggle hidden>
  <span class="snow-toggle-name">Snow</span>
  <span class="snow-toggle-state" aria-hidden="true">
    <span class="snow-toggle-on">on</span><span class="snow-toggle-off">off</span>
  </span>
</button>
```

- **Words and state.** The words are `labels.snow`, `labels.snow_on` and `labels.snow_off`.
  - The accessible name is the text outside `aria-hidden`, so it is "Snow"; `aria-pressed` gives the state. No `aria-label` is needed.
  - CSS shows `on` when `[aria-pressed="true"]` and `off` otherwise. Both sit in one grid cell (the start button's pattern), so the width never changes. The script writes no words, only the attribute.
- **Hook.** It uses `data-snow-toggle`, not `data-field`, because the hearing and start scripts look up `data-field` page-wide.
- **Class.** It is `snow-toggle`, never exactly `button`, so the "one solid button" checks hold. It looks like `.button-quiet` (pill, ink on a transparent background, line border), with `min-height: var(--snow-button-h)` (2.5 rem = 40 px).
- **Place.** The button is `position: absolute` with no positioned ancestor, so it is placed against the document's top and scrolls away. `right: var(--space-4)`.
  - **Above 600 px:** `top: var(--space-1)`. It spans 4–44 px, inside the 48 px top padding of every page, so it covers nothing at 768 and 1280.
  - **At 600 px and below, pages with a back link** (`body:has(.page > .past-back:first-child)`): `top: var(--space-5)`, level with the back link. `.past-back` gets `min-height: var(--snow-button-h)` and `display: flex; align-items: center`. The row is then as tall as the button, and the notice or heading under it starts below the button.
    - This moves the content under the back link down about 14 px, once, as part of the layout; nothing jumps later.
    - At 320 px the content is 288 px wide. "← Back to the case" (about 145 px) and the button (about 95 px) fit side by side.
  - **At 600 px and below, pages without a back link** (home, message pages): `.page:not(:has(> .past-back:first-child))` gets `padding-top: var(--space-7)`, 24 px more (the owner's "about 20 px"), and the button sits at `top: var(--space-1)`, in that band.
- **Keyboard order.** It is before `<main>` in the DOM, so it is the first Tab stop, which matches where it shows. There is no landmark wrapper: a lone `<header>` would add a "banner" landmark holding only this button. Revisit with the top menu bar.
- **Alternatives rejected:**
  - A fixed corner button: it covers bubbles on a phone while scrolling.
  - A footer: easy to miss.

**D8. Readability on a hearing's page.**
- **The status strip** is `background: var(--color-panel)`, `box-shadow: 0 0 0 var(--space-2) var(--color-panel)` and `border-radius: var(--radius-sm)` on `.status-line`.
  - The spread shadow paints the strip 8 px around the line without changing its box, so the three reserved `min-height`s and the 0 px result are untouched.
  - It is drawn on every page that has a status line, which is only a hearing's page.
  - **Rejected:** padding. With `box-sizing: border-box`, padding would eat into the reserved height, so all three `min-height` calcs and the B148 test would need changing.
- **The same strip for every small muted line on the background.** Small muted text loses most against a streak, so it gets the status line's treatment, not a halo. One grouped rule, the same box-shadow method:
  1. The status line (`.status-line`).
  2. The case number (`.case-number`).
  3. The note about the judges (`.case-header .note`).
  4. The judges' wait note (`.part-note`).
  5. The totals line (`.totals`).
  6. The download link line (`.export`).
  - Spread 8 px, inside the page's 16 px side padding, so no strip is cut off and none makes the page scroll sideways at 320 px (a box-shadow is not scrollable overflow).
  - The strip's color is a token, `--strip-color`: `transparent` in `:root` and `var(--color-panel)` in `.theme-storm`. (Found while building: the home page shows the same case header, so a fixed panel color would have put strips on home too.)
  - The five short lines are `width: fit-content`, so a strip is as wide as its text, not a bar across the page. This changes no line break and no height (measured: 0 px).
  - **The totals and the download line share one strip** (owner's review of Half A: two strips of different widths overlapped into steps). The download line sits right under the totals (no margin between them), and it is always the narrower (a short link under the totals' numbers).
    - While the download block shows, `.totals:has(+ .after-end:not([hidden]))::after` draws one strip over both: `inset: 0 0 calc(-1 * var(--one-line)) 0`, the same background, spread and radius, `z-index: -1`. The download line's own strip falls inside it, so the two read as one rectangle.
    - The totals line is `position: relative` only then, and its own strip is turned off then: a positioned element is drawn after the lines below it, so its own spread would cover the top of the download link (seen in Chrome, then fixed).
    - Before the end both lines are hidden, so nothing shows. After a stop there are no totals, and the download line keeps its own strip.
    - `test_hearing_page.py` checks the rule (bad samples: no shared strip, the strip over the text) and that the download block comes right after the totals in the template.
- **The halo, only for the larger text and the back link,** is `text-shadow: var(--text-halo)`. `:root` sets `--text-halo: none`; `.theme-storm` sets it to `0 0 var(--halo-blur) var(--color-bg), 0 0 var(--halo-blur-wide) var(--color-bg)` (two shadows, 2 px and 6 px blur).
  - The value is declared inside the storm block, so `var(--color-bg)` resolves to storm's background.
  - It goes on:
    1. The back link (`.past-back`).
    2. The case title (`.case-header h1`).
    3. The section headings "Arguments" and "Rulings" (`.hearing-part > h2`).
- **Not on the background, so no halo:**
  - The notices, banners and noscript notice (own background).
  - The filter chips (panel).
  - The cards, count band and after-end entry card.
  - The chips in the status line (panel).
- The selectors apply on every page, but the token is `none` outside storm, so home and Characters don't change.

**D9. Button motion.**
- **Tokens:** `--motion-fast: 150ms`, `--lift: -1px`, `--press-scale: 0.98`, `--color-panel-hover`, `--color-brass-hover`, `--color-line-hover`, and storm and winter overrides for the three colors.
- **Hover brightens through color tokens, not `filter: brightness`.**
  - Quiet buttons, chips and the snow button: background `--color-panel-hover` and border `--color-brass`.
  - Unchosen tiles: background `--color-panel-hover` and border `--color-line-hover`, a brighter neutral line. Not the brass: on a tile, the brass border means "chosen" (owner's review of Half A). The chosen tile keeps its brass border. `test_snow.py` checks it (bad samples: a brass hover border, a hover border on every tile).
  - The solid button: background `--color-brass-hover`.
  - New contrast pairs, checked in every theme: `color-ink` on `color-panel-hover`, `color-muted` on `color-panel-hover`, and `color-avatar-ink` on `color-brass-hover`.
  - `filter` was rejected because it re-rasterizes the text, would change the dark label's contrast without a check, and the snow rules forbid filters anyway.
- **Transitions:** `.button, .filter-button, .mode, .snow-toggle { transition: transform var(--motion-fast) ease-out, background-color var(--motion-fast), border-color var(--motion-fast), color var(--motion-fast) }`.
- **Hover:** inside `@media (hover: hover)`, `:hover` gives `transform: translateY(var(--lift))` plus the hover colors, using `:not(:disabled):not(.is-busy)` on buttons.
  - The chosen tile keeps its warm tint and brass border: only `.mode:not(:has(input:checked)):hover` changes the background and the border. Every tile lifts.
- **Press:** `:active:not(:disabled):not(.is-busy)` gives `transform: scale(var(--press-scale))`.
- **The busy start button** (`.start-button:disabled` / `.is-busy`) gets `transform: none` explicitly, so a press that turns into "Starting…" springs back.
- **Why this is safe:**
  - A transform never changes layout.
  - The focus ring (`outline`) moves with its element.
  - The tile's clipped radio stays inside the tile, which is already `position: relative`.
  - `.show-more` and `.back-link` are not in the list.
- **Reduced motion** (inside the one rule): `.button, .filter-button, .mode, .snow-toggle { transform: none !important }`. The rule does not use `*`, because the bubble tail uses the separate `translate`/`rotate` properties, which `transform: none` would not touch anyway, and a blanket rule is harder to reason about. Also `.snow, .snow-toggle { display: none !important }`.
  - `reduced_motion_problems` gains two required parts: the hide and the still buttons. Bad samples drop each one.

**D10. Scripts.**
- **`static/js/snow/preference.js`** (pure, no browser names):
  - `STORAGE_KEY = "verdikt-snow"`;
  - `readSnow(storage)` returns `false` only when the stored value is `"off"`; it returns `true` for null storage, a missing value or anything that throws;
  - `saveSnow(storage, on)` stores `"on"` or `"off"`, and a throw is swallowed.
- **`static/js/snow/toggle.js`** (DOM):
  - `browserStorage(win)` returns `win.localStorage`, or `null` if even reaching it throws (blocked storage);
  - `applySnow(doc, on)` toggles `snow-on` on `doc.documentElement` and sets the button's `aria-pressed`;
  - `setupSnowToggle(doc, win)` applies the stored choice, removes `hidden`, flips on click and saves, and re-applies on `pageshow` (back-forward cache).
  - Without the button (a future page), it only applies the class.
- **`static/js/site/main.js`:** `setupSnowToggle(document, window)`.
- **`start/main.js`** calls it inside its existing `typeof document` guard; **`hearing/main.js`** calls it at its top.
- **Script tags.**
  - `base.html` gets `{% block scripts %}` with the site script as its default, after `</main>`.
  - `index.html` and `hearing.html` override the block with their own module tag, moved out of `content`; the JSON data block stays in `content`.
  - So each page loads exactly one script file, and the tests at `test_start_form.py:214` (`[None, start]`, in that order) and `test_hearing_page.py:220` stay unchanged.
- **Checks.** `test_page_style.py` adds `SNOW_JS` and `SITE_JS` to the "checks read the modules" test. `browserNames` moves from `tests/js/hearing/pure.test.js` into a shared helper, `tests/js/browser_names.js`, used by both files. Importing a test file would run its tests a second time.

**D11. Tests, by file.**
- **`tests/test_snow.py`** (new):
  - The markup on all five page kinds: two containers outside `<main>`, both `aria-hidden`, no text; one button before `<main>`, `type="button"`, `aria-pressed`, `hidden`, name "Snow"; no checkbox.
  - The CSS: `.snow` is `display: none` without the class; `pointer-events: none` on both containers; the back container is fixed with `z-index: -1`; keyframes animate only `transform` and `opacity`; no `filter` or `background-position` animation in snow rules; the hover lift only inside `@media (hover: hover)`; `:disabled` and `.is-busy` excluded; no keyframe on buttons.
  - The theme tokens turn the layers on and off.
  - The tiles: every color in them is `--color-snow`'s value (bad sample: another color).
  - Each check gets a bad sample, in the file's style.
- **`test_page_style.py`:** the module lists, the hover pairs, the front-wind contrast (D6), the motion rule's new parts, and the three halo selectors with `--text-halo` (`none` in `:root`, set in storm).
- **`test_characters_page.py:159`:** only the site script, and no inline handler.
- **`test_hearing_page.py`:** the strip is a spread shadow in the panel color on the status line and each small muted line, with no `padding` and the min-heights unchanged.
- **`test_static_files.py`:** add `/static/js/site/main.js`, `/static/js/snow/toggle.js` and `/static/snow/far.svg` (SVG content type).
- **Node, `tests/js/snow/`:**
  - `preference.test.js`: purity, empty/on/off/garbage, a throwing `getItem` and `setItem`, null storage;
  - `toggle.test.js`: a fake document and window, with the class, `aria-pressed`, `hidden` removed, a click flips and saves, a throwing `localStorage` getter, and `pageshow` re-applies.

## What the build changed (Half B)

Found while building; each is small, and none changes a requirement.

- **The tiles' file names are tokens.** "snow" is a CSS color name (`#fffafa`), so the color check refuses the bare word in a `page.css` value, such as `url("snow/far.svg")`. The seven URLs are `--snow-tile-url-*` in `tokens.css` `:root`, next to the tile sizes (both sheets are in `static/`, so the relative URL is the same from either). The check is unchanged.
- **The keyframes are `flake-in`, `flake-fall`, `flake-blow` and `flake-gust`**, for the same reason; storm's `--snow-gust` is `flake-gust`.
- **The light layers' height** reads `--snow-tall: 100lvh`, a token, since `lvh` may only appear in `tokens.css`.
- **The snow button is on the panel color**, not transparent: over the blizzard a transparent pill let the streaks run through its words. Ink on panel is a checked pair. Otherwise it looks like a quiet pill.
- **The snow word and the speaker-name check.** `test_prompts.py` refuses every part of a speaker's name, whole word and case-sensitive, in our source and in the page files, and "Snow" is a surname. Comments say "snow" in lower case or "the snow word". The button's label line, `snow: str = "Snow"` in `labels.py`, is the one line the source check skips, by exact text, with a test that "Jon Snow" or another "Snow" line in `labels.py` still fails. The rendered pages are not name-checked (they show the names on purpose).
- **The tiles' gradient** has a middle stop (opacity 0.8 at 45%), still in the one color, so a small dot keeps a solid core.
- **The motion checks** count the snow button: `MOVING` in `test_snow.py` and `KEPT_STILL` in `test_page_style.py` gain `.snow-toggle`; `HIDDEN_WHEN_STILL` is new.
- **The front-wind check** includes the hover pairs from Half A: the lowest storm pair under the wind is `color-muted` on `color-panel-hover`, 3.75:1; `color-avatar-ink` on `color-prosecution` is 3.87:1, as calculated in D6.
- **The D5 numbers are unchanged.** In headless Chrome at 1280 px the light snow is faint but visible (small dots, b1 and b3); the blizzard is strong. Both are for the owner's Safari check, by tokens only.

## Risks / Trade-offs

- **[Large animated layers use GPU memory, especially at device-pixel-ratio 2–3 on phones.]** The blizzard has four back movers plus the front one. Each is roughly (W + 0.35H + 700) × (H + 0.35W + 100) CSS px. Browsers tile large layers and rasterize only near the window, so the real cost is lower (a guess, not measured). → Plain background images, not masks (D3), and `display: none` for unused layers. In Safari, the owner checks for smoothness and heat. If needed, merge far and mid into one tile (fewer layers), or shrink the light layers' tiles. No design change.
- **[The blizzard is not smooth on a phone.]** → Hide the far layer at 600 px and below: one line, `.snow-far { display: none }` inside the existing phone media query.
- **[The front wind and the halo don't make every pixel readable.]** The text over a far or mid streak with no halo would drop to about 1.2–2.3:1. → The strips for the status line and the small muted lines, the halo for the larger text, D6's ≥ 3:1 check for the front layer, and the owner's Safari check.
- **[The snow fades in again on every page load]** (every link is a full page load). → A 0.5 s fade from nothing is calmer than a pop. It is accepted by the owner's decision 5.
- **[iOS Safari applies `:active` only when the page has a touch listener.]** → A press on iPhone may show no scale. It is cosmetic, and no listener is added for it.
- **[The 14 px taller back-link row on phones]** moves content once on three pages. → It is static layout, with no jump while reading. The phone screenshots are updated.
- **[A theme with `--snow-gust: none`]** relies on `animation-name: none` from a token. → Tested by reading the tokens.

## Migration Plan

CSS, templates and static files only, with no data and no routes. The new files are served with `no-cache` (B125), so returning visitors get them at once. Rollback is reverting the PR. A stored "off" in localStorage is harmless after a rollback.

## Open Questions

- The light snow's exact numbers (D5) and `--color-snow` per theme: to be tuned from the owner's Safari check, by changing tokens only.
- **The spec scenario name "No script".** The validator does not let a MODIFIED block drop a scenario, so the scenario keeps its name and its text now says "only the site script". Renaming it would mean a REMOVED + ADDED pair; not worth it.
