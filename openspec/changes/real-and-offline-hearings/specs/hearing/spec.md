# Spec Delta

## ADDED Requirements

### Requirement: An unknown cost never loses an answer
An answer whose call reports its token counts but an unknown cost SHALL be kept and checked like any other, with no repair, retry or switch because of the cost (B23). Its usage SHALL hold the token counts and a cost of null. The speaker's and the hearing's cost totals SHALL add up the known costs only, and SHALL be marked incomplete.

#### Scenario: A good answer with an unknown cost
- **WHEN** one advocate's call answers well but reports an unknown cost, and every other call reports 0.01
- **THEN** that argument is given in one attempt with no switch, the hearing finishes, its token totals include that call, its total cost is the sum of the other calls, and the cost is marked incomplete for that advocate and the hearing

#### Scenario: Plain data and back
- **WHEN** the record of that hearing is turned into plain data and read back
- **THEN** the two are equal, and that attempt's cost is null
