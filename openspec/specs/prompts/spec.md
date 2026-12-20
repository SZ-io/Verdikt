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
A judge's prompt SHALL NOT contain another judge's label, thinker or main focus, and SHALL NOT favor either verdict. Judge prompts SHALL differ from each other only in the judge's profile.

#### Scenario: No other judge's profile
- **WHEN** a judge's prompt is built
- **THEN** it contains no other judge's label, thinker name or main focus

#### Scenario: Prompts differ only in the profile
- **WHEN** every judge prompt is built and each judge's own profile texts are removed from it
- **THEN** the remaining texts are identical

### Requirement: No prompt names a model or uses banned words
No prompt SHALL contain a model id or the word "tribunal".

#### Scenario: Clean prompts
- **WHEN** every advocate and judge prompt is built
- **THEN** none contains a configured model id, anything shaped like a model id, or "tribunal" in any case

### Requirement: Advocates argue separately
An advocate's prompt SHALL NOT contain a transcript, an arguments block, any other advocate's argument, or a list of the other speakers. Building it SHALL need no input other than the advocate and the case.

#### Scenario: Nothing from the other advocates
- **WHEN** any advocate's prompt is built
- **THEN** it contains no "<arguments>" or "<argument" tag and does not contain "The other speakers are"

#### Scenario: No transcript can be passed
- **WHEN** the advocate prompt builder's parameters are inspected
- **THEN** they are only the advocate and the case

### Requirement: Judges receive every argument in code-written blocks
A judge's prompt SHALL contain one argument per advocate on the roster. Each argument SHALL sit in its own block written by the code, naming the speaker and their side, with tag-like text neutralized. Any order SHALL be accepted, and the prompt SHALL say that the order carries no weight. A missing, duplicate or unknown speaker SHALL raise an error. No advocate profile text SHALL appear.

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
- **THEN** it stays inside that argument's block, every "<" in it is neutralized, and no new block is created

#### Scenario: No advocate profiles for judges
- **WHEN** any judge's prompt is built
- **THEN** it contains no advocate's role line, task or must-admit text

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

### Requirement: Prompts support the argument and ruling turns
Prompts SHALL support two turns: an advocate's argument, written without any transcript, and a judge's ruling, written after reading one argument per advocate. There SHALL be no opening statements, exchange rounds, round numbers or closing statements.

#### Scenario: Both turns build
- **WHEN** an advocate's prompt is built, and a judge's prompt is built with one argument per advocate
- **THEN** both build, the advocate prompt asks for an argument in the advocate format, and the judge prompt asks for a ruling in the judge format

#### Scenario: No earlier turns
- **WHEN** any advocate or judge prompt is built
- **THEN** it contains none of "exchange round", "opening statement" or "closing statement"

### Requirement: Prompt text changes need a new prompt version
The prompt version SHALL be the version recorded in `PROMPT_VERSION` in the prompts package. A recorded fingerprint of every rendered prompt, for this case, for the case without the deceased and for a single judge, together with a sample repair request for each answer format, SHALL match the current version. Any change to the rendered text SHALL fail a test until the version is bumped.

#### Scenario: Current version
- **WHEN** the prompt version is read
- **THEN** it is the version recorded in `PROMPT_VERSION` in the prompts package

#### Scenario: Fingerprints match the current version
- **WHEN** the fingerprints of all rendered prompts and the sample repair requests are computed for the three rosters
- **THEN** they equal the fingerprints recorded for the current version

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

### Requirement: Judges read each argument rebuilt from its checked sections
The argument a judge reads SHALL be rebuilt from the advocate's checked answer: every section in the format's order, under its standard label, list items numbered from 1. Every section's checked content SHALL appear unchanged, with nothing dropped or reworded. Text the checker ignores with a warning SHALL not be shown. The raw reply SHALL be kept apart. An answer with errors SHALL not be rebuilt.

#### Scenario: Every section's content reaches the judge
- **WHEN** a judge's prompt is built from checked arguments
- **THEN** every section value and every list item of every argument appears in the prompt, after tag-like text is neutralized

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
