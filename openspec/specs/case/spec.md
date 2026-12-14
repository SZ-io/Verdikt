# case Specification

## Purpose

Holds the one canonical case the app hears, copied faithfully from the official case pack, so every prompt, page and test works from the same facts, rules and profiles.

## Requirements

### Requirement: The case pack is the single source of the case
The system SHALL take every case text from `docs/case-pack.md`, word for word, with one named exception: each speaker's public `description`, written for visitors and never sent to a model. The old draft dossier SHALL no longer exist in the repository.

#### Scenario: Every stored text appears in the case pack
- **WHEN** every text string in the case data is collected, except code-only keys and the `description` field
- **THEN** each one is non-empty and appears verbatim in `docs/case-pack.md`

#### Scenario: Only the description is exempt
- **WHEN** the fields the pack-match check skips are listed
- **THEN** they are the code-only keys and the field named `description`, and no other field

#### Scenario: The draft dossier is gone
- **WHEN** the repository is checked for `docs/case-dossier.md`
- **THEN** the file does not exist

### Requirement: The charge sheet matches the pack
The case SHALL record the pack's charge sheet: case ID, title, source, defendant, deceased, what happened, question, the allowed verdicts and the type of judgment.

#### Scenario: Charge sheet values
- **WHEN** the charge sheet is read
- **THEN** the case ID is "TRB-JS-001", the title is "The killing of Daenerys Targaryen", the defendant is "Jon Snow (Aegon Targaryen)" and the deceased is "Daenerys Targaryen"

#### Scenario: Exactly two allowed verdicts
- **WHEN** the allowed verdicts are read
- **THEN** they are exactly "JUSTIFIED" and "NOT JUSTIFIED", in that order

### Requirement: The agreed facts are complete and canonical
The case SHALL hold the pack's eight agreed facts in the pack's order. Facts SHALL never be added, dropped, reordered or randomized.

#### Scenario: Eight facts in order
- **WHEN** the agreed facts are read
- **THEN** there are exactly 8, and the first begins "Daenerys had claimed the Iron Throne" and the last begins "Earlier, Daenerys had freed enslaved people"

### Requirement: Open questions, note and evidence rules are stored
The case SHALL hold the pack's six open questions, its note to the judges, its five rules for using evidence, its "not allowed as evidence" text and its "What counts as evidence" text.

#### Scenario: Counts of open questions and evidence rules
- **WHEN** the open questions and evidence rules are read
- **THEN** there are 6 open questions and 5 evidence rules

#### Scenario: Evidence texts are present
- **WHEN** the note to the judges, the "not allowed as evidence" text and the "What counts as evidence" text are read
- **THEN** each is non-empty and appears verbatim in the case pack

### Requirement: The "About the judges" text replaces the disclaimer
The case SHALL carry the pack's "About the judges" text as its notice that the judges do not pretend to be the thinkers. It SHALL NOT carry any other disclaimer.

#### Scenario: About-the-judges text
- **WHEN** the case's notice about the judges is read
- **THEN** it begins "Each judge profile turns ideas from specific books into working rules"

### Requirement: Texts the pack reserves for later changes are not stored
The case SHALL NOT store the pack's Purpose text, its Sequence text, or its required advocate and judge output lists.

#### Scenario: No Purpose, Sequence or output-list text
- **WHEN** every text string in the case data is collected
- **THEN** none contains "Tribunal", "Run each of the four advocates separately", "Required advocate output" or "Required judge output"

### Requirement: Four advocates in two seats with structured profiles
The case SHALL hold four advocates in the pack's order: Jon Snow and Tyrion Lannister for the defense, Daenerys Targaryen and Grey Worm for the prosecution. Each profile SHALL hold the pack's role line and its nine labeled parts: task, background, values, key evidence to stress, how to argue, must admit, blind spots, tone and must not.

#### Scenario: Roster and seats
- **WHEN** the advocates are read
- **THEN** there are 4, two per seat, with unique keys, and Daenerys Targaryen is recorded as the deceased

#### Scenario: Every profile part is filled
- **WHEN** any advocate's profile is read
- **THEN** its role line and all nine labeled parts are non-empty

### Requirement: Three judge profiles based on Kant, Mill and Arendt
The case SHALL hold three judge profiles in the pack's order: "Judge A — Duty and Right" (Kant), "Judge B — Harm and Liberty" (Mill) and "Judge C — Power and Responsibility" (Arendt). Each SHALL hold its label, thinker, main focus, exactly three books with what the judge takes from each, exactly five questions, what matters most, limits and ruling.

#### Scenario: Judge labels and thinkers
- **WHEN** the judges are read
- **THEN** there are 3, with thinkers Kant, Mill and Arendt in that order, and keys unique across all advocates and judges

#### Scenario: Books and questions per judge
- **WHEN** any judge profile is read
- **THEN** it has exactly 3 books, each with a non-empty title and takeaway, and exactly 5 questions

### Requirement: Case data is immutable
The case data SHALL be read-only at runtime.

#### Scenario: Assignment is refused
- **WHEN** code tries to assign a new value to a field of the case
- **THEN** the assignment raises an error, and the case's lists are tuples

### Requirement: Only the case module names the case and its people
No source module other than the case module SHALL contain a real person's name from the case (advocates, defendant, deceased, thinkers) or the case title. Names SHALL be compared as whole words with punctuation stripped. Judge labels SHALL NOT count as names.

#### Scenario: No names outside the case module
- **WHEN** every source module other than the case module is scanned
- **THEN** none contains, as a whole word, any part of a person's name (for example "Jon", "Aegon", "Targaryen", "Kant", "Mill", "Arendt"), and none contains the case title

#### Scenario: Labels are not names
- **WHEN** the banned name parts are computed
- **THEN** they include "Aegon" and "Targaryen" without parentheses, and do not include "Judge", "A", "Duty" or "and"

### Requirement: The home page shows the charge sheet
The home page SHALL show the case ID, the title, the "About the judges" text, the defendant, the deceased, what happened, every agreed fact and the question. After them it SHALL have the start form (mode only), a start button hidden until the page's script shows it, and a `<noscript>` notice that starting a hearing needs JavaScript. It SHALL NOT say that hearings are unavailable.

#### Scenario: Charge sheet on the home page
- **WHEN** a visitor opens `/`
- **THEN** the response is 200 and contains the case ID, title, about-the-judges text, defendant, deceased, what happened, each of the 8 agreed facts and the question, HTML-escaped

#### Scenario: The start form follows the charge sheet
- **WHEN** a visitor opens `/`
- **THEN** the start form comes after the question, its start button carries the hiding class, the page has the `<noscript>` notice, and the text "Hearings are not available yet." does not appear

### Requirement: Each speaker has a public description
Each advocate and each judge SHALL hold a `description`: one or two sentences for visitors that state only facts the case pack states, give no hint of a verdict and are not written as instructions. It SHALL share no wording with an advocate's "Must admit", "Blind spots" or "Must not" text.

#### Scenario: Every speaker has one
- **WHEN** the four advocates and the three judges are read
- **THEN** each has a non-empty description of at most two sentences

#### Scenario: No wording from the instruction lines
- **WHEN** each advocate's description is compared with that advocate's must admit, blind spots and must not texts
- **THEN** they share no run of six or more consecutive words

### Requirement: A description is never sent to a model
No advocate, judge or repair prompt SHALL contain any speaker's description, so adding or changing a description SHALL NOT change the prompt text or need a new `PROMPT_VERSION`.

#### Scenario: Not in any prompt
- **WHEN** every advocate, judge and repair message of a hearing is rendered
- **THEN** none contains any speaker's description

#### Scenario: Prompt fingerprints unchanged
- **WHEN** the prompt fingerprints are computed after the descriptions are added
- **THEN** they equal the recorded fingerprints of the current `PROMPT_VERSION`
