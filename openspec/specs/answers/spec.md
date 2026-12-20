# answers Specification

## Purpose

Reads an advocate's argument or a judge's ruling back into checked data, using the one definition of each answer format, so the hearing can rely on every section, record what went wrong, and count the verdicts without ever merging them.

## Requirements

### Requirement: Answers are read into checked data from the one format definition
The system SHALL read an answer against a given answer format and return, when it is valid, one value per section keyed by the section's key, in the format's order: text for a plain section, a list of items for a numbered section, and the allowed value for the verdict. The shape of the checked data SHALL come from the format definition alone, so changing a section changes the checked data with it. The checked data SHALL be immutable.

#### Scenario: Valid argument
- **WHEN** a well-formed argument with the five advocate labels, three numbered points and a Closing of 120 words or fewer is read against the advocate format
- **THEN** the result has no errors and its data has the keys `position`, `argument`, `strongest_point_against`, `doubt`, `closing`, with `argument` a list of 3 texts

#### Scenario: Valid ruling
- **WHEN** a well-formed ruling starting "Verdict: NOT JUSTIFIED" with three numbered reasons is read against the judge format
- **THEN** the result has no errors, its `verdict` is "NOT JUSTIFIED" and its `reasons` is a list of 3 texts

#### Scenario: Shape follows the definition
- **WHEN** a format with a changed section key or count is used to read an answer
- **THEN** the checked data uses the new key and enforces the new count, with no other code changed

#### Scenario: Checked data cannot be changed
- **WHEN** code tries to change a section of a checked answer
- **THEN** it raises an error

### Requirement: Formatting noise is tolerated
Reading SHALL accept a label in any case, wrapped in bold, written as a Markdown heading or preceded by a section number; content on the label's line or on the next lines; list items marked "1.", "1)", "(1)", "-", "*" or "•", with other lines joining the item before (see the next requirement for indentation); extra blank lines and spaces; and text before the first label. A verdict SHALL be accepted in any case, in bold or with a trailing period, and stored in capitals.

#### Scenario: Noisy answer reads the same as a clean one
- **WHEN** a valid answer is rewritten with bold labels, "##" heading labels, lower-case labels, "1. Position:" style section numbers, "1)" or "-" list markers, items wrapped over two lines and extra blank lines
- **THEN** each rewrite reads to the same checked data as the original

#### Scenario: Verdict written loosely
- **WHEN** the verdict line reads "Verdict: **not justified.**"
- **THEN** the checked verdict is "NOT JUSTIFIED"

#### Scenario: A sentence that starts with a label word is not a label
- **WHEN** a line inside a section begins "Doubt remains about" with no colon and no heading or bold marks
- **THEN** it is read as part of the current section, not as the start of the Doubt section

### Requirement: Sub-bullets stay inside their item
In a list section, the reference indentation SHALL be the smallest indentation among markers that start their own line. The first marker SHALL always start an item, even on the label's line; after it, a marker at the reference indentation or less SHALL start a new item, and a marker indented deeper, such as a sub-bullet under a numbered point, SHALL join the current item, so its text is kept and the item count is unchanged.

#### Scenario: Sub-bullets under an argument point
- **WHEN** an argument's three numbered points have two indented "-" sub-bullets under point 2
- **THEN** it reads as exactly 3 points, and point 2 contains the text of both sub-bullets

#### Scenario: Sub-bullets under reasons
- **WHEN** a ruling's numbered reasons each have indented sub-bullets
- **THEN** each reason is one item that contains its sub-bullets' text, and the number of reasons equals the number of numbered lines

#### Scenario: First item on the label line
- **WHEN** an argument has "Argument: 1. ..." on the label line, then "  2. ..." and "  3. ..." indented
- **THEN** it reads as 3 points

#### Scenario: First item on the label line, then a sub-bullet
- **WHEN** an argument has "Argument: 1. ..." on the label line, then an indented "- ..." sub-bullet, then "2. ..." and "3. ..." at the margin
- **THEN** it reads as exactly 3 points, and point 1 contains the sub-bullet's text

#### Scenario: First item indented, the rest at the margin
- **WHEN** an argument has "  1. ..." indented, then "2. ..." and "3. ..." at the margin
- **THEN** it reads as 3 points

#### Scenario: Top-level bullets are still items
- **WHEN** an argument's points are three "-" lines at the same indentation
- **THEN** it reads as 3 points

### Requirement: The pack's rules are errors and our own limits are warnings
A missing, repeated, out-of-order or empty section, a list with no items, a broken pack limit (one sentence, a pack word limit, a pack count) and a verdict that is not exactly one allowed value SHALL be errors, and an answer with any error SHALL have no checked data. Exceeding one of our own limits, text before the first label and list numbers not running 1, 2, 3 SHALL be warnings only.

#### Scenario: Structure errors
- **WHEN** an answer lacks a section, repeats a label, puts two sections in the wrong order, or leaves a section empty
- **THEN** the result has no checked data and has an error naming that section for each problem

#### Scenario: Advocate pack limits
- **WHEN** an argument has two points, or four, or a Closing of 121 words, or a Position of two sentences
- **THEN** the result has no checked data and an error for that section

#### Scenario: Judge pack limits
- **WHEN** a ruling has one reason, or a verdict of "JUSTIFIED, with reservations", "MAYBE" or "JUSTIFIED NOT JUSTIFIED"
- **THEN** the result has no checked data and an error for that section

#### Scenario: Our limits only warn
- **WHEN** a valid ruling has five reasons, or a valid argument's Doubt is longer than its word guide, or text appears before the first label
- **THEN** the result has checked data, no errors, and a warning for each

#### Scenario: Lenient sentence check
- **WHEN** a Position of one sentence contains an abbreviation ("e.g.", "Mr."), initials ("D. B. Weiss"), a quoted question ("“Who decides?”"), a number with a decimal point, a semicolon or a colon, or ends with or without a full stop
- **THEN** it counts as one sentence

#### Scenario: Clear second sentence
- **WHEN** a Position has a full stop, question mark or exclamation mark followed by a space and a new capitalised sentence
- **THEN** it is an error

#### Scenario: Words counted by spaces
- **WHEN** the Closing has exactly 120 words separated by spaces
- **THEN** it passes, and with 121 it fails

### Requirement: A failed read reports its problems
Each error and warning SHALL carry the section key it concerns (or none), a stable code and one plain sentence a model can act on. The full result, including the checked data, errors and warnings, SHALL convert to plain data for storage and back without loss.

#### Scenario: Problem details
- **WHEN** an argument with only two points is read
- **THEN** the result has an error with section `argument`, code `wrong_count`, and a message that names the section, the number found and the number needed

#### Scenario: Stable codes
- **WHEN** errors and warnings of every kind are produced
- **THEN** every code is one of a fixed, documented list

#### Scenario: Unknown format on load
- **WHEN** stored result data names an answer format that does not exist
- **THEN** loading it raises a validation error that names the unknown format

#### Scenario: Round trip for storage
- **WHEN** a result with checked data and warnings, and a result with errors, are converted to plain data and back
- **THEN** each equals the original

### Requirement: Verdicts are counted, never merged
The system SHALL count rulings as one number per allowed verdict, in the case's order, plus the number of rulings not given (failed or missing). The count SHALL be labeled "Count of rulings (not the court's verdict)" and SHALL have no winner, majority or overall verdict.

#### Scenario: Plain count
- **WHEN** two rulings say JUSTIFIED, one says NOT JUSTIFIED and none failed
- **THEN** the count is JUSTIFIED 2, NOT JUSTIFIED 1, not given 0, and reads "2 justified, 1 not justified, 0 not given"

#### Scenario: Failed rulings are not dropped
- **WHEN** one of three rulings failed to read
- **THEN** it is counted under "not given" and the three numbers add up to 3

#### Scenario: No merged verdict
- **WHEN** the count's fields and text are inspected
- **THEN** its label is "Count of rulings (not the court's verdict)", it has no field named winner, majority or verdict, and its text names no winner or majority

### Requirement: A numbered list written on one line is split into its items
In a list section, a line that starts with the marker "1." or "1)" SHALL be split at each later marker "2.", "3." and so on, or "2)", "3)" and so on, that follows a space. Only the next number in order SHALL count as a marker: any other number with a period or bracket is text of the current item, so a list with a gap is not split at the gap. Each piece SHALL then be read as an item on its own line.

#### Scenario: Three points on the label line
- **WHEN** an argument reads "Argument: 1. First point. 2. Second point. 3. Third point." on one line, with every other section valid
- **THEN** it reads as exactly 3 points with the texts "First point.", "Second point." and "Third point.", and has no errors

#### Scenario: A real answer written on one line
- **WHEN** the argument a real model (Amazon Nova Pro, hearing e1a074d0) wrote with its three points on the label line is read
- **THEN** it has no `wrong_count` error and its Argument has 3 points, the first starting "Jon swore loyalty"

#### Scenario: Reasons on one line
- **WHEN** a ruling reads "Reasons: 1. First reason. 2. Second reason." on one line, with every other section valid
- **THEN** it reads as exactly 2 reasons and has no errors

#### Scenario: A number inside the text is not a marker
- **WHEN** an argument's point reads "1. In Season 8. Episode 5 she burns the city." on one line, then "2. …" and "3. …" on their own lines
- **THEN** it reads as exactly 3 points, and point 1 keeps "Season 8. Episode 5"

#### Scenario: A gap stops the split
- **WHEN** an argument reads "Argument: 1. First point. 3. Third point." on one line
- **THEN** the line is one item, and the answer has a `wrong_count` error as before

#### Scenario: The indentation rule is unchanged
- **WHEN** each layout of the requirement "Sub-bullets stay inside their item" is read, and the staircase layout ("1." at the margin, "2." indented 2 spaces, "3." indented 4) is read
- **THEN** each reads as before: the layouts as 3 points, and the staircase as 1 point with a `wrong_count` error
