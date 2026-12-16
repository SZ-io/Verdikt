# llm Specification

## Purpose

How a model call reports failure, so the hearing can choose between a spare model and stopping, and count the cost of every failed call; and the fake client that lets every failure be tested offline, for free.

## Requirements

### Requirement: A failed call reports its kind and status
A model call that fails for good SHALL raise a model error with exactly one kind: `auth`, `credit`, `bad_request`, `incomplete`, `transient` or `provider`. The error SHALL carry the HTTP status when the failure came from a response with a status other than 200, and no status otherwise. Its message SHALL name the model and never contain the API key.

#### Scenario: Kind and status on an HTTP failure
- **WHEN** the provider answers a call with HTTP 401
- **THEN** the call raises a model error with kind `auth` and status 401, whose message names the model and does not contain the key

#### Scenario: No status when the response was 200
- **WHEN** a reply with HTTP 200 is cut off at max_tokens
- **THEN** the model error has kind `incomplete` and no status

### Requirement: Only auth and credit failures stop a hearing
Each failure kind SHALL state, in one place, whether it stops the hearing: `auth` and `credit` SHALL stop it, because every model is called with the same key; every other kind SHALL allow a spare model.

#### Scenario: Which kinds stop a hearing
- **WHEN** each failure kind is asked whether it stops the hearing
- **THEN** `auth` and `credit` answer yes, and `bad_request`, `incomplete`, `transient` and `provider` answer no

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

### Requirement: Network failures are transient, and a corrupt reply is a provider failure
A network error before any text has been handed out SHALL be retried, and SHALL raise kind `transient` when every attempt fails. A network error after text has been handed out SHALL raise kind `transient` at once, saying the reply broke off midway. A reply that cannot be decoded (for example a corrupt compressed body) SHALL raise kind `provider`, never an error of another type.

#### Scenario: Broke off midway
- **WHEN** the connection drops after the first piece of text has been handed out
- **THEN** the call raises kind `transient` at once, with no retry, and the message says the reply broke off midway

#### Scenario: Corrupt compressed reply
- **WHEN** a reply says it is gzip-compressed but its body is not valid gzip
- **THEN** the call raises a model error with kind `provider`, not a decoding error

### Requirement: Each call has one overall time limit
A model call SHALL have one deadline, set when it starts, covering connecting, the response headers, every wait for data, and every retry and pause between retries, however often the provider sends keep-alive messages. When the deadline passes, the call SHALL raise kind `transient` with no further retry. The limit SHALL be set when the client is created, 120 seconds by default.

#### Scenario: A stuck model that keeps sending keep-alives
- **WHEN** the provider sends only keep-alive comments, each sooner than the wait-for-data limit, for longer than the call's time limit
- **THEN** the call raises kind `transient` soon after the time limit, with no retry

#### Scenario: A retry does not get a fresh deadline
- **WHEN** the first attempt fails with a network error after most of the time limit has passed, and the next attempt only sends keep-alive comments
- **THEN** the call raises kind `transient` soon after the time limit counted from the start of the call, not from the start of the retry

#### Scenario: No pause runs past the deadline
- **WHEN** a retried status asks the client to wait longer than the time left before the deadline
- **THEN** the call raises kind `transient` by the deadline instead of waiting and trying again

### Requirement: Usage already reported is kept on failure
When a reply has reported its token counts and cost and then fails, the model error SHALL carry that usage, whatever the kind, so the money spent can still be counted. When nothing was reported, the error SHALL carry no usage.

#### Scenario: Usage before an error inside the stream
- **WHEN** a reply reports its token counts and cost and then an error arrives inside the stream
- **THEN** the model error has kind `provider` and carries that usage

#### Scenario: Usage before the connection drops
- **WHEN** a reply reports its token counts and cost and then the connection drops
- **THEN** the model error has kind `transient` and carries that usage

### Requirement: The fake client follows a script per model
The fake client SHALL accept a script: for each model, a list of steps used one per call, in order. The steps SHALL be: the normal answer; an exact reply text; a failure with a kind, an optional status, optional usage and optional text streamed before it; and a hold that waits until a given event is set before carrying on. When a model's steps run out, or it has none, a call SHALL get the normal answer.

#### Scenario: Steps used in order, then the normal answer
- **WHEN** a model is scripted with an exact reply, then a failure of kind `transient`, and is called three times
- **THEN** the first call streams that exact reply and a usage record, the second raises kind `transient`, and the third gives the same answer an unscripted fake client gives

#### Scenario: A failure after some text
- **WHEN** a model is scripted to fail with kind `provider`, status 404, some usage and text streamed before it
- **THEN** the call streams that text, then raises a model error with kind `provider`, status 404 and that usage

#### Scenario: A hold waits for its event
- **WHEN** a model is scripted with a hold and called
- **THEN** the call hands out nothing until the event is set, and then carries on

#### Scenario: Scripts are kept apart per model
- **WHEN** two models are scripted differently
- **THEN** each model's calls use only its own steps

### Requirement: A scripted fake client records every call
A scripted fake client SHALL record every call it gets, scripted or not, as the model and a copy of the messages, in the order the calls started. Changing the messages after a call SHALL not change the record. An unscripted fake client SHALL record nothing, so a long-running app in demo mode does not grow its memory.

#### Scenario: Calls recorded in order
- **WHEN** a scripted fake client is called for model A and then for model B
- **THEN** its record lists model A with its messages, then model B with its messages

#### Scenario: Unscripted client records nothing
- **WHEN** an unscripted fake client is called
- **THEN** its record stays empty

### Requirement: Without a script, the fake client is repeatable
An unscripted fake client SHALL always give the same reply to the same input: the same model, messages, answer format and demo voice give the same text and usage. It SHALL never fail, and SHALL stay offline and free. A pace SHALL change only when the pieces arrive and the usage's latency, never the text, the pieces or any other usage field.

#### Scenario: Same reply as before
- **WHEN** an unscripted fake client is called with a model, messages and an answer format, with a demo voice and without one
- **THEN** the text equals the text recorded in the tests for the same input, and the usage has cost 0 and is marked simulated

#### Scenario: Same reply at any pace
- **WHEN** an unscripted fake client with pace 0.1 and a sleep that returns at once is called with the same input
- **THEN** it hands out the same pieces as at pace 0, and its usage differs at most in latency

### Requirement: Usage reports the answering attempt's latency and the number of attempts
The usage of a reply SHALL report the latency of the attempt that produced it, measured from that attempt's start, so waits between retries are left out. Its `client_attempts` SHALL say which attempt that was, counted from 1. Usage carried by a failed call SHALL follow the same rule for the attempt it came from. The fake client SHALL report `client_attempts` 1.

#### Scenario: One attempt
- **WHEN** a call succeeds on its first attempt
- **THEN** its usage has `client_attempts` 1

#### Scenario: A retry wait is left out
- **WHEN** a call's first attempt gets a retryable status with `Retry-After: 5`, the client waits 5 s on a clock the test controls, and the second attempt succeeds at once
- **THEN** its usage has `client_attempts` 2 and a latency under 5 s

#### Scenario: A failed call's usage after a retry
- **WHEN** a call's first attempt gets a retryable status, and its second attempt reports usage and then breaks off
- **THEN** the model error's usage has `client_attempts` 2, with the latency of the second attempt only

#### Scenario: The fake client
- **WHEN** the fake client answers
- **THEN** its usage has `client_attempts` 1

### Requirement: The fake client can pace its pieces
The fake client SHALL take a pace in seconds, 0 by default, and a sleep function. When the pace is above 0, it SHALL wait the pace through that sleep function between one piece of text and the next, and never before the first piece or after the last. At pace 0 it SHALL never call the sleep function. A negative or non-finite pace SHALL be refused when the client is created.

#### Scenario: Pauses between pieces
- **WHEN** a fake client with pace 0.1 and a recording sleep answers with text in N pieces
- **THEN** the sleep was called N - 1 times, each with 0.1, and the pieces and usage are handed out as without a pace

#### Scenario: No pause at pace 0
- **WHEN** a fake client with the default pace and a recording sleep answers
- **THEN** the sleep was never called

#### Scenario: Scripted text is paced too
- **WHEN** a paced fake client is scripted with an exact reply, and then with a failure after some text
- **THEN** the sleep is called between the reply's pieces, and between the pieces streamed before the failure, which is still raised with its kind

#### Scenario: A bad pace is refused
- **WHEN** a fake client is created with pace -1, infinity or NaN
- **THEN** creating it raises an error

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

### Requirement: An advocate's call carries a demo voice that only the fake client uses
Every call the hearing makes for an advocate, repairs and calls to a spare model included, SHALL carry that advocate's demo voice: the side, and the advocate's place among that side's advocates in the case's order, counted from 0. A judge's call SHALL carry none. The fake client SHALL learn the side only from the voice, never from the messages. The real client SHALL accept the voice and SHALL NOT send it.

#### Scenario: Four voices in a hearing
- **WHEN** a hearing runs with a client that records the voices
- **THEN** the four advocates' voices are the two places of each side, all different, and the judges' calls have none

#### Scenario: A repair and a spare keep the voice
- **WHEN** an advocate's first answer is unreadable and its model then fails, so it moves to a spare
- **THEN** all its calls carry the same voice

#### Scenario: The real client does not send it
- **WHEN** the real client makes the same request with and without a voice
- **THEN** the two request bodies are equal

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
