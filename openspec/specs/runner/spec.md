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
Real and offline hearings SHALL be counted separately. The most hearings of one kind running at once SHALL be the `MAX_RUNNING_HEARINGS` setting, 3 by default and at least 1. A start at the limit SHALL be refused at once with a clear error that names the limit; there SHALL be no queue. A slot SHALL be taken before the lineup is drawn, so starts made together never pass the limit, and SHALL be freed when the hearing ends for any reason, or when its lineup cannot be drawn.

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

#### Scenario: One kind never blocks the other
- **WHEN** `MAX_RUNNING_HEARINGS` is 3 and three real hearings are running with their models held
- **THEN** three offline hearings can be started and finish, and a fourth real start is refused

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
An unexpected error inside a hearing SHALL be logged, mark it "crashed", and add a final "hearing stopped" event. On shutdown, new starts SHALL be refused with a clear error; running hearings SHALL be cancelled, and after at most about 5 s each SHALL be marked "stopped" and get the same final event. Every reader SHALL then end. Shutdown SHALL then wait, for at most 5 s more, for the saves still pending (storage spec).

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

#### Scenario: Shutdown waits for saves, but not for ever
- **WHEN** the runner shuts down with short wait limits, one hearing ignores its cancellation and its save is held for ever
- **THEN** shutdown returns within the two wait limits plus 2 s

#### Scenario: No start during shutdown
- **WHEN** a hearing is started after shutdown has begun
- **THEN** start raises a clear error that says the app is shutting down

#### Scenario: Finished hearings are left alone
- **WHEN** the runner shuts down after a hearing has finished
- **THEN** that hearing stays "finished", with no "hearing stopped" event

### Requirement: The app sets up and closes shared resources with its lifespan
When the app starts, it SHALL load settings once and create the store (none when storage is "off" or "error"), an offline runner with the fake client, and, only when a key is set, a real runner with the real client and a model catalog. Both runners SHALL use the one store. When the app stops, it SHALL stop both runners together, then close the store, then the clients. The home page SHALL work as before, and the health check SHALL answer 200 with `"status": "ok"` and `"storage"` set to "on", "off" or "error".

#### Scenario: Demo mode at startup
- **WHEN** the app starts with no key
- **THEN** there is no real runner and no real client, and an offline hearing finishes

#### Scenario: A key at startup
- **WHEN** the app starts with a key set
- **THEN** the real runner uses the real client, the offline runner uses the fake client, and no network request is made at startup

#### Scenario: Shutdown closes the runner and the client
- **WHEN** the app stops
- **THEN** both runners refuse new starts, and the clients have been closed after both runners shut down

#### Scenario: Shutdown closes the store between the runner and the client
- **WHEN** the app stops with storage "on"
- **THEN** the store is closed after both runners shut down and before the clients are closed

#### Scenario: Pages still work
- **WHEN** the app is started and the home page and the health check are requested
- **THEN** both answer 200 as before

#### Scenario: The health check reports storage
- **WHEN** the health check is requested with no `DATABASE_URL`, with a working SQLite file, and with a SQLite file in a folder that does not exist
- **THEN** each reply is 200 with `{"status": "ok", "storage": "off"}`, `{"status": "ok", "storage": "on"}` and `{"status": "ok", "storage": "error"}`

#### Scenario: Two runners stop in the time of one
- **WHEN** the app stops while a real and an offline hearing both ignore their cancellation
- **THEN** shutting the runners down takes no longer than it takes for one of them

### Requirement: A hearing that ends is handed to the store once
When the runner has a store, each hearing SHALL be handed to it exactly once, at the moment it ends in any of the four states, with its id, state, start and end times, mode, seed, events and result. The hand-over SHALL never wait: the runner and its readers go on while the save runs. With no store, the runner SHALL behave exactly as it did before saving existed.

#### Scenario: Handed over once per end
- **WHEN** a finished, a failed, a crashed and a stopped hearing end with a recording store
- **THEN** the store gets each id exactly once, with that hearing's end state

#### Scenario: The hand-over does not delay the end
- **WHEN** a hearing ends while its store's save is held
- **THEN** a reader following it gets its last event and ends, and its slot is free, before the save is released

#### Scenario: A hearing that ignores its cancellation
- **WHEN** the runner shuts down and one hearing ignores its cancellation
- **THEN** that hearing is handed to the store once, as "stopped", and not again when its task later ends

#### Scenario: No store
- **WHEN** the runner is created without a store and a hearing is run
- **THEN** it finishes and can be read as before, and nothing is saved

#### Scenario: Memory is unchanged with a store
- **WHEN** 21 hearings are run one after another with a store
- **THEN** the first hearing's id is unknown to the runner, the other 20 can still be read, and all 21 are saved

### Requirement: An ended hearing's record can be read by id
The runner SHALL record when each hearing ended, in UTC. For a hearing it holds, it SHALL give the same ended-hearing record it hands to a store (id, state, start and end times, mode, seed, case id, simulated flag, events and result) once the hearing has ended, and nothing while it runs. An id it does not hold SHALL raise the same clear error as following it. The runner SHALL still import nothing from the storage package, and its memory of hearings SHALL be unchanged.

#### Scenario: Nothing while running
- **WHEN** a hearing's models are held and its record is read
- **THEN** nothing is returned

#### Scenario: The record after the end
- **WHEN** a hearing finishes and its record is read
- **THEN** its state is "finished", its events equal the hearing's events, its result equals the runner's result, and its end time is in UTC and not before its start time

#### Scenario: The same record the store gets
- **WHEN** a hearing ends with a recording store and its record is read afterwards
- **THEN** the record read equals the record the store got

#### Scenario: A stopped hearing
- **WHEN** the runner shuts down while a hearing's models are held, and its record is read
- **THEN** its state is "stopped", its last event is "hearing stopped" with reason shutdown, and its result is empty

#### Scenario: Unknown id
- **WHEN** the record of an id that no start returned is read
- **THEN** a clear error is raised that names the id

### Requirement: Every hearing has a kind
Every hearing SHALL be real or offline, set when it starts and never changed. Its record SHALL be marked simulated exactly when it is offline, whatever the settings are, in memory, when it is handed to the store and when it is read back. A hearing SHALL be found by its id whichever kind it is.

#### Scenario: The kind in memory and saved
- **WHEN** one real and one offline hearing end in an app with a key and a store, and each is read from memory and after a restart
- **THEN** the real one is real and the offline one is offline, all four times

#### Scenario: A hearing saved before this change
- **WHEN** a row saved before this change, with its simulated flag true, is opened
- **THEN** it opens as an offline hearing
