# outputs Specification

## Purpose

Defines, in one place, the answer formats advocates and judges must follow, so the prompts, the token ceilings, the fake client and the checker (the answers package) all work from the same sections, wording and limits.

## Requirements

### Requirement: One definition per answer format
The system SHALL define the advocate format and the judge format once each. Each SHALL be an ordered list of sections, and each section SHALL have a key, a label, an instruction, a word limit and, where the pack gives one, a count. Each section SHALL also record which limits are the case pack's: a sentence limit, a hard word limit, and whether its upper count is the pack's or ours. The token ceilings for the argument and ruling turns SHALL be worked out from these limits.

#### Scenario: Advocate sections in order
- **WHEN** the advocate format is read
- **THEN** its labels are, in order: "Position", "Argument", "Strongest point against you", "Doubt", "Closing"; "Argument" has a count of exactly 3; "Closing" has a word limit of 120

#### Scenario: Judge sections in order
- **WHEN** the judge format is read
- **THEN** its labels are, in order: "Verdict", "Main principle", "Reasons", "Strongest objection", "Doubt"; "Reasons" has a count of at least 2 and at most 4; the verdict's allowed values equal the case's allowed verdicts

#### Scenario: Limits drive the token ceilings
- **WHEN** a section's word limit or count is changed
- **THEN** the format's total word limit and the token ceiling of its turn change with it, and the advocate total is 560 words

#### Scenario: The pack's limits are marked
- **WHEN** the sections' limits are read
- **THEN** "Position" has a sentence limit of 1; "Closing" has a hard word limit of 120; no other section has a sentence limit or a hard word limit; the upper count of "Argument" (3) is the pack's and the upper count of "Reasons" (4) is ours

#### Scenario: Impossible pack limits are refused
- **WHEN** a section is defined with a sentence limit below 1, or a hard word limit below 1 or above its word limit
- **THEN** defining it raises an error

### Requirement: The format wording comes from the case pack
Each section's label and instruction SHALL be the case pack's wording, word for word.

#### Scenario: Every instruction appears in the pack
- **WHEN** each section of both formats is rendered as "{label}: {instruction}"
- **THEN** that text appears verbatim in `docs/case-pack.md`

### Requirement: The fake client answers in the requested format
When given an answer format, the fake client SHALL reply with every section of that format, in order, each starting on its own line with its label and a colon, and respecting the format's counts, word limits and sentence limits, so that its reply reads back with no errors and no warnings. The reply SHALL stay marked as simulated, in a place where the marker breaks no limit, and SHALL name no model. The real client SHALL ignore the format and send no response-format request.

#### Scenario: Fake advocate answer
- **WHEN** the fake client is asked for an answer in the advocate format
- **THEN** the reply has the five labels at the start of lines, in order, the Position is one sentence, the Argument section has 3 numbered points, the Closing has at most 120 words, and the reply contains the simulated marker and no model id

#### Scenario: Fake judge answer
- **WHEN** the fake client is asked for an answer in the judge format
- **THEN** the reply's first line is "Verdict: " followed by exactly one of the allowed verdicts, the Reasons section has between 2 and 4 numbered reasons, and fake judges with different models do not all give the same verdict

#### Scenario: Fake answers always read back cleanly
- **WHEN** the fake client answers in each format for 200 different model names
- **THEN** every reply reads back with checked data, no errors and no warnings, and the judge replies include both allowed verdicts

#### Scenario: Real client ignores the format
- **WHEN** the real client builds a request with an answer format given
- **THEN** the request body contains no "response_format" field
