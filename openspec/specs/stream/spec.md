# stream Specification

## Purpose

Lets a browser start a hearing with a mode only and follow its events live over Server-Sent Events, with clear replies when the app is busy, the hearing is unknown, or a real key is set.

## Requirements

### Requirement: A hearing is started over HTTP with a mode only
A POST to `/hearings` SHALL start a hearing of the kind its JSON body names. `{"kind": "real", "mode": "multi"}` (or `"single"`) SHALL start a real hearing in that mode, and the mode SHALL be required. `{"kind": "offline"}` SHALL start an offline hearing, and SHALL take no mode. The reply SHALL be 201 with a JSON body holding exactly `id` and `url` (`/hearings/<id>`), and a `Location` header equal to `url`. A missing, unknown or extra field SHALL get 422, and no hearing SHALL start.

#### Scenario: A multi-mode start
- **WHEN** real hearings are open and `{"kind": "real", "mode": "multi"}` is posted to `/hearings`
- **THEN** the reply is 201, its body has exactly the keys `id` and `url`, `url` is `/hearings/<id>`, the `Location` header equals `url`, and following that id gives a first event "hearing started" with mode multi

#### Scenario: A single-mode start
- **WHEN** real hearings are open and `{"kind": "real", "mode": "single"}` is posted to `/hearings`
- **THEN** the reply is 201, and the hearing's first event "hearing started" has mode single and every speaker on the first `SINGLE_MODELS` entry

#### Scenario: The mode is required
- **WHEN** an empty JSON object, no body at all, `{"mode": "multi"}` or `{"kind": "real"}` is posted to `/hearings`
- **THEN** the reply is 422 and no hearing is running

#### Scenario: An unknown mode is refused
- **WHEN** `{"kind": "real", "mode": "both"}` or `{"kind": "demo"}` is posted to `/hearings`
- **THEN** the reply is 422 and no hearing is running

#### Scenario: A visitor cannot choose a model or a seed
- **WHEN** `{"kind": "real", "mode": "single", "model": "fake/single-model-2"}` or `{"kind": "offline", "seed": 1}` is posted to `/hearings`
- **THEN** the reply is 422 and no hearing is running

#### Scenario: A lineup that cannot be drawn
- **WHEN** a start is posted while the lineup cannot be drawn from the settings
- **THEN** the reply is 500 with a plain message, the error is logged, and no hearing is running

#### Scenario: An offline start
- **WHEN** `{"kind": "offline"}` is posted to `/hearings`
- **THEN** the reply is 201 with `id`, `url` and `Location` as for a real hearing, and that hearing is offline

#### Scenario: An offline start takes no mode
- **WHEN** `{"kind": "offline", "mode": "multi"}` is posted to `/hearings`
- **THEN** the reply is 422 and no hearing is running

### Requirement: A busy or closing app answers 503 with Retry-After
When the limit on hearings of that kind running at once is reached, when the remaining credit is enough for one hearing but is needed by real hearings already running, or when the app is shutting down, a start SHALL get 503 with a `Retry-After: 30` header and a message that says why. No hearing SHALL start, and the hearings already running SHALL be unaffected.

#### Scenario: Too busy
- **WHEN** `MAX_RUNNING_HEARINGS` is 1, one hearing is running with its models held, and a start of the same kind is posted
- **THEN** the reply is 503 with `Retry-After: 30` and a message that names the limit of 1, and the held hearing is still running

#### Scenario: Shutting down
- **WHEN** a start is posted after the runner has begun to shut down
- **THEN** the reply is 503 with `Retry-After: 30` and a message that says the app is shutting down

#### Scenario: The other kind is full
- **WHEN** `MAX_RUNNING_HEARINGS` is 1, a real hearing is running with its models held, and an offline start is posted
- **THEN** the reply is 201

### Requirement: Events are sent as Server-Sent Events, unchanged
A GET to `/hearings/<id>/events` SHALL reply 200 `text/event-stream` with `Cache-Control: no-cache` and `X-Accel-Buffering: no`. Each event SHALL be sent with `id` set to its index in the hearing's events, `event` set to its type, and `data` set to the event's JSON exactly as the hearing produced it, including the runner's "hearing stopped". The stream SHALL end after the hearing's last event.

#### Scenario: A finished hearing streams every event
- **WHEN** a hearing has finished and its events are requested
- **THEN** the stream has one SSE event per hearing event, in order, with ids 0, 1, 2 and so on, each `event` equal to that event's type, each `data` reading back to an event equal to the runner's, and the stream ends after "hearing finished"

#### Scenario: The headers stop proxy buffering
- **WHEN** a hearing's events are requested
- **THEN** the reply has content type `text/event-stream`, `Cache-Control: no-cache` and `X-Accel-Buffering: no`

#### Scenario: Events arrive while the hearing runs
- **WHEN** a hearing's judges are held and its events are requested
- **THEN** "hearing started" and every advocate's events arrive before the hold is released, and the rest arrive after it, ending with "hearing finished"

#### Scenario: A crashed hearing ends with hearing stopped
- **WHEN** a hearing crashes and its events are requested
- **THEN** the last SSE event has `event: hearing_stopped`, its data has reason crashed, and the stream ends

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

### Requirement: A quiet stream sends keep-alive comments
While no event arrives for 15 s, the stream SHALL send an SSE comment line, which carries no event, so a proxy does not close a quiet connection.

#### Scenario: A held hearing gets a keep-alive
- **WHEN** the keep-alive interval is shortened for the test and a held hearing's events are requested
- **THEN** a comment line arrives on the stream before the hold is released, and no extra event is sent

#### Scenario: The interval is 15 s
- **WHEN** the app's keep-alive interval is read
- **THEN** it is 15 s

### Requirement: A client leaving closes its reader and leaves nothing running
When a client disconnects, its reader of the hearing SHALL be closed and every task the request started SHALL end. The hearing SHALL keep running to its end.

#### Scenario: Disconnect mid-hearing
- **WHEN** a client reads a held hearing's first events and then disconnects
- **THEN** its reader is closed, the number of running tasks goes back to what it was before the request, and after the hold is released the hearing finishes and its events can be requested in full

#### Scenario: Many early disconnects log no error
- **WHEN** 20 clients each read the first event of a finished hearing and disconnect with the rest still queued
- **THEN** no error is logged, every reader is closed, and the number of running tasks goes back to what it was before the requests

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
A GET to `/hearings/<id>/export.json` for an ended hearing, in memory or saved, SHALL reply 200 `application/json` with `Content-Disposition: attachment; filename="verdikt-hearing-<id>.json"`. The body SHALL hold exactly `id`, `kind` (`real` or `offline`), `state`, `created_at` and `ended_at` (UTC), `events` (each exactly as the event stream sends it, in order) and `result` (null for a crashed or stopped hearing). It SHALL be the same from memory or from the store, and SHALL hold no key and no database URL.

#### Scenario: A finished hearing in memory
- **WHEN** a hearing has finished and its export is requested
- **THEN** the reply is 200 `application/json` with the attachment header, its keys are exactly the seven, `state` is "finished", `events` equals the data of every event its stream sends, and `result` equals the runner's result

#### Scenario: The same export after a restart
- **WHEN** a finished hearing is exported, the app is restarted on the same SQLite file, and the hearing is exported again
- **THEN** the two bodies are byte-equal

#### Scenario: Failed, crashed and stopped hearings
- **WHEN** a failed, a crashed and a stopped hearing are exported after a restart
- **THEN** each reply is 200 with its own state; the failed one's result keeps its failure, and the crashed and stopped ones have a null result and end with "hearing stopped"

#### Scenario: No secret in the export
- **WHEN** settings hold a fake OpenRouter key and a `DATABASE_URL` with a fake password, and an offline hearing's export is read from memory and after a restart
- **THEN** neither body holds the key or the password

#### Scenario: Without a database
- **WHEN** the app runs with no `DATABASE_URL` and a finished hearing is exported
- **THEN** the reply is 200 with the seven keys

#### Scenario: The kind in the export
- **WHEN** an offline hearing, a real hearing and a hearing saved before this change are exported
- **THEN** their `kind` is `offline`, `real` and `offline`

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

### Requirement: A real start that isn't possible gets 403 with the reason
When real hearings are not open, the budget is used up or the credit can't be checked, a real start SHALL get 403 with the body `{"detail": {"reason": <reason>}}`, the reason being `not_open`, `budget` or `unchecked`. No hearing SHALL start, no model SHALL be called, and hearings already running SHALL be unaffected.

#### Scenario: Each reason
- **WHEN** a real start is posted with no key, with a key that has 0 left, and with a key that has no limit
- **THEN** each reply is 403, with the reason `not_open`, `budget` and `unchecked`, and nothing is running

#### Scenario: No amount in the reply
- **WHEN** a real start is refused with 0.42 left on the key
- **THEN** the reply does not hold 0.42 or the minimum
