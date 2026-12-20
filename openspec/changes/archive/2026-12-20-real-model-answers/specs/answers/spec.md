# Spec Delta

## ADDED Requirements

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
