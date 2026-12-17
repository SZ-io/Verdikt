"""The words on the pages: titles, headings and status texts, in one place.

Words only. The case's own text (title, facts, names) comes from case.py, and the answer
sections' headings come from outputs.py. A word in braces, such as {name}, is filled in by the
page with a value from the case data or an event; the text around it stays as written here.

The hearing page (#68) gets every field through the page data (verdikt.page), so its scripts
hold no words of their own. The past hearings page (#85) is drawn on the server only.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Labels:
    # --- The home page and the shared case header (#72) ---
    site_name: str = "Verdikt"
    case_number: str = "Case"  # shown before the case id: "Case TRB-JS-001"
    charge_sheet: str = "Charge sheet"
    defendant: str = "Defendant"
    deceased: str = "Deceased"
    what_happened: str = "What happened"
    agreed_facts: str = "Agreed factual record"
    question: str = "Question"

    # --- The start form on the home page (#76) ---
    # The mode's legend and the two mode names are shared with the hearing page's status line
    # (mode_label, mode_multi, mode_single, below). This form starts a real hearing.
    start_heading: str = "Start a hearing"
    mode_multi_hint: str = "Each of the seven speakers starts on a different model."
    mode_single_hint: str = "All seven speakers start on the same model."
    start_button: str = "Start the hearing"
    # The line under the heading: one text per state of real hearings (static/js/start/real.js).
    real_checking: str = "Checking whether real hearings are open…"
    real_open: str = "Real AI models argue and judge this case, live. It can take a few minutes."
    real_budget: str = (
        "The budget for real hearings is used up. You can still run an offline hearing."
    )
    real_not_open: str = (
        "Real hearings aren't open right now. You can still run an offline hearing."
    )
    real_unchecked: str = (
        "We can't check the budget right now. Try again later, or run an offline hearing."
    )
    # The offline box under it (#109). It never changes.
    offline_heading: str = "Offline hearing"
    offline_text: str = (
        "See how a hearing works, for free. No AI runs here. The text is ready-made."
    )
    offline_button: str = "Start an offline hearing"
    starting: str = "Starting…"
    noscript_start: str = "Starting a hearing needs JavaScript. Turn it on and reload the page."
    # The busy banner: the wait comes from the reply's Retry-After header, never a fixed number
    # (B101). A separate sentence for 1 second, so the script needs no plural rule.
    start_busy: str = (
        "The site can't start a new hearing right now. Try again in {seconds} seconds."
    )
    start_busy_one: str = "The site can't start a new hearing right now. Try again in 1 second."
    start_busy_soon: str = "The site can't start a new hearing right now. Try again in a moment."
    start_setup_failed: str = "The hearing could not be set up. Try again later."
    start_network: str = "The site could not be reached. Check your connection and try again."
    start_error: str = "The hearing could not be started. Try again."

    # --- The hearing page (#68): notices ---
    hearing_title: str = "Hearing"  # the browser tab's title on a hearing page
    offline_notice: str = "Offline hearing. The text is ready-made: no AI runs, and it is free."
    noscript_notice: str = (
        "The live hearing needs JavaScript. Turn it on and reload the page to watch it."
    )

    # --- Sections and the status line ---
    arguments_heading: str = "Arguments"
    rulings_heading: str = "Rulings"
    judges_wait: str = "The judges read all four arguments before they rule."
    judge_subtitle: str = "Judge profile based on"  # followed by the profile's thinker
    status_waiting: str = "Waiting for the hearing to start"
    status_arguments: str = "Arguments: {done} of {total} done"
    status_rulings: str = "Rulings: {done} of {total} done"
    status_finished: str = "Finished"
    status_failed: str = "Hearing failed"
    status_stopped: str = "Hearing stopped"
    status_connection_lost: str = "Connection lost"
    mode_label: str = "Mode"
    mode_multi: str = "Multi-model"
    mode_single: str = "Single-model"
    # The chip in the status line (#109): an offline hearing has no mode to show.
    kind_offline: str = "Offline hearing"
    kind_real: str = "Real hearing · {mode}"
    seed_label: str = "Seed {seed} · prompts {prompt_version}"

    # --- The speaker filter (#73) ---
    # One word per filter in the page data's "filters": everyone, each seat (case.py), judges.
    filter_label: str = "Show"  # the button group's accessible name
    filter_everyone: str = "Everyone"
    filter_defense: str = "Defense"
    filter_prosecution: str = "Prosecution"
    filter_judges: str = "Judges"

    # --- The seven card states ---
    state_waiting: str = "Waiting"
    state_speaking: str = "Speaking"
    state_retrying: str = "Retrying"
    state_done: str = "Done"
    state_failed: str = "Failed"
    state_not_given: str = "Not given"
    state_stopped: str = "Stopped"

    # --- On each card ---
    model_label: str = "Model"
    model_none: str = "not chosen yet"
    model_offline: str = "Ready-made text, no AI"  # an offline hearing's whole model line
    usage_line: str = "{input} in · {output} out · {cost} · {latency} s"
    usage_calls: str = "{calls} calls"
    usage_incomplete: str = "cost incomplete: a call reported no cost"
    text_box: str = "Text of {name}"  # the scrolling text box's accessible name
    # Over the empty text box while a speaker has started but written nothing yet (#90), followed
    # by three dots drawn in CSS (so no ellipsis in the word); the caret takes over once text
    # comes. Hidden from screen readers: the state label says it.
    typing: str = "typing"
    show_all: str = "Show all"
    show_less: str = "Show less"
    # A finished argument's labeled parts (#101) use the format's headings (outputs.py), except
    # where a page word section_<key> exists. This one is the page's own label for the part the
    # prompt calls "Strongest point against you" (written for the advocate, not for a visitor).
    # Page only: the prompts keep the case pack's heading, so PROMPT_VERSION does not change.
    section_strongest_point_against: str = "Strongest objection"
    discarded_attempt: str = "Discarded attempt {attempt} (not used)"
    verdict_pending: str = "The full ruling appears when the hearing ends."
    note_repair: str = "The answer could not be read. Asking the same model again."
    note_switched: str = "Switched to a spare model."
    note_cancelled: str = "Stopped: the hearing ended while this speaker was writing."
    note_failed: str = "This speaker gave no answer, so the hearing could not go on."

    # --- The count and the totals ---
    count_not_given: str = "not given"
    totals: str = "Hearing total: {input} in · {output} out · {cost}"

    # --- The export (#84): shown once the hearing has ended ---
    export_link: str = "Download this hearing (JSON)"

    # --- Banners ---
    banner_failed_title: str = "The hearing failed"
    banner_failed_advocate: str = (
        "An advocate gave no argument, so the judges could not rule. No count is shown."
    )
    banner_failed_auth: str = "The model service refused the key, so the hearing stopped."
    banner_failed_credit: str = (
        "The budget for real hearings is used up, so the hearing stopped. "
        "What was already written is kept."
    )
    banner_stopped_title: str = "The hearing stopped"
    banner_connection_title: str = "Connection lost"
    banner_connection_body: str = (
        "The page lost its connection to this hearing and cannot follow it any more. "
        "Reload the page to try again."
    )
    reload: str = "Reload the page"
    home: str = "Back to the case"

    # --- Announcements (the one live region) ---
    announce_argument_done: str = "{name}: argument done."
    announce_argument_failed: str = "{name}: no argument."
    announce_ruling_done: str = "{name}: ruling {verdict}."
    announce_ruling_not_given: str = "{name}: ruling not given."
    announce_finished: str = "The hearing is finished."
    announce_failed: str = "The hearing failed."
    announce_stopped: str = "The hearing stopped."
    announce_connection_lost: str = "Connection lost."

    # --- The not-found page (and the API's 404 message) ---
    # Two texts, chosen by the storage state (#84, B135). With storage off or error, hearings
    # live in memory only, so not_found_body says so. With storage on, every hearing that ends
    # is saved and can be reopened, so not_found_body_saved says only that the id is unknown.
    not_found_title: str = "Hearing not found"
    not_found_body: str = (
        "No hearing with that id. Hearings are kept in memory only, so it may have been "
        "dropped or lost when the site restarted."
    )
    not_found_body_saved: str = (
        "No hearing with that id. Check that the link is complete and correct."
    )

    # --- A saved hearing that can't be reopened (#84): the page and the API's message ---
    # Unreadable: the saved record fails its checks (500). Unavailable: the database can't be
    # read right now (503).
    reopen_unreadable_title: str = "Hearing can't be shown"
    reopen_unreadable_body: str = (
        "This hearing was saved, but its record could not be read, so it can't be shown."
    )
    reopen_unavailable_title: str = "Saved hearings unavailable"
    reopen_unavailable_body: str = (
        "Saved hearings can't be reached right now. Try again in a few minutes."
    )

    # --- The past hearings page (#85) ---
    past_title: str = "Past hearings"  # the browser tab's title and the page's heading
    past_intro: str = "Hearings saved on this site, newest first."
    past_caption: str = "Saved hearings, newest first"  # the table's caption, for screen readers
    past_started: str = "Started (UTC)"
    past_kind: str = "Kind"
    past_state: str = "State"
    past_cost: str = "Cost"
    past_open: str = "Open"
    past_open_label: str = "Open the hearing that started {started} UTC"  # the link's name
    past_newer: str = "Newer"
    past_older: str = "Older"
    past_pages: str = "Pages"  # the paging links' accessible name
    # Storage off and storage error share one message (owner's decision); /healthz still tells
    # them apart.
    past_unavailable_title: str = "Past hearings aren't available"
    past_unavailable_body: str = (
        "The database isn't available at the moment, so past hearings can't be shown. "
        "You can still start a new hearing."
    )
    past_empty_title: str = "No saved hearings yet"
    past_empty_body: str = "Hearings appear here once they have ended."
    past_out_of_range_title: str = "No hearings on this page"
    past_out_of_range_body: str = "The page number is not one this list has."
    past_first_page: str = "Go to the first page"
    # The arrow before "Back to the case" at the top and the bottom of the page (option 3). It
    # sits in an aria-hidden span, so a screen reader reads only "Back to the case".
    back_arrow: str = "←"
    # The row text. The count's own words are count_not_given (above) and the verdicts.
    past_kind_offline: str = "Offline"
    past_kind_real: str = "Real · {mode}"
    past_no_count: str = "no count"
    past_cost_offline: str = "no cost"
    past_cost_none: str = "none recorded"
    past_cost_partial: str = "{cost} (partial)"
    # One word per end state (verdikt.runner.RunState, all but running).
    run_state_finished: str = "Finished"
    run_state_failed: str = "Failed"
    run_state_crashed: str = "Crashed"
    run_state_stopped: str = "Stopped"

    # --- The entry card to the past hearings (#85): on the home page and, after the end, on
    # the hearing page ---
    past_card_title: str = "Past hearings"
    past_card_home: str = (
        "Open a hearing that already ran: read its arguments and rulings, or download it."
    )
    past_card_hearing: str = "See this hearing next to the others that ran on this site."
    past_card_button: str = "Browse past hearings"

    # --- The Characters page and its entry card on the home page (#93) ---
    characters_title: str = "Characters"  # the browser tab's title and the page's heading
    characters_card_title: str = "Characters"
    characters_card_text: str = (
        "Meet the four advocates and the three judges before you start a hearing."
    )
    characters_card_button: str = "Meet the characters"

    # --- The snow button at the top right of every page (#99). Its name is the first word;
    # aria-pressed says whether it is on, and the word after it (hidden from screen readers)
    # shows it. tests/test_prompts.py skips exactly the line below in its name check: here
    # the word is the weather, not a surname. ---
    snow: str = "Snow"
    snow_on: str = "on"
    snow_off: str = "off"


LABELS = Labels()
