# Proposal

## Why

The three page moods from the look refresh (#97) are still. This is the next UI polish item: issue #99, under umbrella #91, milestone "UI polish". It adds falling snow to every page (a light snowfall on the home theme pages and the Characters page, a blizzard on a hearing's page), a button to turn the snow off and on, and small, calm animations on the buttons, so the site feels alive without making the text harder to read.

## What Changes

- **Snow on every page, behind the cards.**
  - Home, the past hearings page, the message pages and the Characters page: a light snowfall. A few small soft dots fall straight down slowly, in two layers.
  - A hearing's page (live and reopened): a blizzard. Thin soft streaks blow from right to left and a little down, in four layers behind the cards. One faint layer of wind sits in front of the cards. The whole storm slowly grows weaker and stronger (gusts). No lightning, no flashes.
  - The snow is decorative: hidden from screen readers, never catches a click, and never makes the page scroll sideways.
  - It is drawn by CSS from a few small SVG tile files, used as plain background images (no masks). One flake color everywhere, `#ecf3f9`, which is also `--color-snow` in `tokens.css`. It moves with transform and opacity only.
- **A snow button on every page**, at the top right, outside `<main>`. It scrolls away with the page.
  - It is a `<button>` with `aria-pressed`. It shows "Snow on" or "Snow off", and its accessible name stays "Snow".
  - Snow is on for a new visitor. The choice is kept in the browser (localStorage). If storage fails, snow is on and the button still works for that page.
  - The CSS shows no snow until the script marks `<html>`; then the snow fades in. Without JavaScript there is no snow and no button.
  - On a phone the button sits beside the back link where there is one. On pages without one, the page starts a little lower on phones only. It covers no text at 320, 375, 768 or 1280 px.
- **Readable text on a hearing's page.** The status line and every small muted line that sits directly on the page background (the case number, the note about the judges, the judges' wait note, the totals and the download link) get a solid strip in the panel color. The larger text (the title and the two section headings) and the back link get a dark halo. Nothing moves when the status text changes.
- **Calm button motion (CSS only).** Buttons, link buttons, the start button, the filter chips, the mode tiles and the snow button:
  - On hover (only where a pointer can hover), they lift 1 px and get a little brighter.
  - On click they press in a little.
  - Their colors fade in over 150 ms.
  - Nothing moves on a disabled or busy button. Text links stay as they are.
- **Reduced motion.** With the system's "reduce motion" setting there is no snow, no snow button, no lift and no transition. This is done inside the one existing reduced-motion rule.
- **Scripts.** The pages with no script today (Characters, past hearings, message pages) load one small site script for the button. The home page and a hearing's page still load one script each, which now also sets up the button.
- **Out of scope:** a top menu bar, pausing the snow in hidden tabs, B157, and any other UI polish item.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `page`:
  - "The Characters page follows the page rules": no longer "no script"; it loads only the site script, with no inline code.
  - "Motion respects the reduced-motion setting": the one rule also hides the snow and the snow button and keeps buttons still.
  - New:
    - snow behind the content, light or blizzard by page;
    - the faint wind in front of the cards keeps text readable;
    - the snow button and its remembered choice;
    - no snow and no button without JavaScript;
    - text on a hearing's page stays readable over the snow;
    - calm button motion;
    - the snow scripts follow the page's script rules.

  "The start scripts follow the page's script rules" does not change; the snow scripts get their own requirement.

## Impact

- **Code:**
  - Changed:
    - `templates/base.html`: the snow layers' and the button's partials, outside `<main>`, and a default `scripts` block (the site script);
    - `templates/index.html` and `templates/hearing.html`: their module script moves into the `scripts` block;
    - `static/tokens.css`: snow, motion and hover tokens; the storm theme block overrides some;
    - `static/page.css`: the snow layers, keyframes, the button, the status strip, the halo, button motion and the reduced-motion rule;
    - `static/js/start/main.js` and `static/js/hearing/main.js`: set up the button;
    - `labels.py`: the button's words.
  - New:
    - `templates/partials/snow.html` (the layers) and `templates/partials/snow_toggle.html` (the button);
    - `static/snow/*.svg` (seven tile files, made once by a throwaway script outside the repo; only the SVGs are committed);
    - `static/js/snow/preference.js` (pure), `static/js/snow/toggle.js` (DOM) and `static/js/site/main.js`;
  - No change to the engine, events, storage, prompts or routes. `main.py` is unchanged.
- **Tests:**
  - `test_page_style.py`: the snow, motion, strip and halo checks; the new scripts are read by the JS checks; the snow SVGs use no color but `--color-snow`'s value; new contrast pairs (hover colors) and the front-wind contrast check; the motion check also requires the snow and the button to be hidden.
  - `test_characters_page.py`: "no script" becomes "only the site script".
  - `test_hearing_page.py`: the status strip, with the chip-row heights unchanged.
  - A new `test_snow.py`: the markup on every page, the tiles' one color, and no layer catches clicks.
  - `test_static_files.py`: the new files.
  - New Node tests in `tests/js/snow/`.
- **Docs:**
  - `docs/architecture.md` §8 and its "no script" lines;
  - `docs/how-it-works.md`;
  - CLAUDE.md Layout;
  - `docs/roadmap.md` and `README.md` line 122;
  - a new section in `docs/verification/ui-polish.md`, which also records the owner's live check of PR #98.
