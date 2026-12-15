## MODIFIED Requirements

### Requirement: Rulings and the count
A judge's verdict SHALL show as soon as `ruling_done` gives it. On `hearing_finished`, each given ruling's streamed text SHALL be replaced by its parsed sections under the ruling headings. `hearing_finished` SHALL not change an advocate's card; an advocate's parts come only from its own `argument_done`. The count band SHALL show the plain count under the count label, never a merged, winning or majority verdict.

#### Scenario: The rulings replace the judges' text
- **WHEN** the finished fixture is applied
- **THEN** each judge's view holds the five ruling sections from the result, in the format's order with its headings and the reasons as a list, and no streamed text

#### Scenario: A verdict shows before the end
- **WHEN** `ruling_done` with a verdict is applied before `hearing_finished`
- **THEN** the judge's card shows Done with that verdict above its streamed text

#### Scenario: A ruling not given stays not given
- **WHEN** the not-given fixture is applied in full
- **THEN** that judge's card shows Not given and has no sections

#### Scenario: Advocates keep their text
- **WHEN** the finished fixture is applied
- **THEN** each advocate's text in the page state equals the text streamed by its accepted attempt (the view shows its labeled parts instead)

#### Scenario: The end does not touch the advocates
- **WHEN** the finished fixture is applied up to just before `hearing_finished`, and then `hearing_finished` is applied
- **THEN** every advocate's view is the same before and after it

#### Scenario: The count
- **WHEN** the `count` event is applied
- **THEN** the count band shows "Count of rulings (not the court's verdict)" and one number for each allowed verdict and for not given, from the event, with no other verdict text

## ADDED Requirements

### Requirement: A finished advocate's argument shows in labeled parts
When an advocate's `argument_done` carries an answer, that card SHALL at once show the answer in five labeled parts instead of its streamed text: Position, Argument (its three points as a numbered list), the strongest point against, Doubt and Closing, in the format's order. The page's own word "Strongest objection" SHALL label the strongest point against; the other labels SHALL be the format's headings. The answer's text SHALL be shown unchanged.

#### Scenario: One advocate finishes while the others still speak
- **WHEN** the finished fixture is applied up to and including the first advocate's `argument_done`
- **THEN** that advocate's view holds five parts in the format's order, with three items in the Argument part and its streamed text not shown (the state still holds it), while every other advocate still shows its streamed text and no parts

#### Scenario: The labels
- **WHEN** a finished advocate's parts are shown
- **THEN** the labels are "Position", "Argument", "Strongest objection", "Doubt" and "Closing", from the page data, and the page data's argument headings still equal the advocate format's labels

#### Scenario: The text is the answer's
- **WHEN** the finished fixture is applied
- **THEN** each part's text, and each argument point, equals the matching field of that advocate's `argument_done` answer

#### Scenario: Discarded attempts stay plain
- **WHEN** the repair fixture is applied in full
- **THEN** the repaired advocate shows its labeled parts, and its discarded attempt is still shown as plain text

#### Scenario: A reopened hearing looks the same as the live one
- **WHEN** the reopened fixture and the live fixture of the same hearing are each applied in full
- **THEN** every advocate's view is the same in both, with the labeled parts

### Requirement: Without an answer an advocate's card stays as today
An advocate's card SHALL show labeled parts only after an `argument_done` that carries an answer. An `argument_done` without one (a hearing saved before this change) SHALL leave the streamed text, as before. An advocate that fails or is stopped before its `argument_done` SHALL have no parts. Parts once shown SHALL stay when the hearing later fails or is stopped.

#### Scenario: An older saved hearing
- **WHEN** the finished fixture is applied with the answer removed from every `argument_done`
- **THEN** each advocate's view holds its streamed text, no parts, and "Show all", the same as before this change

#### Scenario: A failed advocate
- **WHEN** the advocate-failed fixture is applied in full
- **THEN** the failed advocate and the advocate stopped before finishing have no parts, and each advocate that finished shows its labeled parts

#### Scenario: A hearing stopped after the arguments
- **WHEN** the stopped fixture is applied in full
- **THEN** every advocate shows its labeled parts and the state Done

#### Scenario: A hearing that fails during the judges
- **WHEN** the auth-failed fixture is applied in full
- **THEN** every advocate shows its labeled parts

### Requirement: The labeled box is closed until "Show all"
A finished advocate's labeled parts SHALL show in a closed box of the text box's height, with no scrolling inside it and a fade at its bottom, so no line is cut through its letters. "Show all" SHALL open the box to its full height without the fade and "Show less" SHALL close it, for whichever content the card shows, labeled parts or plain text. A card that keeps its plain text SHALL keep today's scrolling box.

#### Scenario: Show all and Show less on labeled parts
- **WHEN** in a real browser a finished advocate's "Show all" is pressed, and then "Show less"
- **THEN** the box first shows every part in full with no fade and the button reads "Show less" with `aria-expanded` true, and then the box is back to its closed height with the fade and the button reads "Show all" with `aria-expanded` false

#### Scenario: The closed box does not scroll
- **WHEN** in a real browser a finished advocate's closed box is scrolled with the wheel or the keyboard
- **THEN** its content does not move

#### Scenario: Plain text keeps its scrolling box
- **WHEN** a hearing saved before this change is reopened in a real browser
- **THEN** each advocate's plain text scrolls inside its box, and "Show all" opens it as before

### Requirement: Nothing moves at the switch, and the text boxes hold whole lines
Showing an advocate's labeled parts SHALL not change that card's size or move any other card. Each text box SHALL be a whole number of text lines tall plus one of its two paddings, so a box following its newest line shows no line cut through its letters at the top. The switch SHALL be instant, with no animation.

#### Scenario: No card moves at the switch
- **WHEN** in a real browser at 1280 px and at 375 px wide a demo hearing runs, and every card's position and size are measured just before and just after each advocate's switch to labeled parts
- **THEN** no card's position or size has changed

#### Scenario: The top line is whole while text streams
- **WHEN** in a real browser an advocate's and a judge's text fill and overflow their boxes while they stream
- **THEN** the top line in each box is not cut through its letters
