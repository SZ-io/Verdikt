# Spec Delta

## ADDED Requirements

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

## MODIFIED Requirements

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
