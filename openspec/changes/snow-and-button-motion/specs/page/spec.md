# Spec Delta

## MODIFIED Requirements

### Requirement: Motion respects the reduced-motion setting
`page.css` SHALL hold exactly one `@media (prefers-reduced-motion: reduce)` rule, and it SHALL stop every animation and transition and turn smooth scrolling off. The same rule SHALL hide the snow and the snow button, and keep every button, filter chip and mode tile still on hover and press. No other file SHALL hold a `prefers-reduced-motion` rule. Removing the rule, or any of its parts, SHALL make a test fail.

#### Scenario: One global rule
- **WHEN** the static CSS files are read
- **THEN** `page.css` has exactly one reduced-motion rule, it sets animations and transitions to none (or zero length) and `scroll-behavior` to `auto`, and no other file has such a rule

#### Scenario: The rule is required
- **WHEN** the check runs on a copy of `page.css` without the rule, or with the rule missing its animation part
- **THEN** it reports the problem

#### Scenario: No snow and no snow button
- **WHEN** the reduced-motion rule is read
- **THEN** it hides the snow layers and the snow button, and the check reports a copy of the rule without either

#### Scenario: Buttons stay still
- **WHEN** the reduced-motion rule is read
- **THEN** it removes the hover lift and the press from buttons, link buttons, filter chips, mode tiles and the snow button

### Requirement: The Characters page follows the page rules
The Characters page SHALL load only the site script (the snow button's) and no inline code, and SHALL never ask the store. Its words SHALL come from the page words and its names and descriptions from the case data; its template SHALL name no speaker and hold no speaker key.

#### Scenario: No script
- **WHEN** `/characters` is requested
- **THEN** its HTML has no inline script and no inline handler; its only `<script>` element is a module loading the site script

#### Scenario: The store is never asked
- **WHEN** storage is "on" with a store whose every call fails, and `/characters` is requested
- **THEN** the reply is 200 and the store was never called

#### Scenario: No names in the template
- **WHEN** the page's template and its partials are scanned
- **THEN** none contains a speaker's name, a speaker key, the case title or "tribunal"

## ADDED Requirements

### Requirement: Snow falls behind the content on every page
Every page SHALL be able to show falling snow behind its cards and text: a light snowfall on the home page, the past hearings page, the message pages and the Characters page, and a blizzard blowing from right to left on a hearing's page, live or reopened. The snow SHALL be hidden from screen readers, SHALL NOT catch clicks or taps, and SHALL NOT make the page scroll sideways. It SHALL have no flashes.

#### Scenario: Light snow or blizzard by page
- **WHEN** the home page, `/hearings`, a message page, `/characters` and a hearing's page are requested
- **THEN** each has the snow markup once, outside `<main>`, and the hearing page's theme turns on the blizzard's layers while the other themes turn on the light snow's layers

#### Scenario: Decorative and click-through
- **WHEN** any page's snow markup and its styles are read
- **THEN** every snow element is inside an `aria-hidden="true"` container with no text, and every snow container has `pointer-events: none`

#### Scenario: Behind the content
- **WHEN** the styles are read
- **THEN** the back snow container is fixed to the window behind the page's content, and the page's cards and text are drawn over it

#### Scenario: No sideways scroll
- **WHEN** a page with snow on is drawn 320, 375, 768, 1280 and 1920 px wide
- **THEN** the page is no wider than the window, and no empty strip or corner shows at any moment of the snow's loop

#### Scenario: Movement only by transform and opacity
- **WHEN** the snow's keyframes are read
- **THEN** they change only `transform` and `opacity`, and no snow rule uses `filter`, a CSS mask or an animated background position

#### Scenario: One flake color
- **WHEN** the snow's SVG tiles are read
- **THEN** every color in them is the value of `--color-snow` in `tokens.css`, and the check reports a tile with any other color

### Requirement: The faint wind in front of the cards keeps text readable
On a hearing's page one faint layer of wind SHALL pass in front of the cards. At its brightest, it SHALL keep every declared text pair of the hearing page's theme at a contrast of at least 3:1.

#### Scenario: Contrast under the brightest streak
- **WHEN** each declared text/background pair of the storm theme is mixed with the snow color at the wind layer's highest opacity
- **THEN** every pair keeps a contrast of at least 3:1, and the check reports a sample opacity that would not

#### Scenario: Only on a hearing's page
- **WHEN** the home theme's and the Characters theme's tokens are read
- **THEN** the front layer is turned off in both

### Requirement: No snow and no snow button without JavaScript
The styles SHALL show no snow until the page's script marks the document as "snow on". The snow button SHALL be hidden in the HTML, and only the script SHALL show it. When the script turns the snow on, the snow SHALL fade in.

#### Scenario: Nothing shows without the mark
- **WHEN** the styles are read
- **THEN** the snow containers are not displayed unless the root element has the snow-on class, and the fade-in is an animation on that class

#### Scenario: The button starts hidden
- **WHEN** any page is requested
- **THEN** its snow button carries the `hidden` attribute

### Requirement: A snow button on every page
Every page SHALL have one snow button at its top right, outside `<main>` and before it, that scrolls away with the page. It SHALL be a `type="button"` `<button>` with `aria-pressed`, never a checkbox. Its visible text SHALL read "Snow on" or "Snow off", its accessible name SHALL stay "Snow", and its words SHALL come from the page words. It SHALL be at least 40 px high and cover no text at 320, 375, 768 or 1280 px wide.

#### Scenario: The button's markup
- **WHEN** the home page, `/hearings`, a message page, `/characters` and a hearing's page are requested
- **THEN** each has exactly one snow button before `<main>`, a `type="button"` button with `aria-pressed`, whose text outside `aria-hidden` parts is the page words' "Snow", and no input of type checkbox

#### Scenario: The state words
- **WHEN** the button is pressed or not
- **THEN** it shows the page words' "on" when `aria-pressed="true"` and "off" when `"false"`, and its width is the same in both states

#### Scenario: Not the solid button
- **WHEN** a page's HTML is read
- **THEN** the snow button's class is not exactly `button`, so each page's count of solid buttons is unchanged

#### Scenario: Nothing is covered
- **WHEN** every page is drawn 320, 375, 768 and 1280 px wide with the button shown
- **THEN** the button overlaps no text and no card, and the back link, where there is one, stays where it is relative to the page's heading

#### Scenario: The back links stay first
- **WHEN** a hearing's page, `/hearings` and `/characters` are requested
- **THEN** the back link is still the first part inside `<main>`

### Requirement: The snow choice is remembered in the browser
Snow SHALL be on for a new visitor. Pressing the button SHALL turn the snow off or on at once and keep the choice in the browser's local storage, so every page and later visit start with that choice. If the storage cannot be read or written, the snow SHALL be on and the button SHALL still turn it off and on for the page.

#### Scenario: A new visitor
- **WHEN** the script starts with empty storage
- **THEN** the root element gets the snow-on class, the button shows and `aria-pressed` is `"true"`

#### Scenario: The choice is kept
- **WHEN** the button is pressed once, and the script then starts again with the same storage
- **THEN** the snow is off, `aria-pressed` is `"false"` and the stored value is "off"; pressing again stores "on"

#### Scenario: Storage that throws
- **WHEN** reading, writing or even reaching the storage throws
- **THEN** the snow is on, no error escapes, and the button still switches the snow and `aria-pressed` for the page

#### Scenario: Back to a page
- **WHEN** a page is shown again from the browser's back-forward cache after the choice changed on another page
- **THEN** the page applies the stored choice

### Requirement: Text on a hearing's page stays readable over the snow
On a hearing's page, the status line and every small muted line drawn directly on the page background SHALL sit on a solid strip in the panel color. The larger text on the background and the back link SHALL get a dark halo. A strip SHALL NOT change any line's size, be cut off, or make the page scroll sideways.

#### Scenario: The status strip moves nothing
- **WHEN** the status line's styles are read
- **THEN** it has the panel color behind it, drawn without padding or margin changes, and its reserved heights (one chip row wide, two on a phone) are unchanged

#### Scenario: Small muted lines get the strip
- **WHEN** the styles are read
- **THEN** the case number, the note about the judges, the judges' wait note, the totals and the download link have the same panel-colored strip as the status line, drawn without padding or margin changes

#### Scenario: Larger text and the back link get the halo
- **WHEN** the styles are read
- **THEN** the back link, the case title and the section headings carry the halo, in the page's background color, which is on in the storm theme only

#### Scenario: No strip is cut off
- **WHEN** a hearing's page is drawn 320 px wide
- **THEN** every strip shows whole and the page is no wider than the window

### Requirement: Calm button motion
Buttons, link buttons, the start button, the filter chips, the mode tiles and the snow button SHALL lift slightly and brighten on hover, only where the pointer can hover, and press in slightly when clicked. Their colors SHALL fade over a short time. A disabled or busy button SHALL NOT move. There SHALL be no bouncing or pulsing. Text links SHALL stay as they are. The keyboard focus ring and the mode tiles' radios SHALL keep working.

#### Scenario: Hover only where it can hover
- **WHEN** the styles are read
- **THEN** every hover lift sits inside `@media (hover: hover)`, and no rule outside it lifts a button on hover

#### Scenario: Disabled and busy stay still
- **WHEN** the styles are read
- **THEN** no lift or press applies to a disabled button or to the start button while it is busy

#### Scenario: Calm, not bouncing
- **WHEN** the styles are read
- **THEN** the motion uses transitions only (no keyframe animation on a button, chip or tile), with durations from the tokens

#### Scenario: Hover colors keep their contrast
- **WHEN** the hover colors are checked in every theme
- **THEN** each hover text/background pair meets WCAG AA (4.5:1 for text)

#### Scenario: The radios still work
- **WHEN** the mode tile styles are read
- **THEN** the radio stays clipped inside its tile (never removed), and the tile's focus ring is unchanged

### Requirement: The snow scripts follow the page's script rules
The snow scripts SHALL live under the static folder, so the existing checks read them: no HTML writes, no strings run as code, no inline styles or color values, no words and no speaker names or ids. The module that decides the snow choice SHALL use no browser object; it gets the storage passed in. Each page SHALL still load exactly one script file.

#### Scenario: The checks read the snow scripts
- **WHEN** the JS checks collect their files
- **THEN** the snow and site modules are among them, and every check passes on them

#### Scenario: The choice module is pure
- **WHEN** the preference module is read and imported in Node
- **THEN** it names no browser object and imports without a browser

#### Scenario: One script per page
- **WHEN** the home page and a hearing's page are requested
- **THEN** each still loads only its own entry module (the start script, the hearing script), which also sets up the snow button
