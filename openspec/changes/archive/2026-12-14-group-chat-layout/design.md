# Design

## Context

See proposal.md (Why). What exists today:

- The server draws the hearing page (`hearing.html`). The cards sit in two `.side[data-seat]` columns inside `.sides`, in the case's order, and the judges sit in `.judges` below. JS never creates or moves a card. `render.js` finds each card once and rewrites only its text, its classes and its `hidden` flags. `writeCard` replaces the card's whole `className` (`render.js:213`).
- The speaker filter toggles `is-filtered-out` on the seat columns and the two sections, never on a card. The right column is pinned to grid column 2 inside `@media (min-width: 761px)` (B128). Tests guard both rules.
- The text box has a fixed height (`--box-height`), so streaming text never moves the page. The parts that appear later keep their space (`.keep-space`). The caret is a blinking `::after` on `.text-box.is-live`. One global reduced-motion rule turns off every animation.
- /hearings writes its top link inline (`hearings.html:15`). `test_past_hearings.py:402-404` checks its exact string and its position.
- The page rules: no `style=`, no `.style`, and no innerHTML-style APIs. Colors and lengths come only from `tokens.css`. Every text color has a declared WCAG pair in `tests/test_page_style.py` `PAIRS`. Words come only from `labels.py`, and names only from `case.py`.

## Goals / Non-Goals

**Goals:**
- A chat look made from CSS and one server-drawn element per card. The hearing state and the event handling stay as they are, except for one derived view flag.
- No card ever moves, and nothing jumps.

**Non-Goals:**
- Finish order, an interleaved stream, judge bubbles: the owner chose fixed order and the Rulings section below.
- New colors or a theme change. Bubble backgrounds reuse the existing panel color unless design D5 needs a new one.
- Any change to the filter's logic, the reducer, the handlers or the stream.

## Decisions

**D1. One back-link partial, byte-identical on /hearings.**
- `partials/back_link.html` holds exactly the current line: `<p class="past-back"><a class="back-link" href="/"><span aria-hidden="true">{{ labels.back_arrow }}</span> {{ labels.home }}</a></p>`.
- `hearings.html` includes it in place of line 15. The hearing page includes it as the first line of its `content` block, before the demo notice and the case header. A visitor always finds the way back in the same place.
- The class name `past-back` stays, even though the hearing page now uses it too. Renaming it would change the /hearings HTML, which must stay byte-identical. A short comment in the partial says why.
- Jinja whitespace: the include must not add or drop a newline. No snapshot is committed. During the build, the /hearings HTML of three states (a list page, "No hearings on this page", the no-database page) is saved before and after the change into `~/verdikt-scratch/group-chat-layout/` and compared. The result (identical or not) goes in the verification file. The existing `test_past_hearings.py:402-404` stays unchanged and keeps checking the link's exact string and place.
- Alternative rejected: a new class for the hearing page. It would put two copies of the same markup in the code.

**D2. The lanes are the existing seat columns, restyled.**
- `.sides` gets a chat class (for example `class="sides chat"`). The `.side[data-seat]` columns become lanes by CSS only.
- The filter, the pin and `is-filtered-out` are untouched, so "Each side keeps its place" holds as it is.
- The count, the totals and the export block stay where they are, outside `.sides`. A template test asserts this.

**D3. The tails and the lean use the existing side classes.**
- A card already carries `side-<seat>`, and the template writes it.
- The tail is a `::before` on `.chat .card`: a small rotated square, or border triangle, in the card's own panel color, with a hairline border on its two outer edges.
- `.side-prosecution` in the chat flips the tail to the right edge and the lean to the right. The default (the first seat, Defense) is the left. Seat names already appear in the CSS (`.side-prosecution`), so nothing new is named.
- The lean is a `margin-inline-end` (left lane) or `margin-inline-start` (right lane) of `--bubble-lean`. It applies at every width, so the phone keeps the lean (owner decision 3).
- As built: the bubble also keeps `--tail-size` free on its tail's side (`margin-inline: var(--tail-size) var(--bubble-lean)`, mirrored on `.side-prosecution`), so the tail, which reaches out about 0.7 of `--tail-size`, stays inside its lane and can never widen the page.
- The tail's offset from the bubble's top aligns with the avatar's center. Its size is `--tail-size`.
- The judges' cards are outside `.chat`, so they get no tail and no lean.
- **Revised after the owner saw the screenshots (avatar outside, a clearer tail).** The bubbles still read as two columns of cards, so:
  - The avatar sits outside the bubble, on the lane side (Defense left, Prosecution right), its top level with the bubble's top edge. The name, role line, state label, model and usage lines and the text stay inside.
  - It is placed by CSS only: `.chat .avatar` is `position: absolute` with `inset-inline-start: calc(-1 * var(--bubble-gutter))` (mirrored on `.chat .side-prosecution .avatar`), relative to the card. The template is unchanged, so `card-<key>`, `writeCard`'s `className`, the filter's `[data-seat]`/`[data-part]` containers and the hook-order tests are all untouched; the avatar's `--accent` background still comes from the card. A picture (`static/avatars/<key>.png` or `.svg`) still fills the circle (`.avatar img`, `object-fit: cover`), with the initials as the fallback.
  - The bubble's tail-side margin becomes `--bubble-gutter` = `--bubble-avatar` + `--space-2` + `--tail-size` (`margin-inline: var(--bubble-gutter) var(--bubble-lean)`, mirrored), so the avatar and the tail stay inside the lane and never widen the page.
  - The tail is the same turned square (fill plus the bubble's hairline on its two outer edges), larger (`--tail-size` 0.875rem, was 0.75rem), its middle level with the avatar's middle, pointing at it.
  - On a phone the avatar is `--avatar-size-phone` (2.25rem): the phone query sets only `--bubble-avatar`, never a margin, so the lean and tail side hold at every width. The head's phone rules that made room for the avatar (the pill's left margin, the name's flex basis) are reset inside `.chat`.
  - The narrower phone bubble made the demo usage line wrap when a speaker finished (B150), so on a phone a bubble's usage line keeps two lines (`min-height: calc(2 * var(--one-line))`).
  - Alternative rejected: moving the avatar out of `.card` in the template. It would change the card's markup and its hook-order tests for no gain, since CSS can place it.

**D4. The right lane's offset sits in the wide-screen query.**
- `padding-block-start: var(--lane-offset)` goes on the same pinned selector, `.sides > .side:nth-child(2)` inside `@media (min-width: 761px)`. On a phone the lanes stack, so there is no offset there.
- When only Prosecution is shown, its lane keeps the offset, so its cards keep their positions (spec: "The filter keeps places").
- The existing pin test reads declarations by name, so an extra declaration in that rule keeps it green. The new lane test checks the offset inside that query only.

**D5. Card polish: tokens only.**
- The new tokens are `--lane-offset`, `--bubble-lean`, `--tail-size`, `--typing-dot` and, if needed, `--measure-bubble`, a maximum line length for the text box. As built: no `--measure-bubble` (the column already gives about 67 characters a line at 1280 px), and one more token, `--leading-snug` (1.35), for a role line that wraps.
- The head gets a little more gap and a two-line name block (name, role line in muted text). The text box gets more inner padding.
- The text box keeps `--leading` (1.6) and `--text-md`. Its width is capped by the column, roughly 60–70 characters a line at 1280 px.
- If a bubble gets its own background (for example a slightly lifted panel color, `--color-bubble`), its text pairs are added to `PAIRS`: ink, muted, text, ok, warn, fail and brass on it, and the focus ring at 3:1. Otherwise there is no new pair.
- The judges' cards share `.card`, `.card-head` and `.text-box`, so they may change slightly, but `.judges` keeps its grid.

**D6. "typing": one span, one derived flag, CSS for the dots.**
- `speaker_card.html` gets `<span class="typing" data-field="typing" aria-hidden="true" hidden>{{ words.typing }}</span>`, on every card. The judges' cards get it too, because the partial is shared and decision 4 says "a card".
- The span is `aria-hidden` because the state pill already says "Speaking". It is outside the live region, so it is never announced.
- `view.js` `cardView` adds `typing: (state is speaking or retrying) && card.text === "" && !state.connectionLost`. This is the same condition as `caret`, plus the empty text. As fixed after the review (B151): `caret` is `live && card.text !== ""`, so the caret and the word never show together (the caret was drawn through the word's first letter). It is derived, so the state's shape does not change and replay equals live.
- `render.js` `writeCard` does `show(card.typing, view.typing)`. That is a `hidden` flag only, with no `.style` and no DOM move.
- No jump: the span and the text box share one grid cell, in a wrapper `.text-area` with `display: grid` and both children at `grid-area: 1 / 1`. The span sits at the box's top-left over the empty box.
  - The span cannot go inside `.text-box`, because `writeText` may reset the box's `textContent`, which would remove it.
  - It cannot be a `.keep-space` line either: that would add an empty line to every card.
  - The box's height is fixed, so the card's height never depends on the span.
- The wrapper gets no `data-field`, so `field(element, "text")` still finds the box.
- The dots are three `::after` steps or a `@keyframes` on `content`-free inline dots of `--typing-dot`. The animation is plain `@keyframes`. The one reduced-motion rule (`animation: none !important`) already covers it, so no second motion rule is added (`test_one_reduced_motion_rule_turns_all_motion_off`).
- The words are `labels.py` `typing: str = "typing"`, with no ellipsis: the animated dots follow the word (owner's decision after Half A). The page-data fixture is regenerated.
- Under reduced motion the animation is off and the dots' own rule applies: all three dots show, still and fully visible, never blank. Only the keyframe steps make dots transparent. A CSS test reads the dots' own rule (owner's decision after Half A).

**D7. The verification file.**
- Work under the UI polish umbrella gets one verification file, `docs/verification/ui-polish.md`. This PR writes its first section.
- That file also records PR #89's live check, from the text the owner gives at build time.
- The step-9 file (`step-9-saving.md`) gets one line pointing there, because #89 belongs to step 9.

## Risks / Trade-offs

- [The include changes /hearings' whitespace] → Save the /hearings HTML of three states (list, "No hearings on this page", no database) before and after, outside the repo, and compare them byte for byte; the result is recorded in the verification file. The existing tests also check the exact string and its position.
- [The tail or the avatar overflows the lane at 375 px and causes sideways scroll] → Both sit inside the bubble's tail-side margin (`--bubble-gutter`). The lean is wider than the tail (a test checks that `--bubble-lean` ≥ `--tail-size` in the tokens). Check by hand with the iframe and `sips` method at 375 px: `scrollWidth` equals the window's width.
- [Fixed order looks like turn-taking] → This is the owner's accepted trade-off. The status line still says "n of 4 arguments", and all four bubbles show "typing" at once, which shows they argue at the same time.
- [The judges change slightly through shared styles] → A screenshot before and after at 1280 and 375 px, kept in the verification file.
- [The right lane's offset leaves an empty band at the top right] → This is intended (it reads as a reply). The offset is a token, so it is easy to tune.
- [The typing span on the judges' cards] → They pass through Speaking too, so it is consistent. If the owner prefers advocates only, a CSS rule (`.judges .typing`) can hide it with no spec change beyond the scenario wording.
