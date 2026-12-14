# Proposal

## Why

A visitor meets the seven speakers only as names and initials on a hearing's page. Nothing says who they are before a hearing starts, and no speaker has a picture. This is the second item of the UI polish work: issue #93, under umbrella #91, milestone "UI polish". It adds a Characters page, reached from a card at the top of the home page, and gives every speaker a picture. The pictures then also show as the hearing page's avatars.

## What Changes

- **A public description per speaker.**
  - A new `description` field on `Representative` and `JudgeProfile` in `case.py` holds one or two neutral sentences for visitors. They state only facts the case pack states, give no hint of a verdict, and are not written as instructions.
  - **A deliberate exception to "word for word from the pack".** This field is the one text in `case.py` that is not copied from the pack. CLAUDE.md says so first. `test_case.py`'s pack-match check skips the field by name.
  - It never reaches a model: no prompt reads it, the prompt fingerprints stay the same, and `PROMPT_VERSION` stays.
  - It shares no wording with an advocate's "Must admit", "Blind spots" or "Must not".
- **Pictures for the seven speakers.**
  - The owner's seven pictures are committed as `static/avatars/<key>.jpg`: 512×512 JPEG, quality about 80, with no text metadata.
  - `find_avatar` also accepts `.jpg`, after `.svg` and `.png`. The hearing page's avatars, the judges' cards in the Rulings section included, show the pictures with no template change. Initials stay the fallback.
- **A Characters card at the top of the home page**, above the case header.
  - It reuses `partials/entry_card.html` with the quiet button, so the start button stays the only solid one.
  - Inside it is a row of seven small round portraits: Defense (2), Prosecution (2), a thin divider, then Judges (3). The row is decorative and wraps on a phone.
  - The Past hearings card stays exactly where and how it is.
- **A Characters page, `GET /characters`.**
  - At the top is the back link (`partials/back_link.html`), then a heading, then three groups: Defense, Prosecution and Judges.
  - Each card has a square picture on top (or the initials), then the name, the role line and the description.
    - An advocate's role line is its `role_line`.
    - A judge's card shows its label, then "Judge profile based on <thinker>", as on the hearing page.
  - Wide screens get a three-column grid inside a limited page width, so the judges fill one row. At 375 px the cards are in one column.
  - The page has no script and never asks the store. Its words come from `labels.py`, reusing the existing seat words.
- **One speaker list for both pages.** The hearing page's speaker builder moves into a shared function, which the Characters page and the home card also use. The hearing page's data keeps exactly its current shape. Only its avatar values change, now that pictures exist.
- **Out of scope:** the look refresh, a top menu, restyling the Past hearings card, B148 and B152.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `case`:
  - "The case pack is the single source of the case" now names the `description` field as the one exception.
  - New: each speaker has a public description that is never sent to a model.
- `page`:
  - "Avatars, with initials as the fallback" now covers `.jpg` and the committed pictures.
  - New:
    - the Characters card at the top of the home page;
    - the Characters page: its content, back link, grid and phone layout, and page rules;
    - the shared speaker data.

  "The home page has an entry card to the past hearings" does not change.

## Impact

- **Code:**
  - Changed:
    - `case.py`: the `description` field and seven texts;
    - `page/avatars.py`: `.jpg`;
    - `page/data.py`: the speaker builder moves out;
    - `page/__init__.py`;
    - `main.py`: the `/characters` route and the home page's context;
    - `labels.py`: the card's and the page's words;
    - `templates/index.html` and `templates/partials/entry_card.html`: an optional portrait row;
    - `static/tokens.css` and `static/page.css`.
  - New:
    - `page/speakers.py` (the shared list);
    - `page/characters.py`;
    - `templates/characters.html`;
    - `templates/partials/portrait_row.html` and `templates/partials/character_card.html`;
    - `static/avatars/*.jpg` (seven files).
  - No change to prompts, the engine, the events, the hearing page's scripts or storage.
- **Tests:**
  - `test_case.py`: the exemption and the description checks.
  - `test_prompts.py`: the description reaches no prompt, and the fingerprints are unchanged.
  - `test_page_data.py`:
    - `.jpg`;
    - the committed pictures (512×512, no text metadata);
    - delete `test_no_avatar_folder_is_committed`.
  - A new `test_characters_page.py`.
  - `test_start_form.py`: the home card, and still one solid button.
  - `test_page_style.py`: any new pairs or tokens.
  - Regenerated `tests/data/events/page-data.json` and `start-data.json`.
  - The Node tests do not read `avatar`, so they need no change.
- **Docs:**
  - CLAUDE.md: the exception, and the layout lines for the new files.
  - `docs/how-it-works.md`, `docs/roadmap.md` and `docs/architecture.md` §8.
  - `README.md`, if it lists the pages.
  - A new section in `docs/verification/ui-polish.md`, which also records PR #92's live check.
