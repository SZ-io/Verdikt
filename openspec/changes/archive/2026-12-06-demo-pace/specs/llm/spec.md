## ADDED Requirements

### Requirement: The fake client can pace its pieces
The fake client SHALL take a pace in seconds, 0 by default, and a sleep function. When the pace is above 0, it SHALL wait the pace through that sleep function between one piece of text and the next, and never before the first piece or after the last. At pace 0 it SHALL never call the sleep function. A negative or non-finite pace SHALL be refused when the client is created.

#### Scenario: Pauses between pieces
- **WHEN** a fake client with pace 0.1 and a recording sleep answers with text in N pieces
- **THEN** the sleep was called N - 1 times, each with 0.1, and the pieces and usage are handed out as without a pace

#### Scenario: No pause at pace 0
- **WHEN** a fake client with the default pace and a recording sleep answers
- **THEN** the sleep was never called

#### Scenario: Scripted text is paced too
- **WHEN** a paced fake client is scripted with an exact reply, and then with a failure after some text
- **THEN** the sleep is called between the reply's pieces, and between the pieces streamed before the failure, which is still raised with its kind

#### Scenario: A bad pace is refused
- **WHEN** a fake client is created with pace -1, infinity or NaN
- **THEN** creating it raises an error

### Requirement: DEMO_PACE_S sets the demo pace
The `DEMO_PACE_S` setting SHALL be a number of seconds from 0 to 1, 0 by default. Settings SHALL refuse a value that is not a number, is negative, is not finite or is above 1, so the app does not start with one. In demo mode the app's fake client SHALL use it as its pace. The real client SHALL never be paced.

#### Scenario: Default and range
- **WHEN** settings are loaded with no `DEMO_PACE_S`, and then with `0`, `0.1` and `1`
- **THEN** the pace is 0, then 0, 0.1 and 1

#### Scenario: Bad values refused
- **WHEN** settings are loaded with `DEMO_PACE_S` set to `junk`, `-0.1`, `nan`, `inf` or `1.5`
- **THEN** each fails with a validation error, and the app does not start with any of them

#### Scenario: Demo mode uses the pace
- **WHEN** the app starts with no key and `DEMO_PACE_S` set to 0.1
- **THEN** its model client is the fake client with pace 0.1

#### Scenario: The real client is not paced
- **WHEN** the app starts with a key and `DEMO_PACE_S` set to 0.1
- **THEN** its model client is the real client, created exactly as without the setting

#### Scenario: The image's value is valid
- **WHEN** the `DEMO_PACE_S` value set in the Docker image is loaded as a setting
- **THEN** it loads as 0.1

## MODIFIED Requirements

### Requirement: Without a script, the fake client is unchanged
An unscripted fake client SHALL give exactly the replies it gave before this change: the same model and messages give the same text and usage, never fail, and stay offline and free. A pace SHALL change only when the pieces arrive and the usage's latency, never the text, the pieces or any other usage field.

#### Scenario: Same reply as before
- **WHEN** an unscripted fake client is called with a model, messages and an answer format
- **THEN** the text equals the text recorded before this change for the same input, and the usage has cost 0 and is marked simulated

#### Scenario: Same reply at any pace
- **WHEN** an unscripted fake client with pace 0.1 and a sleep that returns at once is called with the same input
- **THEN** it hands out the same pieces as at pace 0, and its usage differs at most in latency
