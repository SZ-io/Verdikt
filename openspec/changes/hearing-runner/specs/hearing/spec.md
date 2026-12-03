# Spec Delta

## MODIFIED Requirements

### Requirement: Advocates, then judges, each speaker isolated
A hearing SHALL take the model client and a drawn lineup from its caller. It SHALL run every advocate in parallel, each given only its own argument messages. It SHALL run the judges, in parallel, only after every advocate has a valid argument. A judge SHALL be given the case file and every argument, never another ruling. No state SHALL carry from one hearing to the next.

#### Scenario: Advocates get only their own messages
- **WHEN** a hearing runs with a recording fake client
- **THEN** each advocate's first call has exactly the messages the prompts build for that advocate, and no call to an advocate contains an argument tag

#### Scenario: Judges come after every argument
- **WHEN** a hearing runs with a recording fake client
- **THEN** no judge is called before all four advocates' last calls have been made, and each judge's messages contain one argument block per advocate

#### Scenario: Advocates run at the same time
- **WHEN** every advocate's model is held until a shared event is set, and the event is set only after all four advocates have been called
- **THEN** the hearing finishes

#### Scenario: Judges never see a ruling
- **WHEN** a hearing finishes in which each judge's model gives a valid ruling whose every section holds sentences found in no other judge's ruling
- **THEN** no judge ever sees another judge's ruling or verdict: a judge's first call has no line that is only an actual verdict ("Verdict: JUSTIFIED" or "Verdict: NOT JUSTIFIED"), no judge's call contains another judge's whole ruling, and no judge's call contains any sentence of another judge's ruling; the answer format's instruction line for the verdict is allowed

#### Scenario: A repaired judge sees only its own earlier reply
- **WHEN** a judge's first answer has a verdict line but is missing sections, its repair succeeds, and each judge's valid ruling holds sentences found in no other judge's ruling
- **THEN** its repair call contains its own earlier reply, any line in its calls that is only an actual verdict comes from that reply, and no other judge's whole ruling and no sentence of another judge's ruling appears in any of its calls

#### Scenario: Two hearings share nothing
- **WHEN** two hearings run one after the other with the same seed, the same client and freshly drawn lineups
- **THEN** both give the same arguments and rulings, and the second hearing's calls contain nothing from the first
