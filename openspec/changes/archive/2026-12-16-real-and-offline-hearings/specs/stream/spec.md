# Spec Delta

## ADDED Requirements

### Requirement: A real start that isn't possible gets 403 with the reason
When real hearings are not open, the budget is used up or the credit can't be checked, a real start SHALL get 403 with the body `{"detail": {"reason": <reason>}}`, the reason being `not_open`, `budget` or `unchecked`. No hearing SHALL start, no model SHALL be called, and hearings already running SHALL be unaffected.

#### Scenario: Each reason
- **WHEN** a real start is posted with no key, with a key that has 0 left, and with a key that has no limit
- **THEN** each reply is 403, with the reason `not_open`, `budget` and `unchecked`, and nothing is running

#### Scenario: No amount in the reply
- **WHEN** a real start is refused with 0.42 left on the key
- **THEN** the reply does not hold 0.42 or the minimum

## MODIFIED Requirements

### Requirement: A hearing is started over HTTP with a mode only
A POST to `/hearings` SHALL start a hearing of the kind its JSON body names. `{"kind": "real", "mode": "multi"}` (or `"single"`) SHALL start a real hearing in that mode, and the mode SHALL be required. `{"kind": "offline"}` SHALL start an offline hearing, and SHALL take no mode. The reply SHALL be 201 with a JSON body holding exactly `id` and `url` (`/hearings/<id>`), and a `Location` header equal to `url`. A missing, unknown or extra field SHALL get 422, and no hearing SHALL start.

#### Scenario: A multi-mode start
- **WHEN** real hearings are open and `{"kind": "real", "mode": "multi"}` is posted to `/hearings`
- **THEN** the reply is 201, its body has exactly the keys `id` and `url`, `url` is `/hearings/<id>`, the `Location` header equals `url`, and following that id gives a first event "hearing started" with mode multi

#### Scenario: A single-mode start
- **WHEN** real hearings are open and `{"kind": "real", "mode": "single"}` is posted to `/hearings`
- **THEN** the reply is 201, and the hearing's first event "hearing started" has mode single and every speaker on the first `SINGLE_MODELS` entry

#### Scenario: The mode is required
- **WHEN** an empty JSON object, no body at all, `{"mode": "multi"}` or `{"kind": "real"}` is posted to `/hearings`
- **THEN** the reply is 422 and no hearing is running

#### Scenario: An unknown mode is refused
- **WHEN** `{"kind": "real", "mode": "both"}` or `{"kind": "demo"}` is posted to `/hearings`
- **THEN** the reply is 422 and no hearing is running

#### Scenario: A visitor cannot choose a model or a seed
- **WHEN** `{"kind": "real", "mode": "single", "model": "fake/single-model-2"}` or `{"kind": "offline", "seed": 1}` is posted to `/hearings`
- **THEN** the reply is 422 and no hearing is running

#### Scenario: A lineup that cannot be drawn
- **WHEN** a start is posted while the lineup cannot be drawn from the settings
- **THEN** the reply is 500 with a plain message, the error is logged, and no hearing is running

#### Scenario: An offline start
- **WHEN** `{"kind": "offline"}` is posted to `/hearings`
- **THEN** the reply is 201 with `id`, `url` and `Location` as for a real hearing, and that hearing is offline

#### Scenario: An offline start takes no mode
- **WHEN** `{"kind": "offline", "mode": "multi"}` is posted to `/hearings`
- **THEN** the reply is 422 and no hearing is running

### Requirement: A busy or closing app answers 503 with Retry-After
When the limit on hearings of that kind running at once is reached, when the remaining credit is enough for one hearing but is needed by real hearings already running, or when the app is shutting down, a start SHALL get 503 with a `Retry-After: 30` header and a message that says why. No hearing SHALL start, and the hearings already running SHALL be unaffected.

#### Scenario: Too busy
- **WHEN** `MAX_RUNNING_HEARINGS` is 1, one hearing is running with its models held, and a start of the same kind is posted
- **THEN** the reply is 503 with `Retry-After: 30` and a message that names the limit of 1, and the held hearing is still running

#### Scenario: Shutting down
- **WHEN** a start is posted after the runner has begun to shut down
- **THEN** the reply is 503 with `Retry-After: 30` and a message that says the app is shutting down

#### Scenario: The other kind is full
- **WHEN** `MAX_RUNNING_HEARINGS` is 1, a real hearing is running with its models held, and an offline start is posted
- **THEN** the reply is 201

### Requirement: An ended hearing can be exported as JSON
A GET to `/hearings/<id>/export.json` for an ended hearing, in memory or saved, SHALL reply 200 `application/json` with `Content-Disposition: attachment; filename="verdikt-hearing-<id>.json"`. The body SHALL hold exactly `id`, `kind` (`real` or `offline`), `state`, `created_at` and `ended_at` (UTC), `events` (each exactly as the event stream sends it, in order) and `result` (null for a crashed or stopped hearing). It SHALL be the same from memory or from the store, and SHALL hold no key and no database URL.

#### Scenario: A finished hearing in memory
- **WHEN** a hearing has finished and its export is requested
- **THEN** the reply is 200 `application/json` with the attachment header, its keys are exactly the seven, `state` is "finished", `events` equals the data of every event its stream sends, and `result` equals the runner's result

#### Scenario: The same export after a restart
- **WHEN** a finished hearing is exported, the app is restarted on the same SQLite file, and the hearing is exported again
- **THEN** the two bodies are byte-equal

#### Scenario: Failed, crashed and stopped hearings
- **WHEN** a failed, a crashed and a stopped hearing are exported after a restart
- **THEN** each reply is 200 with its own state; the failed one's result keeps its failure, and the crashed and stopped ones have a null result and end with "hearing stopped"

#### Scenario: No secret in the export
- **WHEN** settings hold a fake OpenRouter key and a `DATABASE_URL` with a fake password, and an offline hearing's export is read from memory and after a restart
- **THEN** neither body holds the key or the password

#### Scenario: Without a database
- **WHEN** the app runs with no `DATABASE_URL` and a finished hearing is exported
- **THEN** the reply is 200 with the seven keys

#### Scenario: The kind in the export
- **WHEN** an offline hearing, a real hearing and a hearing saved before this change are exported
- **THEN** their `kind` is `offline`, `real` and `offline`

## REMOVED Requirements

### Requirement: Starting a hearing needs demo mode
**Reason**: It kept a key from being spent until a spending stop existed. The credit check is that stop, and the kind now belongs to each hearing, not to the whole site.
**Migration**: See "A hearing is started over HTTP with a mode only", "A real start that isn't possible gets 403 with the reason" and the `real-hearings` spec.
