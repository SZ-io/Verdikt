# Spec Delta

## ADDED Requirements

### Requirement: A repair request for a broken answer
For an answer that has errors, the system SHALL build a repair request: the original messages unchanged, then the broken reply as the model's own turn, then a request that lists every error message, says nothing else about the answer, and repeats the answer format. It SHALL list errors only, never warnings, and SHALL refuse to build a request when there are no errors. No repair request SHALL name a model or ask for JSON.

#### Scenario: Repair request content
- **WHEN** a repair request is built for an argument whose reply has a "wrong_count" error and a "not_one_sentence" error
- **THEN** the messages are the original messages, then the reply with the assistant role, then one user message containing both error messages and the advocate format's "{label}: {instruction}" lines in order

#### Scenario: Original messages untouched
- **WHEN** a repair request is built
- **THEN** its first messages equal the original messages, and the original list is not changed

#### Scenario: Errors only
- **WHEN** a repair request is built for a reply with one error and one warning
- **THEN** the request contains the error's message and not the warning's

#### Scenario: Nothing to repair
- **WHEN** a repair request is asked for a reply with no errors
- **THEN** it raises an error

#### Scenario: Clean repair request
- **WHEN** a repair request is built for a fake model's broken reply in either format
- **THEN** it contains no model id and does not contain "JSON"

## MODIFIED Requirements

### Requirement: Prompt text changes need a new prompt version
The prompt version SHALL be "v5". A recorded fingerprint of every rendered prompt, for this case, for the case without the deceased and for a single judge, together with a sample repair request for each answer format, SHALL match the current version. Any change to the rendered text SHALL fail a test until the version is bumped.

#### Scenario: Current version
- **WHEN** the prompt version is read
- **THEN** it is "v5"

#### Scenario: Fingerprints match the current version
- **WHEN** the fingerprints of all rendered prompts and the sample repair requests are computed for the three rosters
- **THEN** they equal the fingerprints recorded for the current version
