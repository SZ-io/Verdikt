# lineup Specification

## Purpose

Which model speaks for which speaker (each advocate and each judge) in one hearing, in multi-model or single-model mode, and which model takes over when a speaker's model fails.

## Requirements

### Requirement: Multi-model mode gives every speaker a different model
In multi mode, every speaker SHALL get a different model: judges from the judge pool, advocates from the representative pool, each pool keeping at least one spare. The draw SHALL follow the seed. A failed speaker SHALL move to the next spare of its own pool that is not in the lineup and has not failed before; when families must be distinct, no two models in the lineup SHALL share a family.

#### Scenario: Seven different models from their own pools
- **WHEN** a multi-mode lineup is drawn from the default pools
- **THEN** the seven speakers have seven different models, every judge's model is in the judge pool, every advocate's model is in the representative pool, and each pool has at least one spare

#### Scenario: Same seed, same lineup
- **WHEN** two multi-mode lineups are drawn with the same seed and pools
- **THEN** they give every speaker the same model

#### Scenario: A spare from the same pool
- **WHEN** a judge's model fails in a multi-mode lineup
- **THEN** the judge gets a judge-pool spare that no speaker is using and that has not failed, and the switch is recorded with the old model, the new model and the reason

### Requirement: The mode is a setting, and every lineup records its mode and seed
The hearing mode SHALL be a setting, `HEARING_MODE`, with the values `multi` and `single` and the default `multi`. A lineup SHALL be drawn in the mode it is given, or in the setting's mode when none is given. Every lineup SHALL record its mode and its seed; a seed SHALL be made when none is given, in both modes.

#### Scenario: Multi by default
- **WHEN** no `HEARING_MODE` is set and a lineup is drawn from settings with no mode given
- **THEN** the lineup records mode `multi`

#### Scenario: The setting chooses single
- **WHEN** `HEARING_MODE` is `single` and a lineup is drawn from settings with no mode given
- **THEN** the lineup records mode `single`

#### Scenario: A seed in single mode
- **WHEN** a single-mode lineup is drawn with no seed
- **THEN** the lineup records a seed, and a lineup drawn with seed 7 records seed 7

### Requirement: Single-model mode gives every speaker the chosen model
In single mode, all seven speakers SHALL get the chosen model, and each speaker SHALL keep its judge or representative role. The chosen model SHALL be the model passed in, or the first entry of `SINGLE_MODELS` when none is passed.

#### Scenario: No model given
- **WHEN** a single-mode lineup is drawn with `SINGLE_MODELS` set to A, B, C and no model given
- **THEN** all four advocates and all three judges have model A, the judges are tagged judge and the advocates representative

#### Scenario: A model given
- **WHEN** a single-mode lineup is drawn with `SINGLE_MODELS` set to A, B, C and model B given
- **THEN** all seven speakers have model B

### Requirement: Only a listed model can be chosen, and only in single mode
A model passed in single mode SHALL be an entry of `SINGLE_MODELS`; any other id SHALL raise a lineup error that names it. Passing a model in multi mode SHALL raise a lineup error saying a model can only be chosen in single mode.

#### Scenario: A model not in the list
- **WHEN** a single-mode lineup is drawn with `SINGLE_MODELS` set to A, B and model X given
- **THEN** a lineup error is raised that names X and says it is not in `SINGLE_MODELS`

#### Scenario: A model in multi mode
- **WHEN** a multi-mode lineup is drawn with model A given
- **THEN** a lineup error is raised that says a model can only be chosen in single mode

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

### Requirement: One model per family and the in-use rule apply only in multi mode
In single mode, the same model for every speaker SHALL be allowed, and the family rule SHALL not apply to the chosen model, to its spares, or to a switch, even when `REQUIRE_DISTINCT_FAMILIES` is on.

#### Scenario: Distinct families on, single mode
- **WHEN** `REQUIRE_DISTINCT_FAMILIES` is on and a single-mode lineup is drawn with `SINGLE_MODELS` set to `vendor/a`, `vendor/b`
- **THEN** all seven speakers have `vendor/a`, and a speaker whose model fails switches to `vendor/b`

### Requirement: In single mode, a failed speaker alone moves to the next model in the list
In single mode, a speaker whose model fails SHALL move to the first entry of `SINGLE_MODELS`, in list order, that is not its current model, not the chosen model and has not failed for that speaker. The other speakers SHALL keep their models. Every switch SHALL be recorded with the speaker, the old model, the new model and the reason. With no such entry left, a lineup error SHALL be raised.

#### Scenario: Next in the list, for one speaker only
- **WHEN** in a single-mode lineup with `SINGLE_MODELS` A, B, C and chosen model A, one advocate's model fails
- **THEN** that advocate has model B, the other six speakers have model A, and one switch is recorded for that advocate from A to B with the reason

#### Scenario: The chosen model is skipped
- **WHEN** in a single-mode lineup with `SINGLE_MODELS` A, B, C and chosen model B, a judge's model fails
- **THEN** that judge has model A

#### Scenario: Two speakers fail on the chosen model
- **WHEN** in a single-mode lineup with `SINGLE_MODELS` A, B, C and chosen model A, two different speakers' models fail
- **THEN** both speakers have model B

#### Scenario: No model left
- **WHEN** in a single-mode lineup with `SINGLE_MODELS` A, B and chosen model A, one speaker fails on A and then on B
- **THEN** the second failure raises a lineup error that names the speaker

### Requirement: A single-model lineup with a switch says so
A lineup SHALL report "single-model with substitution" when its mode is single and it has at least one switch, worked out from the mode and the switches and never stored separately. A single-mode lineup with no switch, and every multi-mode lineup, SHALL not report it.

#### Scenario: Before and after a switch
- **WHEN** a single-mode lineup is drawn, then one speaker's model fails and switches
- **THEN** the lineup does not report "single-model with substitution" before the switch and does after it

#### Scenario: Multi mode never says so
- **WHEN** a multi-mode lineup has a switch
- **THEN** it does not report "single-model with substitution"

### Requirement: The catalog check also covers the single-model list
When the catalog check is on and the catalog can be read, single mode SHALL drop unlisted `SINGLE_MODELS` entries before the pick. A passed model that is not listed SHALL raise a lineup error naming it; with none passed, the first listed entry SHALL be chosen; fewer than 2 listed entries SHALL raise a lineup error. When the catalog cannot be read, the list SHALL be used as it is.

#### Scenario: The default entry has been retired
- **WHEN** the catalog check is on, `SINGLE_MODELS` is A, B, C, the catalog lists B and C, and a single-mode lineup is drawn with no model given
- **THEN** every speaker has model B and the only spare is C

#### Scenario: A chosen model that has been retired
- **WHEN** the catalog check is on, `SINGLE_MODELS` is A, B, C, the catalog lists B and C, and model A is given
- **THEN** a lineup error is raised that names A and says the catalog does not list it

#### Scenario: Too few listed models
- **WHEN** the catalog check is on, `SINGLE_MODELS` is A, B, and the catalog lists only A
- **THEN** a lineup error is raised that says the list has 1 model and needs at least 2

#### Scenario: Catalog unavailable
- **WHEN** the catalog check is on and the catalog cannot be read
- **THEN** a single-mode lineup is drawn from `SINGLE_MODELS` as it is

### Requirement: The caller owns the catalog, and hearings starting together share one refresh
There SHALL be no catalog shared at module level: the caller SHALL pass the catalog in. Drawing a lineup with the catalog check on and no catalog SHALL raise an error saying a catalog is needed. When several callers ask for the list together and it needs a refresh, the catalog SHALL fetch it once, and every caller SHALL get that result.

#### Scenario: Catalog check on, no catalog passed
- **WHEN** a lineup is drawn from settings with the catalog check on and no catalog passed
- **THEN** an error is raised that says a catalog is needed, and nothing is fetched

#### Scenario: Catalog check off, no catalog passed
- **WHEN** a lineup is drawn from settings with the catalog check off and no catalog passed
- **THEN** it is drawn from the configured lists, as before

#### Scenario: One refresh for callers asking together
- **WHEN** five callers ask an empty catalog for the list together, while its fetch is held until all five are waiting
- **THEN** the fetch runs once, and all five get the same list

#### Scenario: A failed refresh shared by callers asking together
- **WHEN** three callers ask an empty catalog for the list together and its single fetch fails
- **THEN** the fetch runs once, and all three get no list, so each lineup uses the configured lists
