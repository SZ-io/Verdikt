# Spec Delta

## ADDED Requirements

### Requirement: Advocates argue separately
An advocate's prompt SHALL NOT contain a transcript, an arguments block, any other advocate's argument, or a list of the other speakers. Building it SHALL need no input other than the advocate and the case.

#### Scenario: Nothing from the other advocates
- **WHEN** any advocate's prompt is built
- **THEN** it contains no "<arguments>" or "<argument" tag and does not contain "The other speakers are"

#### Scenario: No transcript can be passed
- **WHEN** the advocate prompt builder's parameters are inspected
- **THEN** they are only the advocate and the case

### Requirement: Judges receive every argument in code-written blocks
A judge's prompt SHALL contain one argument per advocate on the roster. Each argument SHALL sit in its own block written by the code, naming the speaker and their side, with tag-like text neutralised. Any order SHALL be accepted, and the prompt SHALL say that the order carries no weight. A missing, duplicate or unknown speaker SHALL raise an error. No advocate profile text SHALL appear.

#### Scenario: Each argument in its own labeled block
- **WHEN** a judge's prompt is built with one argument per advocate
- **THEN** each argument's text sits inside its own block that names that advocate and their side, and the prompt says the order of the arguments carries no weight

#### Scenario: Order changes only the order of the blocks
- **WHEN** a judge's prompt is built with the same arguments in two different orders
- **THEN** the two prompts differ only in the order of the argument blocks

#### Scenario: Missing, duplicate or unknown speaker
- **WHEN** a judge's prompt is built with an advocate missing, an advocate twice, or a speaker not on the roster
- **THEN** building raises an error

#### Scenario: Injection stays inside its block
- **WHEN** an argument contains a forged argument tag or an instruction to the judge
- **THEN** it stays inside that argument's block, every "<" in it is neutralised, and no new block is created

#### Scenario: No advocate profiles for judges
- **WHEN** any judge's prompt is built
- **THEN** it contains no advocate's role line, task or must-admit text

### Requirement: Prompts state the answer format
An advocate's prompt SHALL state every section of the advocate format, and a judge's prompt every section of the judge format, in order, with label, instruction and word limit or count, and ask for nothing before the first section or after the last. The judge's verdict line SHALL be exactly one of the case's allowed verdicts. No prompt SHALL ask for JSON.

#### Scenario: Advocate format in the prompt
- **WHEN** any advocate's prompt is built
- **THEN** it contains each advocate section's "{label}: {instruction}" in order, the word limit of each section, and the instruction to write nothing before the first label or after the last section

#### Scenario: Judge format in the prompt
- **WHEN** any judge's prompt is built
- **THEN** it contains each judge section's "{label}: {instruction}" in order, the word limit of each section except the Verdict line, which states the allowed values instead, and the allowed verdicts "JUSTIFIED" and "NOT JUSTIFIED"

#### Scenario: No JSON
- **WHEN** any advocate or judge prompt is built
- **THEN** it does not contain "JSON"

### Requirement: Prompts support the argument and ruling turns
Prompts SHALL support two turns: an advocate's argument, written without any transcript, and a judge's ruling, written after reading one argument per advocate. There SHALL be no opening statements, exchange rounds, round numbers or closing statements.

#### Scenario: Both turns build
- **WHEN** an advocate's prompt is built, and a judge's prompt is built with one argument per advocate
- **THEN** both build, the advocate prompt asks for an argument in the advocate format, and the judge prompt asks for a ruling in the judge format

#### Scenario: No earlier turns
- **WHEN** any advocate or judge prompt is built
- **THEN** it contains none of "exchange round", "opening statement" or "closing statement"

### Requirement: Prompt text changes need a new prompt version
The prompt version SHALL be "v4". A recorded fingerprint of every rendered prompt, for this case, for the case without the deceased and for a single judge, SHALL match the current version. Any change to the rendered text SHALL fail a test until the version is bumped.

#### Scenario: Current version
- **WHEN** the prompt version is read
- **THEN** it is "v4"

#### Scenario: Fingerprints match the current version
- **WHEN** the fingerprints of all rendered prompts are computed for the three rosters
- **THEN** they equal the fingerprints recorded for the current version

## REMOVED Requirements

### Requirement: Prompts support the current turns
**Reason**: The case pack's sequence replaces openings, exchange rounds, closings and the JSON opinion; its scenarios describe those turns.
**Migration**: See "Prompts support the argument and ruling turns", "Judges receive every argument in code-written blocks" (which carries over the injection protection) and "Prompts state the answer format".

### Requirement: Every change to prompt text needs a new prompt version
**Reason**: Its scenarios are tied to "v3" by name.
**Migration**: Replaced by "Prompt text changes need a new prompt version", whose scenarios do not name a version, so later bumps only change the value.
