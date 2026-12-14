# Spec Delta

## ADDED Requirements

### Requirement: The hearing page links back to the case at the top
The hearing page SHALL show a quiet brass "← Back to the case" link to `/` as its first part, above the case's title, in every state: running, ended in each way, reopened from storage, after a lost connection, and with JavaScript off. The arrow SHALL be hidden from screen readers. It SHALL be the same markup as the past hearings page's top link, whose HTML SHALL NOT change.

#### Scenario: Every state of the hearing page
- **WHEN** the page of a running hearing, of a finished, a failed, a stopped and a crashed hearing, and of a saved hearing after a restart is requested
- **THEN** each HTML has the link to `/` before the case title, its arrow in an `aria-hidden` element, and with JavaScript off it still shows

#### Scenario: The past hearings page is unchanged
- **WHEN** a page of the list and each of its message states is requested
- **THEN** the top link's HTML and its place are exactly as before this change

#### Scenario: The resting and the focused link
- **WHEN** the styles are read
- **THEN** the hearing page's link uses the same rules as the list page's link: brass, no underline at rest, underlined on hover and on keyboard focus, with the usual focus ring

#### Scenario: The link carries no script hook
- **WHEN** the hearing page's HTML is read
- **THEN** the link and its paragraph carry no `data-field`, `data-banner`, `data-filter`, `data-seat` or `data-part` attribute

### Requirement: Advocates are shown as bubbles in their seat's lane
Each seat's column SHALL be a bubble lane. On a wide screen the first seat's lane SHALL be on the left, its bubbles' avatar and tail on the left, and the second seat's on the right, mirrored; the right lane SHALL start lower by a fixed token length. Each advocate's avatar SHALL sit outside its bubble, the tail pointing at it. The judges' cards SHALL keep their layout in the Rulings section below.

#### Scenario: Which side, which tail
- **WHEN** in a real browser at 1280 px wide a hearing's page is open
- **THEN** each Defense card is in the left lane with its tail on its left edge and its avatar outside it on the left, and each Prosecution card is in the right lane with its tail on its right edge and its avatar outside it on the right, each avatar within its lane

#### Scenario: The right lane starts lower
- **WHEN** in a real browser at 1280 px wide the first card of each lane is measured
- **THEN** the right lane's first card starts lower than the left lane's first card by the lane offset token

#### Scenario: The lane rules are in the styles
- **WHEN** the styles are read
- **THEN** each seat's tail side, avatar side, the lane offset (inside the wide-screen query only) and the bubble lean use token lengths only

#### Scenario: Judges keep their layout
- **WHEN** in a real browser at 1280 px wide a finished hearing's page is open
- **THEN** the three judges' cards are side by side in one row in the Rulings section, below both lanes, with no tail and with their avatar inside the card

#### Scenario: Outside the chat
- **WHEN** a hearing's page is requested
- **THEN** the count, the totals and the `data-field="export"` block are outside the lanes' container

### Requirement: Bubbles never move
Every card SHALL keep the place the server drew it in, in the case's order, for the whole hearing: no event, no finish order, no filter choice and no replay SHALL move a card to another place in the page.

#### Scenario: Finishing in another order
- **WHEN** in a real browser at 1280 px wide a demo hearing runs to its end
- **THEN** each advocate card's position at the end equals its position at the start

#### Scenario: Replay
- **WHEN** an ended hearing's page is opened and its events replay
- **THEN** every card stays in the order the server drew, the same as live

#### Scenario: The filter keeps places
- **WHEN** in a real browser at 1280 px wide Defense, then Prosecution, then Everyone is chosen
- **THEN** each card that stays shown keeps its position and size, the right lane's offset included

### Requirement: Bubbles lean to their side on a phone
On a narrow screen the lanes SHALL stack in one column, the first seat's bubbles before the second seat's, as before. Each bubble SHALL keep its lean and tail toward its own side, and the page SHALL never be wider than the window.

#### Scenario: 375 px wide
- **WHEN** in a real browser at 375 px wide a hearing's page is open, under each of the four filters
- **THEN** the cards are in one column, Defense bubbles lean left with their avatar outside on the left and Prosecution bubbles lean right with their avatar outside on the right, and the page's scroll width equals the window's width

### Requirement: "typing" shows while a speaker has started but written nothing yet
A card SHALL show "typing", worded in the page words, only while its speaker is speaking or retrying and its current text is empty and the connection is not lost. It SHALL be hidden while waiting, once the current attempt's text is not empty (the caret then shows), and in every finished state. It SHALL never be announced.

#### Scenario: Shown after the start
- **WHEN** a speaker's `attempt_started` is applied and no `text` has come yet
- **THEN** the card's view says typing and has no caret, and the card shows "typing" with no caret over it

#### Scenario: Hidden once text comes
- **WHEN** a `text` event for that attempt is applied
- **THEN** the card's view no longer says typing, and the caret shows

#### Scenario: Shown again on a retry
- **WHEN** an attempt fails with text, so its text is dropped, and the speaker is retrying
- **THEN** the card shows "typing" again until the new attempt's text comes

#### Scenario: Hidden in every other state
- **WHEN** a card is waiting, done, failed, not given or stopped, or the connection is lost
- **THEN** the card's view does not say typing

#### Scenario: The words and the markup
- **WHEN** a hearing's page is requested
- **THEN** every card has one hidden "typing" element whose words are the page words' `typing`, hidden from screen readers, and the live region's announcements are unchanged by it

#### Scenario: Replay
- **WHEN** a fixture is applied all at once and one event at a time
- **THEN** each card's typing flag is the same at the end, and false for every card once the hearing has ended

### Requirement: "typing" moves nothing and respects reduced motion
Showing or hiding "typing" SHALL NOT change any card's size or move anything on the page. The word SHALL be followed by three dots, animated by CSS only, and the page's one reduced-motion rule SHALL stop that animation. With the animation stopped, all three dots SHALL show, still and fully visible, never blank.

#### Scenario: No jump when text arrives
- **WHEN** in a real browser at 1280 and at 375 px wide a paced demo hearing runs, and a card goes from "typing" to its first text
- **THEN** that card's height and every card's position are the same before and after

#### Scenario: Reduced motion
- **WHEN** the styles are read
- **THEN** the dots' animation is a CSS keyframe animation, no script animates it, and the one `prefers-reduced-motion` rule still turns every animation off

#### Scenario: The dots without the animation
- **WHEN** the styles are read with the animation off
- **THEN** the dots' own rule (outside the keyframes) paints all three dots in the text color, none transparent
