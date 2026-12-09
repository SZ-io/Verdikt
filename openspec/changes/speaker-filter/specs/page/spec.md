# Spec Delta

## ADDED Requirements

### Requirement: A speaker filter with four group buttons
A hearing's page SHALL have a speaker filter between the banners and the Arguments section: one `role="group"` with an accessible name, holding four `type="button"` buttons with `aria-pressed`: Everyone, one per advocate seat in the case's order, then Judges. Exactly one SHALL be pressed, Everyone on load. Every word SHALL come from the page words and the seats from the case data. The choice SHALL NOT be kept across a reload.

#### Scenario: Four buttons in order, Everyone pressed
- **WHEN** a hearing's page is requested
- **THEN** it has one `role="group"` filter with four `type="button"` buttons whose texts are, in order, the Everyone word, the word for each seat in the case's order and the Judges word, and only Everyone has `aria-pressed="true"`

#### Scenario: Exactly one button pressed
- **WHEN** any filter is chosen, from any other
- **THEN** exactly that button has `aria-pressed="true"` and the other three have `aria-pressed="false"`

#### Scenario: Every seat has its word
- **WHEN** the page words are compared with the case's seats
- **THEN** every seat has a filter word, and the filter's words name no character

#### Scenario: Not kept on reload
- **WHEN** a filter other than Everyone is chosen and the page is reloaded
- **THEN** Everyone is pressed again and every part shows, and the page's URL never changed

#### Scenario: An unknown choice means Everyone
- **WHEN** the filter is asked to show a choice it does not know
- **THEN** it shows what Everyone shows, with Everyone pressed

### Requirement: Each filter shows one group of cards
Everyone SHALL show every part. A seat's filter SHALL show that seat's column only, and hide the other seat's column and the Rulings section. Judges SHALL show the Rulings section only, and hide the Arguments section. The status line, the banners, the count of rulings and the hearing's totals SHALL never be hidden by the filter. The filter SHALL behave the same while a hearing runs, after it has ended, on a replay, and after the connection is lost.

#### Scenario: Defense
- **WHEN** Defense is chosen
- **THEN** the Defense column's cards show, and the Prosecution column and the Rulings section are hidden

#### Scenario: Prosecution
- **WHEN** Prosecution is chosen
- **THEN** the Prosecution column's cards show, and the Defense column and the Rulings section are hidden

#### Scenario: Judges
- **WHEN** Judges is chosen
- **THEN** the three judges' cards show, and the Arguments section is hidden

#### Scenario: Everyone
- **WHEN** Everyone is chosen after any other filter
- **THEN** all seven cards and both sections show

#### Scenario: Never hidden
- **WHEN** each of the four filters is chosen on a finished hearing, a failed hearing and a hearing whose connection was lost
- **THEN** the status line, the shown banner, the count of rulings (when given) and the totals (when given) show under every filter

### Requirement: Filtering keeps every card up to date
The filter SHALL change only which parts are shown. It SHALL NOT change the hearing's page state, which events are applied, or the announcements. Events for a hidden speaker SHALL be applied as for a shown one, so showing a card again shows its current state and text, with no gap and no repeat. Every finished argument, finished ruling and end of the hearing SHALL be announced whatever the filter, and choosing a filter SHALL add no announcement.

#### Scenario: Hidden cards keep updating
- **WHEN** a fixture is applied in part, Judges is chosen, the rest of the fixture is applied, and Everyone is chosen
- **THEN** every card's view equals its view when the whole fixture is applied with no filter

#### Scenario: The filter leaves the state alone
- **WHEN** a fixture is applied in full and each of the four filters is worked out from the page data
- **THEN** the page state is deeply equal before and after

#### Scenario: A hidden speaker's finish is announced
- **WHEN** Judges is chosen and an advocate's `argument_done` with `given: true` is applied
- **THEN** that advocate's finished argument is announced, as with no filter

#### Scenario: A click is not announced
- **WHEN** a filter is chosen
- **THEN** the list of announcements is unchanged

### Requirement: Each side keeps its place
On a wide screen, a seat's column SHALL stay in its own place when the other seat is hidden: Defense in the left column and Prosecution in the right, with the other column's space left empty. Choosing Defense, Prosecution or Everyone SHALL NOT move any card that stays shown. Under Judges, the Rulings section SHALL show right under the filter, with its three judges side by side as under Everyone. On a phone the page SHALL stay one column, and a hidden part SHALL take no space.

#### Scenario: Defense stays on the left
- **WHEN** in a real browser at 1280 px wide, Defense is chosen after Everyone
- **THEN** each Defense card's position and size are the same as under Everyone, and nothing shows in the right column

#### Scenario: Prosecution stays on the right
- **WHEN** in a real browser at 1280 px wide, Prosecution is chosen after Everyone
- **THEN** each Prosecution card's position and size are the same as under Everyone, and nothing shows in the left column

#### Scenario: Judges move up, side by side
- **WHEN** in a real browser at 1280 px wide, Judges is chosen
- **THEN** the Rulings section starts right under the filter, and its three judges' cards are in one row with the same widths as under Everyone

#### Scenario: One column on a phone
- **WHEN** in a real browser at 375 px wide, each of the four filters is chosen
- **THEN** the shown cards are in one column, no hidden part leaves an empty gap, and the page is no wider than the window

### Requirement: A text box shown again follows its text
When a hidden card is shown again, its text box SHALL be placed as if it had stayed shown: a box that was following its end when it was hidden SHALL scroll to the end of its current text, whether its speaker is still writing or stopped without finishing; a box the reader had scrolled up in SHALL keep its place; a box whose speaker finished while hidden SHALL show the start of its text.

#### Scenario: A live box follows after being shown
- **WHEN** a speaker is speaking with its box following the end, its card is hidden, more text arrives, and the card is shown again
- **THEN** the box shows the end of the current text and keeps following new text

#### Scenario: A following box whose speaker stopped while hidden goes to the end
- **WHEN** a speaker is speaking with its box following the end, its card is hidden, more text arrives, the connection is lost (or the hearing stops or fails) before the speaker finishes, and the card is shown again
- **THEN** the box shows the end of its current text

#### Scenario: A finished box shows its start
- **WHEN** a speaker finishes while its card is hidden, and the card is shown again
- **THEN** the box shows the start of the finished text

#### Scenario: A box scrolled up keeps its place
- **WHEN** the reader scrolled up in a live box, its card is hidden, and it is shown again
- **THEN** the box is not moved to the end

### Requirement: Without JavaScript the filter stays hidden
With JavaScript off, the filter's buttons SHALL be invisible, hidden by a class that keeps their space, and every part of the page SHALL show. The page's script SHALL remove that class when it loads, so showing the filter moves nothing.

#### Scenario: Hidden, keeping its space
- **WHEN** a hearing's page is requested
- **THEN** the filter group carries the hiding class, whose rule hides it with `visibility: hidden` and not `display: none`, and no section or column is hidden in the HTML

### Requirement: The filter fits a phone and works from the keyboard
At 375 px wide, the filter's buttons SHALL wrap onto more lines rather than scroll sideways, and each SHALL be at least 44 px tall. Each button SHALL be reachable with Tab and work with Enter and Space, with the page's visible focus ring. The pressed button SHALL differ from the others by more than color: it SHALL be filled, with text that meets the contrast rule on its fill.

#### Scenario: Phone width
- **WHEN** a hearing's page is viewed in a real browser at 375 px wide
- **THEN** all four buttons are fully visible without scrolling sideways, each is at least 44 px tall, and the page is no wider than the window

#### Scenario: Keyboard
- **WHEN** a reader tabs to a filter button and presses Enter or Space
- **THEN** that filter is chosen, the focus stays on the button, and the focus ring shows

#### Scenario: The pressed look
- **WHEN** the style checks read the pressed button's rule
- **THEN** it sets a fill color, and its text and fill are a declared pair that meets the contrast rule
