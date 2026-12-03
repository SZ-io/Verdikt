# Spec Delta

## ADDED Requirements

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
