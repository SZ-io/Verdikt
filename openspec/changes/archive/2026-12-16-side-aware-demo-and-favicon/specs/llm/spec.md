## RENAMED Requirements

- FROM: `### Requirement: Without a script, the fake client is unchanged`
- TO: `### Requirement: Without a script, the fake client is repeatable`

## MODIFIED Requirements

### Requirement: Without a script, the fake client is repeatable
An unscripted fake client SHALL always give the same reply to the same input: the same model, messages, answer format and demo voice give the same text and usage. It SHALL never fail, and SHALL stay offline and free. A pace SHALL change only when the pieces arrive and the usage's latency, never the text, the pieces or any other usage field.

#### Scenario: Same reply as before
- **WHEN** an unscripted fake client is called with a model, messages and an answer format, with a demo voice and without one
- **THEN** the text equals the text recorded in the tests for the same input, and the usage has cost 0 and is marked simulated

#### Scenario: Same reply at any pace
- **WHEN** an unscripted fake client with pace 0.1 and a sleep that returns at once is called with the same input
- **THEN** it hands out the same pieces as at pace 0, and its usage differs at most in latency

## ADDED Requirements

### Requirement: An advocate's call carries a demo voice that only the fake client uses
Every call the hearing makes for an advocate, repairs and calls to a spare model included, SHALL carry that advocate's demo voice: the side, and the advocate's place among that side's advocates in the case's order, counted from 0. A judge's call SHALL carry none. The fake client SHALL learn the side only from the voice, never from the messages. The real client SHALL accept the voice and SHALL NOT send it.

#### Scenario: Four voices in a hearing
- **WHEN** a hearing runs with a client that records the voices
- **THEN** the four advocates' voices are the two places of each side, all different, and the judges' calls have none

#### Scenario: A repair and a spare keep the voice
- **WHEN** an advocate's first answer is unreadable and its model then fails, so it moves to a spare
- **THEN** all its calls carry the same voice

#### Scenario: The real client does not send it
- **WHEN** the real client makes the same request with and without a voice
- **THEN** the two request bodies are equal
