# runner Specification

## Purpose

Runs hearings inside the app: starts each one in the background with an id, lets any number of readers follow its events, limits how many run at once, keeps a bounded number of finished hearings in memory, and sets up and closes shared resources with the app.

## Requirements

### Requirement: A hearing starts in the background and has an id
Starting a hearing SHALL draw a fresh lineup from settings, with the mode, model and seed given, and run the hearing as its own task. It SHALL return an id of 32 lowercase hex characters, different for every hearing. The hearing SHALL run to its end whether or not anyone reads its events. A lineup error SHALL go back to the caller, and no hearing SHALL be created.

#### Scenario: Start returns an id at once
- **WHEN** a hearing is started while every model is held
- **THEN** start returns within 1 s with a 32-character lowercase hex id, and the hearing is running

#### Scenario: Two hearings get different ids
- **WHEN** two hearings are started with the same seed
- **THEN** their ids differ

#### Scenario: No reader is needed
- **WHEN** a hearing is started and no one follows it
- **THEN** it finishes, and its result equals the result of the engine run directly with the same seed and settings

#### Scenario: A reader leaving does not stop the hearing
- **WHEN** a reader follows a hearing, stops after the first event, and the hearing is let go on
- **THEN** the hearing still finishes

#### Scenario: A lineup error goes back to the caller
- **WHEN** a single-mode hearing is started with a model that is not in `SINGLE_MODELS`
- **THEN** start raises a lineup error that names the model, and no hearing with a new id exists

### Requirement: Readers get every event from the start, then new ones
Any number of readers SHALL follow one hearing. A reader SHALL get the hearing's events in order, from the first or from a given starting index, then each new event, and SHALL stop after the hearing's last event. No event SHALL be dropped. A slow or stopped reader SHALL never make the hearing wait. Following an unknown id SHALL raise a clear error that names the id.

#### Scenario: A late reader gets everything
- **WHEN** a reader starts following a hearing after it has finished
- **THEN** it gets every event the engine emitted, in order, ending with "hearing finished"

#### Scenario: A reader joining midway
- **WHEN** a reader starts following while the judges' models are held, and the hold is then released
- **THEN** it gets the events from "hearing started" up to the last, in order, with none missing or repeated

#### Scenario: A starting index
- **WHEN** a finished hearing is followed from index 5
- **THEN** the reader gets the events from the sixth one on

#### Scenario: Several readers get the same events
- **WHEN** three readers follow the same hearing from the start
- **THEN** each gets the same list of events

#### Scenario: A reader that never reads does not slow the hearing
- **WHEN** a reader starts following a hearing and never asks for an event
- **THEN** the hearing finishes, and its log holds every event

#### Scenario: Unknown id
- **WHEN** an id that was never returned by start is followed
- **THEN** a clear error is raised that names the id

### Requirement: Only a limited number of hearings run at once
The most hearings running at once SHALL be the `MAX_RUNNING_HEARINGS` setting, 3 by default and at least 1. A start at the limit SHALL be refused at once with a clear error that names the limit; there SHALL be no queue. A slot SHALL be taken before the lineup is drawn, so starts made together never pass the limit, and SHALL be freed when the hearing ends for any reason, or when its lineup cannot be drawn.

#### Scenario: Default and minimum
- **WHEN** settings are loaded with no `MAX_RUNNING_HEARINGS`, and then with `MAX_RUNNING_HEARINGS` set to 0
- **THEN** the first gives 3, and the second fails with a validation error

#### Scenario: Refused at the limit
- **WHEN** `MAX_RUNNING_HEARINGS` is set to 2, two hearings are running with their models held, and a third is started
- **THEN** start raises within 1 s an error that says the limit of 2 is reached, and the two hearings are still running

#### Scenario: Starts made together
- **WHEN** `MAX_RUNNING_HEARINGS` is set to 2 and five hearings are started together while the catalog fetch is held
- **THEN** exactly two starts succeed and three are refused

#### Scenario: A finished hearing frees its slot
- **WHEN** `MAX_RUNNING_HEARINGS` is set to 1 and a hearing finishes
- **THEN** a new hearing can be started

#### Scenario: A failed hearing frees its slot
- **WHEN** `MAX_RUNNING_HEARINGS` is set to 1 and a hearing fails because an advocate's model returns an `auth` failure
- **THEN** a new hearing can be started

#### Scenario: A lineup error frees its slot
- **WHEN** `MAX_RUNNING_HEARINGS` is set to 1 and a start raises a lineup error
- **THEN** the next valid start succeeds

### Requirement: Finished hearings stay in memory, up to a fixed number
A hearing's result and events SHALL stay readable after it ends. At most the 20 most recently ended hearings SHALL be kept; when another ends, the one that ended first SHALL be dropped. A dropped id SHALL be unknown. A reader already following a dropped hearing SHALL still get all of its events.

#### Scenario: The result can be read after the end
- **WHEN** a hearing finishes
- **THEN** its status and its result can be read by its id

#### Scenario: The oldest is dropped
- **WHEN** 21 hearings are run one after another
- **THEN** the first hearing's id is unknown, and the other 20 can still be read

#### Scenario: A reader of a dropped hearing finishes
- **WHEN** a reader is following a hearing that is dropped before the reader has read all of its events
- **THEN** the reader still gets every event, ending with the hearing's last

### Requirement: A crash or a shutdown ends every hearing with a final event
An unexpected error inside a hearing SHALL be logged, mark it "crashed", and add a final "hearing stopped" event. On shutdown, new starts SHALL be refused with a clear error; running hearings SHALL be cancelled, and after at most about 5 s each SHALL be marked "stopped" and get the same final event. Every reader SHALL then end.

#### Scenario: A crash
- **WHEN** the model client raises an error that is not a model error
- **THEN** the error is logged, the hearing is marked "crashed", its last event is "hearing stopped" with reason crashed, a reader ends after it, and its slot is free

#### Scenario: Shutdown stops running hearings
- **WHEN** the runner shuts down while two hearings have their models held and a reader follows each
- **THEN** both hearings are marked "stopped", each reader's last event is "hearing stopped" with reason shutdown, and the held attempts are recorded as cancelled in the engine's events

#### Scenario: Shutdown during a pause
- **WHEN** the runner shuts down while a hearing's paced fake client is in the middle of a pause between pieces, and a reader follows it
- **THEN** the pause is cancelled at once, the hearing is marked "stopped", the reader's last event is "hearing stopped" with reason shutdown, every running attempt is recorded as cancelled, and shutdown returns without waiting out its wait limit

#### Scenario: Shutdown does not wait for ever
- **WHEN** the runner shuts down with a short wait limit and one hearing ignores its cancellation
- **THEN** shutdown returns within the wait limit plus 2 s, and that hearing is marked "stopped" with its final event

#### Scenario: No start during shutdown
- **WHEN** a hearing is started after shutdown has begun
- **THEN** start raises a clear error that says the app is shutting down

#### Scenario: Finished hearings are left alone
- **WHEN** the runner shuts down after a hearing has finished
- **THEN** that hearing stays "finished", with no "hearing stopped" event

### Requirement: The app sets up and closes shared resources with its lifespan
When the app starts, it SHALL load settings once and create one model client (the real one when a key is set, the fake one otherwise), one model catalog and one runner that uses them. When the app stops, it SHALL shut the runner down, then close the client. The home page and the health check SHALL work as before.

#### Scenario: Demo mode at startup
- **WHEN** the app starts with no key
- **THEN** the runner uses a fake client, and a hearing started through it finishes

#### Scenario: A key at startup
- **WHEN** the app starts with a key set
- **THEN** the runner uses the real client, and no network request is made at startup

#### Scenario: Shutdown closes the runner and the client
- **WHEN** the app stops
- **THEN** the runner refuses new starts, and the client has been closed after the runner shut down

#### Scenario: Pages still work
- **WHEN** the app is started and the home page and the health check are requested
- **THEN** both answer 200 as before
