# Spec Delta

## ADDED Requirements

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
