## ADDED Requirements

### Requirement: A saved hearing that can't be read gets an HTML error page
A saved row the store reports as unreadable SHALL get 500 with an HTML page saying the hearing was saved but can't be shown. A store reported as unavailable SHALL get 503 with `Retry-After: 30` and an HTML page saying saved hearings can't be reached right now. Titles and texts SHALL come from the page words. Both pages SHALL use the not-found page's layout, link home, and show no error details.

#### Scenario: A row that fails validation
- **WHEN** a saved row's result is edited so that a checked answer holds both errors and an answer, the app is restarted on the same file, and that hearing's page is requested
- **THEN** the reply is 500 `text/html` with the "can't be shown" title and text and a link to `/`, and holds no traceback or exception name

#### Scenario: A database that fails while loading
- **WHEN** storage is "on", the hearings table is dropped after startup, and the page of an id that is not in memory is requested
- **THEN** the reply is 503 `text/html` with `Retry-After: 30`, the "can't be reached" title and text, and a link to `/`

### Requirement: A download link shows once the hearing has ended
The hearing page SHALL hold a link to the hearing's export, `/hearings/<id>/export.json`, with the `download` attribute and its words from the page words. The link SHALL be hidden when the page loads and SHALL be shown once a final event (hearing finished, failed or stopped) has been applied. It SHALL stay hidden while the hearing runs and after a connection lost before the end. The template SHALL hold no inline code for it.

#### Scenario: The link is in the page, hidden
- **WHEN** a hearing's page is requested
- **THEN** the HTML has one link to `/hearings/<id>/export.json` with the `download` attribute and the page words' link text, inside an element that is `hidden`

#### Scenario: Shown after each end
- **WHEN** the finished, the failed and the stopped event fixtures are each applied in full
- **THEN** the view says the link is shown

#### Scenario: Hidden before the end
- **WHEN** a fixture is applied up to, but not including, its final event
- **THEN** the view says the link is hidden

#### Scenario: Hidden after a lost connection
- **WHEN** some events are applied and then the stream closes for good before the end
- **THEN** the view says the link is hidden

#### Scenario: The page shows what the view says
- **WHEN** the renderer writes a view that says the link is shown, and then one that says it is hidden
- **THEN** the link's element loses its `hidden` attribute, then gets it back

### Requirement: A saved hearing reopens on its page
When the runner does not hold an id and storage is "on", the page route SHALL look in the store. A saved hearing SHALL get the same 200 page as an ended hearing in memory; its events reach it through the event stream, as for any hearing. The runner SHALL always be asked first.

#### Scenario: A saved hearing's page after a restart
- **WHEN** a finished, a failed, a crashed and a stopped hearing are saved, the app is restarted on the same SQLite file, and each one's page is requested
- **THEN** each reply is 200 with the same server-rendered page as before the restart

#### Scenario: A saved hearing replays as live
- **WHEN** a saved hearing's events, read from the restarted app's stream, are applied to the page state in one go
- **THEN** the final state is deeply equal to the state from applying the first app's stream of the same hearing

## MODIFIED Requirements

### Requirement: An unknown hearing gets an HTML not-found page; the API's 404s do not change
A GET to `/hearings/<id>` for an id that is neither in memory nor, when storage is "on", in the store SHALL reply 404 with an HTML page that says no hearing has that id and links home. With storage "off" or "error" its text SHALL be today's in-memory text, unchanged; with storage "on", the saved text, which does not say "memory". Both come from the page words. Every other 404 SHALL stay JSON: the events and export routes (same text), and unmatched paths.

#### Scenario: An id that was never started
- **WHEN** `/hearings/does-not-exist` is requested with no `DATABASE_URL`
- **THEN** the reply is 404 `text/html` with the not-found heading, the in-memory text and a link to `/`

#### Scenario: An unknown id with storage on
- **WHEN** `/hearings/does-not-exist` is requested with a working SQLite file
- **THEN** the reply is 404 `text/html` with the not-found heading, the saved text and a link to `/`, and the page does not contain "memory"

#### Scenario: An unknown id when the database could not be opened
- **WHEN** `/hearings/does-not-exist` is requested with a SQLite file in a folder that does not exist
- **THEN** the reply is 404 `text/html` with the in-memory text

#### Scenario: A dropped hearing
- **WHEN** more hearings than the runner keeps have ended with no `DATABASE_URL`, and the page of the oldest is requested
- **THEN** the reply is the 404 HTML not-found page

#### Scenario: A dropped hearing that was saved
- **WHEN** more hearings than the runner keeps have ended with storage "on", and the page of the oldest is requested
- **THEN** the reply is 200 with the hearing's page

#### Scenario: The events route keeps its JSON 404
- **WHEN** `/hearings/does-not-exist/events` is requested
- **THEN** the reply is 404 `application/json` whose `detail` equals the not-found page's text for the same storage state

#### Scenario: An unknown path keeps its JSON 404
- **WHEN** a path no route matches, such as `/no-such-page`, is requested
- **THEN** the reply is 404 `application/json`

### Requirement: The page's data comes from the server
The page SHALL carry one JSON data block built on the server: the speakers from the case data (key, name, side, role line, initials, avatar), the section headings from the output formats, the count label, the page words, the demo-mode flag, the URL of the hearing's event stream and the URL of its export. The page's templates and scripts SHALL NOT hard-code any speaker's name, key or heading.

#### Scenario: The data block matches the case
- **WHEN** a hearing's page is requested and its JSON data block is parsed
- **THEN** its speaker keys, names, sides and role lines equal the case data, in the case's order

#### Scenario: Headings and the count label
- **WHEN** the data block is parsed
- **THEN** its argument and ruling headings equal the section labels of the advocate and judge formats, in order, and its count label is "Count of rulings (not the court's verdict)"

#### Scenario: Demo flag and events URL
- **WHEN** the app runs with no key and a hearing's page is requested
- **THEN** the data block's demo flag is true, its events URL is `/hearings/<id>/events`, and the page shows the demo-mode notice

#### Scenario: The export URL
- **WHEN** a hearing's page is requested and its data block is parsed
- **THEN** its export URL is `/hearings/<id>/export.json`

#### Scenario: The data block is safe inside the page
- **WHEN** the data block is built from strings holding `</script>`, `<` and `&`
- **THEN** the HTML holds them escaped, so the block cannot end early, and parsing it gives back the original strings
