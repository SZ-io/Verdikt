# stream Specification

## Purpose

Lets a browser start a hearing with a mode only and follow its events live over Server-Sent Events, with clear replies when the app is busy, the hearing is unknown, or a real key is set.

## Requirements

### Requirement: A hearing is started over HTTP with a mode only
A POST to `/hearings` with a JSON body holding only `mode` (`multi` or `single`) SHALL start a hearing in that mode. The mode SHALL be required. The reply SHALL be 201 with a JSON body holding exactly `id` and `url` (`/hearings/<id>`), and a `Location` header equal to `url`. A missing, unknown or extra field SHALL get 422, and no hearing SHALL start.

#### Scenario: A multi-mode start
- **WHEN** `{"mode": "multi"}` is posted to `/hearings`
- **THEN** the reply is 201, its body has exactly the keys `id` and `url`, `url` is `/hearings/<id>`, the `Location` header equals `url`, and following that id gives a first event "hearing started" with mode multi

#### Scenario: A single-mode start
- **WHEN** `{"mode": "single"}` is posted to `/hearings`
- **THEN** the reply is 201, and the hearing's first event "hearing started" has mode single and every speaker on the first `SINGLE_MODELS` entry

#### Scenario: The mode is required
- **WHEN** an empty JSON object, or no body at all, is posted to `/hearings`
- **THEN** the reply is 422 and no hearing is running

#### Scenario: An unknown mode is refused
- **WHEN** `{"mode": "both"}` is posted to `/hearings`
- **THEN** the reply is 422 and no hearing is running

#### Scenario: A visitor cannot choose a model or a seed
- **WHEN** `{"mode": "single", "model": "fake/single-model-2"}` or `{"mode": "multi", "seed": 1}` is posted to `/hearings`
- **THEN** the reply is 422 and no hearing is running

#### Scenario: A lineup that cannot be drawn
- **WHEN** a start is posted while the lineup cannot be drawn from the settings
- **THEN** the reply is 500 with a plain message, the error is logged, and no hearing is running

### Requirement: A busy or closing app answers 503 with Retry-After
When the limit on hearings running at once is reached, or the app is shutting down, a start SHALL get 503 with a `Retry-After: 30` header and a message that says why. No hearing SHALL start, and the hearings already running SHALL be unaffected.

#### Scenario: Too busy
- **WHEN** `MAX_RUNNING_HEARINGS` is 1, one hearing is running with its models held, and a start is posted
- **THEN** the reply is 503 with `Retry-After: 30` and a message that names the limit of 1, and the held hearing is still running

#### Scenario: Shutting down
- **WHEN** a start is posted after the runner has begun to shut down
- **THEN** the reply is 503 with `Retry-After: 30` and a message that says the app is shutting down

### Requirement: Starting a hearing needs demo mode
While an OpenRouter key is set, a start SHALL get 403 with a message that hearings can only be started in demo mode until the step 11 limits are in place. No hearing SHALL start and no network request SHALL be made.

#### Scenario: A key is set
- **WHEN** the app runs with an OpenRouter key set and `{"mode": "multi"}` is posted to `/hearings`
- **THEN** the reply is 403 with that message, no hearing is running, and no network request is made

#### Scenario: Demo mode starts
- **WHEN** the app runs with no key and `{"mode": "multi"}` is posted to `/hearings`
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
A `Last-Event-ID: n` header SHALL resume the stream from index n + 1, with ids continuing from there. A value that is not a whole number of 0 or more, written in at most 18 digits, SHALL get 400, before the hearing is looked up. When the hearing has ended and n + 1 is at or past its number of events, the reply SHALL be 204 with no body, decided before any stream starts.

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

### Requirement: An unknown or forgotten hearing is not found
Events for an id that the app does not hold, because it was never started or was dropped from memory, SHALL get 404 with a JSON message, decided before any stream starts.

#### Scenario: An id that was never started
- **WHEN** events are requested for an id that no start returned
- **THEN** the reply is 404 with a JSON message, its content type is not `text/event-stream`, and no event is sent

#### Scenario: A dropped hearing
- **WHEN** 21 hearings are run one after another and the first one's events are requested
- **THEN** the reply is 404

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
