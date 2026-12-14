# Spec Delta

## MODIFIED Requirements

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

## ADDED Requirements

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
