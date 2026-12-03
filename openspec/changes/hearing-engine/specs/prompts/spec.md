# Spec Delta

## ADDED Requirements

### Requirement: Judges read each argument rebuilt from its checked sections
The argument a judge reads SHALL be rebuilt from the advocate's checked answer: every section in the format's order, under its standard label, list items numbered from 1. Every section's checked content SHALL appear unchanged, with nothing dropped or reworded. Text the checker ignores with a warning SHALL not be shown. The raw reply SHALL be kept apart. An answer with errors SHALL not be rebuilt.

#### Scenario: Every section's content reaches the judge
- **WHEN** a judge's prompt is built from checked arguments
- **THEN** every section value and every list item of every argument appears in the prompt, after tag-like text is neutralised

#### Scenario: Standard labels and layout
- **WHEN** an answer written with bold labels, bullet markers and extra blank lines is checked and rebuilt
- **THEN** the rebuilt text has each label once, followed by a colon, in the format's order, with list items numbered 1, 2 and so on, and the same section content

#### Scenario: A clean answer is unchanged
- **WHEN** a fake client's answer in the advocate format is checked and rebuilt
- **THEN** the rebuilt text equals the reply

#### Scenario: Ignored text is not shown
- **WHEN** an answer has text before its first label
- **THEN** the rebuilt text does not contain that text, and the raw reply still does

#### Scenario: A broken answer cannot be rebuilt
- **WHEN** an answer with errors is rebuilt
- **THEN** it raises an error
