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
A GET to `/hearings/<id>` for an id the runner does not hold (never started, or dropped from memory) SHALL reply 404 with an HTML page that says no hearing has that id, explains that hearings are kept in memory only and may be lost when the site restarts, and links to the home page. Every other 404 SHALL stay as it was: the events route, and paths no route matches, SHALL still reply with JSON.

#### Scenario: An id that was never started
- **WHEN** `/hearings/does-not-exist` is requested
- **THEN** the reply is 404 `text/html` with the not-found heading, the in-memory explanation and a link to `/`

#### Scenario: A dropped hearing
- **WHEN** more hearings than the runner keeps have ended, and the page of the oldest is requested
- **THEN** the reply is the 404 HTML not-found page

#### Scenario: The events route keeps its JSON 404
- **WHEN** `/hearings/does-not-exist/events` is requested
- **THEN** the reply is 404 `application/json` with the same `detail` message as before this change

#### Scenario: An unknown path keeps its JSON 404
- **WHEN** a path no route matches, such as `/no-such-page`, is requested
- **THEN** the reply is 404 `application/json`

### Requirement: The page's data comes from the server
The page SHALL carry one JSON data block built on the server: the speakers from the case data (key, name, side, role line, initials, avatar), the section headings from the output formats, the count label, the page words, the demo-mode flag and the URL of the hearing's event stream. The page's templates and scripts SHALL NOT hard-code any speaker's name, key or heading.

#### Scenario: The data block matches the case
- **WHEN** a hearing's page is requested and its JSON data block is parsed
- **THEN** its speaker keys, names, sides and role lines equal the case data, in the case's order

#### Scenario: Headings and the count label
- **WHEN** the data block is parsed
- **THEN** its argument and ruling headings equal the section labels of the advocate and judge formats, in order, and its count label is "Count of rulings (not the court's verdict)"

#### Scenario: Demo flag and events URL
- **WHEN** the app runs with no key and a hearing's page is requested
- **THEN** the data block's demo flag is true, its events URL is `/hearings/<id>/events`, and the page shows the demo-mode notice

#### Scenario: The data block is safe inside the page
- **WHEN** the data block is built from strings holding `</script>`, `<` and `&`
- **THEN** the HTML holds them escaped, so the block cannot end early, and parsing it gives back the original strings

### Requirement: Avatars, with initials as the fallback
Each card SHALL show the speaker's avatar file, `static/avatars/<key>.svg` or `.png` (SVG first), when one exists. Otherwise it SHALL show initials computed on the server: for an advocate, the first letters of the first and last words of the name; for a judge, the judge's letter from its label. Avatars and initials SHALL be decorative: hidden from screen readers, since the name is next to them.

#### Scenario: No avatar files
- **WHEN** the avatars folder has no file for a speaker
- **THEN** the card shows that speaker's initials, uppercase, computed from the case data (two letters for each advocate, one letter for each judge)

#### Scenario: An avatar file is used
- **WHEN** a temporary avatars folder holds `<key>.svg` for one speaker and `<key>.png` for another
- **THEN** those two cards show their files, and the others show initials

#### Scenario: SVG before PNG
- **WHEN** both `<key>.svg` and `<key>.png` exist for one speaker
- **THEN** the card uses the SVG

#### Scenario: Avatars are decorative
- **WHEN** a card shows an avatar or initials
- **THEN** the avatar element is `aria-hidden="true"`, an image has empty `alt`, and an avatar SVG committed to the repo holds no `<title>` element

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
A judge's verdict SHALL show as soon as `ruling_done` gives it. On `hearing_finished`, each given ruling's streamed text SHALL be replaced by its parsed sections under the ruling headings; the advocates SHALL keep their streamed text. The count band SHALL show the plain count under the count label, never a merged, winning or majority verdict.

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
- **THEN** each advocate's text equals the text streamed by its accepted attempt

#### Scenario: The count
- **WHEN** the `count` event is applied
- **THEN** the count band shows "Count of rulings (not the court's verdict)" and one number for each allowed verdict and for not given, from the event, with no other verdict text

### Requirement: Models, seed and usage come from the events
Models SHALL come only from `hearing_started` and `substitution` (shown as old, then new), and the mode, seed and prompt version from `hearing_started`. Each card SHALL show its calls' summed tokens, cost and latency, and the hearing's totals SHALL come from the final event's result. In demo mode every cost SHALL be labeled "simulated"; an unknown usage SHALL mark the cost incomplete.

#### Scenario: Models from the start event
- **WHEN** `hearing_started` is applied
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
- **WHEN** the demo flag is true and usage is shown
- **THEN** each cost and the total carry the "simulated" label; with the flag false, they do not

#### Scenario: Unknown usage
- **WHEN** an `attempt_finished` arrives with no usage
- **THEN** that card's cost is marked incomplete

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
`page.css` SHALL hold exactly one `@media (prefers-reduced-motion: reduce)` rule, and it SHALL stop every animation and transition and turn smooth scrolling off. No other file SHALL hold a `prefers-reduced-motion` rule. Removing the rule SHALL make a test fail.

#### Scenario: One global rule
- **WHEN** the static CSS files are read
- **THEN** `page.css` has exactly one reduced-motion rule, it sets animations and transitions to none (or zero length) and `scroll-behavior` to `auto`, and no other file has such a rule

#### Scenario: The rule is required
- **WHEN** the check runs on a copy of `page.css` without the rule, or with the rule missing its animation part
- **THEN** it reports the problem
