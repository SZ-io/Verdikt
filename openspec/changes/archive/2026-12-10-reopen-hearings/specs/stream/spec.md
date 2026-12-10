## ADDED Requirements

### Requirement: A saved hearing that can't be read gets a safe error
A saved row that the store reports as unreadable (it fails validation, or has an unknown storage version) SHALL get 500 with the page words' "can't be read" text as a JSON message. A store reported as unavailable (a database error while loading) SHALL get 503 with `Retry-After: 30` and the page words' "can't be reached" text. Either reply SHALL be decided before any stream starts, and the app SHALL keep serving other requests.

#### Scenario: A row that fails validation
- **WHEN** a saved row's result is edited so that a checked answer holds both errors and an answer, the app is restarted on the same file, and that hearing's events are requested
- **THEN** the reply is 500 with the "can't be read" message, its content type is not `text/event-stream`, one error line naming the id is logged, and the health check still answers 200

#### Scenario: A row from an unknown storage version
- **WHEN** a saved row's storage version is set to 2 and its events are requested after a restart
- **THEN** the reply is 500 with the "can't be read" message

#### Scenario: A database that fails while loading
- **WHEN** storage is "on", the hearings table is dropped after startup, and an id that is not in memory is requested
- **THEN** the reply is 503 with `Retry-After: 30` and the "can't be reached" message

#### Scenario: The password is not in a load error's log
- **WHEN** loading raises an error whose message holds the full database URL with a fake password
- **THEN** no captured log line holds the fake password

### Requirement: An ended hearing can be exported as JSON
A GET to `/hearings/<id>/export.json` for an ended hearing, in memory or saved, SHALL reply 200 `application/json` with `Content-Disposition: attachment; filename="verdikt-hearing-<id>.json"`. The body SHALL hold exactly `id`, `state`, `created_at` and `ended_at` (UTC), `events` (each exactly as the event stream sends it, in order) and `result` (null for a crashed or stopped hearing). It SHALL be the same from memory or from the store, and SHALL hold no key and no database URL.

#### Scenario: A finished hearing in memory
- **WHEN** a hearing has finished and its export is requested
- **THEN** the reply is 200 `application/json` with the attachment header, its keys are exactly the six, `state` is "finished", `events` equals the data of every event its stream sends, and `result` equals the runner's result

#### Scenario: The same export after a restart
- **WHEN** a finished hearing is exported, the app is restarted on the same SQLite file, and the hearing is exported again
- **THEN** the two bodies are byte-equal

#### Scenario: Failed, crashed and stopped hearings
- **WHEN** a failed, a crashed and a stopped hearing are exported after a restart
- **THEN** each reply is 200 with its own state; the failed one's result keeps its failure, and the crashed and stopped ones have a null result and end with "hearing stopped"

#### Scenario: No secret in the export
- **WHEN** settings hold a fake OpenRouter key and a `DATABASE_URL` with a fake password, and a demo hearing's export is read from memory and after a restart
- **THEN** neither body holds the key or the password

#### Scenario: Without a database
- **WHEN** the app runs with no `DATABASE_URL` and a finished hearing is exported
- **THEN** the reply is 200 with the six keys

### Requirement: An export that can't be given is refused before any body
A running hearing's export SHALL get 409 with a JSON message saying it can be exported once it has ended. An unknown id SHALL get 404 with the events route's 404 message for the same storage state. A saved hearing that can't be read SHALL get the events route's 500 or 503.

#### Scenario: A running hearing
- **WHEN** a hearing's models are held and its export is requested
- **THEN** the reply is 409 with the JSON message, and the hearing is still running

#### Scenario: An unknown id
- **WHEN** an id that no start returned is exported, with storage "off" and with storage "on"
- **THEN** both replies are 404 with the events route's 404 message for that storage state

#### Scenario: A saved hearing that can't be read
- **WHEN** a saved row's storage version is set to 2 and its export is requested after a restart
- **THEN** the reply is 500 with the "can't be read" message

### Requirement: A saved hearing is streamed after a restart
When the runner does not hold an id and storage is "on", the events route SHALL look in the store. A saved hearing SHALL be streamed as an ended hearing: its saved events, in the same SSE form, then the end. The runner SHALL always be asked first.

#### Scenario: A saved hearing streams every event after a restart
- **WHEN** a hearing finishes with storage "on", the app is restarted on the same SQLite file, and its events are requested
- **THEN** the stream is byte-equal to the stream the first app sent for the same hearing, and it ends after "hearing finished"

#### Scenario: Every end state reopens
- **WHEN** a failed, a crashed and a stopped hearing are saved, the app is restarted, and each one's events are requested
- **THEN** each stream sends that hearing's saved events in order and ends; the failed one ends with "hearing failed", and the crashed and stopped ones with "hearing stopped" and their reasons

#### Scenario: Memory comes first
- **WHEN** storage is "on", a hearing has finished and is still in memory, and its events are requested
- **THEN** the stream is served from memory, and the store is not read

## MODIFIED Requirements

### Requirement: A stream resumes after the last event the client got
A `Last-Event-ID: n` header SHALL resume the stream from index n + 1, with ids continuing from there. A value that is not a whole number of 0 or more, written in at most 18 digits, SHALL get 400, before the hearing is looked up in memory or in the store. When the hearing has ended and n + 1 is at or past its number of events, the reply SHALL be 204 with no body, decided before any stream starts. These rules SHALL be the same for a saved hearing as for an ended hearing in memory.

#### Scenario: Resume without repeats or gaps
- **WHEN** a client reads a held hearing's events up to index k, disconnects, the hold is released, and the client reconnects with `Last-Event-ID: k`
- **THEN** the second stream starts at id k + 1, and the two streams together hold every event exactly once, in order

#### Scenario: A bad Last-Event-ID
- **WHEN** events are requested with `Last-Event-ID` set to `abc`, and then to `-1`
- **THEN** both replies are 400

#### Scenario: A Last-Event-ID that is too long
- **WHEN** events are requested with a `Last-Event-ID` of 5000 digits, for a hearing that exists and for an id that does not
- **THEN** both replies are 400; a `Last-Event-ID` of 18 digits is still read as a number

#### Scenario: An ended hearing that was read to the end
- **WHEN** a hearing has ended with N events and its events are requested with `Last-Event-ID` set to N - 1, and then to N + 5
- **THEN** both replies are 204 with no body

#### Scenario: A 204 reply closes the reader it opened
- **WHEN** a hearing has ended and its events are requested with `Last-Event-ID` at or past its last event
- **THEN** the reply is 204, and the reader opened to check it has been closed

#### Scenario: An ended hearing not yet read to the end
- **WHEN** a hearing has ended with N events and its events are requested with `Last-Event-ID` set to N - 3
- **THEN** the reply is 200 and streams the events with ids N - 2 and N - 1, then ends

#### Scenario: A running hearing read up to date
- **WHEN** a held hearing's events are requested with `Last-Event-ID` set to its last event's index
- **THEN** the reply is 200 and the stream stays open until the hold is released, then sends the new events

#### Scenario: Resume and 204 on a saved hearing
- **WHEN** a hearing with N events is saved, the app is restarted, and its events are requested with `Last-Event-ID` set to N - 3, then N - 1, then N + 5
- **THEN** the first reply is 200 with the events with ids N - 2 and N - 1, then ends, and the other two are 204 with no body

#### Scenario: A bad Last-Event-ID never reaches the store
- **WHEN** storage is "on" and events are requested for an id that is not in memory with `Last-Event-ID` set to `abc`
- **THEN** the reply is 400, and the store is not read

### Requirement: An unknown or forgotten hearing is not found
Events for an id that is neither in memory nor, when storage is "on", in the store SHALL get 404 with a JSON message, decided before any stream starts. The message SHALL be the hearing page's not-found text for the same storage state: the unchanged in-memory text with storage "off" or "error", the saved text with storage "on".

#### Scenario: An id that was never started
- **WHEN** events are requested for an id that no start returned
- **THEN** the reply is 404 with a JSON message, its content type is not `text/event-stream`, and no event is sent

#### Scenario: A dropped hearing
- **WHEN** 21 hearings are run one after another with no `DATABASE_URL` and the first one's events are requested
- **THEN** the reply is 404

#### Scenario: A dropped hearing that was saved
- **WHEN** 21 hearings are run one after another with storage "on" and the first one's events are requested
- **THEN** the reply is 200 and streams the first hearing's saved events

#### Scenario: The message follows the storage state
- **WHEN** events are requested for an unknown id with no `DATABASE_URL`, with a SQLite file in a folder that does not exist, and with a working SQLite file
- **THEN** all three replies are 404; the first two carry the in-memory text, and the third the saved text, which does not contain "memory"
