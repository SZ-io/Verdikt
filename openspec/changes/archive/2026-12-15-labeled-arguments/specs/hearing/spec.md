## ADDED Requirements

### Requirement: An advocate's done event carries its accepted argument
The "argument done" event SHALL carry an optional answer, absent by default. When the argument is given, the answer SHALL be the accepted, checked argument in the advocate format's sections, equal to the record's checked argument. When it is not given, the answer SHALL be absent. Reading events back SHALL check the answer by the same rules as a checked argument, and an event without one SHALL still read back.

#### Scenario: A given argument carries its answer
- **WHEN** a hearing with no failures finishes
- **THEN** each advocate's "argument done" event has given true and an answer with a position, three argument points, a strongest point against, a doubt and a closing, equal to that speaker's checked argument in the record

#### Scenario: An argument not given carries none
- **WHEN** an advocate's answer is still unreadable after its repair and the hearing fails
- **THEN** that advocate's "argument done" event has given false and no answer

#### Scenario: The answer survives the JSON round trip
- **WHEN** an "argument done" event with an answer is written as JSON and read back
- **THEN** the event read back equals the one written

#### Scenario: An older event without the answer still reads back
- **WHEN** the JSON of an "argument done" event written without the answer field is read back
- **THEN** it reads back with no answer

#### Scenario: A broken answer is refused on reading
- **WHEN** the JSON of an "argument done" event whose answer has two argument points, or a missing section, or an unknown section, is read back
- **THEN** reading it fails with a validation error
