# real-hearings Specification

## Purpose

Decides when a real hearing, which spends money on the OpenRouter key, may start, and keeps free offline hearings available whenever it may not.

## Requirements

### Requirement: An offline hearing can always be started
An offline hearing SHALL be startable with or without a key, and whatever the key's remaining credit. It SHALL use only the offline client and the made-up model names, in multi-model mode, whatever the model settings are. It SHALL make no network request and cost nothing.

#### Scenario: No key
- **WHEN** the app runs with no key and an offline hearing is started
- **THEN** it starts and finishes, and no network request is made

#### Scenario: A key and real model settings
- **WHEN** the app runs with a key, real-looking model lists, `REQUIRE_DISTINCT_FAMILIES` and `CHECK_CATALOG` on, and an offline hearing is started
- **THEN** it finishes, every model in its record is a made-up one, and no network request is made

#### Scenario: No money left
- **WHEN** the key has 0 left and an offline hearing is started
- **THEN** it starts and finishes

### Requirement: Real hearings need a key and real models
Real hearings SHALL be "not open" when no key is set, or when any model list in the settings still holds a made-up model name. Then no credit check and no model call SHALL be made. When a key is set but a list is made-up, the app SHALL log once at startup which settings are missing, without the key.

#### Scenario: No key
- **WHEN** the app runs with no key and the state of real hearings is asked for
- **THEN** it is "not open", and no network request is made

#### Scenario: A key without model lists
- **WHEN** the app starts with a key and no `JUDGE_MODELS`
- **THEN** the state is "not open", and one log line names `JUDGE_MODELS` and does not hold the key

### Requirement: The key's remaining credit decides whether real hearings are open
With a key and real models, the state SHALL be "open" when the key's remaining credit is at least `MIN_CREDIT_PER_HEARING_USD`, and "budget used up" when it is less. It SHALL be "can't check" when the key has no limit, or when the credit can't be read within 5 seconds for any reason.

#### Scenario: Enough credit
- **WHEN** the minimum is 1.00 and the key has 1.00 left
- **THEN** the state is "open"

#### Scenario: Too little credit
- **WHEN** the minimum is 1.00 and the key has 0.99, 0 or -0.10 left
- **THEN** the state is "budget used up"

#### Scenario: No limit on the key
- **WHEN** OpenRouter reports a remaining credit of null
- **THEN** the state is "can't check"

#### Scenario: The check fails
- **WHEN** the check gets HTTP 401, 429 or 500, a network error, a timeout, a reply that is not JSON, or a remaining credit that is missing, text, true or not finite
- **THEN** the state is "can't check", and the log line holds neither the key nor the reply

### Requirement: The page's answer is kept for a minute
For the page, the app SHALL ask OpenRouter at most once in 60 seconds, whether the last check worked or failed, and once for visitors asking together.

#### Scenario: Asked again within a minute
- **WHEN** the state is asked for twice within 60 seconds, and a third time after that
- **THEN** OpenRouter is asked twice

#### Scenario: Visitors asking together
- **WHEN** five visitors ask at the same moment while the check is held
- **THEN** OpenRouter is asked once, and all five get the same state

### Requirement: A real start checks the credit again
Every real start SHALL read the remaining credit fresh. It SHALL start only when the credit is at least `MIN_CREDIT_PER_HEARING_USD` times the number of real hearings running plus one. Starts made together SHALL be checked one after another, so they never share the same credit. Offline hearings SHALL NOT count.

#### Scenario: A fresh check
- **WHEN** the page's answer is "open", the key is then spent, and a real start is pressed within the same minute
- **THEN** the start is refused as "budget used up", and no hearing is created

#### Scenario: Credit for one hearing, pressed twice
- **WHEN** the key has 1.50 left, the minimum is 1.00, and two real starts arrive together
- **THEN** exactly one starts

#### Scenario: Enough for one more, but another is running
- **WHEN** one real hearing is running and the key has 1.50 left
- **THEN** the start is refused as "busy", not as "budget used up"

#### Scenario: Offline hearings don't count
- **WHEN** three offline hearings are running and the key has 1.00 left
- **THEN** a real hearing starts

### Requirement: The browser learns only the state
`GET /real-hearings` SHALL reply 200 with exactly one key, `state`: `open`, `budget`, `not_open` or `unchecked`, and SHALL NOT be stored by the browser. No page, reply, event or export SHALL hold the remaining credit, the limit or the minimum. The check SHALL NOT query the database.

#### Scenario: One key only
- **WHEN** the route is requested while the key has 7.31 left
- **THEN** the body is `{"state": "open"}`, with `Cache-Control: no-store`, and 7.31 appears nowhere in it

#### Scenario: The database is not asked
- **WHEN** the route is requested while storage is on and every database call would fail
- **THEN** the reply is 200

### Requirement: MIN_CREDIT_PER_HEARING_USD sets the credit a real hearing needs
The setting SHALL be a number of US dollars above 0, 1.00 by default. Settings SHALL refuse a value that is not a number, is 0 or negative, or is not finite, so the app does not start with one.

#### Scenario: Default
- **WHEN** settings are loaded without it
- **THEN** it is 1.00

#### Scenario: Bad values refused
- **WHEN** it is `junk`, `0`, `-1`, `nan` or `inf`
- **THEN** each fails with a validation error

### Requirement: A hearing that runs out of credit ends and keeps its text
When the key runs out while a real hearing runs, the hearing SHALL end as failed with the reason `credit`. No other model SHALL be tried. Every event up to that moment SHALL stay in the hearing, in the saved record and in the export.

#### Scenario: The third advocate hits the limit
- **WHEN** two advocates have finished and a third's call is refused because the key's limit is reached
- **THEN** the hearing fails with reason `credit`, no switch is recorded, and the two finished arguments are in its events and in its export
