## ADDED Requirements

### Requirement: A simulated argument argues its own side
Given a demo voice and the advocate format, the fake client SHALL answer only with sentences written for that voice's side and for the section they appear in. The Position SHALL say that the killing was justified for the defense, and that it was not justified for the prosecution. The sentences SHALL stay general: they name nobody from the case.

#### Scenario: Each side keeps to its own sentences
- **WHEN** the fake client answers in the advocate format for every voice and 200 different model names
- **THEN** every sentence comes from that side's sentences for that section, and every reply reads back with no errors and no warnings

### Requirement: No advocate sentence shows twice in a demo hearing
Each side's sentences SHALL be split between its two advocates, with none in both halves and enough in each half for every section. Within one argument no sentence SHALL repeat.

#### Scenario: A whole hearing
- **WHEN** unscripted demo hearings run with 50 seeds in multi-model mode and in single-model mode
- **THEN** in each hearing no sentence appears twice across the four accepted arguments

### Requirement: A simulated ruling does not repeat itself
Within one simulated ruling no sentence SHALL repeat, whatever its number of reasons. The judges' sentences SHALL be neutral, so they fit either verdict. Two judges MAY use the same sentence.

#### Scenario: No repeats in a ruling
- **WHEN** the fake client answers in the judge format for 200 different model names
- **THEN** no reply holds the same sentence twice, every reply reads back with no errors and no warnings, and both verdicts occur
