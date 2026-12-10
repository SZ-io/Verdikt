## ADDED Requirements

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
