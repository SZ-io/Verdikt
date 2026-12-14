# Spec Delta

## ADDED Requirements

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
