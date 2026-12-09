# Spec Delta

## ADDED Requirements

### Requirement: The home page has a start form with the mode only
The home page SHALL have a start form with exactly two radio buttons named `mode`, with the values `multi` and `single`, and one start button. The `HEARING_MODE` setting's value SHALL be checked when the page loads. The form SHALL hold no model, seed or other field. It SHALL use `action="/"` and `method="get"`, so a native submission can never start a hearing.

#### Scenario: The default mode is checked
- **WHEN** the home page is requested with `HEARING_MODE` set to `multi`, and again with it set to `single`
- **THEN** each time, exactly that radio button is checked and the other is not

#### Scenario: Mode only
- **WHEN** the home page's form is read
- **THEN** its only inputs are the two `mode` radio buttons, and no model id from the settings appears in the HTML

#### Scenario: A native submission goes home
- **WHEN** the home page's form is read
- **THEN** its `action` is `/` and its `method` is `get`

### Requirement: The home page's start data comes from the server
The home page SHALL carry one JSON data block built on the server, holding the mode choices with their labels, the default mode, the start URL `/hearings` and the page words. The start form's template and scripts SHALL take every word from the page words, and SHALL NOT hard-code any text a visitor sees or hears.

#### Scenario: The data block matches the settings and the words
- **WHEN** the home page is requested and its JSON data block is parsed
- **THEN** its modes are `multi` and `single` with the mode labels from the page words, its default mode equals `HEARING_MODE`, its start URL is `/hearings`, and its words equal the page words

### Requirement: Without JavaScript the start button stays hidden
With JavaScript off, the home page SHALL show a notice that starting a hearing needs JavaScript, and the start button SHALL be invisible. The button SHALL be hidden by a class that keeps its space, so that showing it moves nothing. The start script SHALL remove that class when it loads.

#### Scenario: The notice and the hidden button
- **WHEN** the home page is requested
- **THEN** it has a `<noscript>` element holding the home page's "needs JavaScript" notice from the page words, and the start button carries the hiding class

#### Scenario: The hiding class keeps the space
- **WHEN** `page.css` is read
- **THEN** the hiding class sets `visibility: hidden` and does not set `display: none`

### Requirement: Only one start request at a time
A submit of the form, by the button or by the Enter key, SHALL send one start request with the chosen mode, unless a request is already in flight. Then no second request SHALL be sent. While a request is in flight, the button SHALL be disabled and read "Starting…" from the page words, at the same size, and a polite status region SHALL announce "Starting…".

#### Scenario: A second submit is refused
- **WHEN** the form state is asked to begin a start twice, with no reply in between
- **THEN** the first begin is accepted with the chosen mode and the second is refused

#### Scenario: The in-flight view
- **WHEN** a start has begun
- **THEN** the view has the button disabled, its label is the "Starting…" word, the status text is the "Starting…" word, and no banner is shown

#### Scenario: Both labels are in the button
- **WHEN** the home page is requested
- **THEN** the start button holds both its idle label and its "Starting…" label from the page words, and the home page has exactly one element with `role="status"`

#### Scenario: The label swap keeps the size
- **WHEN** `page.css` is read
- **THEN** the start button is an inline grid, both labels sit in its one cell (`grid-area: 1 / 1`), the label not in use has `visibility: hidden` (the "Starting…" label by default, the idle label while busy), the "Starting…" label is visible while busy, and no label is taken out of the layout with `display`

### Requirement: A started hearing opens its page
A 201 reply whose JSON body has a `url` of exactly `/hearings/` followed by 32 lowercase hexadecimal characters SHALL send the visitor to that URL, in the same tab, as a new history entry. Any other 201 SHALL be treated as a failed start: a missing or malformed `url`, or a body that is not JSON.

#### Scenario: A good reply
- **WHEN** the reply is 201 with a body whose `url` is `/hearings/` followed by 32 lowercase hex characters
- **THEN** the outcome is "go to" that URL

#### Scenario: A bad page URL
- **WHEN** the reply is 201 with a body whose `url` is missing, `null`, `/x`, `//evil.example/hearings/` plus 32 hex characters, `https://evil.example/hearings/` plus 32 hex characters, `/hearings/../x`, `/hearings/` plus 32 uppercase hex characters, `/hearings/` plus 31 hex characters, or `/hearings/` plus 32 hex characters and `/events`
- **THEN** the outcome is the generic start error, and no navigation happens

#### Scenario: A body that is not JSON
- **WHEN** the reply is 201 and its body cannot be parsed as JSON
- **THEN** the outcome is the generic start error

#### Scenario: The server's ids fit the pattern
- **WHEN** a hearing is started with `POST /hearings`
- **THEN** the reply's `url` is `/hearings/` followed by 32 lowercase hex characters

### Requirement: A refused or failed start shows a banner from the page words
A failed start SHALL show one banner, chosen by the outcome: too busy (503), demo mode only (403), set-up failed (500), network failure (the request rejects or times out), or a generic start error (any other status, or a bad 201). The banner's text SHALL come only from the page words, never from the reply body. It SHALL be written into one `role="alert"` region that is in the page from the start.

#### Scenario: Each status has its banner
- **WHEN** the reply's status is 503, 403, 500, 422, 404 or 502
- **THEN** the banner is, in turn, too busy, demo mode only, set-up failed, and the generic start error for the last three

#### Scenario: A network failure
- **WHEN** the start request rejects (no reply at all), or is stopped by its timeout
- **THEN** the banner is the network failure banner

#### Scenario: The server's message is never shown
- **WHEN** a 503, 403 or 500 reply carries a `detail` text
- **THEN** the banner text equals the page word for that banner and does not contain the `detail` text

#### Scenario: One alert region, there from the start
- **WHEN** the home page is requested
- **THEN** it has exactly one element with `role="alert"`, and it holds no text: only the empty banner and the empty, `aria-hidden` copy of an old banner

### Requirement: The empty alert region stays in the accessibility tree
The `role="alert"` region SHALL stay in the accessibility tree while it is empty, so assistive technology knows it before a banner is written (B120). It SHALL NOT be hidden with `display: none`, and while empty it SHALL take no space: no margin, padding or border.

#### Scenario: The empty alert region takes no space and stays in the tree
- **WHEN** `page.css` is read
- **THEN** no rule for the alert region or its banners uses `display: none`, the region sets no margin, padding or border, and an empty banner has margin, padding and border 0

### Requirement: The busy banner's wait comes from Retry-After
The too-busy banner SHALL tell the visitor to wait the number of seconds in the reply's `Retry-After` header when it is a whole number from 1 to 3600 written only in digits. In every other case the banner SHALL say "in a moment" instead. No fixed number of seconds SHALL appear in the page (B101).

#### Scenario: A usable wait
- **WHEN** a 503 reply has `Retry-After` of `30`, `1`, `3600` or `030`
- **THEN** the banner names 30, 1, 3600 and 30 seconds, using the singular word for 1

#### Scenario: An unusable wait
- **WHEN** a 503 reply has no `Retry-After`, or one of ``, `0`, `3601`, `30.0`, ` 30`, `-5`, `1e3`, `+30` or `Wed, 21 Oct 2026 07:28:00 GMT`
- **THEN** the banner says "in a moment" and names no number

### Requirement: After a banner the button is ready and has focus
After a failed start, the button SHALL be enabled with its idle label, the status region SHALL be empty, and keyboard focus SHALL move to the button, so that a visitor can try again at once. A new submit SHALL hide the previous banner but keep its space, so the page's height does not change and the button does not move, until the new reply replaces it.

#### Scenario: Ready again
- **WHEN** a start has begun and then failed with any banner
- **THEN** the view has the button enabled with its idle label, an empty status text, the banner's text, and a request to focus the button

#### Scenario: A new try hides the old banner
- **WHEN** a start has failed and a new start begins
- **THEN** the view shows no banner, and the old banner's text is kept as the hidden old banner, which keeps its space

#### Scenario: The next banner takes the old banner's place
- **WHEN** a start has failed, a new start begins, and it fails too
- **THEN** the view shows the new banner and no old banner

#### Scenario: A new try keeps the old banner's space
- **WHEN** `page.css` is read
- **THEN** the alert region is a grid, the banner and the old banner's copy share its one cell (`grid-area: 1 / 1`), and the copy has `visibility: hidden` and sets no `display`

### Requirement: A start request that never answers times out
The start request SHALL be abandoned after 60 seconds without a reply, long enough for a sleeping site to wake. A timeout SHALL count as a network failure.

#### Scenario: The timeout length
- **WHEN** the start script's timeout is read
- **THEN** it is 60000 milliseconds

#### Scenario: A timeout is a network failure
- **WHEN** the start request ends with a timeout error
- **THEN** the outcome is the network failure banner, and the button is ready again

### Requirement: Coming back to the home page resets the form
When the home page is shown again from the browser's back-forward cache (the Back button after a start), the form SHALL be reset: no request in flight, the button enabled with its idle label, no banner and an empty status region. A normal page load SHALL change nothing.

#### Scenario: Back after a start
- **WHEN** a start has begun, and the page is then shown with `persisted` true
- **THEN** the state is idle, a new start can begin, and the view has the button enabled with its idle label, no banner and an empty status text

#### Scenario: A first load
- **WHEN** the page is shown with `persisted` false
- **THEN** the state does not change

#### Scenario: A late reply after the reset is ignored
- **WHEN** a start has begun, the page is shown with `persisted` true, and the first request's reply then arrives
- **THEN** no banner is shown and no navigation happens, and the state stays idle

#### Scenario: A late reply during a newer start is ignored
- **WHEN** a start has begun, the page is shown with `persisted` true, a second start begins, and the first request's reply then arrives
- **THEN** the first reply changes nothing: the second start is still in flight, and only its own reply decides the outcome

### Requirement: A failed start's banner is in view
The banner region SHALL come directly after the start button. After a failed start, the page SHALL scroll the banner into view with the least movement (`block: "nearest"`), so the banner is visible even on a phone with the button near the bottom of the screen. A successful start and an in-flight request SHALL NOT scroll.

#### Scenario: The banner sits right under the button
- **WHEN** the home page is requested
- **THEN** the element right after the start button is the `role="alert"` region

#### Scenario: A failed start scrolls the banner into view
- **WHEN** a start fails with any banner in the page's script
- **THEN** the banner element is asked to scroll into view with `block: "nearest"`, after focus has moved to the button

#### Scenario: No scroll without a banner
- **WHEN** a start begins, and when a start succeeds
- **THEN** no scroll is asked for

#### Scenario: Visible on a phone
- **WHEN** a start is refused in a real browser at 375 px wide, with the page scrolled so the button is at the bottom of the screen
- **THEN** after the refusal the whole banner is inside the window

### Requirement: The page's script applies the start rules
The start script SHALL write the idle view when it loads, listen to the form's `submit` event and to `pageshow`, send the request with the chosen mode and a 60-second timeout, write every view as text, move focus as the view asks, and go to the page URL only for a good reply. The form and its button SHALL carry `autocomplete="off"`, so the browser does not restore a disabled button on a reload. It SHALL be testable with a stand-in page, request function and timeout, without real waiting.

#### Scenario: One request for two submits
- **WHEN** the form is submitted twice before the first request answers
- **THEN** one request is sent, as a POST to `/hearings` with the JSON body `{"mode": <the checked mode>}`, and both submit events have their default prevented

#### Scenario: The page while in flight
- **WHEN** a request is in flight
- **THEN** the button is disabled, shows its "Starting…" label, and the status region holds the "Starting…" word

#### Scenario: The page after a banner
- **WHEN** the request answers 503, 403 or 500, or rejects
- **THEN** the button is enabled with its idle label, has focus, the status region is empty and the banner region holds the banner's words

#### Scenario: A new try clears the banner
- **WHEN** a start has failed and the form is submitted again
- **THEN** the banner is empty while the new request is in flight, the hidden copy holds the old banner's words, and when the new reply is a banner it replaces the copy

#### Scenario: A first load writes the idle view
- **WHEN** the script starts on a page whose button is disabled with the busy class and whose banner, copy and status hold text, as a browser may restore them on a reload
- **THEN** the button is enabled with its idle label, the banner, the copy and the status are empty, and neither focus nor scroll is asked for

#### Scenario: The timeout
- **WHEN** a request is sent
- **THEN** it carries a timeout signal of 60000 milliseconds, and when that signal fires the page shows the network banner

#### Scenario: Navigation only for a good page URL
- **WHEN** the request answers 201 with a good page URL, and separately with a bad one
- **THEN** the page goes to the good URL, and for the bad one it does not navigate and shows the generic start error

#### Scenario: The browser restores no form state
- **WHEN** the home page is requested
- **THEN** the start form and the start button each carry `autocomplete="off"`

#### Scenario: Back and first load in the page
- **WHEN** `pageshow` fires with `persisted` true while a request is in flight, and separately with `persisted` false
- **THEN** with `persisted` true the button is enabled with its idle label and the banner and status are empty; with `persisted` false nothing changes

#### Scenario: A late reply in the page
- **WHEN** `pageshow` fires with `persisted` true while a request is in flight, and that request then answers
- **THEN** the page does not navigate and shows no banner

### Requirement: The start form fits a phone and nothing jumps
At a width of 375 px, the home page SHALL have no horizontal scrolling, and the radio buttons SHALL be stacked. Showing the start button, switching its label to "Starting…" and showing a banner SHALL NOT move anything above the banner. A new try after a banner SHALL NOT change the page's height.

#### Scenario: Phone width
- **WHEN** the home page is viewed in a real browser at 375 px wide
- **THEN** the page is no wider than the window, and the two radio buttons are one above the other

#### Scenario: No layout jumps
- **WHEN** a start is sent and refused in a real browser
- **THEN** the button's position and size are the same before the script loads, after it loads, while it reads "Starting…" and after the banner appears, and the banner appears below the button

#### Scenario: A new try near the end of the page
- **WHEN** in a real browser at 375 x 740, with the page scrolled to its end, a start is refused and the button is pressed again
- **THEN** the page's height and the button's position on the screen are the same before and after the second press

### Requirement: The start scripts follow the page's script rules
The start scripts SHALL live under the static folder, so the existing checks read them: no HTML writes, no strings run as code, no inline styles or color values, and no speaker names or ids. They SHALL write words into the page only as text.

#### Scenario: The checks read the start scripts
- **WHEN** the JS checks collect their files
- **THEN** both start modules are among them, and every check passes on them
