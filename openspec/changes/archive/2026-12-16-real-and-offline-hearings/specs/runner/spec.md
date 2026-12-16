# Spec Delta

## ADDED Requirements

### Requirement: Every hearing has a kind
Every hearing SHALL be real or offline, set when it starts and never changed. Its record SHALL be marked simulated exactly when it is offline, whatever the settings are, in memory, when it is handed to the store and when it is read back. A hearing SHALL be found by its id whichever kind it is.

#### Scenario: The kind in memory and saved
- **WHEN** one real and one offline hearing end in an app with a key and a store, and each is read from memory and after a restart
- **THEN** the real one is real and the offline one is offline, all four times

#### Scenario: A hearing saved before this change
- **WHEN** a row saved before this change, with its simulated flag true, is opened
- **THEN** it opens as an offline hearing

## MODIFIED Requirements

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
