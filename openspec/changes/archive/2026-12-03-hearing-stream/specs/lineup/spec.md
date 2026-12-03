# Spec Delta

## MODIFIED Requirements

### Requirement: The single-model list needs at least two models
Settings SHALL refuse a `SINGLE_MODELS` with fewer than 2 different entries, counting a repeated id once, so the app does not start with one. A single-mode lineup SHALL also need at least 2 different entries in `SINGLE_MODELS`, counting a repeated id once, so a spare always exists; with fewer (for example after the catalog check drops some) it SHALL raise a lineup error that says how many it has and needs. The defaults SHALL be made-up demo ids, at least two.

#### Scenario: Empty list refused by settings
- **WHEN** settings are loaded with `SINGLE_MODELS` set to an empty list
- **THEN** loading fails with a validation error

#### Scenario: One model refused by settings
- **WHEN** settings are loaded with `SINGLE_MODELS` set to A, and then to A, A
- **THEN** both fail with a validation error that says at least 2 different models are needed

#### Scenario: The app does not start with one model
- **WHEN** the app starts with `SINGLE_MODELS` set to A, A
- **THEN** startup fails with that validation error

#### Scenario: Two different models load
- **WHEN** settings are loaded with `SINGLE_MODELS` set to A, B
- **THEN** the list is A, B

#### Scenario: One different model is not enough
- **WHEN** a single-mode lineup is drawn with `SINGLE_MODELS` set to A, A
- **THEN** a lineup error is raised that says the list has 1 model and needs at least 2

#### Scenario: Demo defaults
- **WHEN** settings are loaded with no `SINGLE_MODELS` set
- **THEN** the list has at least two entries, every one a made-up `fake/` id, and a single-mode lineup can be drawn from it

#### Scenario: The list is not needed in multi mode
- **WHEN** a multi-mode lineup is drawn with `SINGLE_MODELS` set to two models that are in neither pool
- **THEN** the lineup is drawn as usual and uses neither of them
