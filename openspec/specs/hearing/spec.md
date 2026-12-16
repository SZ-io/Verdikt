# hearing Specification

## Purpose

Runs one hearing of the case from a drawn lineup. The advocates argue separately, then the judges rule separately. The engine handles each failure with a repair, a spare or a stop, and produces a full record and progress events.

## Requirements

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

### Requirement: Each judge reads the arguments in a seeded order
Each judge SHALL read the arguments in an order that depends only on the hearing's seed and the judge's key. Each order SHALL contain every advocate exactly once, and SHALL be recorded for that judge.

#### Scenario: Same seed, same orders
- **WHEN** two hearings run with the same seed
- **THEN** each judge reads the arguments in the same order in both, and the order is recorded for that judge

#### Scenario: The order is the judge's own
- **WHEN** a hearing runs
- **THEN** the argument blocks in each judge's messages follow that judge's recorded order, and that order is a permutation of the advocates

#### Scenario: Independent of the lineup
- **WHEN** two hearings with the same seed run in multi mode and in single mode
- **THEN** each judge's order is the same in both

### Requirement: One repair on the same model, then a spare, at most two models
An unreadable answer SHALL get one repair request on the same model, built from that speaker's messages and that reply only. A failed call, or an answer still unreadable after the repair, SHALL move the speaker to a spare, which starts again from the original messages. A speaker SHALL use at most two models. An answer with warnings only SHALL be accepted.

#### Scenario: Repair succeeds
- **WHEN** an advocate's model first replies with an answer missing a section, then with a valid answer
- **THEN** the second call to that model holds the original messages, the broken reply and a repair request, and the repaired answer is that advocate's argument

#### Scenario: Repair fails, the spare succeeds
- **WHEN** an advocate's model replies with broken answers twice
- **THEN** one switch is recorded for that advocate, and the spare's first call holds exactly the original messages

#### Scenario: A call error goes straight to a spare
- **WHEN** a judge's model fails with a provider failure
- **THEN** no repair is requested for it, one switch is recorded with the failure kind as its reason, and the spare's answer is that judge's ruling

#### Scenario: Never a third model
- **WHEN** an advocate's first model and its spare both fail
- **THEN** that advocate has no valid argument, at most four calls were made for it, and exactly one switch is recorded for it

#### Scenario: Warnings need no repair
- **WHEN** a judge's answer has warnings but no errors
- **THEN** it is accepted with its warnings, and no repair is requested

### Requirement: The failure kind decides between a spare and a stop
An `auth` or `credit` failure SHALL stop the hearing at once, with no spare. Every other failure kind SHALL allow a spare. When no spare is left in the lineup, the speaker SHALL be treated as having reached the two-model cap.

#### Scenario: Auth or credit stops the hearing
- **WHEN** an advocate's model fails with an `auth` (or a `credit`) failure
- **THEN** the hearing fails with that kind as its reason, and no switch is recorded for that advocate

#### Scenario: Every other kind allows a spare
- **WHEN** a speaker's model fails with `transient`, `provider`, `incomplete` or `bad_request`
- **THEN** that speaker moves to a spare

#### Scenario: No spare left
- **WHEN** in single mode with two listed models, a judge fails on both
- **THEN** that judge's ruling is "not given" and the hearing finishes

#### Scenario: Spares used up by others
- **WHEN** in multi mode more advocates fail than the representative pool has spares
- **THEN** an advocate left without a spare has no valid argument, and the hearing fails

### Requirement: An advocate without an argument fails the hearing; a judge without a ruling is not given
An advocate with no valid argument SHALL fail the hearing, and no judge SHALL be called. A judge with no valid ruling SHALL count as "not given", and the hearing SHALL finish with the count. A hearing that fails during the judges SHALL keep the rulings already done and SHALL have no count.

#### Scenario: An advocate fails
- **WHEN** an advocate's first model and its spare both give broken answers after their repairs
- **THEN** the hearing fails, the reason names that advocate, no judge is called, and there is no count

#### Scenario: A judge fails
- **WHEN** one judge's first model and its spare both fail
- **THEN** the hearing finishes, that judge's ruling is "not given", and the count shows 1 not given

#### Scenario: Auth during the judges
- **WHEN** one judge has finished its ruling and another judge's model fails with an `auth` failure
- **THEN** the hearing fails, the finished ruling stays in the record, and there is no count

### Requirement: Failed and cancelled attempts are recorded and closed
A failed attempt's text SHALL never reach a judge or the final answer, and its usage SHALL be counted, as unknown when none was reported. When the hearing stops, every speaker still running SHALL be cancelled at once and its open model stream closed. Its attempt SHALL be recorded as cancelled, with usage unknown. Every stream SHALL be closed when its attempt ends.

#### Scenario: Text from a failed call is discarded
- **WHEN** a judge's model streams some text, then fails with usage reported
- **THEN** that text is not in the judge's ruling, and the failed attempt's tokens and cost are in the speaker's and the hearing's totals

#### Scenario: No usage reported
- **WHEN** a model fails without reporting usage
- **THEN** that attempt's usage is unknown, and the hearing's total cost is marked incomplete

#### Scenario: Running speakers are cancelled
- **WHEN** one advocate's model is held and another advocate fails for good
- **THEN** the hearing fails without waiting for the held advocate, the held advocate's attempt is recorded as cancelled with usage unknown, and its stream has been closed

#### Scenario: Finished answers are kept
- **WHEN** the hearing fails after some advocates have finished
- **THEN** their checked arguments stay in the record

### Requirement: The hearing record
A hearing SHALL return one record: status and failure reason; mode, seed and prompt version; each speaker's starting and final model and every switch; every attempt (model, first try or repair, outcome, failure kind or problems, usage, latency); every answer, checked and raw; each judge's argument order; tokens and cost per speaker and in total; and the count. It SHALL convert to plain data and back.

#### Scenario: A finished hearing
- **WHEN** a hearing with no failures finishes
- **THEN** the record has status finished, the lineup's mode and seed, the current prompt version, four checked arguments, three checked rulings, seven speakers with one attempt each, and the count labeled "Count of rulings (not the court's verdict)"

#### Scenario: Switches and repairs are recorded
- **WHEN** one speaker needs a repair and another switches to a spare
- **THEN** the record shows the repair attempt and the switch with old model, new model and reason, and a single-mode hearing with a switch says "single-model with substitution"

#### Scenario: Round trip
- **WHEN** a record is turned into plain data and read back
- **THEN** it equals the original

#### Scenario: Never one merged verdict
- **WHEN** a hearing finishes
- **THEN** the record holds each judge's verdict separately and the count, and no single overall verdict

### Requirement: Progress is reported through events that never wait
A hearing SHALL report its progress by calling the caller's event function, one event at a time, and SHALL never wait on it. The events SHALL cover: hearing started, attempt started, live text, attempt finished or failed, repair requested, switch, argument or ruling done, count, and hearing finished or failed. Live text SHALL carry its speaker and attempt number. An event function that raises SHALL not stop the hearing.

#### Scenario: The order of events
- **WHEN** a hearing with no failures finishes
- **THEN** the first event is "hearing started", the last is "hearing finished" carrying the record, and for each speaker "attempt started" comes before its text, which comes before "attempt finished"

#### Scenario: Text of a failed attempt can be discarded
- **WHEN** a speaker's attempt 1 streams text and then fails
- **THEN** an "attempt failed" event for attempt 1 follows that text, and the speaker's next text carries attempt 2

#### Scenario: The live text adds up
- **WHEN** a hearing finishes
- **THEN** joining each accepted attempt's text events gives that speaker's raw answer

#### Scenario: A broken event function
- **WHEN** the event function raises on every call
- **THEN** the hearing still finishes with the same record

### Requirement: A full hearing runs offline for free
A demo command SHALL run one full hearing with the fake client and the default demo settings, with no key, no network and no cost. It SHALL print each argument and ruling, the switches and the count with its label. An option SHALL make it show a repair and a switch.

#### Scenario: The demo runs
- **WHEN** the hearing demo runs without a key
- **THEN** it prints four arguments, three rulings and the count with its label, and makes no network request

#### Scenario: The demo shows failures
- **WHEN** the hearing demo runs with its failures option
- **THEN** it prints a repair request and a switch, and the hearing still finishes

### Requirement: Events only grow
Changes to the events a reader can receive, the hearing's 12 and the runner's "hearing stopped", SHALL only add: a new event type, or a new field that has a default, at any depth of an event's data. No type or field SHALL be renamed or removed. A pinned list of every type and field path SHALL be checked by a test, so stored and older readers keep working.

#### Scenario: Nothing pinned is removed
- **WHEN** the event types and field paths are read from the current event models
- **THEN** every type and every field path in the pinned list is still there, including "hearing stopped"

#### Scenario: A new field has a default
- **WHEN** an event model has a field path that is not in the pinned list
- **THEN** that field has a default, so data written without it still reads back

#### Scenario: The pinned list covers every type
- **WHEN** the pinned list is read
- **THEN** it holds exactly 13 event types: the hearing's 12 and "hearing stopped"

### Requirement: Usage records the client's attempts
Each usage in the hearing record and its events SHALL hold `client_attempts`: how many times the model client sent the request for that one call, its own retries included. Its latency SHALL be the one the client reported for the attempt that answered. Usage saved without `client_attempts` SHALL read back with 1.

#### Scenario: Usage records the client's attempts
- **WHEN** a hearing runs with the fake client
- **THEN** every usage in the record and its events has `client_attempts` 1

#### Scenario: Usage saved without client_attempts still reads back
- **WHEN** a usage record written as plain data without `client_attempts` is read back
- **THEN** it reads back with `client_attempts` 1

### Requirement: An advocate's done event carries its accepted argument
The "argument done" event SHALL carry an optional answer, absent by default. When the argument is given, the answer SHALL be the accepted, checked argument in the advocate format's sections, equal to the record's checked argument. When it is not given, the answer SHALL be absent. Reading events back SHALL check the answer by the same rules as a checked argument, and an event without one SHALL still read back.

#### Scenario: A given argument carries its answer
- **WHEN** a hearing with no failures finishes
- **THEN** each advocate's "argument done" event has given true and an answer with a position, three argument points, a strongest point against, a doubt and a closing, equal to that speaker's checked argument in the record

#### Scenario: An argument not given carries none
- **WHEN** an advocate's answer is still unreadable after its repair and the hearing fails
- **THEN** that advocate's "argument done" event has given false and no answer

#### Scenario: The answer survives the JSON round trip
- **WHEN** an "argument done" event with an answer is written as JSON and read back
- **THEN** the event read back equals the one written

#### Scenario: An older event without the answer still reads back
- **WHEN** the JSON of an "argument done" event written without the answer field is read back
- **THEN** it reads back with no answer

#### Scenario: A broken answer is refused on reading
- **WHEN** the JSON of an "argument done" event whose answer has two argument points, or a missing section, or an unknown section, is read back
- **THEN** reading it fails with a validation error

### Requirement: An unknown cost never loses an answer
An answer whose call reports its token counts but an unknown cost SHALL be kept and checked like any other, with no repair, retry or switch because of the cost (B23). Its usage SHALL hold the token counts and a cost of null. The speaker's and the hearing's cost totals SHALL add up the known costs only, and SHALL be marked incomplete.

#### Scenario: A good answer with an unknown cost
- **WHEN** one advocate's call answers well but reports an unknown cost, and every other call reports 0.01
- **THEN** that argument is given in one attempt with no switch, the hearing finishes, its token totals include that call, its total cost is the sum of the other calls, and the cost is marked incomplete for that advocate and the hearing

#### Scenario: Plain data and back
- **WHEN** the record of that hearing is turned into plain data and read back
- **THEN** the two are equal, and that attempt's cost is null
