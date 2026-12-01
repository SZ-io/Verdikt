# prompts Specification

## Purpose

Defines what each advocate and judge is told: their role and profile, the case file, the evidence they may use, how a judge relates to the thinker behind the profile, and how every change to prompt text is versioned.

## Requirements

### Requirement: Prompts render the case file from the case data
Every advocate and judge prompt SHALL contain the case ID and title, the source, defendant, deceased and what happened, every agreed fact in order, the question, the open questions, the evidence rules and the "not allowed as evidence" text, all word for word from the case data.

#### Scenario: Advocate sees the case file
- **WHEN** any advocate's prompt is built for any turn
- **THEN** its system message contains "TRB-JS-001: The killing of Daenerys Targaryen", the defendant, what happened, the question, each of the 8 agreed facts, each open question and each evidence rule

#### Scenario: Judge sees the case file and the note to the judges
- **WHEN** any judge's prompt is built
- **THEN** its system message contains the same case file and the pack's note to the judges

#### Scenario: Advocates do not get the note to the judges
- **WHEN** any advocate's prompt is built
- **THEN** it does not contain the note to the judges

### Requirement: Each advocate sees only their own structured profile
An advocate's prompt SHALL contain their own role line and all nine labeled profile parts, each under its label. It SHALL NOT contain any part of another advocate's profile.

#### Scenario: Own profile, labeled
- **WHEN** an advocate's prompt is built
- **THEN** it contains their role line and each profile part, preceded by its label (for example "Must admit:")

#### Scenario: No other advocate's profile
- **WHEN** an advocate's prompt is built
- **THEN** it does not contain any other advocate's task, background or must-admit text

### Requirement: Advocates argue their assigned side honestly
An advocate's prompt SHALL tell them to argue the side their task assigns, honestly: state the strongest point against them fairly and answer it, admit everything their profile says to admit, and name a real doubt. It SHALL NOT tell them they may change position.

#### Scenario: Honest-advocate rule present
- **WHEN** any advocate's prompt is built
- **THEN** it says to argue the side the task assigns, to state and answer the strongest point against them, to admit what the profile says to admit, and to name a real doubt

#### Scenario: No change-of-position rule
- **WHEN** any advocate's prompt is built
- **THEN** it contains neither "change your position" nor "does not fix an opinion"

### Requirement: Prompts state the pack's evidence rule
Every advocate and judge prompt SHALL state that the only evidence is the agreed facts and the HBO series up to Season 8, Episode 6; that Jon is judged by what he could know at the time; that every guess or "what if" is labeled as a guess; and that novels, interviews, fan theories and criminal law are not evidence. No prompt SHALL tell a model to ignore the TV series.

#### Scenario: Evidence rule in every prompt
- **WHEN** any advocate or judge prompt is built
- **THEN** it contains the pack's "What counts as evidence" text and the "not allowed as evidence" text, and an instruction to label every guess or "what if" as a guess

#### Scenario: Old outside-knowledge rule is gone
- **WHEN** any advocate or judge prompt is built
- **THEN** it does not contain "Ignore anything you may remember"

### Requirement: Judges follow a profile drawn from a thinker's books, without impersonating the thinker
A judge's prompt SHALL say the judge follows principles drawn from three books by the thinker, is not that thinker, does not speak for them, and must not predict, claim or imply how the thinker would have decided. It SHALL contain the judge's label, main focus, each book with its takeaway, the five questions, what matters most, limits and ruling.

#### Scenario: Not the thinker
- **WHEN** a judge's prompt is built
- **THEN** it contains "You are not {thinker}" and "Do not predict, claim or imply how {thinker} would have decided", and does not contain "judicial method" or "published opinions"

#### Scenario: Whole profile present
- **WHEN** a judge's prompt is built
- **THEN** it contains the judge's label, main focus, all three book titles and takeaways, all five questions, what matters most, limits and ruling

### Requirement: Each judge sees only their own profile and is never told who should win
A judge's prompt SHALL NOT contain another judge's label, thinker or main focus, and SHALL NOT favour either verdict. Judge prompts SHALL differ from each other only in the judge's profile.

#### Scenario: No other judge's profile
- **WHEN** a judge's prompt is built
- **THEN** it contains no other judge's label, thinker name or main focus

#### Scenario: Prompts differ only in the profile
- **WHEN** every judge prompt is built and each judge's own profile texts are removed from it
- **THEN** the remaining texts are identical

### Requirement: Prompts support the current turns
Prompts SHALL support an advocate's opening statement, a reply in an exchange round with a round number, and a closing statement, and a judge's opinion as one JSON object with "justified" or "not_justified" and reasons. Every speech in the transcript SHALL sit in its own block set by the code, with tag-like text neutralised.

#### Scenario: Existing turns still build
- **WHEN** an advocate's prompt is built for an opening, a reply in round 2 of 3, and a closing, and a judge's prompt is built with a transcript
- **THEN** each builds, the reply names "round 2 of 3", and the judge prompt asks for the JSON opinion format

#### Scenario: Transcript protections hold
- **WHEN** a speech contains a forged speech tag or an instruction
- **THEN** it stays inside its own speech block, neutralised, as before

### Requirement: Every change to prompt text needs a new prompt version
The prompt version SHALL be "v3". A recorded fingerprint of every rendered prompt, for this case, for the case without the deceased and for a single judge, SHALL match the current version. Any change to the rendered text SHALL fail a test until the version is bumped.

#### Scenario: Version is v3
- **WHEN** the prompt version is read
- **THEN** it is "v3"

#### Scenario: Fingerprints match the version
- **WHEN** the fingerprints of all rendered prompts are computed for the three rosters
- **THEN** they equal the fingerprints recorded for "v3"

### Requirement: No prompt names a model or uses banned words
No prompt SHALL contain a model id or the word "tribunal".

#### Scenario: Clean prompts
- **WHEN** every advocate and judge prompt is built
- **THEN** none contains a configured model id, anything shaped like a model id, or "tribunal" in any case
