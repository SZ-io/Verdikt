# Spec Delta

## ADDED Requirements

### Requirement: The key running out is told apart from other refusals
A refused model call SHALL be read by the reply's `error.metadata.limit_source`, whether the refusal is an HTTP status or an error inside the stream. A 402 SHALL be `credit`, except that `openrouter_in_flight_budget`, which passes by itself, SHALL be `transient`. A 403 with `openrouter_key_limit` SHALL be `credit`; every other 403 SHALL stay `provider`.

#### Scenario: The key's limit is reached
- **WHEN** a call gets HTTP 403 with `limit_source` `openrouter_key_limit`, or HTTP 402 with `openrouter_key_limit`, `openrouter_credits` or no readable body
- **THEN** it raises at once, without a retry, with kind `credit`

#### Scenario: Any other 403
- **WHEN** a call gets HTTP 403 with another `limit_source`, with moderation details, or with a body that is not JSON
- **THEN** it raises with kind `provider`, as before

#### Scenario: Too much in flight is temporary
- **WHEN** a call's first attempt gets HTTP 402 with `openrouter_in_flight_budget` and `Retry-After: 5`, and the second succeeds
- **THEN** the client waits about 5 s and the call succeeds; when every attempt gets it, the call raises with kind `transient`

#### Scenario: The credit runs out inside the stream
- **WHEN** an error with code 402, or with code 403 and `limit_source` `openrouter_key_limit`, arrives inside the stream
- **THEN** the call raises kind `credit`

### Requirement: A credit failure never names an amount
The message of a `credit` failure SHALL name the model and the status, and SHALL NOT hold any text from the provider's reply. The same SHALL hold for any other refusal that names a `limit_source`, because that text can name the key's limit and what was spent, and the message reaches the hearing's events and its export.

#### Scenario: The provider's text is left out
- **WHEN** a call gets HTTP 402 whose text says "can only afford 1234 tokens", or HTTP 403 with `openrouter_key_limit` whose text says "$10.02 of $10.00 used"
- **THEN** the error's message names the model and holds neither text nor amount

### Requirement: A reported cost must be a number of zero or more
A cost SHALL count only when it is a finite number of 0 or more. Any other cost (text, true, false, a negative number, NaN, infinity, null or none at all) SHALL be reported as unknown, never as a number (B23). An unknown cost SHALL NOT make a call fail: the answer and the token counts are kept.

#### Scenario: Good costs
- **WHEN** a reply reports a cost of 0, 1 or 0.0123
- **THEN** the usage holds that cost

#### Scenario: Bad costs
- **WHEN** a complete reply reports its token counts with a cost of `"0.01"`, `true`, `-0.01`, `NaN`, `Infinity` or null, or with no cost
- **THEN** the call succeeds with its whole text, and its usage holds the token counts and an unknown cost

#### Scenario: A bad cost on a failed call
- **WHEN** a reply reports its token counts with a cost of `-0.01` and is then cut off at max_tokens
- **THEN** the call fails with kind `incomplete`, and the error's usage holds the token counts and an unknown cost

### Requirement: The key's remaining credit can be read
The app SHALL read the key's remaining credit from `GET https://openrouter.ai/api/v1/key`, with the key in the request header only, in one try of at most 5 seconds. A key with no limit, and any reply without a finite number there, SHALL give "unknown", never a number. It SHALL NOT log the key, the reply or an amount.

#### Scenario: A limited key
- **WHEN** the reply is `{"data": {"limit": 10, "limit_remaining": 7.31}}`
- **THEN** the remaining credit is 7.31

#### Scenario: Unknown
- **WHEN** `limit_remaining` is null, missing, text or true, or the request fails
- **THEN** the result is "unknown", and no error other than that reaches the caller

## MODIFIED Requirements

### Requirement: Each HTTP status maps to one kind
A response that is not 200, to a model call or to the model catalog fetch, SHALL give: 401 `auth`; 402 `credit`; 400, 413 and 422 `bad_request`; 403 and 404 `provider`; 408, 429 and any 5xx `transient`; any other status `provider`. Two refusals are exceptions (see "The key running out is told apart from other refusals"). For a model call, only `transient` statuses SHALL be retried, and only before any text has been handed to the caller. The catalog fetch SHALL not retry; a network error there SHALL be `transient` and a list it cannot read SHALL be `provider`.

#### Scenario: Statuses and their kinds
- **WHEN** a call gets HTTP 401, 402, 400, 413, 422, 403, 404 or 418
- **THEN** it raises at once, without a retry, with kind `auth`, `credit`, `bad_request`, `bad_request`, `bad_request`, `provider`, `provider` or `provider`, and that status

#### Scenario: Transient statuses are retried, then reported
- **WHEN** every attempt of a call gets HTTP 408, 429 or 503
- **THEN** the call makes every allowed attempt, then raises with kind `transient` and the last status

#### Scenario: The catalog fetch uses the same table
- **WHEN** reading the model catalog gets HTTP 401, 402 or 503, a network error, or a list that is not the expected JSON
- **THEN** it raises a model error with kind `auth` (status 401), `credit` (status 402), `transient` (status 503), `transient` (no status) or `provider` (no status), each after one try

### Requirement: A reply that ends badly is a failure with a kind
A reply SHALL fail with kind `incomplete` when it ends without "[DONE]", is cut off at max_tokens (`finish_reason` "length"), is stopped by a content filter (`finish_reason` "content_filter"), has no text, or reports no token counts. It SHALL fail with kind `provider` when it ends with `finish_reason` "error", when an error arrives inside the stream (unless it says the key has run out), or when a piece of the stream cannot be read.

#### Scenario: Content filter
- **WHEN** a reply streams text and ends with `finish_reason` "content_filter" and "[DONE]"
- **THEN** the call raises a model error with kind `incomplete`

#### Scenario: Provider error as a finish reason
- **WHEN** a reply streams text and ends with `finish_reason` "error" and "[DONE]"
- **THEN** the call raises a model error with kind `provider`

#### Scenario: Other bad endings
- **WHEN** a reply has no "[DONE]", is cut off at max_tokens, is empty, or reports no token counts
- **THEN** each raises kind `incomplete`; and an error inside the stream or an unreadable piece raises kind `provider`

### Requirement: DEMO_PACE_S sets the demo pace
The `DEMO_PACE_S` setting SHALL be a number of seconds from 0 to 1, 0 by default. Settings SHALL refuse a value that is not a number, is negative, is not finite or is above 1, so the app does not start with one. The app's fake client, which runs the offline hearings, SHALL use it as its pace, with or without a key. The real client SHALL never be paced.

#### Scenario: Default and range
- **WHEN** settings are loaded with no `DEMO_PACE_S`, and then with `0`, `0.1` and `1`
- **THEN** the pace is 0, then 0, 0.1 and 1

#### Scenario: Bad values refused
- **WHEN** settings are loaded with `DEMO_PACE_S` set to `junk`, `-0.1`, `nan`, `inf` or `1.5`
- **THEN** each fails with a validation error, and the app does not start with any of them

#### Scenario: Demo mode uses the pace
- **WHEN** the app starts with `DEMO_PACE_S` set to 0.1, once with no key and once with a key
- **THEN** both times its offline client is the fake client with pace 0.1

#### Scenario: The real client is not paced
- **WHEN** the app starts with a key and `DEMO_PACE_S` set to 0.1
- **THEN** its real client is created exactly as without the setting

#### Scenario: The image's value is valid
- **WHEN** the `DEMO_PACE_S` value set in the Docker image is loaded as a setting
- **THEN** it loads as 0.1
