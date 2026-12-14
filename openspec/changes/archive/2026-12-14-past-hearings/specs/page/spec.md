# Spec Delta

## ADDED Requirements

### Requirement: A page lists the saved hearings
`GET /hearings` SHALL reply 200 with an HTML page listing saved hearings, newest start first, in a table with the columns Started (UTC), Mode, State, Count of rulings and Cost, and an "Open" link to `/hearings/<id>` in each row. Running hearings SHALL NOT be listed. The page SHALL show no seed and no model id. `POST /hearings` and every route under `/hearings/<id>` SHALL stay as they are.

#### Scenario: Saved hearings are listed
- **WHEN** storage is "on", three demo hearings have ended and been saved, and `/hearings` is requested
- **THEN** the reply is 200 `text/html` with one row per hearing, newest first, each with a link to its `/hearings/<id>` page

#### Scenario: The start time
- **WHEN** a hearing that started at 08:15:06 UTC on 13 December 2026 is listed
- **THEN** its row shows `2026-12-13 08:15` in a `time` element whose `datetime` is the full UTC time, and the column heading says UTC

#### Scenario: A running hearing is not listed
- **WHEN** one hearing is held running and another has ended and been saved
- **THEN** only the ended one is listed

#### Scenario: Nothing secret or internal
- **WHEN** the list page is requested
- **THEN** it holds no seed, no model id and no database URL

#### Scenario: The other routes do not change
- **WHEN** a hearing is started with `POST /hearings`, and an unknown id's events and export routes and an unknown path are requested
- **THEN** the start replies 201 as before, and each 404 stays `application/json`

### Requirement: Each row's count uses the hearing page's wording
A row's count SHALL read like the hearing page's count, for example "2 justified, 1 not justified, 0 not given", built on the server with the verdicts in the case's order and every word from the page words, and SHALL be shown under the count label "Count of rulings (not the court's verdict)". A hearing with no count SHALL show "no count". No row SHALL show a winner or a majority.

#### Scenario: The same wording as the hearing page
- **WHEN** the shared wording fixture's counts are formatted by the server and by the hearing page's view
- **THEN** both give exactly the fixture's text for each count

#### Scenario: No count
- **WHEN** a failed, a crashed and a stopped hearing are listed
- **THEN** each row's count says "no count"

#### Scenario: The label
- **WHEN** the list page is requested with at least one row
- **THEN** the count column's heading is the count label

### Requirement: Each row's cost comes from the row itself
A row's cost SHALL say "simulated" when that saved hearing's own simulated flag is true, whatever the app's settings are now. Otherwise it SHALL show the cost total in the hearing page's money format, marked partial when the cost is not complete, and a "none recorded" word when there is no total.

#### Scenario: A demo hearing
- **WHEN** a demo hearing is saved and the list is requested by an app that has a key set
- **THEN** its row's cost says "simulated"

#### Scenario: A real cost
- **WHEN** a saved row that is not simulated has a cost total of 0.0123 and is complete
- **THEN** its row's cost is `$0.01`, in the same format the hearing page's totals use for that amount

#### Scenario: A partial cost
- **WHEN** a saved row that is not simulated is not cost-complete
- **THEN** its row's cost is marked partial

#### Scenario: No total
- **WHEN** a saved row that is not simulated has no cost total
- **THEN** its row's cost shows the "none recorded" word

### Requirement: Each end state has its word
Every end state (finished, failed, crashed, stopped) SHALL have its own word in the page words, and a row SHALL show its state with that word.

#### Scenario: Every end state has a word
- **WHEN** the end states are compared with the page words
- **THEN** each has a word, and "crashed" is one of them

### Requirement: The list is paged
The list SHALL show 20 hearings a page. `?page=N` SHALL show page N; no `page` means page 1. A "Newer" link SHALL appear on every page after the first, and an "Older" link only when an older hearing exists.

#### Scenario: Two pages
- **WHEN** 21 hearings are saved
- **THEN** page 1 shows 20 rows and an Older link to page 2 and no Newer link, and page 2 shows 1 row and a Newer link and no Older link

#### Scenario: Exactly one page
- **WHEN** 20 hearings are saved
- **THEN** page 1 shows 20 rows and neither link

### Requirement: The page number is checked before the store is asked
A `page` that is not a whole number from 1 to the page cap, written with digits only and no leading zero, SHALL get 200 with a plain "No hearings on this page" message and a link to page 1, without the store being asked. A valid page past the last hearing SHALL get the same message. No `page` value SHALL ever cause a 500.

#### Scenario: Not a page number
- **WHEN** `page` is `0`, `-1`, `abc`, `1.5`, `01`, empty, or a 5000-digit number
- **THEN** the reply is 200 with the "No hearings on this page" message and a link to page 1, and the store is never called

#### Scenario: Over the cap
- **WHEN** `page` is one more than the cap
- **THEN** the reply is the same message, and the store is never called

#### Scenario: Past the end
- **WHEN** 3 hearings are saved and `page=2` is requested
- **THEN** the reply is 200 with the same message and a link to page 1

### Requirement: The list page says plainly when nothing can be listed
With storage "off" or "error" the page SHALL reply 200 with one shared message: the title "Past hearings aren't available", the text "The database isn't available at the moment, so past hearings can't be shown. You can still start a new hearing." and a link back to the case. With storage "on" and no saved hearing, it SHALL reply 200 with "No saved hearings yet" and a link home. None of these SHALL ask the store.

#### Scenario: Storage off
- **WHEN** `/hearings` is requested with no `DATABASE_URL`
- **THEN** the reply is 200 with the shared "aren't available" title and text, the links back to the case, and no table

#### Scenario: Storage error
- **WHEN** `/hearings` is requested with a SQLite file in a folder that does not exist
- **THEN** the reply is 200 with the same title and text as with storage off, the links back to the case, and no table, while `/healthz` still says "error"

#### Scenario: Nothing saved yet
- **WHEN** `/hearings` is requested with a working, empty SQLite file
- **THEN** the reply is 200 with "No saved hearings yet" and the links back to the case

### Requirement: Every state of the list page links back to the case at the top and the bottom
Every state of `GET /hearings` (the list, nothing saved yet, past hearings aren't available, no hearings on this page) SHALL show a quiet brass link "← Back to the case" above its heading, underlined only on hover and focus, and an outline button "← Back to the case" at the bottom, left of any paging links. The arrow SHALL be hidden from screen readers. The 404, 500 and 503 message pages SHALL keep their solid button.

#### Scenario: The list
- **WHEN** a page of the list with an Older link is requested
- **THEN** the quiet link comes before the heading, and the outline button comes after the table, before the paging links, both to `/`, each with its arrow in an `aria-hidden` element

#### Scenario: Each message
- **WHEN** the empty, the "aren't available" and the "No hearings on this page" states are requested
- **THEN** each has the same two links back to the case and no solid button; "No hearings on this page" also has its outline link to the first page

#### Scenario: The resting and the focused link
- **WHEN** the styles are read
- **THEN** the quiet link is brass with no underline, and is underlined on hover and on keyboard focus, with the usual focus ring

### Requirement: A database that fails during the list gets the unavailable page
When storage is "on" but the list can't be read, `GET /hearings` SHALL reply 503 with `Retry-After: 30` and the same HTML page as a saved hearing that can't be reached, with no error details.

#### Scenario: The table is gone
- **WHEN** storage is "on", the hearings table is dropped after startup, and `/hearings` is requested
- **THEN** the reply is 503 `text/html` with `Retry-After: 30`, the "can't be reached" title and text, and a link to `/`, and no traceback

### Requirement: The list page fits a phone and follows the page rules
At 375 px wide each row SHALL stack into one block (start time and state, then mode, count and cost, then Open) with no sideways scrolling. The table's rows and cells SHALL keep their table roles. The page SHALL have no inline code, take every color and size from the tokens, keep the focus ring on its links, and take every word from the page words.

#### Scenario: Phone width
- **WHEN** the list page is drawn 375 px wide with 20 rows
- **THEN** the page is no wider than the screen and each row is one stacked block

#### Scenario: The page rules
- **WHEN** the template and style checks run
- **THEN** the list page's template and styles pass them, and every text color it uses has a declared contrast pair

### Requirement: The home page has an entry card to the past hearings
The home page SHALL show, below the start form, a card titled "Past hearings" with the line "Open a hearing that already ran: read its arguments and rulings, or download it." and a "Browse past hearings" link button to `/hearings`, in the quiet outline style. It SHALL always show, whatever the storage state, and the home page SHALL never ask the store.

#### Scenario: The card on the home page
- **WHEN** the home page is requested
- **THEN** it holds the card's title, line and a link to `/hearings` with the button text, after the start form

#### Scenario: The home page never asks the store
- **WHEN** storage is "on" with a store whose list fails, and the home page is requested
- **THEN** the reply is 200 with the card, and the store was never called

#### Scenario: One solid button
- **WHEN** the home page is requested
- **THEN** the start button is the only solid brass button, and the card's link uses the quiet style

### Requirement: The hearing page shows the entry card once the hearing has ended
The hearing page SHALL hold the same card, with the line "See this hearing next to the others that ran on this site.", inside the same hidden block as the download link, so it shows exactly when the download link shows.

#### Scenario: Hidden on load
- **WHEN** a hearing's page is requested
- **THEN** the card's link to `/hearings` is inside the hidden element that also holds the download link

#### Scenario: Shown with the download link
- **WHEN** the finished, failed and stopped fixtures are applied in full, and when a fixture stops before its final event
- **THEN** the card shows after each end and is hidden before it, as the download link is
