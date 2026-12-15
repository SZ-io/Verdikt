# Design

## Context

See proposal.md for the why. The facts below come from reading the code:

- **The argument data.** The checked argument is `ARGUMENT_MODEL` (`answers/results.py:131`), a frozen, `extra="forbid"` model built from `ADVOCATE_FORMAT`. Its fields are `position`, `argument` (a tuple of exactly 3), `strongest_point_against`, `doubt` and `closing`, with the pack's hard rules (one-sentence position, 3 points, closing of 120 words or fewer).
- **The engine has it at the right moment.** When it sends `ArgumentDone` (`hearing/engine.py:262`), `speaker.result.answer` already holds that model.
- **Events read back the same way.** Events are `_Frozen` models (`frozen=True`, extra fields ignored). The store and the export read them back with `model_validate_json`.
- **Today the judges' parts arrive only at the end.** They are built in `handlers.js` (`hearing_finished`, lines 149-161) from `result.speakers[].result.answer` and `headings.ruling`. `render.js:writeSections` turns `card.sections` into `<dt>`/`<dd>` pairs, with an `<ol>` for a list. `headings.argument` is in the page data but nothing reads it.
- **The fixed text box.** An advocate's text box is `--box-height` (12.5rem = 200 px) tall, with 4 px of padding at top and bottom (`.chat` sets the side padding to 0). Its lines are 17 px × 1.6 = 27.2 px, so it holds 7.06 lines. While streaming, the box follows its end (`render.js:157`), so the top line is cut. The judges' box (15rem) holds 8.53 lines.
- **"Show all".** It shows when a card is Done and has text (`view.js:67`). It toggles `.is-open` on the text box only (`render.js:53-59`).
- **Hiding.** `[hidden] { display: none !important }` holds even for grid parts (`page.css:146`). `.text-area:has(> .text-box[hidden]) { display: none }` (B149) removes the wrapper once its box is hidden.
- **The checks.** The event-fields test allows a new optional parent with required children (`tests/test_event_fields.py:129-130`). The contrast test checks every pair in `PAIRS` in `:root` and in every theme.

## Goals / Non-Goals

**Goals:**
- One data path, from `argument_done`.
- Code shared with the judges' sections, not copied.
- No card moves at the switch.
- Every word in `labels.py` and every size in `tokens.css`.

**Non-Goals:**
- No change to the judges' cards, apart from their box height (D6).
- No overflow measuring, no live parsing, no animation.

## Decisions

### D1. The event field is the argument model itself

`ArgumentDone` gets `answer: ARGUMENT_MODEL | None = None` (imported from `verdikt.answers`). The engine sends `answer=speaker.result.answer if given else None`.

- **Why the model:** loading checks the answer by the same rules as on the day it was written. It is exactly the five keys, with 3 points; an unknown key is refused by `extra="forbid"`. An event without the field reads back as `None`.
- **Alternatives:**
  - A plain `dict[str, str | list[str]]`: refused, because nothing would check it on load.
  - A whole `ParseResult`: refused, because it also carries errors and warnings the page does not need.
- **The pinned paths.** `tests/data/event_fields.json` pins `argument_done`'s new paths: `answer`, `answer.position`, `answer.argument`, `answer.strongest_point_against`, `answer.doubt` and `answer.closing`. They are written exactly as the schema walk produces them; the children are required, which the test allows under an optional parent.
- **Storage.** `storage_version` stays 1. Rows saved before the change load unchanged. Rows saved after it would also load on the older code, since `_Frozen` ignores unknown fields, so a rollback is safe.
- **Bad data refused on load.** In `ArgumentDone.model_validate_json`, an answer with 2 points, with a section missing, or with an unknown key raises a `ValidationError`. A saved row with such an event is refused as a whole, like a broken `result` is today (`UnreadableHearing`).

### D2. One path: the page builds the parts from `argument_done` only

- **The handler.** In `handlers.js`, `argument_done` with `given` and an `answer` sets `card.sections` from `state.page.headings.argument`. It keeps `card.text` in the state; it does not clear it.
- **One builder for both.** The judges' code at `hearing_finished` and this handler share one pure helper in `handlers.js`, `sectionsFrom(headings, answer)`, which returns `{key, label, items}` for a list and `{key, label, text}` otherwise. Nothing reads the advocates' answers from `hearing_finished`.
- **Same page everywhere.** Live, reload, replay and reopened hearings all apply the same events, so they give the same page.
- **Why keep the text in the state:**
  - The existing rule and scenarios ("its text is the pieces joined in order", "Advocates keep their text") still hold.
  - `view.js`'s rules need no new case. `showText` is already `sections === null`, and `showMore` is already `done && text !== ""`, which is true for a labeled advocate. A judge's text is still cleared at `hearing_finished`, so judges get no "Show all" there, as today.
- **Fallback.**
  - With no `answer`, `sections` stays `null`, so the card is as today.
  - A failed or stopped advocate never gets a given `argument_done`.
  - Once a card is terminal, `hearing_failed`, `hearing_stopped` and `stopTheRest` do not touch it, so its parts stay.
  - Discarded attempts are a separate list, unchanged.

### D3. Where the page word replaces the heading

- `labels.py` gets `section_strongest_point_against: str = "Strongest objection"`.
- `view.js:cardView` maps each section's label to `words["section_" + key]` when that word exists, and otherwise keeps the heading's label.
- Only this one word exists. The judges' keys (`strongest_objection`, `doubt` and the others) have no word, so their labels do not change.
- `headings.argument` stays equal to `outputs.py`, so `test_headings_equal_the_output_formats` is unchanged. `outputs.py`, the prompts and `PROMPT_VERSION` are untouched.
- **Alternative:** override the label inside `build_page_data`'s headings. Refused, because the headings must stay equal to the format.

### D4. One sections list per card, placed where the text area is

- `speaker_card.html` includes `partials/ruling_sections.html` for every card, not only the judges. It stays in the same place, so the order of the card's parts is unchanged; only the partial's comment changes.
- **Why nothing moves.** In an advocate's card the `<dl>` and `.text-area` are siblings in the card's grid. At the switch, the text box gets `hidden`, so the text area leaves the flow (B149's rule), and the `<dl>` shows. One grid item is swapped for another of the same height (D6), so the gaps and the card's height stay the same.
- **Alternative:** build the parts inside the text box. Refused, because `writeText` appends text nodes to that box and the typing overlay shares its cell.
- `render.js:writeSections` is unchanged. It already builds `<dt>`/`<dd>` pairs and an `<ol>` with `textContent`, and gives only the `verdict` key the verdict class.

### D5. The look ("Side color and lines")

The shared base stays as it is: `.sections`, `.sections dt` (`--font-ui` from the body, `--text-xs` = 13 px, weight 600), `.sections dd` (`--font-serif`, 16 px from the body's `--text-base`, `--color-text`), `.sections ol` (`padding-left: var(--space-5)`, 24 px). Line height is 1.6 throughout, from the body's `--leading`.

The advocates' differences are all under `.chat .sections`. `.chat` holds only the advocates' lanes, so no speaker keys are needed:

| Rule | Value |
|---|---|
| `.chat .sections` | `height: var(--box-height)`, `padding: var(--space-1) 0` (4 px 0), `overflow: hidden`, `position: relative` |
| `.chat .sections dt` | `color: var(--accent)` (defense `#8db4d6`, prosecution `#d9798a`; storm does not change them) |
| `.chat .sections dt:not(:first-of-type)` | `border-top: 1px solid var(--color-line)` (storm `#26303b`), `padding-top: var(--space-3)` (12 px) |
| `.chat .sections` gap | `0`: no gap between a label and its own text, only the line height (owner's correction) |
| `.chat .sections dt:not(:first-of-type)` margin | `margin-top: var(--space-3)`: 12 px, then the 1 px line, then 12 px, then the next label |
| `.chat .sections::after` (the fade) | `content: ""`, `position: absolute`, `inset-inline: 0`, `inset-block-end: 0`, `height: var(--fade-height)` (44 px), `background: linear-gradient(transparent, var(--color-panel))` (storm panel `#121820`), `pointer-events: none` |
| `.chat .sections.is-open` | `height: auto`; its `::after` is `display: none` |

- **Judges.** Their labels stay `--color-muted`, with their 12 px gap, no lines and no fade, because their `<dl>` is outside `.chat`.
- **An opened list takes its own height only** (owner's correction). The hidden text box makes its `.text-area` `display: none` (B149's rule), and the typing word is hidden with it, so nothing adds space under the opened list or makes the box taller. A test checks the rule, and the `d-show-all` screenshots confirm it.
- **The switch** is a change of the `hidden` attribute only: no transition, no animation.
- **New token:** `--fade-height: 2.75rem`.
- **Contrast** (approved by the owner: storm only, and 4.43:1 and 3.52:1 under a wind streak are accepted; no existing contrast test is weakened). The labels' text color is `--accent`, which in a bubble is a side color. The contrast test learns that `accent` stands for `color-defense` and `color-prosecution`. A new list, `STORM_PAIRS`, checks both on `color-panel` in the storm theme only, at 4.5:1 or more: they are 8.18:1 and 5.99:1. The same pairs join the front-wind check (3:1 or more under the wind's peak: 4.43:1 and 3.52:1).
- **Why storm only:** the labels appear only on a hearing's page, which is storm. On the winter panel, prosecution would be 3.73:1, so a pair checked in every theme would fail for a place where these labels never appear.

### D6. Whole-line boxes

`tokens.css` sets these values in `:root`; no theme changes them:

| Token | Value |
|---|---|
| `--box-height` | `calc(7 * var(--text-md) * var(--leading) + var(--space-1))`, about 194.4 px (one padding, B163) |
| `--box-height-judge` | `calc(9 * var(--text-md) * var(--leading) + var(--space-1))`, about 248.8 px |

- **Advocates.** Their box gets 5.6 px shorter than on main (200 px). At the end of the text, the top edge then falls on a line's start, so the top line is not cut and nothing of the line above shows (B163).
- **Judges.** Their box gets 8.8 px taller than on main (240 px) from the start, so nothing moves during a hearing. B157's numbers shift a little; it stays deferred.
- The `.text-box { height: var(--box-height) }` rule and its test do not change.
- A browser check during the build confirms both boxes, since scroll rounding and font metrics differ between browsers.

### D7. "Show all" acts on the content that shows

- In `render.js:setupCard`, the click handler picks `card.sections` when it exists and is not `hidden`, and otherwise `card.text`. It toggles `.is-open` on that element, sets `aria-expanded` and swaps the words `show_all` and `show_less`.
- A labeled card switches at the same event that first shows "Show all", so its text box is never open before the switch.
- A plain-text card (an older hearing) keeps its scrolling box and today's toggle.
- The `.is-open` class lives on the box, never on the card element, because `writeCard` rewrites the card's class name.

### D8. Fixtures and docs

- **Fixtures.** `uv run python tests/make_event_fixtures.py` regenerates all event fixtures and `page-data.json`. Every `argument_done` with `given: true` gains its `answer`, and the page data gains the word. The generator's code does not change, and `test_event_fixtures.py` checks the files against a fresh run.
- **Docs:**
  - `docs/architecture.md`: §5's event contract (`argument_done` carries the answer) and §8's front end;
  - `docs/design/hearing-page.md`: the `argument_done` row of the event-to-page contract.

## Risks / Trade-offs

- [An `argument_done` answer is checked again on every load] → A later change that tightens a hard rule in `outputs.py` would make saved hearings unreadable. That is already true of `result`, so it is not a new kind of risk; the architecture doc says so next to the event contract.
- [The answer is stored twice: in `argument_done` and in `result`] → About 1.5 kB per advocate (my guess), roughly 6 kB on a 95 kB row. Accepted, for one data path the page can use when each advocate finishes.
- [The closed box hides text] → No scrolling, by decision. "Show all" is a real button, keyboard reachable, with `aria-expanded`. Screen readers read the whole list anyway, because `overflow` does not hide content from them.
- [The whole-line height depends on font metrics and scroll rounding] → Browser screenshots at 1280 and 375 px during the build, while streaming, for both boxes.
- [The contrast test gains a special case for `--accent`] → It is kept small and has its own bad-sample test, like the other checks.
- [Fixture diffs are large] → They are made only by the generator, and the review reads the generator's run, not the hand-diff.

## Migration Plan

- No data migration. Hearings saved before this change load unchanged and show plain text (the fallback).
- A rollback is a plain revert. Rows saved with the field still load on the old code, since unknown fields are ignored.

## Open Questions

None. The gap between a label and its text was settled by the owner: 0 px for the advocates.
