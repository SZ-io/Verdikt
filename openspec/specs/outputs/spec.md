# outputs Specification

## Purpose

Defines, in one place, the answer formats advocates and judges must follow, so the prompts, the token ceilings, the fake client and later the checker all work from the same sections, wording and limits.

## Requirements

### Requirement: One definition per answer format
The system SHALL define the advocate format and the judge format once each. Each SHALL be an ordered list of sections, and each section SHALL have a key, a label, an instruction, a word limit and, where the pack gives one, a count. The token ceilings for the argument and ruling turns SHALL be worked out from these limits.

#### Scenario: Advocate sections in order
- **WHEN** the advocate format is read
- **THEN** its labels are, in order: "Position", "Argument", "Strongest point against you", "Doubt", "Closing"; "Argument" has a count of exactly 3; "Closing" has a word limit of 120

#### Scenario: Judge sections in order
- **WHEN** the judge format is read
- **THEN** its labels are, in order: "Verdict", "Main principle", "Reasons", "Strongest objection", "Doubt"; "Reasons" has a count of at least 2 and at most 4; the verdict's allowed values equal the case's allowed verdicts

#### Scenario: Limits drive the token ceilings
- **WHEN** a section's word limit or count is changed
- **THEN** the format's total word limit and the token ceiling of its turn change with it, and the advocate total is 560 words

### Requirement: The format wording comes from the case pack
Each section's label and instruction SHALL be the case pack's wording, word for word.

#### Scenario: Every instruction appears in the pack
- **WHEN** each section of both formats is rendered as "{label}: {instruction}"
- **THEN** that text appears verbatim in `docs/case-pack.md`

### Requirement: The fake client answers in the requested format
When given an answer format, the fake client SHALL reply with every section of that format, in order, each starting on its own line with its label and a colon, and respecting the format's counts and word limits. The reply SHALL stay marked as simulated and SHALL name no model. The real client SHALL ignore the format and send no response-format request.

#### Scenario: Fake advocate answer
- **WHEN** the fake client is asked for an answer in the advocate format
- **THEN** the reply has the five labels at the start of lines, in order, the Argument section has 3 numbered points, the Closing has at most 120 words, and the reply contains the simulated marker and no model id

#### Scenario: Fake judge answer
- **WHEN** the fake client is asked for an answer in the judge format
- **THEN** the reply's first line is "Verdict: " followed by exactly one of the allowed verdicts, the Reasons section has between 2 and 4 numbered reasons, and fake judges with different models do not all give the same verdict

#### Scenario: Real client ignores the format
- **WHEN** the real client builds a request with an answer format given
- **THEN** the request body contains no "response_format" field
