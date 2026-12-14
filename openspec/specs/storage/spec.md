# storage Specification

## Purpose

Saves every hearing that ends to a database, once, so it outlives a restart and can be reopened later without running it again, and keeps the app working exactly as before when no database is set or the database fails.

## Requirements

### Requirement: The database setting decides the storage state
The `DATABASE_URL` setting SHALL be optional and secret. Unset or empty, storage SHALL be "off": nothing is created and nothing is saved. Set, the app SHALL create the hearings table at startup if it is missing, and storage SHALL be "on". If that fails, the app SHALL log one error line, storage SHALL be "error", and the app SHALL start and run without saving. The state SHALL be decided once, at startup.

#### Scenario: No database set
- **WHEN** the app starts with no `DATABASE_URL`, and a hearing is run to its end
- **THEN** storage is "off", no database file or table is created, and the hearing can be read from memory as before

#### Scenario: An empty value counts as unset
- **WHEN** the app starts with `DATABASE_URL` set to an empty string
- **THEN** storage is "off"

#### Scenario: A working database
- **WHEN** the app starts with `DATABASE_URL` set to a SQLite file in a temporary folder
- **THEN** storage is "on", and the file holds an empty `hearings` table

#### Scenario: Starting twice keeps saved hearings
- **WHEN** the app starts with a SQLite file that already holds a saved hearing
- **THEN** storage is "on" and the saved hearing is still there

#### Scenario: A database that can't be reached
- **WHEN** the app starts with `DATABASE_URL` pointing to a SQLite file in a folder that does not exist
- **THEN** the app starts, one error line is logged, storage is "error", and a hearing started afterwards runs to its end and can be read from memory

#### Scenario: Settings are read only at startup
- **WHEN** the app's modules are imported with an invalid `DATABASE_URL` in the environment
- **THEN** the import succeeds, because no setting is read until the app starts

### Requirement: A Postgres URL uses the psycopg driver
A `DATABASE_URL` that starts with `postgres://` or `postgresql://` SHALL be used as `postgresql+psycopg://`, with the rest of the URL unchanged. A URL that already names a driver, and a SQLite URL, SHALL be used unchanged.

#### Scenario: The short Postgres form
- **WHEN** the URL starts with `postgres://`
- **THEN** the engine's driver is `postgresql+psycopg`, and the host, port, database name and query are unchanged

#### Scenario: The long Postgres form
- **WHEN** the URL starts with `postgresql://`
- **THEN** the engine's driver is `postgresql+psycopg`

#### Scenario: Other URLs are left alone
- **WHEN** the URL is `sqlite:///<path>` or already starts with `postgresql+psycopg://`
- **THEN** it is used unchanged

### Requirement: Every hearing that ends is saved once
When storage is "on", every hearing SHALL be saved exactly once, when it ends: finished, failed, crashed or stopped. A running hearing SHALL never be saved. A hearing that has ended SHALL never be saved again.

#### Scenario: A finished hearing
- **WHEN** a hearing finishes with storage "on"
- **THEN** exactly one row with its id exists, with state "finished"

#### Scenario: A failed hearing
- **WHEN** a hearing fails because an advocate's model returns an `auth` failure
- **THEN** exactly one row with its id exists, with state "failed"

#### Scenario: A crashed hearing
- **WHEN** the model client raises an error that is not a model error
- **THEN** exactly one row with its id exists, with state "crashed"

#### Scenario: A hearing stopped at shutdown
- **WHEN** the runner shuts down while a hearing's models are held
- **THEN** exactly one row with its id exists, with state "stopped", saved before shutdown returns

#### Scenario: Nothing is saved while running
- **WHEN** a hearing is running with its models held
- **THEN** no row with its id exists

### Requirement: A saved row holds the hearing's events, result and summary
A saved row SHALL hold the hearing's id, its end state, when it started and ended (UTC), its mode, seed, prompt version and case id, whether its answers were simulated, its events exactly as streamed, and its result when the engine ended it. It SHALL also hold the token and cost totals and a count of rulings per verdict (with "not given") when the result has them. A crashed or stopped hearing SHALL have no result, no totals and no count.

#### Scenario: The summary of a finished hearing
- **WHEN** a finished demo hearing is saved
- **THEN** its row's mode, seed, prompt version, case id, token and cost totals and cost-complete flag equal the result's, simulated is true, the event count equals the number of events, and the count of rulings maps each verdict to its number and "not given" to its number

#### Scenario: The summary of a stopped hearing
- **WHEN** a hearing stopped at shutdown is saved
- **THEN** its row's mode, seed and prompt version equal those in its "hearing started" event, and its result, totals, cost-complete flag and count of rulings are empty

#### Scenario: Events exactly as streamed
- **WHEN** any saved hearing's events are read from its row as JSON
- **THEN** each item equals that event's JSON as the event stream sends it, in the same order

#### Scenario: No verdict as a column
- **WHEN** the table's columns are listed
- **THEN** no column is named after a verdict

#### Scenario: Times are UTC
- **WHEN** a saved hearing is loaded
- **THEN** its start and end times are in UTC, and the end is not before the start

### Requirement: A saved hearing reads back unchanged
Loading a saved hearing by id SHALL give back its end state, its events and its result equal to those the runner held, for every end state. Events and result SHALL be read back through the same validation as any other hearing record, so a saved hearing that is not valid is refused when loaded. An unknown id SHALL give nothing.

#### Scenario: Round trip of a finished hearing
- **WHEN** a finished hearing is saved and loaded by its id
- **THEN** the loaded events equal the runner's events, and the loaded result equals the runner's result

#### Scenario: Round trip of a failed hearing
- **WHEN** a failed hearing is saved and loaded by its id
- **THEN** the loaded events and result equal the runner's, and the result's failure is kept

#### Scenario: Round trip of a stopped hearing
- **WHEN** a hearing stopped at shutdown is saved and loaded by its id
- **THEN** the loaded events equal the runner's, the last one is "hearing stopped" with reason shutdown, and the loaded result is empty

#### Scenario: Round trip of a crashed hearing
- **WHEN** a crashed hearing is saved and loaded by its id
- **THEN** the loaded events equal the runner's, the last one is "hearing stopped" with reason crashed, and the loaded result is empty

#### Scenario: A broken row is refused
- **WHEN** a saved row's result is edited so that a checked answer holds both errors and an answer, and the row is loaded
- **THEN** loading raises a validation error

#### Scenario: Unknown id
- **WHEN** an id that was never saved is loaded
- **THEN** nothing is returned

### Requirement: A failed save never stops a hearing or the app
A save SHALL run without making the hearing, its readers or any other request wait. If a save fails, it SHALL be logged with the hearing's id, the hearing SHALL stay in memory with its state, events and result readable, and the app SHALL keep running and saving later hearings.

#### Scenario: A save that fails
- **WHEN** storage is "on", the database refuses a save, and a hearing finishes
- **THEN** an error naming the hearing's id is logged, the hearing's state, events and result can still be read by its id, and a reader following it gets every event

#### Scenario: The next save still works
- **WHEN** one save fails and the database then accepts saves again
- **THEN** the next hearing that ends is saved

#### Scenario: A slow save does not hold a stream
- **WHEN** a save is held, and a reader follows that hearing and another hearing runs
- **THEN** the reader gets every event and ends, and the other hearing finishes while the save is still held

### Requirement: Shutdown waits a limited time for pending saves
On shutdown, the runner SHALL wait for every save that is still pending, the saves of hearings stopped at shutdown included, for at most 5 s after the hearings' own wait. Saves still pending after that SHALL be logged with their ids, and shutdown SHALL return.

#### Scenario: Stopped hearings are saved before exit
- **WHEN** the app stops while two hearings are running with their models held
- **THEN** both are saved with state "stopped" before the app's shutdown returns

#### Scenario: A save that never ends
- **WHEN** the runner shuts down with a short save wait while one save is held for ever
- **THEN** shutdown returns within the save wait plus 2 s, and a line naming that hearing's id is logged

#### Scenario: Nothing pending
- **WHEN** the runner shuts down with no running hearing and no pending save
- **THEN** shutdown returns without waiting out the save wait

### Requirement: Secrets are never saved or logged
A saved row SHALL never hold the OpenRouter key or the database URL. No log line SHALL hold the database URL's password, the failed-connection line at startup and a failed save's line included. When the URL is shown at all, it SHALL be shown with its password hidden.

#### Scenario: The key is not in the row
- **WHEN** settings hold a fake OpenRouter key, a demo hearing is run and saved, and every column of its row is read as text
- **THEN** the fake key appears in none of them

#### Scenario: The password is not in the startup log
- **WHEN** the app starts with a `DATABASE_URL` that holds a fake password and can't be used
- **THEN** storage is "error", and no captured log line holds the fake password

#### Scenario: The password is not in an error's text
- **WHEN** opening the database raises an error whose message holds the full URL with a fake password
- **THEN** the logged line holds the URL with its password hidden, never the fake password

#### Scenario: The password is not in a failed save's log
- **WHEN** a save fails with an error whose message holds the full URL with a fake password
- **THEN** no captured log line holds the fake password

#### Scenario: Printing the settings
- **WHEN** settings with a `DATABASE_URL` are printed
- **THEN** the URL is hidden

### Requirement: Finding a saved hearing for a visitor never raises an untyped error
The store SHALL offer a find by id, next to the strict load, giving the saved hearing (same validation as load) or nothing for an unknown id. A row that fails validation or has an unknown storage version SHALL raise the store's own "unreadable" error; any other error while reading SHALL raise its own "unavailable" error. Each SHALL be logged once with the id, the password hidden.

#### Scenario: A saved hearing is found
- **WHEN** a finished hearing is saved and found by its id
- **THEN** the found hearing equals what load gives for the same id

#### Scenario: An unknown id
- **WHEN** an id that was never saved is found
- **THEN** nothing is returned and nothing is logged

#### Scenario: A row that fails validation
- **WHEN** a saved row's result is edited so that a checked answer holds both errors and an answer, and it is found
- **THEN** the store's "unreadable" error is raised, and one error line naming the id is logged

#### Scenario: A row from an unknown storage version
- **WHEN** a saved row's storage version is set to 2 and it is found
- **THEN** the store's "unreadable" error is raised

#### Scenario: A table that is gone
- **WHEN** the hearings table is dropped and an id is found
- **THEN** the store's "unavailable" error is raised, it is not a database library's exception, and one error line naming the id is logged

#### Scenario: The password is not in a find's log
- **WHEN** reading raises an error whose message holds the full database URL with a fake password
- **THEN** the store's "unavailable" error is raised, and no captured log line holds the fake password

### Requirement: Saved hearings can be listed a page at a time from their summary
The store SHALL list saved hearings' summaries (id, start and end time in UTC, state, mode, simulated flag, cost total, cost-complete flag and count of rulings), newest start first, the id breaking ties, with a limit and an offset. It SHALL read only those columns, never the events or the result. Rows with an unknown storage version or a state that is not an end state SHALL be left out.

#### Scenario: Newest first
- **WHEN** three hearings are saved with different start times and the first page is listed
- **THEN** they come back newest start first

#### Scenario: Equal start times
- **WHEN** two saved hearings have the same start time
- **THEN** the one with the greater id comes first, every time the list is read

#### Scenario: Limit and offset
- **WHEN** 25 hearings are saved and the list is read with limit 21 and offset 20
- **THEN** it holds the 5 oldest, in order

#### Scenario: Past the end
- **WHEN** the list is read with an offset beyond the last saved hearing
- **THEN** it is empty, and nothing is raised

#### Scenario: Summary columns only
- **WHEN** the list is read while every SQL statement sent to the database is recorded
- **THEN** no statement selects the events column or the result column

#### Scenario: A row with broken events still lists
- **WHEN** a saved row's events and result columns are overwritten with text that is not JSON, and the list is read
- **THEN** that hearing is listed with its summary

#### Scenario: Rows that can't be listed are left out
- **WHEN** one saved row has storage version 2 and another has the state "running"
- **THEN** neither is listed, and the other hearings are

#### Scenario: The count and the cost of a finished demo hearing
- **WHEN** a finished demo hearing is saved and listed
- **THEN** its summary has the row's count of rulings per verdict and "not given", its cost total, its cost-complete flag, and simulated true

#### Scenario: A stopped hearing
- **WHEN** a hearing stopped at shutdown is saved and listed
- **THEN** its summary has no count of rulings and no cost total

### Requirement: Listing saved hearings never raises an untyped error
A listing that fails because the database can't be read (it can't be reached, or the table is missing) SHALL raise the store's "unavailable" error, not a database library error, and SHALL log one line with the password hidden.

#### Scenario: A table that is gone
- **WHEN** the hearings table is dropped after startup and the list is read
- **THEN** the store's "unavailable" error is raised, and it is not a database library exception

#### Scenario: The password is not in the log
- **WHEN** a listing fails with an error whose text holds the database URL with a password
- **THEN** no log line holds the password
