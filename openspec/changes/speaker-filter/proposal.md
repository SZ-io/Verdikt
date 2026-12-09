# Proposal

## Why

The hearing page (PR #77) shows all seven cards at once. On a phone that is a long scroll, and a reader who wants to follow one side or only the judges has to hunt for them. The mockup (#66, PR #69) has a speaker filter above the cards, but it was left out of #68 to keep that PR reviewable. Issue #73 is step 10's last part (part 8 of 8): when it merges, step 10 is finished.

## What Changes

- **A speaker filter on the hearing page,** between the banners and the Arguments section: a group of four toggle buttons, Everyone, Defense, Prosecution and Judges, in a `role="group"` with an accessible name, each with `aria-pressed`. Everyone is pressed when the page loads. The choice is not kept on reload.
- **What each filter shows:**
  - Everyone: everything, as today.
  - Defense or Prosecution: that side's column only. The other side's column and the Rulings section are hidden. On a wide screen the shown column stays in its own place (Defense on the left, Prosecution on the right) and the other column's space stays empty, so no card moves.
  - Judges: the Rulings section only (three judges side by side, as now). The Arguments section is hidden, so the Rulings row moves up under the filter.
  - On a phone the page stays one column; a hidden side takes no space.
  - The status line, the banners, the count of rulings and the totals are never hidden.
- **Filtering never touches the hearing:** events are applied to every card whatever the filter. Hidden cards keep updating, and showing them again shows the current text with no gap or repeat. Every finish and failure is announced whatever the filter; a click announces nothing extra (`aria-pressed` says what changed).
- **A box shown again follows its text:** a live text box that was following its text before it was hidden scrolls to the end when it is shown again; a finished box stays at its start.
- **Without JavaScript** the filter is hidden with the existing `js-reveal` class, which keeps its space, so nothing jumps when the script shows it.
- **Phone and keyboard:** the buttons wrap onto lines (no sideways scroll), each at least 44 px tall, with the usual brass focus ring. The pressed button is filled brass with dark text. This differs from the mockup (sideways scroll, brass outline), and the design note says so.
- **Words:** the group's name and the four button texts come from `labels.py`, one per seat plus Everyone and Judges. The seats and their order come from `case.py` through the page data.
- **Docs:**
  - `docs/how-it-works.md`, `docs/roadmap.md` row 10 and the README row: step 10 done;
  - `docs/architecture.md` §7 and §8;
  - the mockup's design note;
  - the step 10 verification file, which also records PR #78's and PR #80's live checks, the B125 incident, and the check after this PR's own deploy.
- **Not in this change:** filtering one speaker at a time, keeping the choice in the URL, headings over the side columns, and any change to the events, the engine, the runner or the stream.

## Capabilities

### New Capabilities
None.

### Modified Capabilities
- `page`: adds the speaker filter's requirements:
  - the buttons, their words and the default;
  - what each filter shows and what it never hides;
  - cards kept up to date while hidden, and announcements whatever the filter;
  - each side keeping its place, and the phone layout;
  - a shown box following its text;
  - the JavaScript-off fallback;
  - the phone and keyboard rules.

## Impact

- **Code:**
  - New: `src/verdikt/static/js/hearing/filter.js` (pure).
  - Changed:
    - `labels.py` (the filter words);
    - `page/data.py` (the list of filters in the page data);
    - `templates/hearing.html` (the button group, `data-seat` on the side columns, hooks on the two sections);
    - `static/js/hearing/main.js` (the current choice and the clicks);
    - `static/js/hearing/render.js` (the filter classes, and following a box that is shown again);
    - `page.css` (the buttons, the hidden parts, columns kept in place).
  - The runner, the engine, the stream routes and the event handlers do not change.
- **Tests:**
  - New: `tests/js/hearing/filter.test.js`.
  - Changed:
    - `tests/js/hearing/pure.test.js` (the purity list);
    - `tests/test_hearing_page.py` and `tests/test_page_data.py`;
    - `tests/test_page_style.py` (the module list, the CSS checks);
    - the regenerated `tests/data/events/page-data.json` (new words and the filter list; the event files do not change).
- **CI:** no change.
- **APIs:** none. The hearing page's HTML and its page data gain the filter.
- **Dependencies:** none.
- No prompt text changes, so `PROMPT_VERSION` stays.
