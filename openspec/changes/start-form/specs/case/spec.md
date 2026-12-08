# Spec Delta

## MODIFIED Requirements

### Requirement: The home page shows the charge sheet
The home page SHALL show the case ID, the title, the "About the judges" text, the defendant, the deceased, what happened, every agreed fact and the question. After them it SHALL have the start form (mode only), a start button hidden until the page's script shows it, and a `<noscript>` notice that starting a hearing needs JavaScript. It SHALL NOT say that hearings are unavailable.

#### Scenario: Charge sheet on the home page
- **WHEN** a visitor opens `/`
- **THEN** the response is 200 and contains the case ID, title, about-the-judges text, defendant, deceased, what happened, each of the 8 agreed facts and the question, HTML-escaped

#### Scenario: The start form follows the charge sheet
- **WHEN** a visitor opens `/`
- **THEN** the start form comes after the question, its start button carries the hiding class, the page has the `<noscript>` notice, and the text "Hearings are not available yet." does not appear
