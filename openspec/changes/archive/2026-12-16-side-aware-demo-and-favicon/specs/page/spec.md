## ADDED Requirements

### Requirement: The site has an icon
Every HTML page SHALL link the site icon three ways: an SVG, a 32 px ICO and a 180 px PNG for Apple devices. All three SHALL show the same drawing, brass scales on the home theme's background, in the colors of the design tokens.

#### Scenario: Every page links the icon
- **WHEN** the home page, the Characters page, the past hearings page, a hearing's page and a not-found page are requested
- **THEN** each has the three icon links, and each linked address answers 200 with an image type

#### Scenario: The drawing uses the tokens' colors
- **WHEN** the SVG's colors are compared with the home theme's tokens
- **THEN** they are exactly `--color-brass` and `--color-bg`

### Requirement: The icon answers at the root addresses
The addresses browsers ask for by themselves, `/favicon.ico`, `/apple-touch-icon.png` and `/apple-touch-icon-precomposed.png`, SHALL answer with the icon. Every icon reply SHALL follow the static files' caching rule: `Cache-Control: no-cache`, and 304 for an unchanged file.

#### Scenario: The root addresses answer
- **WHEN** each root address is requested, and then again with the ETag it gave
- **THEN** the first reply is 200 with an image type and `Cache-Control: no-cache`, and the second is 304 with `Cache-Control: no-cache`

#### Scenario: The icon in a browser
- **WHEN** a page is opened in Safari and in Chrome
- **THEN** the tab shows the scales, and no icon request gets 404
