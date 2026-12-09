# Design

## Context

See proposal.md for why, and specs/page for the rules. What exists today:

- **`templates/hearing.html`** draws, in order:
  - the notices, the case header and the status line;
  - three hidden banners;
  - `<section class="hearing-part">` Arguments, holding `.sides`, a two-column grid with one `<div class="side">` per seat (`data.seats`, from `case.py`), each holding that seat's cards;
  - `<section class="hearing-part">` Rulings, holding `.judges`, a three-column grid;
  - the count, the totals and the one `aria-live` region.

  The side columns have no seat hook and no heading.
- **`page/data.py`** puts `seats` (seat values in the case's order), `speakers` and `words` (`asdict(LABELS)`) into the page data. That data is rendered into the template and also embedded as the `#page-data` JSON block.
- **The scripts** (`static/js/hearing/`):
  - Four pure modules: `state.js`, `handlers.js`, `reducer.js` and `view.js`. `pure.test.js` lists them and checks that they name no browser object.
  - `render.js` writes views into the page. `writeCard` sets each card's whole `className` (`render.js:155`), so any class put on a card is wiped. `writeText` follows the end of a box when the box was at its bottom (`render.js:77-90`). Because it reads `scrollHeight`, `scrollTop` and `clientHeight`, a box under `display: none` reads as all zeros: it counts as "at the bottom" and gets `scrollTop = 0`.
  - `main.js` wires stream → reducer → render.
- **`page.css`:**
  - `.js-reveal` is `visibility: hidden` (from #76).
  - `.sides` turns into one column at ≤760 px, and `.judges` at ≤900 px.
  - The brass button pair (`color-avatar-ink` on `color-brass`) is already declared in the contrast pairs.
  - No token exists for a 44 px tap height.
- **The fixture** `tests/data/events/page-data.json` holds the page data, so a new label or a new page data key means regenerating it with `tests/make_event_fixtures.py`.

## Goals / Non-Goals

**Goals:**
- Every choice the filter makes is in one pure module that Node tests. `render.js` only carries it out, and `main.js` only holds the current choice.
- The hearing state, the reducer, the handlers and the announcements do not change at all.
- No card that stays shown moves when the filter changes (wide screen, decision 8).

**Non-Goals:**
- A DOM test harness (jsdom). As at #68 and #76, the wiring is checked in a real browser.
- A roving tabindex or arrow-key navigation inside the group. These are four plain buttons, each a Tab stop.
- Animating parts in or out.
- Headings over the two side columns (the mockup had them; not part of #73).

## Decisions

### D1. The filter list comes from the server
`build_page_data` adds `"filters": ["everyone", *seats, "judges"]`, for example `["everyone", "defense", "prosecution", "judges"]`. The template loops over `data.filters` to draw the buttons, and `filter.js` reads the same list. So the button order, the seats and the script cannot disagree, and nothing in `static/` or `templates/` names a seat.

- Each button's text is `data.words["filter_" + key]`.
- `labels.py` gains `filter_label = "Show"` (the group's `aria-label`), `filter_everyone = "Everyone"`, `filter_defense = "Defense"`, `filter_prosecution = "Prosecution"` and `filter_judges = "Judges"`.
- A pytest checks that every `Seat` in `CASE.seats` has its `filter_<seat>` field.

Alternative: hard-code the four keys in the template and the JS. Rejected, because it names seats outside `case.py`.

### D2. `filter.js`, pure
`static/js/hearing/filter.js` exports:

| Name | What it does |
|---|---|
| `DEFAULT_FILTER = "everyone"` | The choice on load |
| `filterView(pageData, choice)` | Turns an unknown choice into `"everyone"`, then returns `{choice, buttons: [{key, pressed}], hideArguments, hideRulings, hideSeats: {<seat>: bool}}`. Everyone hides nothing. A seat's filter hides the other seats and the rulings. Judges hides the arguments. |
| `placeOnShow({following, finishedWhileHidden})` | Where to put a box when its part is shown again: `"start"` (finished while hidden), `"end"` (it was following, whether its speaker is still writing or stopped without finishing, B129), otherwise `"keep"` |

`filter.js` takes no state argument and returns new objects, so it cannot change the hearing state. It is added to `PURE` in `pure.test.js`, and to `HEARING_MODULES` in `test_page_style.py`.

Alternative: keep the choice in the hearing state. Rejected: that state is the deep-compared record of the events (replay equals live), and a UI choice does not belong there.

### D3. Classes on the columns and sections, never on a card
- The template adds `data-seat="{{ seat }}"` on each `.side` column and `data-part="arguments"` or `data-part="rulings"` on the two sections.
- `render.js` gains `renderFilter(page, view)`. It sets `aria-pressed` on each button and toggles `is-filtered-out` on the columns and sections. CSS gives `.is-filtered-out` `display: none`.
- Cards are never touched: `writeCard` rewrites card classes, and every card keeps being written whatever the filter.
- `display: none` also removes hidden parts from the tab order and the accessibility tree.

Alternative: the `hidden` attribute. It works too, but the issue asks for classes, with CSS deciding.

### D4. Each side keeps its place (decision 8)
On a wide screen the second side column is pinned to grid column 2 by a rule that lives only inside a wide-screen media query (`@media (min-width: 761px) { .sides > .side:nth-child(2) { grid-column: 2; } }`, the complement of the existing ≤760 px one-column query). When the first column is hidden, the second does not slide left. The first column is in column 1 by default. The selector is by position, so CSS names no seat.

The cards keep their widths, because the grid keeps two equal columns whether or not one is empty. On a phone the pin does not exist, so it can never create a second column there; a hidden column takes no space. A pytest reads `page.css` and checks that the pin is inside that media query and nowhere else, and it fails on a sample with the pin moved out.

Under Judges the Arguments section is `display: none`, so the Rulings section moves up under the filter: an intended move, in the spec. Under a seat filter the Rulings section is hidden below the shown column, so nothing shown above it moves.

Alternative: hide the other column with `visibility: hidden`. Rejected: it keeps its height, so on a phone it would leave a gap the size of two cards.

### D5. Following a box that is shown again
`render.js` keeps three values per card:
- **`following`**: was the box at its bottom when last seen? It is updated in `writeText` and on the box's `scroll` event, but only while the box has a layout (`clientHeight > 0`).
- **`savedScroll`**: taken when its part is hidden.
- **`finishedWhileHidden`**: set when the card turns Done while hidden.

While a box is hidden, `writeText` appends text but neither reads nor sets its scroll, which fixes the all-zeros read. When `renderFilter` shows a part again, it asks `placeOnShow` for each card in that part and acts on the answer:
- `"end"`: `scrollTop = scrollHeight`;
- `"start"`: `scrollTop = 0`;
- `"keep"`: restore `savedScroll`, because browsers need not keep the scroll position of a `display: none` box.

The decision itself is pure and tested in Node. The wiring is checked in a paced hearing in headless Chrome.

### D6. `main.js`
`main.js` holds `let choice = DEFAULT_FILTER`. It removes `js-reveal` from the group, and listens for one `click` on the group (delegated to `button[data-filter]`). On a click it sets `choice` and calls `renderFilter(page, filterView(data, choice))`. It also calls `renderFilter` once at load. Events never call it, since they cannot change what the filter hides.

Native buttons give Enter and Space, and focus stays on the clicked button. No announcement is added: `aria-pressed` tells a screen reader what changed.

### D7. The look
- `.filter` is a flex row with `flex-wrap: wrap` and a `--space-2` gap, `role="group"`, and `js-reveal` in the HTML.
- Each `.filter-button` has `min-height: var(--tap-min)`, a new token of `2.75rem` (44 px), and a pill radius.
- An unpressed button has ink text, a panel background and a line border (pairs already declared).
- `[aria-pressed="true"]` has `background: var(--color-brass)`, `color: var(--color-avatar-ink)` and a brass border: filled, not only colored, and the pair is already declared.
- The global `:focus-visible` ring applies.
- No transition is added, so the one reduced-motion rule is enough.
- The design note in `docs/design/hearing-page.md` records the two changes from the mockup: wrapping instead of a sideways scroll, and filled instead of outlined.

## Risks / Trade-offs

- [A hidden live box loses its follow position, and the reader sees the top of a long speech] → D5, with a Node test of `placeOnShow` and a browser check during a paced hearing.
- [A two-column grid with one empty column looks lopsided on a wide screen] → It is the owner's choice (decision 8), because it keeps every card still; the screenshots record it.
- [Judges moves the Rulings row up, an exception to "nothing moves"] → It is in the spec, and the reader asked for that view.
- [Adding words and `filters` changes `page-data.json`] → Regenerate it with the committed generator. `test_event_fixtures.py` fails if it is stale, and the diff must show only `words` and `filters`.
- [The `nth-child(2)` pin assumes two seats] → The case has two seats, and `test_case.py` pins them. A third seat would need a third column anyway.

## Migration Plan

None. This is a page-only change, deployed with the next merge, and rolled back by reverting the PR. The check after deploy is recorded in the step 10 verification file: normal Safari shows the new look without a Private window or emptying caches, which relies on B125's `no-cache`.
