## ADDED Requirements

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
