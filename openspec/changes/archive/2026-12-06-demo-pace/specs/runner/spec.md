## MODIFIED Requirements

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
