# Spec Delta

## ADDED Requirements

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

## MODIFIED Requirements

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
When the app starts, it SHALL load settings once and create one model client (the real one when a key is set, the fake one otherwise), one model catalog, the store (none when storage is "off" or "error"), and one runner that uses them. When the app stops, it SHALL shut the runner down, then close the store, then close the client. The home page SHALL work as before, and the health check SHALL answer 200 with `"status": "ok"` and `"storage"` set to "on", "off" or "error".

#### Scenario: Demo mode at startup
- **WHEN** the app starts with no key
- **THEN** the runner uses a fake client, and a hearing started through it finishes

#### Scenario: A key at startup
- **WHEN** the app starts with a key set
- **THEN** the runner uses the real client, and no network request is made at startup

#### Scenario: Shutdown closes the runner and the client
- **WHEN** the app stops
- **THEN** the runner refuses new starts, and the client has been closed after the runner shut down

#### Scenario: Shutdown closes the store between the runner and the client
- **WHEN** the app stops with storage "on"
- **THEN** the store is closed after the runner shut down and before the client is closed

#### Scenario: Pages still work
- **WHEN** the app is started and the home page and the health check are requested
- **THEN** both answer 200 as before

#### Scenario: The health check reports storage
- **WHEN** the health check is requested with no `DATABASE_URL`, with a working SQLite file, and with a SQLite file in a folder that does not exist
- **THEN** each reply is 200 with `{"status": "ok", "storage": "off"}`, `{"status": "ok", "storage": "on"}` and `{"status": "ok", "storage": "error"}`
