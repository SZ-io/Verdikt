# Spec Delta

## ADDED Requirements

### Requirement: Events only grow
Changes to the events a reader can receive, the hearing's 12 and the runner's "hearing stopped", SHALL only add: a new event type, or a new field that has a default, at any depth of an event's data. No type or field SHALL be renamed or removed. A pinned list of every type and field path SHALL be checked by a test, so stored and older readers keep working.

#### Scenario: Nothing pinned is removed
- **WHEN** the event types and field paths are read from the current event models
- **THEN** every type and every field path in the pinned list is still there, including "hearing stopped"

#### Scenario: A new field has a default
- **WHEN** an event model has a field path that is not in the pinned list
- **THEN** that field has a default, so data written without it still reads back

#### Scenario: The pinned list covers every type
- **WHEN** the pinned list is read
- **THEN** it holds exactly 13 event types: the hearing's 12 and "hearing stopped"

### Requirement: Usage records the client's attempts
Each usage in the hearing record and its events SHALL hold `client_attempts`: how many times the model client sent the request for that one call, its own retries included. Its latency SHALL be the one the client reported for the attempt that answered. Usage saved without `client_attempts` SHALL read back with 1.

#### Scenario: Usage records the client's attempts
- **WHEN** a hearing runs with the fake client
- **THEN** every usage in the record and its events has `client_attempts` 1

#### Scenario: Usage saved without client_attempts still reads back
- **WHEN** a usage record written as plain data without `client_attempts` is read back
- **THEN** it reads back with `client_attempts` 1
