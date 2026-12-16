# page Specification

## Purpose

The hearing page: a server-rendered page per hearing that shows the cast from the case data and turns the hearing's events into the live page (arguments, rulings, models, usage, the plain count and every end state), the same way whether the events arrive live or are replayed, plus the checks that keep the page files safe and consistent.

## Requirements

### Requirement: A known hearing has its own page
A GET to `/hearings/<id>` for a hearing the runner holds, running or ended, SHALL reply 200 with an HTML page: the case header, then one card per speaker in the case's order (advocates grouped by seat, then judges), each with its name, role line and the label "Waiting". The page SHALL NOT contain any model id; models SHALL reach it only through events. With JavaScript off, a notice SHALL say the live view needs JavaScript.

#### Scenario: A running hearing's page
- **WHEN** a hearing is started and its page is requested while it runs
- **THEN** the reply is 200 `text/html`, the page shows the case id and title, and it has seven cards in the case's order, each with its speaker's name and role line from the case data and the label "Waiting"

#### Scenario: An ended hearing's page
- **WHEN** a hearing has finished and its page is requested
- **THEN** the reply is 200 with the same server-rendered page (every card "Waiting" until the events are applied)

#### Scenario: No model id in the page
- **WHEN** a hearing's page is requested
- **THEN** none of that hearing's model ids (from its lineup) and none of the configured model ids appear anywhere in the HTML

#### Scenario: JavaScript off
- **WHEN** a hearing's page is requested
- **THEN** it contains a `<noscript>` element holding the "needs JavaScript" notice from the page words

### Requirement: An unknown hearing gets an HTML not-found page; the API's 404s do not change
A GET to `/hearings/<id>` for an id that is neither in memory nor, when storage is "on", in the store SHALL reply 404 with an HTML page that says no hearing has that id and links home. With storage "off" or "error" its text SHALL be today's in-memory text, unchanged; with storage "on", the saved text, which does not say "memory". Both come from the page words. Every other 404 SHALL stay JSON: the events and export routes (same text), and unmatched paths.

#### Scenario: An id that was never started
- **WHEN** `/hearings/does-not-exist` is requested with no `DATABASE_URL`
- **THEN** the reply is 404 `text/html` with the not-found heading, the in-memory text and a link to `/`

#### Scenario: An unknown id with storage on
- **WHEN** `/hearings/does-not-exist` is requested with a working SQLite file
- **THEN** the reply is 404 `text/html` with the not-found heading, the saved text and a link to `/`, and the page does not contain "memory"

#### Scenario: An unknown id when the database could not be opened
- **WHEN** `/hearings/does-not-exist` is requested with a SQLite file in a folder that does not exist
- **THEN** the reply is 404 `text/html` with the in-memory text

#### Scenario: A dropped hearing
- **WHEN** more hearings than the runner keeps have ended with no `DATABASE_URL`, and the page of the oldest is requested
- **THEN** the reply is the 404 HTML not-found page

#### Scenario: A dropped hearing that was saved
- **WHEN** more hearings than the runner keeps have ended with storage "on", and the page of the oldest is requested
- **THEN** the reply is 200 with the hearing's page

#### Scenario: The events route keeps its JSON 404
- **WHEN** `/hearings/does-not-exist/events` is requested
- **THEN** the reply is 404 `application/json` whose `detail` equals the not-found page's text for the same storage state

#### Scenario: An unknown path keeps its JSON 404
- **WHEN** a path no route matches, such as `/no-such-page`, is requested
- **THEN** the reply is 404 `application/json`

### Requirement: The page's data comes from the server
The page SHALL carry one JSON data block built on the server: the speakers from the case data (key, name, side, role line, initials, avatar), the section headings from the output formats, the count label, the page words, whether this hearing is offline, the URL of the hearing's event stream and the URL of its export. The page's templates and scripts SHALL NOT hard-code any speaker's name, key or heading.

#### Scenario: The data block matches the case
- **WHEN** a hearing's page is requested and its JSON data block is parsed
- **THEN** its speaker keys, names, sides and role lines equal the case data, in the case's order

#### Scenario: Headings and the count label
- **WHEN** the data block is parsed
- **THEN** its argument and ruling headings equal the section labels of the advocate and judge formats, in order, and its count label is "Count of rulings (not the court's verdict)"

#### Scenario: Demo flag and events URL
- **WHEN** an offline hearing's page is requested, and then a real one's, by an app that has a key
- **THEN** the data block's offline flag is true and then false, its events URL is `/hearings/<id>/events`, and only the offline hearing's page shows the offline notice

#### Scenario: The export URL
- **WHEN** a hearing's page is requested and its data block is parsed
- **THEN** its export URL is `/hearings/<id>/export.json`

#### Scenario: The data block is safe inside the page
- **WHEN** the data block is built from strings holding `</script>`, `<` and `&`
- **THEN** the HTML holds them escaped, so the block cannot end early, and parsing it gives back the original strings

### Requirement: Avatars, with initials as the fallback
Each card SHALL show the speaker's avatar file, `static/avatars/<key>.svg`, `.png` or `.jpg` (in that order), when one exists. Otherwise it SHALL show initials computed on the server: for an advocate, the first letters of the first and last words of the name; for a judge, the judge's letter from its label. Avatars and initials SHALL be decorative: hidden from screen readers, since the name is next to them. The repository SHALL hold one picture for each of the seven speakers.

#### Scenario: No avatar files
- **WHEN** the avatars folder has no file for a speaker
- **THEN** the card shows that speaker's initials, uppercase, computed from the case data (two letters for each advocate, one letter for each judge)

#### Scenario: An avatar file is used
- **WHEN** a temporary avatars folder holds `<key>.svg` for one speaker, `<key>.png` for another and `<key>.jpg` for a third
- **THEN** those three cards show their files, and the others show initials

#### Scenario: SVG before PNG
- **WHEN** both `<key>.svg` and `<key>.png` exist for one speaker
- **THEN** the card uses the SVG

#### Scenario: PNG before JPEG
- **WHEN** both `<key>.png` and `<key>.jpg` exist for one speaker, and no `<key>.svg`
- **THEN** the card uses the PNG

#### Scenario: Avatars are decorative
- **WHEN** a card shows an avatar or initials
- **THEN** the avatar element is `aria-hidden="true"`, an image has empty `alt`, and an avatar SVG committed to the repo holds no `<title>` element

#### Scenario: The committed pictures
- **WHEN** the committed avatars folder is read
- **THEN** it holds `<key>.jpg` for each of the seven speakers and no other picture, each a 512×512 JPEG with no text metadata (no EXIF, XMP, IPTC or comment segment)

#### Scenario: The hearing page shows the pictures
- **WHEN** a hearing's page is requested with the committed avatars folder
- **THEN** every speaker's card, the judges' cards included, shows its `/static/avatars/<key>.jpg` with empty `alt`, and no card shows initials

### Requirement: Each event is applied once, in index order
The renderer SHALL apply events by their index through one table from event type to handler, covering all 13 event types (the engine's 12 and the runner's "hearing stopped"). An event whose type is not in the table SHALL be ignored, and its index SHALL still count as applied. An event whose index is at or below the last applied index SHALL change nothing. An event after a gap (its index more than one above the last) SHALL still be applied.

#### Scenario: Every event type has a handler
- **WHEN** the renderer's table is listed
- **THEN** it has exactly the 13 event types of the runner's event union

#### Scenario: An unknown event type
- **WHEN** an event of type `something_new` arrives
- **THEN** the page state is unchanged, except that the last applied index moves to it

#### Scenario: A repeated index
- **WHEN** a text event is applied, and then the same index arrives again
- **THEN** that speaker's text holds the piece once

#### Scenario: A gap
- **WHEN** events 0 to 5 are applied and the next event has index 9
- **THEN** event 9 is applied

### Requirement: Replay gives the same page as live
Applying a hearing's whole list of events in one go, applying them one at a time, and applying them with repeats and with resumes from any earlier index SHALL give the same page state.

#### Scenario: All at once and one by one
- **WHEN** each committed event fixture is applied in one go, and separately one event at a time
- **THEN** the two final states are deeply equal

#### Scenario: Repeats and resumes
- **WHEN** each fixture is applied with every event sent twice, and separately with resumes that restart from random earlier indexes (fixed seed)
- **THEN** each final state is deeply equal to the state from applying the fixture once

### Requirement: Speaker states follow the events
Each card SHALL be in exactly one of seven states, each shown by a text label: Waiting, Speaking, Retrying, Done, Failed, Not given or Stopped. The states SHALL follow the event-to-page contract of the hearing page design (the scenarios below). A failed attempt's text SHALL be dropped, and text from an older attempt ignored. After a final event, no card SHALL be Speaking or Retrying.

#### Scenario: Waiting, Speaking, Done
- **WHEN** an advocate's `attempt_started`, then `text` pieces, then `attempt_finished` and `argument_done` with `given: true` are applied
- **THEN** the card goes Waiting → Speaking → Done, and its text is the pieces joined in order

#### Scenario: A failed attempt's text is dropped
- **WHEN** a speaker's attempt 1 streams text and then gets `attempt_failed` with outcome `unreadable`
- **THEN** the card shows Retrying, its live text is empty, and attempt 1's text is kept only as the discarded attempt

#### Scenario: Text from an older attempt is ignored
- **WHEN** attempt 2 has started and a `text` event tagged attempt 1 arrives
- **THEN** the card's text does not change

#### Scenario: A cancelled attempt
- **WHEN** `attempt_failed` with outcome `cancelled` is applied
- **THEN** the card shows Stopped and its live text is dropped

#### Scenario: A ruling not given
- **WHEN** `ruling_done` with `verdict: null` is applied
- **THEN** the judge's card shows Not given

#### Scenario: An advocate fails the hearing
- **WHEN** the fixture where one advocate gives no argument is applied
- **THEN** that advocate shows Failed, the speakers the result marks cancelled or not run show Stopped, the hearing-failed banner shows, there is no count, and no card is Speaking or Retrying

#### Scenario: Auth failure ends the hearing
- **WHEN** the fixture where a call fails with `auth` is applied
- **THEN** the speaker named in the failure shows Failed (not Retrying, though its last own event was `attempt_failed`), and no card is Speaking or Retrying

#### Scenario: The hearing is stopped
- **WHEN** the fixture that ends with `hearing_stopped` is applied
- **THEN** the hearing-stopped banner shows the event's message, every card that was not Done, Failed or Not given shows Stopped, and there is no count

#### Scenario: An advocate's argument is not given
- **WHEN** `argument_done` with `given: false` is applied
- **THEN** the advocate's card shows Failed

#### Scenario: Every state has a label
- **WHEN** the renderer's view of a card is taken in each of the seven states
- **THEN** each has a different text label from the page words, and a state class

### Requirement: Rulings and the count
A judge's verdict SHALL show as soon as `ruling_done` gives it. On `hearing_finished`, each given ruling's streamed text SHALL be replaced by its parsed sections under the ruling headings. `hearing_finished` SHALL not change an advocate's card; an advocate's parts come only from its own `argument_done`. The count band SHALL show the plain count under the count label, never a merged, winning or majority verdict.

#### Scenario: The rulings replace the judges' text
- **WHEN** the finished fixture is applied
- **THEN** each judge's view holds the five ruling sections from the result, in the format's order with its headings and the reasons as a list, and no streamed text

#### Scenario: A verdict shows before the end
- **WHEN** `ruling_done` with a verdict is applied before `hearing_finished`
- **THEN** the judge's card shows Done with that verdict above its streamed text

#### Scenario: A ruling not given stays not given
- **WHEN** the not-given fixture is applied in full
- **THEN** that judge's card shows Not given and has no sections

#### Scenario: Advocates keep their text
- **WHEN** the finished fixture is applied
- **THEN** each advocate's text in the page state equals the text streamed by its accepted attempt (the view shows its labeled parts instead)

#### Scenario: The end does not touch the advocates
- **WHEN** the finished fixture is applied up to just before `hearing_finished`, and then `hearing_finished` is applied
- **THEN** every advocate's view is the same before and after it

#### Scenario: The count
- **WHEN** the `count` event is applied
- **THEN** the count band shows "Count of rulings (not the court's verdict)" and one number for each allowed verdict and for not given, from the event, with no other verdict text

### Requirement: Models, seed and usage come from the events
For a real hearing, models SHALL come only from `hearing_started` and `substitution` (shown as old, then new), and the mode, seed and prompt version from `hearing_started`. Each card SHALL show its calls' summed tokens, cost and latency, and the hearing's totals SHALL come from the final event's result. An unknown usage or an unknown cost SHALL mark the cost incomplete. An offline hearing SHALL show none of these but the seed and prompt version.

#### Scenario: Models from the start event
- **WHEN** `hearing_started` of a real hearing is applied
- **THEN** each card's model is the event's model for that speaker, and the mode, seed and prompt version show

#### Scenario: A switch to a spare
- **WHEN** `substitution` is applied for a speaker
- **THEN** that card shows the old model, then the new one

#### Scenario: Usage adds up
- **WHEN** a speaker has one failed attempt with usage and one accepted attempt with usage
- **THEN** its tokens, cost and latency are the sums of both, and its call count is 2

#### Scenario: Totals from the result
- **WHEN** a final event with a result is applied
- **THEN** the hearing's total tokens and cost equal the result's totals

#### Scenario: Simulated in demo mode
- **WHEN** an offline hearing is replayed to its end, with a switch to a spare in it
- **THEN** at no point does any card, total or note hold a model name, a token count or a "$", and every card's model line holds the ready-made words

#### Scenario: Unknown usage
- **WHEN** an `attempt_finished` arrives with no usage
- **THEN** that card's cost is marked incomplete

#### Scenario: Unknown cost
- **WHEN** an `attempt_finished` arrives with token counts and a cost of null
- **THEN** the card adds the token counts, its cost does not change, and the cost is marked incomplete

### Requirement: A connection lost for good is shown, without claiming a restart
When the event stream closes for good before a final event has been applied, the page SHALL show the "connection lost" banner. The banner SHALL offer to reload the page and SHALL link to the home page, and SHALL NOT say that the site restarted. After a final event, the page SHALL close the stream itself, and a later close SHALL show nothing.

#### Scenario: Closed before the end
- **WHEN** some events are applied and then the stream closes for good
- **THEN** the state says the connection is lost, and the banner view has the reload and home actions

#### Scenario: Closed after the end
- **WHEN** a fixture is applied in full and then the stream closes
- **THEN** the state does not say the connection is lost

#### Scenario: The banner's words
- **WHEN** the connection-lost banner text is read from the page words
- **THEN** it does not contain "restart"

### Requirement: Announcements for screen readers
The page SHALL have exactly one `aria-live="polite"` region. It SHALL announce each finished argument (the speaker's name and the outcome), each finished ruling (the judge's label and the verdict, or "not given"), and the end of the hearing (finished, failed or stopped) or a lost connection. It SHALL NOT announce streamed text or a speaker starting. Replaying events SHALL NOT announce the same thing twice.

#### Scenario: One live region
- **WHEN** a hearing's page is requested
- **THEN** the HTML has exactly one element with `aria-live`, and its value is `polite`

#### Scenario: What is announced
- **WHEN** the finished fixture is applied
- **THEN** the announcements are, in order, the four finished arguments, the three finished rulings and the hearing's end, and none holds streamed text

#### Scenario: Text is never announced
- **WHEN** `attempt_started` and `text` events are applied
- **THEN** no announcement is added

#### Scenario: No repeats on replay
- **WHEN** a fixture is applied with every event sent twice
- **THEN** the announcements equal those from applying it once

### Requirement: Templates hold no inline code
Templates SHALL NOT contain an event-handler attribute (any attribute named `on` followed by letters, such as `onclick`), a `javascript:` URL, a `style=` attribute, a `<style>` element, or a `<script>` other than one with `src` and no body or one of type `application/json`. The checks SHALL run on every template, in every subfolder, and SHALL catch bad samples, and removing a check SHALL make a test fail.

#### Scenario: Event handlers and javascript: URLs are refused
- **WHEN** the template checks run on samples holding `onclick="go()"`, `ONLOAD = 'x'`, `href="javascript:go()"` and `href=" JavaScript:go()"`
- **THEN** each sample is reported

#### Scenario: Ordinary attributes pass
- **WHEN** the checks run on samples holding `data-on="x"`, `class="online"` and a link to `/hearings/1`
- **THEN** none is reported

#### Scenario: The real templates pass
- **WHEN** the checks run on every file in the templates folder and its subfolders
- **THEN** nothing is reported

#### Scenario: A bad template in a subfolder is found
- **WHEN** a template holding `onclick="go()"` is placed in a subfolder of a scanned folder
- **THEN** the check reports it

#### Scenario: A removed check fails a test
- **WHEN** any template check is replaced by one that reports nothing
- **THEN** a test fails

### Requirement: The page's scripts write no HTML and run no strings as code
Scripts in the static folder and any of its subfolders SHALL NOT use `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `eval` or `new Function`. Model text SHALL enter the page only as text. The check SHALL catch bad samples, and removing it SHALL make a test fail.

#### Scenario: Unsafe calls are refused
- **WHEN** the check runs on samples using `el.innerHTML = t`, `el.outerHTML=t`, `el.insertAdjacentHTML('beforeend', t)`, `document.write(t)`, `eval(t)` and `new Function(t)`
- **THEN** each sample is reported

#### Scenario: Text writes pass
- **WHEN** the check runs on a sample using `el.textContent = t` and `document.createElement('p')`
- **THEN** nothing is reported

#### Scenario: The real scripts pass
- **WHEN** the check runs on every `.js` file in the static folder and its subfolders
- **THEN** nothing is reported

#### Scenario: A bad script in a subfolder is found
- **WHEN** a script using `innerHTML`, a color value, `.style` and a speaker id is placed two folders deep in a scanned folder
- **THEN** the JS safety check, the color check, the inline-style check and the speaker-id check each report it

#### Scenario: A removed check fails a test
- **WHEN** the check is replaced by one that reports nothing
- **THEN** a test fails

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

### Requirement: The home page has a start form with the mode only
The home page SHALL have a start form for real hearings with exactly two radio buttons named `mode`, with the values `multi` and `single`, and one start button. The `HEARING_MODE` setting's value SHALL be checked when the page loads. The form SHALL hold no model, seed or other field. It SHALL use `action="/"` and `method="get"`, so a native submission can never start a hearing.

#### Scenario: The default mode is checked
- **WHEN** the home page is requested with `HEARING_MODE` set to `multi`, and again with it set to `single`
- **THEN** each time, exactly that radio button is checked and the other is not

#### Scenario: Mode only
- **WHEN** the real hearings' form is read
- **THEN** its only inputs are the two `mode` radio buttons, and no model id from the settings appears in the HTML

#### Scenario: A native submission goes home
- **WHEN** each of the home page's two forms is read
- **THEN** its `action` is `/` and its `method` is `get`

### Requirement: The home page's start data comes from the server
The home page SHALL carry one JSON data block built on the server, holding the mode choices with their labels, the default mode, the start URL `/hearings`, the state URL `/real-hearings`, whether real hearings are known to be not open, and the page words. It SHALL NOT hold the credit, the limit or the minimum. The start form's template and scripts SHALL take every word from the page words, and SHALL NOT hard-code any text a visitor sees or hears.

#### Scenario: The data block matches the settings and the words
- **WHEN** the home page is requested and its JSON data block is parsed
- **THEN** its modes are `multi` and `single` with the mode labels from the page words, its default mode equals `HEARING_MODE`, its start URL is `/hearings`, its state URL is `/real-hearings`, and its words equal the page words

### Requirement: Without JavaScript the start button stays hidden
With JavaScript off, the home page SHALL show a notice that starting a hearing needs JavaScript, and both start buttons SHALL be invisible. Each button SHALL be hidden by a class that keeps its space, so that showing it moves nothing. The start script SHALL remove that class when it loads.

#### Scenario: The notice and the hidden button
- **WHEN** the home page is requested
- **THEN** it has a `<noscript>` element holding the home page's "needs JavaScript" notice from the page words, and both start buttons carry the hiding class

#### Scenario: The hiding class keeps the space
- **WHEN** `page.css` is read
- **THEN** the hiding class sets `visibility: hidden` and does not set `display: none`

### Requirement: Only one start request at a time
A submit of either form, by its button or by the Enter key, SHALL send one start request, for a real hearing in the chosen mode or for an offline hearing, unless a request from either form is already in flight. Then no second request SHALL be sent. While a request is in flight, its form's button SHALL be disabled and read "Starting…" from the page words, at the same size, and a polite status region SHALL announce "Starting…".

#### Scenario: A second submit is refused
- **WHEN** the form state is asked to begin a start twice, with no reply in between
- **THEN** the first begin is accepted with the chosen mode and the second is refused

#### Scenario: The in-flight view
- **WHEN** a start has begun
- **THEN** the view has the button disabled, its label is the "Starting…" word, the status text is the "Starting…" word, and no banner is shown

#### Scenario: Both labels are in the button
- **WHEN** the home page is requested
- **THEN** the start button holds both its idle label and its "Starting…" label from the page words, and each of the two forms has exactly one element with `role="status"`

#### Scenario: The label swap keeps the size
- **WHEN** `page.css` is read
- **THEN** the start button is an inline grid, both labels sit in its one cell (`grid-area: 1 / 1`), the label not in use has `visibility: hidden` (the "Starting…" label by default, the idle label while busy), the "Starting…" label is visible while busy, and no label is taken out of the layout with `display`

#### Scenario: One request for the two forms
- **WHEN** a real start is in flight and the offline form is submitted, or the other way round
- **THEN** no second request is sent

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
A failed start SHALL show one banner, chosen by the outcome: too busy (503), set-up failed (500), network failure (the request rejects or times out), or a generic start error (any other status, or a bad 201). The banner's text SHALL come only from the page words, never from the reply body. It SHALL be written into its form's one `role="alert"` region that is in the page from the start. A 403 with a known reason SHALL show no banner: it SHALL turn the real box grey with that reason.

#### Scenario: Each status has its banner
- **WHEN** the reply's status is 503, 500, 422, 404, 502, or 403 with no known reason
- **THEN** the banner is, in turn, too busy, set-up failed, and the generic start error for the last four

#### Scenario: A network failure
- **WHEN** the start request rejects (no reply at all), or is stopped by its timeout
- **THEN** the banner is the network failure banner

#### Scenario: The server's message is never shown
- **WHEN** a 503 or 500 reply carries a `detail` text
- **THEN** the banner text equals the page word for that banner and does not contain the `detail` text

#### Scenario: One alert region, there from the start
- **WHEN** the home page is requested
- **THEN** each of its two forms has exactly one element with `role="alert"`, and it holds no text: only the empty banner and the empty, `aria-hidden` copy of an old banner

#### Scenario: Refused with a reason
- **WHEN** a real start gets 403 with the reason `budget`, `not_open` or `unchecked`
- **THEN** no banner shows, and the real box is grey with that reason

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
When the home page is shown again from the browser's back-forward cache (the Back button after a start), the form SHALL be reset: no request in flight, the button enabled with its idle label, no banner and an empty status region, in both boxes, and the real box SHALL ask for its state again. A normal page load SHALL change nothing.

#### Scenario: Back after a start
- **WHEN** a start has begun, and the page is then shown with `persisted` true
- **THEN** the state is idle, a new start can begin, and the view has the button with its idle label, no banner and an empty status text; the real box is "checking" until its new state arrives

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
- **THEN** one request is sent, as a POST to `/hearings` with the JSON body `{"kind": "real", "mode": <the checked mode>}`, or `{"kind": "offline"}` for the offline form, and both submit events have their default prevented

#### Scenario: The page while in flight
- **WHEN** a request is in flight
- **THEN** the button is disabled, shows its "Starting…" label, and the status region holds the "Starting…" word

#### Scenario: The page after a banner
- **WHEN** the request answers 503 or 500, or rejects
- **THEN** the button is enabled with its idle label, has focus, the status region is empty and the banner region holds the banner's words

#### Scenario: A new try clears the banner
- **WHEN** a start has failed and the form is submitted again
- **THEN** the banner is empty while the new request is in flight, the hidden copy holds the old banner's words, and when the new reply is a banner it replaces the copy

#### Scenario: A first load writes the idle view
- **WHEN** the script starts on a page whose button is disabled with the busy class and whose banner, copy and status hold text, as a browser may restore them on a reload
- **THEN** the offline button is enabled with its idle label, the real button is too once its state is "open", the banner, the copy and the status are empty, and neither focus nor scroll is asked for

#### Scenario: The timeout
- **WHEN** a request is sent
- **THEN** it carries a timeout signal of 60000 milliseconds, and when that signal fires the page shows the network banner

#### Scenario: Navigation only for a good page URL
- **WHEN** the request answers 201 with a good page URL, and separately with a bad one
- **THEN** the page goes to the good URL, and for the bad one it does not navigate and shows the generic start error

#### Scenario: The browser restores no form state
- **WHEN** the home page is requested
- **THEN** both start forms and both start buttons carry `autocomplete="off"`

#### Scenario: Back and first load in the page
- **WHEN** `pageshow` fires with `persisted` true while a request is in flight, and separately with `persisted` false
- **THEN** with `persisted` true the offline button is enabled, the real box asks for its state again, and the banner and status are empty; with `persisted` false nothing changes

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

### Requirement: A speaker filter with four group buttons
A hearing's page SHALL have a speaker filter between the banners and the Arguments section: one `role="group"` with an accessible name, holding four `type="button"` buttons with `aria-pressed`: Everyone, one per advocate seat in the case's order, then Judges. Exactly one SHALL be pressed, Everyone on load. Every word SHALL come from the page words and the seats from the case data. The choice SHALL NOT be kept across a reload.

#### Scenario: Four buttons in order, Everyone pressed
- **WHEN** a hearing's page is requested
- **THEN** it has one `role="group"` filter with four `type="button"` buttons whose texts are, in order, the Everyone word, the word for each seat in the case's order and the Judges word, and only Everyone has `aria-pressed="true"`

#### Scenario: Exactly one button pressed
- **WHEN** any filter is chosen, from any other
- **THEN** exactly that button has `aria-pressed="true"` and the other three have `aria-pressed="false"`

#### Scenario: Every seat has its word
- **WHEN** the page words are compared with the case's seats
- **THEN** every seat has a filter word, and the filter's words name no character

#### Scenario: Not kept on reload
- **WHEN** a filter other than Everyone is chosen and the page is reloaded
- **THEN** Everyone is pressed again and every part shows, and the page's URL never changed

#### Scenario: An unknown choice means Everyone
- **WHEN** the filter is asked to show a choice it does not know
- **THEN** it shows what Everyone shows, with Everyone pressed

### Requirement: Each filter shows one group of cards
Everyone SHALL show every part. A seat's filter SHALL show that seat's column only, and hide the other seat's column and the Rulings section. Judges SHALL show the Rulings section only, and hide the Arguments section. The status line, the banners, the count of rulings and the hearing's totals SHALL never be hidden by the filter. The filter SHALL behave the same while a hearing runs, after it has ended, on a replay, and after the connection is lost.

#### Scenario: Defense
- **WHEN** Defense is chosen
- **THEN** the Defense column's cards show, and the Prosecution column and the Rulings section are hidden

#### Scenario: Prosecution
- **WHEN** Prosecution is chosen
- **THEN** the Prosecution column's cards show, and the Defense column and the Rulings section are hidden

#### Scenario: Judges
- **WHEN** Judges is chosen
- **THEN** the three judges' cards show, and the Arguments section is hidden

#### Scenario: Everyone
- **WHEN** Everyone is chosen after any other filter
- **THEN** all seven cards and both sections show

#### Scenario: Never hidden
- **WHEN** each of the four filters is chosen on a finished hearing, a failed hearing and a hearing whose connection was lost
- **THEN** the status line, the shown banner, the count of rulings (when given) and the totals (when given) show under every filter

### Requirement: Filtering keeps every card up to date
The filter SHALL change only which parts are shown. It SHALL NOT change the hearing's page state, which events are applied, or the announcements. Events for a hidden speaker SHALL be applied as for a shown one, so showing a card again shows its current state and text, with no gap and no repeat. Every finished argument, finished ruling and end of the hearing SHALL be announced whatever the filter, and choosing a filter SHALL add no announcement.

#### Scenario: Hidden cards keep updating
- **WHEN** a fixture is applied in part, Judges is chosen, the rest of the fixture is applied, and Everyone is chosen
- **THEN** every card's view equals its view when the whole fixture is applied with no filter

#### Scenario: The filter leaves the state alone
- **WHEN** a fixture is applied in full and each of the four filters is worked out from the page data
- **THEN** the page state is deeply equal before and after

#### Scenario: A hidden speaker's finish is announced
- **WHEN** Judges is chosen and an advocate's `argument_done` with `given: true` is applied
- **THEN** that advocate's finished argument is announced, as with no filter

#### Scenario: A click is not announced
- **WHEN** a filter is chosen
- **THEN** the list of announcements is unchanged

### Requirement: Each side keeps its place
On a wide screen, a seat's column SHALL stay in its own place when the other seat is hidden: Defense in the left column and Prosecution in the right, with the other column's space left empty. Choosing Defense, Prosecution or Everyone SHALL NOT move any card that stays shown. Under Judges, the Rulings section SHALL show right under the filter, with its three judges side by side as under Everyone. On a phone the page SHALL stay one column, and a hidden part SHALL take no space.

#### Scenario: Defense stays on the left
- **WHEN** in a real browser at 1280 px wide, Defense is chosen after Everyone
- **THEN** each Defense card's position and size are the same as under Everyone, and nothing shows in the right column

#### Scenario: Prosecution stays on the right
- **WHEN** in a real browser at 1280 px wide, Prosecution is chosen after Everyone
- **THEN** each Prosecution card's position and size are the same as under Everyone, and nothing shows in the left column

#### Scenario: Judges move up, side by side
- **WHEN** in a real browser at 1280 px wide, Judges is chosen
- **THEN** the Rulings section starts right under the filter, and its three judges' cards are in one row with the same widths as under Everyone

#### Scenario: One column on a phone
- **WHEN** in a real browser at 375 px wide, each of the four filters is chosen
- **THEN** the shown cards are in one column, no hidden part leaves an empty gap, and the page is no wider than the window

### Requirement: A text box shown again follows its text
When a hidden card is shown again, its text box SHALL be placed as if it had stayed shown: a box that was following its end when it was hidden SHALL scroll to the end of its current text, whether its speaker is still writing or stopped without finishing; a box the reader had scrolled up in SHALL keep its place; a box whose speaker finished while hidden SHALL show the start of its text.

#### Scenario: A live box follows after being shown
- **WHEN** a speaker is speaking with its box following the end, its card is hidden, more text arrives, and the card is shown again
- **THEN** the box shows the end of the current text and keeps following new text

#### Scenario: A following box whose speaker stopped while hidden goes to the end
- **WHEN** a speaker is speaking with its box following the end, its card is hidden, more text arrives, the connection is lost (or the hearing stops or fails) before the speaker finishes, and the card is shown again
- **THEN** the box shows the end of its current text

#### Scenario: A finished box shows its start
- **WHEN** a speaker finishes while its card is hidden, and the card is shown again
- **THEN** the box shows the start of the finished text

#### Scenario: A box scrolled up keeps its place
- **WHEN** the reader scrolled up in a live box, its card is hidden, and it is shown again
- **THEN** the box is not moved to the end

### Requirement: Without JavaScript the filter stays hidden
With JavaScript off, the filter's buttons SHALL be invisible, hidden by a class that keeps their space, and every part of the page SHALL show. The page's script SHALL remove that class when it loads, so showing the filter moves nothing.

#### Scenario: Hidden, keeping its space
- **WHEN** a hearing's page is requested
- **THEN** the filter group carries the hiding class, whose rule hides it with `visibility: hidden` and not `display: none`, and no section or column is hidden in the HTML

### Requirement: The filter fits a phone and works from the keyboard
At 375 px wide, the filter's buttons SHALL wrap onto more lines rather than scroll sideways, and each SHALL be at least 44 px tall. Each button SHALL be reachable with Tab and work with Enter and Space, with the page's visible focus ring. The pressed button SHALL differ from the others by more than color: it SHALL be filled, with text that meets the contrast rule on its fill.

#### Scenario: Phone width
- **WHEN** a hearing's page is viewed in a real browser at 375 px wide
- **THEN** all four buttons are fully visible without scrolling sideways, each is at least 44 px tall, and the page is no wider than the window

#### Scenario: Keyboard
- **WHEN** a reader tabs to a filter button and presses Enter or Space
- **THEN** that filter is chosen, the focus stays on the button, and the focus ring shows

#### Scenario: The pressed look
- **WHEN** the style checks read the pressed button's rule
- **THEN** it sets a fill color, and its text and fill are a declared pair that meets the contrast rule

### Requirement: A saved hearing that can't be read gets an HTML error page
A saved row the store reports as unreadable SHALL get 500 with an HTML page saying the hearing was saved but can't be shown. A store reported as unavailable SHALL get 503 with `Retry-After: 30` and an HTML page saying saved hearings can't be reached right now. Titles and texts SHALL come from the page words. Both pages SHALL use the not-found page's layout, link home, and show no error details.

#### Scenario: A row that fails validation
- **WHEN** a saved row's result is edited so that a checked answer holds both errors and an answer, the app is restarted on the same file, and that hearing's page is requested
- **THEN** the reply is 500 `text/html` with the "can't be shown" title and text and a link to `/`, and holds no traceback or exception name

#### Scenario: A database that fails while loading
- **WHEN** storage is "on", the hearings table is dropped after startup, and the page of an id that is not in memory is requested
- **THEN** the reply is 503 `text/html` with `Retry-After: 30`, the "can't be reached" title and text, and a link to `/`

### Requirement: A download link shows once the hearing has ended
The hearing page SHALL hold a link to the hearing's export, `/hearings/<id>/export.json`, with the `download` attribute and its words from the page words. The link SHALL be hidden when the page loads and SHALL be shown once a final event (hearing finished, failed or stopped) has been applied. It SHALL stay hidden while the hearing runs and after a connection lost before the end. The template SHALL hold no inline code for it.

#### Scenario: The link is in the page, hidden
- **WHEN** a hearing's page is requested
- **THEN** the HTML has one link to `/hearings/<id>/export.json` with the `download` attribute and the page words' link text, inside an element that is `hidden`

#### Scenario: Shown after each end
- **WHEN** the finished, the failed and the stopped event fixtures are each applied in full
- **THEN** the view says the link is shown

#### Scenario: Hidden before the end
- **WHEN** a fixture is applied up to, but not including, its final event
- **THEN** the view says the link is hidden

#### Scenario: Hidden after a lost connection
- **WHEN** some events are applied and then the stream closes for good before the end
- **THEN** the view says the link is hidden

#### Scenario: The page shows what the view says
- **WHEN** the renderer writes a view that says the link is shown, and then one that says it is hidden
- **THEN** the link's element loses its `hidden` attribute, then gets it back

### Requirement: A saved hearing reopens on its page
When the runner does not hold an id and storage is "on", the page route SHALL look in the store. A saved hearing SHALL get the same 200 page as an ended hearing in memory; its events reach it through the event stream, as for any hearing. The runner SHALL always be asked first.

#### Scenario: A saved hearing's page after a restart
- **WHEN** a finished, a failed, a crashed and a stopped hearing are saved, the app is restarted on the same SQLite file, and each one's page is requested
- **THEN** each reply is 200 with the same server-rendered page as before the restart

#### Scenario: A saved hearing replays as live
- **WHEN** a saved hearing's events, read from the restarted app's stream, are applied to the page state in one go
- **THEN** the final state is deeply equal to the state from applying the first app's stream of the same hearing

### Requirement: A page lists the saved hearings
`GET /hearings` SHALL reply 200 with an HTML page listing saved hearings, newest start first, in a table with the columns Started (UTC), Kind, State, Count of rulings and Cost, and an "Open" link to `/hearings/<id>` in each row. Running hearings SHALL NOT be listed. The Kind SHALL be "Offline" for an offline hearing, and "Real" with the mode's name for a real one. The page SHALL show no seed and no model id. `POST /hearings` and every route under `/hearings/<id>` SHALL stay as they are.

#### Scenario: Saved hearings are listed
- **WHEN** storage is "on", three offline hearings have ended and been saved, and `/hearings` is requested
- **THEN** the reply is 200 `text/html` with one row per hearing, newest first, each with a link to its `/hearings/<id>` page

#### Scenario: The start time
- **WHEN** a hearing that started at 08:15:06 UTC on 13 December 2026 is listed
- **THEN** its row shows `2026-12-13 08:15` in a `time` element whose `datetime` is the full UTC time, and the column heading says UTC

#### Scenario: A running hearing is not listed
- **WHEN** one hearing is held running and another has ended and been saved
- **THEN** only the ended one is listed

#### Scenario: Nothing secret or internal
- **WHEN** the list page is requested
- **THEN** it holds no seed, no model id and no database URL

#### Scenario: The other routes do not change
- **WHEN** a hearing is started with `POST /hearings`, and an unknown id's events and export routes and an unknown path are requested
- **THEN** the start replies 201 as before, and each 404 stays `application/json`

#### Scenario: The kind of each row
- **WHEN** an offline hearing and a real hearing in each mode are listed
- **THEN** their kinds read "Offline", "Real · Multi-model" and "Real · Single-model"

### Requirement: Each row's count uses the hearing page's wording
A row's count SHALL read like the hearing page's count, for example "2 justified, 1 not justified, 0 not given", built on the server with the verdicts in the case's order and every word from the page words, and SHALL be shown under the count label "Count of rulings (not the court's verdict)". A hearing with no count SHALL show "no count". No row SHALL show a winner or a majority.

#### Scenario: The same wording as the hearing page
- **WHEN** the shared wording fixture's counts are formatted by the server and by the hearing page's view
- **THEN** both give exactly the fixture's text for each count

#### Scenario: No count
- **WHEN** a failed, a crashed and a stopped hearing are listed
- **THEN** each row's count says "no count"

#### Scenario: The label
- **WHEN** the list page is requested with at least one row
- **THEN** the count column's heading is the count label

### Requirement: Each row's cost comes from the row itself
A row's cost SHALL say "no cost" when that saved hearing's own simulated flag is true, whatever the app's settings are now. Otherwise it SHALL show the cost total in the hearing page's money format, marked partial when the cost is not complete, and a "none recorded" word when there is no total.

#### Scenario: A demo hearing
- **WHEN** an offline hearing is saved and the list is requested by an app that has a key set
- **THEN** its row's cost says "no cost"

#### Scenario: A real cost
- **WHEN** a saved row that is not simulated has a cost total of 0.0123 and is complete
- **THEN** its row's cost is `$0.01`, in the same format the hearing page's totals use for that amount

#### Scenario: A partial cost
- **WHEN** a saved row that is not simulated is not cost-complete
- **THEN** its row's cost is marked partial

#### Scenario: No total
- **WHEN** a saved row that is not simulated has no cost total
- **THEN** its row's cost shows the "none recorded" word

### Requirement: Each end state has its word
Every end state (finished, failed, crashed, stopped) SHALL have its own word in the page words, and a row SHALL show its state with that word.

#### Scenario: Every end state has a word
- **WHEN** the end states are compared with the page words
- **THEN** each has a word, and "crashed" is one of them

### Requirement: The list is paged
The list SHALL show 20 hearings a page. `?page=N` SHALL show page N; no `page` means page 1. A "Newer" link SHALL appear on every page after the first, and an "Older" link only when an older hearing exists.

#### Scenario: Two pages
- **WHEN** 21 hearings are saved
- **THEN** page 1 shows 20 rows and an Older link to page 2 and no Newer link, and page 2 shows 1 row and a Newer link and no Older link

#### Scenario: Exactly one page
- **WHEN** 20 hearings are saved
- **THEN** page 1 shows 20 rows and neither link

### Requirement: The page number is checked before the store is asked
A `page` that is not a whole number from 1 to the page cap, written with digits only and no leading zero, SHALL get 200 with a plain "No hearings on this page" message and a link to page 1, without the store being asked. A valid page past the last hearing SHALL get the same message. No `page` value SHALL ever cause a 500.

#### Scenario: Not a page number
- **WHEN** `page` is `0`, `-1`, `abc`, `1.5`, `01`, empty, or a 5000-digit number
- **THEN** the reply is 200 with the "No hearings on this page" message and a link to page 1, and the store is never called

#### Scenario: Over the cap
- **WHEN** `page` is one more than the cap
- **THEN** the reply is the same message, and the store is never called

#### Scenario: Past the end
- **WHEN** 3 hearings are saved and `page=2` is requested
- **THEN** the reply is 200 with the same message and a link to page 1

### Requirement: The list page says plainly when nothing can be listed
With storage "off" or "error" the page SHALL reply 200 with one shared message: the title "Past hearings aren't available", the text "The database isn't available at the moment, so past hearings can't be shown. You can still start a new hearing." and a link back to the case. With storage "on" and no saved hearing, it SHALL reply 200 with "No saved hearings yet" and a link home. None of these SHALL ask the store.

#### Scenario: Storage off
- **WHEN** `/hearings` is requested with no `DATABASE_URL`
- **THEN** the reply is 200 with the shared "aren't available" title and text, the links back to the case, and no table

#### Scenario: Storage error
- **WHEN** `/hearings` is requested with a SQLite file in a folder that does not exist
- **THEN** the reply is 200 with the same title and text as with storage off, the links back to the case, and no table, while `/healthz` still says "error"

#### Scenario: Nothing saved yet
- **WHEN** `/hearings` is requested with a working, empty SQLite file
- **THEN** the reply is 200 with "No saved hearings yet" and the links back to the case

### Requirement: Every state of the list page links back to the case at the top and the bottom
Every state of `GET /hearings` (the list, nothing saved yet, past hearings aren't available, no hearings on this page) SHALL show a quiet brass link "← Back to the case" above its heading, underlined only on hover and focus, and an outline button "← Back to the case" at the bottom, left of any paging links. The arrow SHALL be hidden from screen readers. The 404, 500 and 503 message pages SHALL keep their solid button.

#### Scenario: The list
- **WHEN** a page of the list with an Older link is requested
- **THEN** the quiet link comes before the heading, and the outline button comes after the table, before the paging links, both to `/`, each with its arrow in an `aria-hidden` element

#### Scenario: Each message
- **WHEN** the empty, the "aren't available" and the "No hearings on this page" states are requested
- **THEN** each has the same two links back to the case and no solid button; "No hearings on this page" also has its outline link to the first page

#### Scenario: The resting and the focused link
- **WHEN** the styles are read
- **THEN** the quiet link is brass with no underline, and is underlined on hover and on keyboard focus, with the usual focus ring

### Requirement: A database that fails during the list gets the unavailable page
When storage is "on" but the list can't be read, `GET /hearings` SHALL reply 503 with `Retry-After: 30` and the same HTML page as a saved hearing that can't be reached, with no error details.

#### Scenario: The table is gone
- **WHEN** storage is "on", the hearings table is dropped after startup, and `/hearings` is requested
- **THEN** the reply is 503 `text/html` with `Retry-After: 30`, the "can't be reached" title and text, and a link to `/`, and no traceback

### Requirement: The list page fits a phone and follows the page rules
At 375 px wide each row SHALL stack into one block (start time and state, then mode, count and cost, then Open) with no sideways scrolling. The table's rows and cells SHALL keep their table roles. The page SHALL have no inline code, take every color and size from the tokens, keep the focus ring on its links, and take every word from the page words.

#### Scenario: Phone width
- **WHEN** the list page is drawn 375 px wide with 20 rows
- **THEN** the page is no wider than the screen and each row is one stacked block

#### Scenario: The page rules
- **WHEN** the template and style checks run
- **THEN** the list page's template and styles pass them, and every text color it uses has a declared contrast pair

### Requirement: The home page has an entry card to the past hearings
The home page SHALL show, below the start form, a card titled "Past hearings" with the line "Open a hearing that already ran: read its arguments and rulings, or download it." and a "Browse past hearings" link button to `/hearings`, in the quiet outline style. It SHALL always show, whatever the storage state, and the home page SHALL never ask the store.

#### Scenario: The card on the home page
- **WHEN** the home page is requested
- **THEN** it holds the card's title, line and a link to `/hearings` with the button text, after the start form

#### Scenario: The home page never asks the store
- **WHEN** storage is "on" with a store whose list fails, and the home page is requested
- **THEN** the reply is 200 with the card, and the store was never called

#### Scenario: One solid button
- **WHEN** the home page is requested
- **THEN** the start button is the only solid brass button, and the card's link uses the quiet style

### Requirement: The hearing page shows the entry card once the hearing has ended
The hearing page SHALL hold the same card, with the line "See this hearing next to the others that ran on this site.", inside the same hidden block as the download link, so it shows exactly when the download link shows.

#### Scenario: Hidden on load
- **WHEN** a hearing's page is requested
- **THEN** the card's link to `/hearings` is inside the hidden element that also holds the download link

#### Scenario: Shown with the download link
- **WHEN** the finished, failed and stopped fixtures are applied in full, and when a fixture stops before its final event
- **THEN** the card shows after each end and is hidden before it, as the download link is

### Requirement: The hearing page links back to the case at the top
The hearing page SHALL show a quiet brass "← Back to the case" link to `/` as its first part, above the case's title, in every state: running, ended in each way, reopened from storage, after a lost connection, and with JavaScript off. The arrow SHALL be hidden from screen readers. It SHALL be the same markup as the past hearings page's top link, whose HTML SHALL NOT change.

#### Scenario: Every state of the hearing page
- **WHEN** the page of a running hearing, of a finished, a failed, a stopped and a crashed hearing, and of a saved hearing after a restart is requested
- **THEN** each HTML has the link to `/` before the case title, its arrow in an `aria-hidden` element, and with JavaScript off it still shows

#### Scenario: The past hearings page is unchanged
- **WHEN** a page of the list and each of its message states is requested
- **THEN** the top link's HTML and its place are exactly as before this change

#### Scenario: The resting and the focused link
- **WHEN** the styles are read
- **THEN** the hearing page's link uses the same rules as the list page's link: brass, no underline at rest, underlined on hover and on keyboard focus, with the usual focus ring

#### Scenario: The link carries no script hook
- **WHEN** the hearing page's HTML is read
- **THEN** the link and its paragraph carry no `data-field`, `data-banner`, `data-filter`, `data-seat` or `data-part` attribute

### Requirement: Advocates are shown as bubbles in their seat's lane
Each seat's column SHALL be a bubble lane. On a wide screen the first seat's lane SHALL be on the left, its bubbles' avatar and tail on the left, and the second seat's on the right, mirrored; the right lane SHALL start lower by a fixed token length. Each advocate's avatar SHALL sit outside its bubble, the tail pointing at it. The judges' cards SHALL keep their layout in the Rulings section below.

#### Scenario: Which side, which tail
- **WHEN** in a real browser at 1280 px wide a hearing's page is open
- **THEN** each Defense card is in the left lane with its tail on its left edge and its avatar outside it on the left, and each Prosecution card is in the right lane with its tail on its right edge and its avatar outside it on the right, each avatar within its lane

#### Scenario: The right lane starts lower
- **WHEN** in a real browser at 1280 px wide the first card of each lane is measured
- **THEN** the right lane's first card starts lower than the left lane's first card by the lane offset token

#### Scenario: The lane rules are in the styles
- **WHEN** the styles are read
- **THEN** each seat's tail side, avatar side, the lane offset (inside the wide-screen query only) and the bubble lean use token lengths only

#### Scenario: Judges keep their layout
- **WHEN** in a real browser at 1280 px wide a finished hearing's page is open
- **THEN** the three judges' cards are side by side in one row in the Rulings section, below both lanes, with no tail and with their avatar inside the card

#### Scenario: Outside the chat
- **WHEN** a hearing's page is requested
- **THEN** the count, the totals and the `data-field="export"` block are outside the lanes' container

### Requirement: Bubbles never move
Every card SHALL keep the place the server drew it in, in the case's order, for the whole hearing: no event, no finish order, no filter choice and no replay SHALL move a card to another place in the page.

#### Scenario: Finishing in another order
- **WHEN** in a real browser at 1280 px wide a demo hearing runs to its end
- **THEN** each advocate card's position at the end equals its position at the start

#### Scenario: Replay
- **WHEN** an ended hearing's page is opened and its events replay
- **THEN** every card stays in the order the server drew, the same as live

#### Scenario: The filter keeps places
- **WHEN** in a real browser at 1280 px wide Defense, then Prosecution, then Everyone is chosen
- **THEN** each card that stays shown keeps its position and size, the right lane's offset included

### Requirement: Bubbles lean to their side on a phone
On a narrow screen the lanes SHALL stack in one column, the first seat's bubbles before the second seat's, as before. Each bubble SHALL keep its lean and tail toward its own side, and the page SHALL never be wider than the window.

#### Scenario: 375 px wide
- **WHEN** in a real browser at 375 px wide a hearing's page is open, under each of the four filters
- **THEN** the cards are in one column, Defense bubbles lean left with their avatar outside on the left and Prosecution bubbles lean right with their avatar outside on the right, and the page's scroll width equals the window's width

### Requirement: "typing" shows while a speaker has started but written nothing yet
A card SHALL show "typing", worded in the page words, only while its speaker is speaking or retrying and its current text is empty and the connection is not lost. It SHALL be hidden while waiting, once the current attempt's text is not empty (the caret then shows), and in every finished state. It SHALL never be announced.

#### Scenario: Shown after the start
- **WHEN** a speaker's `attempt_started` is applied and no `text` has come yet
- **THEN** the card's view says typing and has no caret, and the card shows "typing" with no caret over it

#### Scenario: Hidden once text comes
- **WHEN** a `text` event for that attempt is applied
- **THEN** the card's view no longer says typing, and the caret shows

#### Scenario: Shown again on a retry
- **WHEN** an attempt fails with text, so its text is dropped, and the speaker is retrying
- **THEN** the card shows "typing" again until the new attempt's text comes

#### Scenario: Hidden in every other state
- **WHEN** a card is waiting, done, failed, not given or stopped, or the connection is lost
- **THEN** the card's view does not say typing

#### Scenario: The words and the markup
- **WHEN** a hearing's page is requested
- **THEN** every card has one hidden "typing" element whose words are the page words' `typing`, hidden from screen readers, and the live region's announcements are unchanged by it

#### Scenario: Replay
- **WHEN** a fixture is applied all at once and one event at a time
- **THEN** each card's typing flag is the same at the end, and false for every card once the hearing has ended

### Requirement: "typing" moves nothing and respects reduced motion
Showing or hiding "typing" SHALL NOT change any card's size or move anything on the page. The word SHALL be followed by three dots, animated by CSS only, and the page's one reduced-motion rule SHALL stop that animation. With the animation stopped, all three dots SHALL show, still and fully visible, never blank.

#### Scenario: No jump when text arrives
- **WHEN** in a real browser at 1280 and at 375 px wide a paced demo hearing runs, and a card goes from "typing" to its first text
- **THEN** that card's height and every card's position are the same before and after

#### Scenario: Reduced motion
- **WHEN** the styles are read
- **THEN** the dots' animation is a CSS keyframe animation, no script animates it, and the one `prefers-reduced-motion` rule still turns every animation off

#### Scenario: The dots without the animation
- **WHEN** the styles are read with the animation off
- **THEN** the dots' own rule (outside the keyframes) paints all three dots in the text color, none transparent

### Requirement: The hearing page and the Characters page share one speaker list
The hearing page's data, the home page's portrait row and the Characters page SHALL draw their speakers from one list built on the server from the case data: the same keys, names, sides, role lines, initials and avatars, in the case's order. The hearing page's data block SHALL keep its current fields.

#### Scenario: The same speakers on every page
- **WHEN** the hearing page's data, the home page and the Characters page are built
- **THEN** their speakers' keys, names, sides, role lines and avatars are equal, in the same order

#### Scenario: The hearing page's data keeps its shape
- **WHEN** a hearing's page data is parsed
- **THEN** each speaker has exactly the fields key, name, side, role line, initials and avatar, and no description

### Requirement: The home page has a Characters card at the top
The home page SHALL show, as its first part above the case header, an entry card titled "Characters" with the line "Meet the four advocates and the three judges before you start a hearing." and a "Meet the characters" link button to `/characters`, in the quiet outline style. The start button SHALL stay the only solid button. The Past hearings card SHALL stay below the start form, unchanged.

#### Scenario: The card is first
- **WHEN** the home page is requested
- **THEN** the Characters card, with its title, line and a link to `/characters` with the button text, comes before the case header, and the Past hearings card still comes after the start form

#### Scenario: One solid button
- **WHEN** the home page is requested
- **THEN** the start button is the only solid brass button, and both cards' links use the quiet style

#### Scenario: The Past hearings card is unchanged
- **WHEN** the home page is requested before and after this change
- **THEN** the Past hearings card's HTML is the same

### Requirement: The Characters card shows a row of portraits
The Characters card SHALL hold a row of seven small round portraits in the case's order: the first seat's two advocates, the second seat's two, a thin divider, then the three judges. Each SHALL show the speaker's picture, or the initials on the side color when there is none. The row SHALL be decorative, hidden from screen readers, and SHALL wrap on a phone.

#### Scenario: Order and divider
- **WHEN** the home page is requested
- **THEN** the card's row holds seven portraits in the case's order with exactly one divider, between the last advocate and the first judge

#### Scenario: Decorative
- **WHEN** the row is read
- **THEN** it is `aria-hidden="true"`, and every image in it has empty `alt`

#### Scenario: Initials as the fallback
- **WHEN** the home page is built with an empty avatars folder
- **THEN** each portrait shows that speaker's initials

#### Scenario: A phone
- **WHEN** the home page is viewed in a real browser at 375 px wide
- **THEN** the row wraps inside the card and the page has no horizontal scrolling

### Requirement: A Characters page lists the seven speakers
`GET /characters` SHALL return a page with the heading "Characters", then three groups headed with the existing seat and judges words (Defense, Prosecution, Judges), each holding its speakers' cards in the case's order. Each card SHALL show a square picture (or the initials) on top, the name, the role line and the description. A judge's card SHALL show its label as the name and "Judge profile based on <thinker>" as its role line.

#### Scenario: Seven cards in three groups
- **WHEN** `/characters` is requested
- **THEN** the reply is 200 HTML with the three group headings in order, two cards under each seat and three under Judges, each with the speaker's name, role line and description from the case data

#### Scenario: A judge's card
- **WHEN** a judge's card is read
- **THEN** its name is the judge's label and its role line is "Judge profile based on" followed by the thinker

#### Scenario: Pictures are decorative
- **WHEN** a card shows a picture or initials
- **THEN** the picture element is hidden from screen readers and an image has empty `alt`

#### Scenario: Initials as the fallback
- **WHEN** the page is built with an empty avatars folder
- **THEN** each card shows that speaker's initials instead of a picture

### Requirement: The Characters page links back to the case at the top
The Characters page SHALL show the same "← Back to the case" link to `/` as the past hearings page, as its first part, above the heading.

#### Scenario: The back link
- **WHEN** `/characters` is requested
- **THEN** its HTML has the same back-link markup as the past hearings page, before the heading, its arrow in an `aria-hidden` element

### Requirement: The Characters page's layout
On a wide screen the Characters page SHALL be limited to a token width, with each group's cards in a three-column grid, so the three judges fill one row. At 375 px wide the cards SHALL be in one column, the picture on top, with no horizontal scrolling. Every length and color SHALL come from the tokens.

#### Scenario: A wide screen
- **WHEN** the page is viewed in a real browser at 1280 px wide
- **THEN** the content is no wider than its width token, and the three judges' cards sit in one row

#### Scenario: A phone
- **WHEN** the page is viewed in a real browser at 375 px wide
- **THEN** every card is in one column with its picture above its name, and the page has no horizontal scrolling

#### Scenario: Tokens only
- **WHEN** the styles are read
- **THEN** the Characters page's rules use only token colors and lengths, and every text color on a new background has a declared WCAG pair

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

### Requirement: A finished advocate's argument shows in labeled parts
When an advocate's `argument_done` carries an answer, that card SHALL at once show the answer in five labeled parts instead of its streamed text: Position, Argument (its three points as a numbered list), the strongest point against, Doubt and Closing, in the format's order. The page's own word "Strongest objection" SHALL label the strongest point against; the other labels SHALL be the format's headings. The answer's text SHALL be shown unchanged.

#### Scenario: One advocate finishes while the others still speak
- **WHEN** the finished fixture is applied up to and including the first advocate's `argument_done`
- **THEN** that advocate's view holds five parts in the format's order, with three items in the Argument part and its streamed text not shown (the state still holds it), while every other advocate still shows its streamed text and no parts

#### Scenario: The labels
- **WHEN** a finished advocate's parts are shown
- **THEN** the labels are "Position", "Argument", "Strongest objection", "Doubt" and "Closing", from the page data, and the page data's argument headings still equal the advocate format's labels

#### Scenario: The text is the answer's
- **WHEN** the finished fixture is applied
- **THEN** each part's text, and each argument point, equals the matching field of that advocate's `argument_done` answer

#### Scenario: Discarded attempts stay plain
- **WHEN** the repair fixture is applied in full
- **THEN** the repaired advocate shows its labeled parts, and its discarded attempt is still shown as plain text

#### Scenario: A reopened hearing looks the same as the live one
- **WHEN** the reopened fixture and the live fixture of the same hearing are each applied in full
- **THEN** every advocate's view is the same in both, with the labeled parts

### Requirement: Without an answer an advocate's card stays as today
An advocate's card SHALL show labeled parts only after an `argument_done` that carries an answer. An `argument_done` without one (a hearing saved before this change) SHALL leave the streamed text, as before. An advocate that fails or is stopped before its `argument_done` SHALL have no parts. Parts once shown SHALL stay when the hearing later fails or is stopped.

#### Scenario: An older saved hearing
- **WHEN** the finished fixture is applied with the answer removed from every `argument_done`
- **THEN** each advocate's view holds its streamed text, no parts, and "Show all", the same as before this change

#### Scenario: A failed advocate
- **WHEN** the advocate-failed fixture is applied in full
- **THEN** the failed advocate and the advocate stopped before finishing have no parts, and each advocate that finished shows its labeled parts

#### Scenario: A hearing stopped after the arguments
- **WHEN** the stopped fixture is applied in full
- **THEN** every advocate shows its labeled parts and the state Done

#### Scenario: A hearing that fails during the judges
- **WHEN** the auth-failed fixture is applied in full
- **THEN** every advocate shows its labeled parts

### Requirement: The labeled box is closed until "Show all"
A finished advocate's labeled parts SHALL show in a closed box of the text box's height, with no scrolling inside it and a fade at its bottom, so no line is cut through its letters. "Show all" SHALL open the box to its full height without the fade and "Show less" SHALL close it, for whichever content the card shows, labeled parts or plain text. A card that keeps its plain text SHALL keep today's scrolling box.

#### Scenario: Show all and Show less on labeled parts
- **WHEN** in a real browser a finished advocate's "Show all" is pressed, and then "Show less"
- **THEN** the box first shows every part in full with no fade and the button reads "Show less" with `aria-expanded` true, and then the box is back to its closed height with the fade and the button reads "Show all" with `aria-expanded` false

#### Scenario: The closed box does not scroll
- **WHEN** in a real browser a finished advocate's closed box is scrolled with the wheel or the keyboard
- **THEN** its content does not move

#### Scenario: Plain text keeps its scrolling box
- **WHEN** a hearing saved before this change is reopened in a real browser
- **THEN** each advocate's plain text scrolls inside its box, and "Show all" opens it as before

### Requirement: Nothing moves at the switch, and the text boxes hold whole lines
Showing an advocate's labeled parts SHALL not change that card's size or move any other card. Each text box SHALL be a whole number of text lines tall plus one of its two paddings, so a box following its newest line shows no line cut through its letters at the top. The switch SHALL be instant, with no animation.

#### Scenario: No card moves at the switch
- **WHEN** in a real browser at 1280 px and at 375 px wide a demo hearing runs, and every card's position and size are measured just before and just after each advocate's switch to labeled parts
- **THEN** no card's position or size has changed

#### Scenario: The top line is whole while text streams
- **WHEN** in a real browser an advocate's and a judge's text fill and overflow their boxes while they stream
- **THEN** the top line in each box is not cut through its letters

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

### Requirement: The home page has an offline box
Right after the real box, the home page SHALL have a box titled "Offline hearing", with the text "See how a hearing works, for free. No AI runs here. The text is ready-made." and one button, "Start an offline hearing". It SHALL have no mode choice. It SHALL look and work the same whatever the state of real hearings is.

#### Scenario: The box
- **WHEN** the home page is requested
- **THEN** the offline box follows the real box, with that title, text and button, and its form has no input

#### Scenario: Unchanged while the real box is grey
- **WHEN** the real box is grey for each of the three reasons
- **THEN** the offline button is enabled, and a press starts an offline hearing

### Requirement: The real box says whether real hearings are open
When real hearings are not open, the budget is used up or the state can't be checked, the real box SHALL be grey, with both mode choices and the button disabled, and SHALL show that state's reason in the page's normal bright text. When they are open it SHALL look as today, with one line about real hearings in the reason's place. The state SHALL be told by the words and the disabled controls, not by color alone.

#### Scenario: The three reasons
- **WHEN** the state is `budget`, `not_open` or `unchecked`
- **THEN** both radio buttons and the button are disabled, and the line reads, in turn, "The budget for real hearings is used up. You can still run an offline hearing.", "Real hearings aren't open right now. You can still run an offline hearing." and "We can't check the budget right now. Try again later, or run an offline hearing."

#### Scenario: Open
- **WHEN** the state is `open`
- **THEN** both radio buttons and the button are enabled

#### Scenario: The reason is readable
- **WHEN** the color tokens are read
- **THEN** the reason's text has a contrast of at least 4.5 to 1 on the box

### Requirement: The real box checks after the page has loaded
The home page SHALL be sent without asking OpenRouter. The script SHALL then ask for the state once. Until the answer arrives, the mode choices SHALL stay usable, the button SHALL be disabled, and the line SHALL say that the site is checking. No answer within 10 seconds, or an unreadable one, SHALL count as `unchecked`. With no key, the page SHALL be sent already grey and the script SHALL NOT ask.

#### Scenario: The page doesn't wait
- **WHEN** the home page is requested while the credit check is held
- **THEN** it is answered at once

#### Scenario: While checking
- **WHEN** the script has asked and no answer has arrived
- **THEN** the radio buttons are enabled, the button is disabled and the line holds the checking words

#### Scenario: No usable answer
- **WHEN** the request fails, times out after 10000 milliseconds, or answers with another status or an unknown state
- **THEN** the box is grey with the "can't check" reason

#### Scenario: No key
- **WHEN** the home page is requested with no key set
- **THEN** its HTML already has the disabled controls and the "aren't open" reason, and the script sends no state request

#### Scenario: Without JavaScript
- **WHEN** the home page is shown with JavaScript off and a key set
- **THEN** the box looks as today, with the line about real hearings and the "needs JavaScript" notice, and no checking words

### Requirement: Nothing moves when the state arrives
The line's place SHALL always be as tall as its longest text at the current width, so no change of state moves anything on the page or changes its height.

#### Scenario: Every change of state
- **WHEN** the box goes from checking to each of the four states, in a real browser at 1280 px and at 375 px
- **THEN** every element below the line keeps its position, and the page keeps its height

### Requirement: A start refused with a reason moves the focus to the reason
When a real start is refused with a known reason, the button becomes disabled, so keyboard focus SHALL move to the reason's line, which SHALL be announced and in view.

#### Scenario: Refused after a press
- **WHEN** the box is open and a real start is refused with `budget`
- **THEN** the box turns grey, the status region is empty, and the reason's line has the focus

### Requirement: A hearing's page says which kind it is
A hearing's page SHALL say whether the hearing is real or offline. An offline hearing's page SHALL show the offline notice from the start, and "Offline hearing" in the place of the mode. A real hearing's page SHALL show "Real hearing" with the mode's name, and no offline notice.

#### Scenario: The two kinds
- **WHEN** an offline and a real multi-model hearing are replayed
- **THEN** the mode's place reads "Offline hearing" and "Real hearing · Multi-model"

### Requirement: An offline hearing shows no models and no costs
On an offline hearing's page, no model name, token count or cost SHALL show. From before the first event, each card's model line SHALL say that the text is ready-made and that no AI wrote it.

#### Scenario: From the start
- **WHEN** an offline hearing's page is requested, before any event
- **THEN** every card's model line holds the ready-made words, and replaying the hearing never changes it

### Requirement: A hearing stopped by the budget says so
When a hearing ends with the reason `credit`, its page SHALL show a banner saying that the budget for real hearings is used up and that what was already written is kept. Arguments and rulings finished before that SHALL stay on the page.

#### Scenario: The budget runs out
- **WHEN** a hearing whose first two advocates finished fails with the reason `credit`
- **THEN** the banner says the budget is used up, and the two arguments still show in their cards
