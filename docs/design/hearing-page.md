# Hearing page: design mockup

The page where a visitor picks a mode, starts a hearing and watches it happen: the four
advocates' arguments appear live, then the three judges' rulings, then the plain count of
rulings. This folder holds the design, made before any page code (issue
[#66](https://github.com/SZ-io/Verdikt/issues/66), part 1 of step 10). The page itself is built
in [#68](https://github.com/SZ-io/Verdikt/issues/68), on the live stream from
[#67](https://github.com/SZ-io/Verdikt/issues/67).

- [`hearing-page.html`](hearing-page.html): the mockup. One static file with sample data and
  no app code. Buttons at the top switch between its states.
- [`screenshots/`](screenshots/): the screenshots below.

**This is the current look, not a final design.** #68's "Built for change" rules keep a restyle
a matter of changing files, not a rewrite: every color, font and spacing value in one tokens
stylesheet, one template partial per page part, one renderer that maps each event type to a
handler, state shown by CSS classes, and names, labels and headings passed in from the server.

## Screenshots

These were taken with headless Chrome from the mockup's Finished and Retrying states.
Arguments, rulings, models, seed and usage are sample values.

| Finished, desktop (1280 px) | Finished, phone (375 px) |
|---|---|
| ![The finished hearing on a desktop: four arguments, three rulings side by side, the count of rulings](screenshots/desktop-finished.png) | ![The finished hearing on a phone, in one column](screenshots/phone-finished.png) |

Retrying, desktop: one advocate's first answer could not be read, so its text is dropped and a
repair is asked for.

![An advocate card in the retrying state, with the dropped attempt folded away](screenshots/desktop-retrying.png)

## What the page shows

- **The cast,** from `src/verdikt/case.py`: each advocate's name and role line, word for word
  (for example "Defense — speaks for himself · The reluctant protector"), and each judge's
  label with the subtitle "Judge profile based on Kant" (Mill, Arendt). No judge is presented
  as the thinker. Avatars are initials in a circle colored by side; a file in
  `static/avatars/<key>.svg`, `.png` or `.jpg` replaces them (since #93 the seven pictures are
  committed as `<key>.jpg`).
- **The mode** (multi-model or single-model), chosen before the hearing starts. Visitors choose
  only the mode, never a model.
- **Which model each speaker used,** including a switch to a spare (`model-f → model-h`).
- **Each call's usage** (tokens in and out, cost, latency), on each card under the model line,
  and the hearing's total under the count. An offline hearing shows none of this, and one line,
  "Ready-made text, no AI", in place of the model (#109).
- **The arguments** and **the rulings** as they stream in. When an advocate finishes, its
  streamed text is replaced by its argument in five labeled parts (#101): Position, Argument
  (three numbered points), Strongest objection (the page's word for the prompt's "Strongest
  point against you"), Doubt, Closing. When the hearing finishes, each
  judge's streamed text is replaced by the parsed sections, under the headings from
  `src/verdikt/outputs.py`: the verdict (`JUSTIFIED` or `NOT JUSTIFIED`), Main principle,
  Reasons, Strongest objection, Doubt. The three rulings sit side by side.
- **The count,** headed "Count of rulings (not the court's verdict)", for example
  "1 justified, 2 not justified, 0 not given". The rulings are never merged: no winner, no
  majority.
- **The page states:** waiting, arguments live, retrying, judges live, finished, ruling not
  given, hearing failed, hearing stopped, too busy, hearing not found.

### Real or offline (#109)

The mockup's "Demo mode" banner and chip became the hearing's own kind. An offline hearing has the
line "Offline hearing. The text is ready-made: no AI runs, and it is free." and the chip "Offline
hearing"; a real one has the chip "Real hearing" with its mode. The server passes the kind through
the template, from the runner that holds the hearing or from the saved row. The events do not say
it directly: only each call's `usage.simulated` does, and no usage exists before the first call
ends.

## The speaker filter as built (#73)

The mockup's filter (Everyone, Defense, Prosecution, Judges, above the arguments) is built
as drawn, with these changes:

- **Each side keeps its place.** In the mockup, choosing a side drew only that side's column,
  so Prosecution moved to the left. On the built page, on a wide screen, the Defense column
  stays on the left and the Prosecution column on the right, and the other column's space is
  left empty, so no card moves when the filter changes. Judges hides the arguments, so the
  rulings move up under the filter, three side by side as before. On a phone the page is one
  column and a hidden part takes no space.
- **Wrapping, not a sideways scroll.** On a phone the buttons wrap onto a second line instead
  of scrolling sideways, so none is hidden off screen, and each is at least 44 px tall.
- **Filled, not outlined.** The pressed button is filled brass with dark text, instead of a
  brass outline and brass text, so it differs by more than color.
- **The count stays.** As in the mockup, the count of rulings shows under every filter, and so
  do the status line, the banners and the totals.

Screenshots of the built filter are in the
[verification notes](../verification/step-10-hearing-page.md#speaker-filter-73-pr-81).

## The group-chat layout as built (#90)

The mockup draws the arguments as plain cards in two columns. Since #90 (OpenSpec change
`group-chat-layout`) the page reads like a group chat:

- **A way back.** A quiet brass "← Back to the case" link is the page's first line, in every
  state, the same partial (`partials/back_link.html`) as the past hearings page's top link.
- **Bubble lanes.** The two seat columns are the lanes (`.sides.chat`). Defense bubbles lean left,
  their round avatar outside the bubble on the left and the tail pointing at it, at the avatar's
  middle; Prosecution bubbles mirror it (avatar and tail on the right). On a wide
  screen the right lane starts lower (`--lane-offset`), so the sides read like replies; a phone
  stacks the lanes, Defense first, and keeps each bubble's lean and outside avatar, a little
  smaller. The judges' cards are not
  bubbles: no tail, no lean, three side by side as before.
- **Fixed order.** The bubbles stay in the case's order. No event, finish order, filter choice or
  replay moves one; with one side shown, its lane keeps its place and its offset.
- **"typing".** While a speaker has started but written nothing, "typing" and three CSS dots sit
  over the empty text box, in the same grid cell, so showing or hiding it moves nothing. The
  caret takes over with the first text (never both at once, B151). Under reduced motion the dots stand still, all three
  shown.
- **The bubble's inside.** The name and the side/role line read as one block, the model and
  usage lines sit together, and the text starts on the same edge as the head (about 67
  characters a line at 1280 px, 35 at 375 px), with the line height unchanged.

The browser checks and screenshots are in the
[verification notes](../verification/ui-polish.md).

## Speaker states

Each card is in one of seven states. Every state shows a text label, so color is never the only
sign.

| State | Label | Comes from |
|---|---|---|
| waiting | Waiting | Page load, before that speaker's first `attempt_started` (judges wait for all four arguments) |
| speaking | Speaking | `attempt_started`, then `text` |
| retrying | Retrying | `attempt_failed` with outcome `call_failed` or `unreadable`; then `repair_requested` (same model) or `substitution` (a spare) |
| done | Done | `argument_done` with `given: true`, or `ruling_done` with a verdict |
| failed | Failed | The speaker whose failure ended the hearing. An advocate: `argument_done` with `given: false` (the judges need all four arguments). Any speaker named in `hearing_failed`'s `failure.speaker_key` (its `result` status `not_given`): for a refused key or used-up credit (`auth`, `credit`) its last event is `attempt_failed`, with no `argument_done` or `ruling_done` |
| not given | Not given | A judge: `ruling_done` with `verdict: null`. The hearing goes on and the count shows it as "not given" |
| stopped | Stopped | Cancelled mid-turn: `attempt_failed` with outcome `cancelled`. Never started: only from the end (see below) |

A speaker cancelled mid-turn gets `attempt_failed` with outcome `cancelled` (shown as "Stopped"),
but no `argument_done` or `ruling_done`. A speaker that never started gets no event at all: its
"stopped" state comes only from the end, from `hearing_failed.result` (status `not_run`) or from
`hearing_stopped`.

When the hearing ends without finishing, no card may stay "Speaking" or "Retrying". On
`hearing_failed`, the speaker in `failure.speaker_key` shows "Failed" and speakers marked
`cancelled` or `not_run` show "Stopped". On `hearing_stopped`, every card not already done,
failed or not given shows "Stopped".

## Event-to-page contract

The stream's events are the hearing engine's 12 events (`src/verdikt/hearing/events.py`) plus
the runner's own `hearing_stopped` (`src/verdikt/runner.py`). Each SSE event's data is the event
as JSON, unchanged (#67). Text is tagged with its speaker and attempt, for advocates and judges
alike.

| Event or reply | What changes on the page |
|---|---|
| page load | The template draws the cast from `case.py` (keys, names, sides, role lines, judge labels, initials or avatar file), the labels and section headings, and whether the hearing is offline. Every card shows "Waiting". |
| `hearing_started` | The kind chip (with the `mode` for a real hearing), the seed chip (`seed`, `prompt_version`), and each card's model line (`models`: each speaker's starting model). |
| `attempt_started` | That card shows "Speaking", and "typing" over its empty text box until its first `text` (#90). Its model line keeps the model from `hearing_started` or the last `substitution`: the engine runs every attempt on that model, so the event's `model` is the same. A repair (`purpose: "repair"`) keeps the repair note. |
| `text` | Added to that speaker's text for that `attempt`. Text tagged with an older attempt is ignored. |
| `attempt_finished` | The card's usage line adds `usage`: tokens in and out, cost, latency. An offline hearing shows no usage (#109). |
| `attempt_failed` | Outcome `call_failed` or `unreadable`: that attempt's text is dropped (kept folded and struck through), the card shows "Retrying", and the failed call's `usage`, if any, is added to the usage line. Outcome `cancelled`: the text is dropped and the card shows "Stopped". |
| `repair_requested` | Note on the card: the answer could not be read; asking the same model again (a repair). |
| `substitution` | Note on the card: switched to a spare model; the model line shows `old_model → new_model`. |
| `argument_done` | `given: true`: "Done", one short screen-reader announcement, the stepper count goes up. With an `answer` (#101), the streamed text is replaced at once by the five labeled parts, from `answer` under the headings of `outputs.py`, the strongest point against labeled with the page word "Strongest objection"; the parts stay when the hearing later fails or is stopped. Without one (a hearing saved before #101) the plain text stays. `given: false`: "Failed" (the hearing fails), with no parts. |
| `ruling_done` | `verdict` set: the verdict at the top of the judge's card and "Done"; the streamed text stays until the hearing finishes. `verdict: null`: "Not given" (the hearing goes on). It carries only the verdict. |
| `count` | The count band fills in from `count`: the plain count under `count.label`, "Count of rulings (not the court's verdict)". Never a merged verdict. |
| `hearing_finished` | Each judge's streamed text is replaced by the parsed sections from `result` (each speaker's `result`, headings from `outputs.py`). The advocates' cards do not change: their parts came with their own `argument_done`. The hearing's totals come from `result`. The stepper shows "Finished". |
| `hearing_failed` | A banner from `failure` (`reason`: `advocate_without_argument`, `auth` or `credit`; `speaker_key`). The speaker in `failure.speaker_key` (its `result` status `not_given`) shows "Failed": after `auth` or `credit` its last event was `attempt_failed`, so it would otherwise stay "Retrying". Speakers that `result` marks `cancelled` or `not_run` show "Stopped". No card is left "Speaking" or "Retrying". No count. |
| `hearing_stopped` | The runner's own last event, for a hearing the engine did not end (`reason`: `crashed` or `shutdown`). A banner shows `message`; every card not yet done, failed or not given shows "Stopped". No count. |
| any other type | Ignored. An event whose index the page has already applied is skipped, so a reconnect or replay never repeats text. |
| start reply | The hearing's id and its page URL only; the browser goes to that page. |
| 503 with `Retry-After` | The start page shows "Too busy", with the wait from `Retry-After` and a try-again button. |
| 404 | The "Hearing not found" page. The page looks in memory first, then in the database when saving is on, so a saved hearing reopens after a restart (#84). The text follows the storage state: with saving on, "Check that the link is complete and correct"; with saving off, hearings are kept in memory only (B135). A saved hearing that can't be read gets "Hearing can't be shown" (500), and a database that can't be read "Saved hearings unavailable" (503). |
| Download | Once the hearing has ended, "Download this hearing (JSON)" shows under the totals and downloads `/hearings/<id>/export.json` (#84). |
| start refused (403) | A real hearing can't start: the home page's real box turns gray and says why (budget used up, not open, can't check), with no amount. The offline box below it stays usable. Not a mockup state (#109). |

The engine and the runner do not change for this page.

## Open the mockup locally

It is one self-contained file (fonts load from Google Fonts when online). From the project
folder:

```sh
open docs/design/hearing-page.html        # macOS
xdg-open docs/design/hearing-page.html    # Linux
```

Or open the file in any browser. Use the buttons at the top to switch states and modes, or
"Play a live hearing" to watch the text stream in. Adding `#done`, `#retry`, `#failed` and so on
to the address opens that state directly (the screenshots used `#done` and `#retry`).
