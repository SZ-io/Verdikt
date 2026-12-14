# Spec Delta

## MODIFIED Requirements

### Requirement: Avatars, with initials as the fallback
Each card SHALL show the speaker's avatar file, `static/avatars/<key>.svg`, `.png` or `.jpg` (in that order), when one exists. Otherwise it SHALL show initials computed on the server: for an advocate, the first letters of the first and last words of the name; for a judge, the judge's letter from its label. Avatars and initials SHALL be decorative: hidden from screen readers, since the name is next to them. The repository SHALL hold one picture for each of the seven speakers.

#### Scenario: No avatar files
- **WHEN** the avatars folder has no file for a speaker
- **THEN** the card shows that speaker's initials, uppercase, computed from the case data (two letters for each advocate, one letter for each judge)

#### Scenario: An avatar file is used
- **WHEN** a temporary avatars folder holds `<key>.svg` for one speaker, `<key>.png` for another and `<key>.jpg` for a third
- **THEN** those three cards show their files, and the others show initials

#### Scenario: SVG before PNG
- **WHEN** both `<key>.svg` and `<key>.png` exist for one speaker
- **THEN** the card uses the SVG

#### Scenario: PNG before JPEG
- **WHEN** both `<key>.png` and `<key>.jpg` exist for one speaker, and no `<key>.svg`
- **THEN** the card uses the PNG

#### Scenario: Avatars are decorative
- **WHEN** a card shows an avatar or initials
- **THEN** the avatar element is `aria-hidden="true"`, an image has empty `alt`, and an avatar SVG committed to the repo holds no `<title>` element

#### Scenario: The committed pictures
- **WHEN** the committed avatars folder is read
- **THEN** it holds `<key>.jpg` for each of the seven speakers and no other picture, each a 512×512 JPEG with no text metadata (no EXIF, XMP, IPTC or comment segment)

#### Scenario: The hearing page shows the pictures
- **WHEN** a hearing's page is requested with the committed avatars folder
- **THEN** every speaker's card, the judges' cards included, shows its `/static/avatars/<key>.jpg` with empty `alt`, and no card shows initials

## ADDED Requirements

### Requirement: The hearing page and the Characters page share one speaker list
The hearing page's data, the home page's portrait row and the Characters page SHALL draw their speakers from one list built on the server from the case data: the same keys, names, sides, role lines, initials and avatars, in the case's order. The hearing page's data block SHALL keep its current fields.

#### Scenario: The same speakers on every page
- **WHEN** the hearing page's data, the home page and the Characters page are built
- **THEN** their speakers' keys, names, sides, role lines and avatars are equal, in the same order

#### Scenario: The hearing page's data keeps its shape
- **WHEN** a hearing's page data is parsed
- **THEN** each speaker has exactly the fields key, name, side, role line, initials and avatar, and no description

### Requirement: The home page has a Characters card at the top
The home page SHALL show, as its first part above the case header, an entry card titled "Characters" with the line "Meet the four advocates and the three judges before you start a hearing." and a "Meet the characters" link button to `/characters`, in the quiet outline style. The start button SHALL stay the only solid button. The Past hearings card SHALL stay below the start form, unchanged.

#### Scenario: The card is first
- **WHEN** the home page is requested
- **THEN** the Characters card, with its title, line and a link to `/characters` with the button text, comes before the case header, and the Past hearings card still comes after the start form

#### Scenario: One solid button
- **WHEN** the home page is requested
- **THEN** the start button is the only solid brass button, and both cards' links use the quiet style

#### Scenario: The Past hearings card is unchanged
- **WHEN** the home page is requested before and after this change
- **THEN** the Past hearings card's HTML is the same

### Requirement: The Characters card shows a row of portraits
The Characters card SHALL hold a row of seven small round portraits in the case's order: the first seat's two advocates, the second seat's two, a thin divider, then the three judges. Each SHALL show the speaker's picture, or the initials on the side color when there is none. The row SHALL be decorative, hidden from screen readers, and SHALL wrap on a phone.

#### Scenario: Order and divider
- **WHEN** the home page is requested
- **THEN** the card's row holds seven portraits in the case's order with exactly one divider, between the last advocate and the first judge

#### Scenario: Decorative
- **WHEN** the row is read
- **THEN** it is `aria-hidden="true"`, and every image in it has empty `alt`

#### Scenario: Initials as the fallback
- **WHEN** the home page is built with an empty avatars folder
- **THEN** each portrait shows that speaker's initials

#### Scenario: A phone
- **WHEN** the home page is viewed in a real browser at 375 px wide
- **THEN** the row wraps inside the card and the page has no horizontal scrolling

### Requirement: A Characters page lists the seven speakers
`GET /characters` SHALL return a page with the heading "Characters", then three groups headed with the existing seat and judges words (Defense, Prosecution, Judges), each holding its speakers' cards in the case's order. Each card SHALL show a square picture (or the initials) on top, the name, the role line and the description. A judge's card SHALL show its label as the name and "Judge profile based on <thinker>" as its role line.

#### Scenario: Seven cards in three groups
- **WHEN** `/characters` is requested
- **THEN** the reply is 200 HTML with the three group headings in order, two cards under each seat and three under Judges, each with the speaker's name, role line and description from the case data

#### Scenario: A judge's card
- **WHEN** a judge's card is read
- **THEN** its name is the judge's label and its role line is "Judge profile based on" followed by the thinker

#### Scenario: Pictures are decorative
- **WHEN** a card shows a picture or initials
- **THEN** the picture element is hidden from screen readers and an image has empty `alt`

#### Scenario: Initials as the fallback
- **WHEN** the page is built with an empty avatars folder
- **THEN** each card shows that speaker's initials instead of a picture

### Requirement: The Characters page links back to the case at the top
The Characters page SHALL show the same "← Back to the case" link to `/` as the past hearings page, as its first part, above the heading.

#### Scenario: The back link
- **WHEN** `/characters` is requested
- **THEN** its HTML has the same back-link markup as the past hearings page, before the heading, its arrow in an `aria-hidden` element

### Requirement: The Characters page's layout
On a wide screen the Characters page SHALL be limited to a token width, with each group's cards in a three-column grid, so the three judges fill one row. At 375 px wide the cards SHALL be in one column, the picture on top, with no horizontal scrolling. Every length and color SHALL come from the tokens.

#### Scenario: A wide screen
- **WHEN** the page is viewed in a real browser at 1280 px wide
- **THEN** the content is no wider than its width token, and the three judges' cards sit in one row

#### Scenario: A phone
- **WHEN** the page is viewed in a real browser at 375 px wide
- **THEN** every card is in one column with its picture above its name, and the page has no horizontal scrolling

#### Scenario: Tokens only
- **WHEN** the styles are read
- **THEN** the Characters page's rules use only token colors and lengths, and every text color on a new background has a declared WCAG pair

### Requirement: The Characters page follows the page rules
The Characters page SHALL have no script and SHALL never ask the store. Its words SHALL come from the page words and its names and descriptions from the case data; its template SHALL name no speaker and hold no speaker key.

#### Scenario: No script
- **WHEN** `/characters` is requested
- **THEN** its HTML has no `<script>` element and no inline handler

#### Scenario: The store is never asked
- **WHEN** storage is "on" with a store whose every call fails, and `/characters` is requested
- **THEN** the reply is 200 and the store was never called

#### Scenario: No names in the template
- **WHEN** the page's template and its partials are scanned
- **THEN** none contains a speaker's name, a speaker key, the case title or "tribunal"
