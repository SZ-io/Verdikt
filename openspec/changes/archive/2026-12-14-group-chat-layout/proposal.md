# Proposal

## Why

The hearing page shows the four advocates as plain cards in two columns. It reads like a form rather than people arguing. It also has no way back to the case, unlike /hearings. This is the first item of the UI polish work: issue #90, under umbrella #91, milestone "UI polish". It makes the page read like a group chat. It changes no event, no state rule and no order.

## What Changes

- **A way back.** A quiet brass "← Back to the case" link is added at the top of the hearing page, in every state. Its markup moves from `hearings.html` into one partial, `partials/back_link.html`, which both pages include. The /hearings HTML stays byte-identical.
- **Bubble lanes.**
  - The two seat columns stay, and become bubble lanes.
  - Defense bubbles sit in the left lane with their tail on the left. Prosecution bubbles sit in the right lane with their tail on the right.
  - On a wide screen the right lane starts a little lower than the left, by a token length, so the sides read like replies.
- **Fixed order.** No card ever moves. The speaker filter, "Each side keeps its place", replay and the announcements behave exactly as today.
- **Phone (375 px).** One column as today: all Defense, then all Prosecution. Bubbles keep their left or right lean, and there is no sideways scroll.
- **"typing"** shows while a card is speaking or retrying and its text is still empty. Once text arrives, the existing caret takes over.
  - Its words come from a new `labels.py` entry.
  - The word is "typing", followed by three dots animated by CSS keyframes only. The existing reduced-motion rule switches the animation off, and then all three dots show, still.
  - Showing or hiding it moves nothing.
- **Speaker card polish.** Better spacing in the advocate bubble's head (name, role line), better spacing overall, and a more readable text box (line length, line height).
  - Shared card styles may change the judges' cards slightly, but the judges' layout does not change.
  - Every new length is a token. Every new background has a declared WCAG pair.
- **Unchanged:**
  - The Rulings section stays below the chat.
  - The count, the totals and the `data-field="export"` block stay outside the chat container.
  - The events, the handlers' rules, the filter's logic, the routes, the engine and the prompts do not change.
- **Out of scope:** the bigger look refresh (colors, Judge C's title wrap, a top menu), the snow effect, the Characters page, and the other umbrella items.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `page`: new requirements for:
  - the back link on the hearing page;
  - the bubble lanes (which side, the tails, the wide-screen offset, fixed order, the phone lean);
  - "typing" (when shown, when hidden, no layout jump, reduced motion).

  No existing requirement's text changes.

## Impact

- **Code:**
  - New: `templates/partials/back_link.html`.
  - Changed:
    - `templates/hearings.html`: includes the partial; same output.
    - `templates/hearing.html`: the back link; a chat container class around the lanes.
    - `templates/partials/speaker_card.html`: the typing span, and a shared cell for it and the text box.
    - `labels.py`: `typing`.
    - `static/js/hearing/view.js`: a `typing` flag in the card view.
    - `static/js/hearing/render.js`: shows or hides the span with `hidden`.
    - `static/tokens.css`: lane offset, tail size, bubble lean, dot size, any new bubble background.
    - `static/page.css`: lanes, tails, card polish, typing dots.
  - No change to the hearing's state shape, the handlers, the reducer, the filter or the stream.
  - No prompt text changes, so `PROMPT_VERSION` stays.
- **Tests:**
  - Additions to `test_hearing_page.py`, `test_page_style.py` (pairs), `test_page_data.py` and `tests/js/hearing/view.test.js`.
  - A Node test of the page's `render` for the span, if the existing test setup allows it.
  - Regenerated `tests/data/events/page-data.json`.
  - `test_past_hearings.py` stays unchanged and green.
- **Manual checks:** headless Chrome at 1280 and 375 px for no sideways scroll, no jump when "typing" turns into text, the lane offset, and the filter keeping places. The owner checks in Safari.
- **Docs:**
  - `docs/how-it-works.md` (the hearing page section) and `docs/architecture.md` §8.
  - `docs/design/hearing-page.md`, where it describes the layout.
  - `docs/roadmap.md` and `README.md` where a line goes stale.
  - A new verification file for the UI polish work, which also records PR #89's live check.
