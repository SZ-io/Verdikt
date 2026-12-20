# Spec Delta

## MODIFIED Requirements

### Requirement: Prompts state the answer format
An advocate's prompt SHALL state every section of the advocate format, and a judge's prompt every section of the judge format, in order, with label, instruction and word limit or count, and ask for nothing before the first section or after the last. For a numbered section it SHALL say that each numbered item goes on its own line. The judge's verdict line SHALL be exactly one of the case's allowed verdicts. No prompt SHALL ask for JSON.

#### Scenario: Advocate format in the prompt
- **WHEN** any advocate's prompt is built
- **THEN** it contains each advocate section's "{label}: {instruction}" in order, the word limit of each section, and the instruction to write nothing before the first label or after the last section

#### Scenario: Judge format in the prompt
- **WHEN** any judge's prompt is built
- **THEN** it contains each judge section's "{label}: {instruction}" in order, the word limit of each section except the Verdict line, which states the allowed values instead, and the allowed verdicts "JUSTIFIED" and "NOT JUSTIFIED"

#### Scenario: Each numbered item on its own line
- **WHEN** any advocate's or judge's prompt is built, or a repair request in either format
- **THEN** the line for Argument (advocates) or Reasons (judges) says that each numbered item goes on its own line, and no line for a section without numbered items says so

#### Scenario: No JSON
- **WHEN** any advocate or judge prompt is built
- **THEN** it does not contain "JSON"

## ADDED Requirements

### Requirement: Each turn has a thinking budget on top of the room for its answer
Each turn SHALL send a thinking budget of 2000 tokens, for the argument and for the ruling, never 0. The ceiling sent as `max_tokens` SHALL be the room for the answer, worked out from the format's word limit as before, plus that budget, so the room for visible text does not change.

#### Scenario: The budgets
- **WHEN** the limits of the argument turn and of the ruling turn are read
- **THEN** each thinking budget is 2000, the argument's ceiling is 1216 + 2000 = 3216 and the ruling's is 1431 + 2000 = 3431

#### Scenario: The room for the answer is unchanged
- **WHEN** the room for the answer of each turn is read
- **THEN** it is 1216 tokens for an argument and 1431 for a ruling, as in v6

#### Scenario: The budget reaches the request
- **WHEN** the hearing engine calls a model for an argument or a ruling
- **THEN** the call carries that turn's thinking budget of 2000 and its ceiling of 3216 or 3431

### Requirement: The token ceiling is not a length rule
The `max_tokens` ceiling SHALL be a guard against a runaway reply, not a limit on the answer's length. The length of an answer SHALL be checked only by the answer checks: the Closing's hard limit of 120 words is the only word limit that makes an answer fail; every other word limit is a guide that gives a warning.

#### Scenario: A long answer within the ceiling
- **WHEN** a model with no thinking writes a valid argument whose Doubt is 30 words over its guide, within the ceiling
- **THEN** the reply is not cut off, the answer is accepted with an `over_word_guide` warning, and no repair is requested

#### Scenario: A Closing over the hard limit
- **WHEN** an argument's Closing has 121 words
- **THEN** it is an error and the answer gets a repair request, whatever the ceiling
