# Design

## Context

See proposal.md (Why). What exists today:

- The home page (`index.html`) shows the case header, the charge sheet panels, the start form and the Past hearings entry card, in that order. Its one JSON block is the start data (`page/start.py`), used by `js/start/main.js`. It shows no speakers today.
- `partials/entry_card.html` takes `card = {title, text, url, button}` and draws a title, one line and a quiet link button. Its comment already expects a Characters card.
- `page/data.py:_speakers` builds the hearing page's speakers: key, name, side, role line, initials and avatar.
  - A judge's name is its label, and its role line is `labels.judge_subtitle` + thinker.
  - The same dict is drawn by the template and goes into the page's JSON. `tests/data/events/page-data.json` is a committed copy, compared against a fresh build.
- `page/avatars.py:find_avatar` returns `/static/avatars/<key>.svg` or `.png`, else None. There is no avatars folder yet, and `test_no_avatar_folder_is_committed` guards that.
- `test_case.py:canonical_texts` collects every string in `CASE` except `key` and `*_key` fields, and each must appear in the pack.
- The prompts read profile fields by name (`prompts/advocate.py:PROFILE_LABELS`, `prompts/judge.py`). `test_prompts.py:test_prompt_text_changes_need_a_new_version` pins a SHA-256 of every rendered prompt per `PROMPT_VERSION`.
- The page checks scan every template and static text file for name parts, speaker keys, the case title and "tribunal". Binary images are not read. `.jpg` is already a known binary type.
- `labels.py` already has the seat words `filter_defense`, `filter_prosecution` and `filter_judges`.
- The owner's pictures in `~/Downloads/avatars/` are 1024×1024 JPEGs. Each carries an APP11 segment (JUMBF, usually C2PA "content credentials", which can hold the generator's name and settings) besides JFIF.

## Goals / Non-Goals

**Goals:**
- One server-built speaker list feeds three places: the hearing page, the home row and the Characters page.
- Pictures work by dropping files in. The hearing page needs no template change.
- The prompts are byte-for-byte unchanged.

**Non-Goals:**
- A picture `alt` text, or a speaking description. The pictures are decorative, because the name is always next to them.
- Responsive image sizes (`srcset`). One 512 px file serves every size.
- Any change to the Past hearings card's look or place.

## Decisions

**D1. `description` is a plain required field, exempt by name.**
- `Representative.description` goes after `role_line`, and `JudgeProfile.description` after `thinker`. Both are `str` with no default, so a missing text fails at import.
- `test_case.py` gets `PUBLIC_FIELDS = {"description"}` next to the key rule, and `canonical_texts` skips those names. A test asserts that the skipped set is exactly the key fields plus `description` (spec: "Only the description is exempt").
- CLAUDE.md's "copied word for word from the pack" line names this one exception and why: visitor text that is never sent to a model.
- No prompt change is needed: the prompts read fields by name and never iterate a profile. A test renders every advocate, judge and repair message and asserts that no description appears. The existing fingerprint test, unchanged, proves the prompt text is the same.
- "No shared wording" is tested as no common run of six consecutive words (lowercased, punctuation stripped) between an advocate's description and its `must_admit`, `blind_spots` and `must_not`.
- Alternative rejected: reusing Background and Main focus as the description. Main focus reads as an instruction, and the owner chose new text.

**D2. The seven description texts.** They are drafted below for the owner's approval before Half A writes them into `case.py`. They are built only from pack facts (agreed facts, charge sheet, Background, Main focus), are neutral and are in American spelling.

| key | description |
|---|---|
| jon_snow | A commander shaped by the Night’s Watch and the wars in the North, with his own claim to the throne that he said many times he did not want to use. He loved Daenerys and had sworn loyalty to her, and after the fall of King’s Landing he stabbed her to death in the throne room. |
| tyrion_lannister | An experienced political adviser who once believed Daenerys could rule justly and tried many times to hold back her use of force. After King’s Landing fell, he warned Jon that she was a danger to others. |
| daenerys_targaryen | A claimant to the Iron Throne who freed enslaved peoples and fought the Army of the Dead at great cost. She commanded Drogon, the Unsullied and the Dothraki, and kept attacking King’s Landing after its bells rang to signal surrender. |
| grey_worm | Commander of the Unsullied, freed from slavery by Daenerys and fiercely loyal to her. He carried out her last orders, and after the killing he arrested Jon and demanded justice. |
| judge_a | This profile looks at the general rule Jon followed, whether every person involved was respected, and whether one person may kill on his own authority within a just, lawful public order. |
| judge_b | This profile compares what was likely to happen to people if Jon killed her and if he did not, as things looked at that moment. It is wary of simple head-counting, which can be used to excuse tyranny. |
| judge_c | This profile asks whether Jon or Daenerys kept a shared political life where many voices count, or replaced it with violence by one hand. It holds each person responsible for what they did and for what they made possible. |

**D3. Pictures: sips to JPEG, then a segment check.**
- `sips -s format jpeg -s formatOptions 80 -z 512 512 <src> --out <tmp>`: one copy per key into `~/verdikt-scratch/characters-page/avatars/`, then copied into `static/avatars/<key>.jpg`. The files in `~/Downloads` are only read.
  - john_snow.jpeg → jon_snow
  - tyrion.jpeg → tyrion_lannister
  - danerys.jpeg → daenerys_targaryen
  - grey_worm.jpeg → grey_worm
  - judge_a/b/c.jpeg → judge_a/b/c
- **The metadata check is a test, not a promise.** `test_page_data.py` reads each committed JPEG's marker segments up to start-of-scan, with stdlib only. It allows:
  - SOI, DQT, SOF0/2 (from which it reads 512×512), DHT, DRI;
  - APP0 "JFIF";
  - APP2 only if it starts with `ICC_PROFILE` (a color profile, not text about the image).

  Any APP1 (EXIF/XMP), APP11 (JUMBF/C2PA), APP13 (IPTC), COM or other APPn fails it. During the build, the same reader is run on the sips output, and `strings` is grepped for the key names, "prompt" and "c2pa".
- **If sips keeps a forbidden segment**, a one-off stdlib script in the scratch folder (never committed) drops whole segments before start-of-scan and copies the image data byte for byte. It does not re-encode. The test then proves the result.
- `find_avatar` order becomes `(".svg", ".png", ".jpg")`.
- JPEG, not PNG: these are photos. JPEG at quality 80 is a fraction of a PNG's size (about 40–80 KB against several hundred), and the hearing page loads all seven.

**D4. One speaker list, three users.**
- `page/speakers.py:build_speakers(case, labels, avatars_dir)` is today's `_speakers`, moved. `build_page_data` calls it, and its output is unchanged, so the hearing page's data keeps its fields (no description). The fixture diff is only the seven avatar URLs and the new words.
- `page/characters.py:build_characters_data(...)` returns the groups: each seat with its words key (`filter_<seat>`), then judges (`filter_judges`). Each group holds the shared speaker dicts plus `description`, looked up from the case by key.
- The home page gets the same shared list in its template context as `speakers`, for the portrait row only. It is not added to the start data JSON: the start script does not need it, and `start-data.json` changes only by the new words.
- The new routes and contexts read nothing from the store or the runner.

**D5. The entry card takes an optional portrait row.**
- `entry_card.html` adds `{% if card.portraits %}{% include "partials/portrait_row.html" %}{% endif %}` between the line and the button. The Past hearings card passes no `portraits`, so its HTML is unchanged. Before and after copies of the home page are saved to scratch and the card's markup is compared (as in #90 D1). The whitespace control must not shift a newline.
- `portrait_row.html` is a `<div class="portrait-row" aria-hidden="true">`. Each portrait is a `span.portrait.side-<side>` holding `<img alt="">` or the initials. The one `span.portrait-divider` is written when the loop moves from an advocate to the first judge, so no seat or key is named in the template.
- The initials' background uses the same side-color tokens as the hearing page's avatar, with `--color-avatar-ink` text, so the existing declared pairs cover it.
- The card's words go in `labels.py`:
  - `characters_card_title` = "Characters"
  - `characters_card_text` = "Meet the four advocates and the three judges before you start a hearing."
  - `characters_card_button` = "Meet the characters"
- The card goes as the first line of `index.html`'s content, above `case_header.html`.

**D6. The Characters page.**
- `templates/characters.html` extends `base.html` with a page-class modifier (`page-characters`). Its parts:
  - `back_link.html` first;
  - an `<h1>` from `labels.characters_title` ("Characters"), which is also the tab title;
  - per group, an `<h2>` from the seat word, then `<div class="character-grid">` of `partials/character_card.html`.
- The card is an `<article class="character-card side-<side>">`:
  - a square `.character-picture` (`aspect-ratio: 1`, `object-fit: cover`), `aria-hidden="true"`, holding `<img alt="">` or the initials;
  - `<h3>` name, `<p class="role">` role line, `<p>` description.
- The width is limited by `--measure-list` (60rem), so the content is about 19rem per column. If the screenshots show the cards too narrow, a new token is added instead. The grid is `repeat(3, 1fr)`; inside the existing `@media (max-width: 760px)` it becomes one column. New lengths, such as the portrait size and the divider height, are tokens.
- No `<script>`. Route `GET /characters` in `main.py` renders it with `build_characters_data(case=CASE, labels=LABELS)`.

## Risks / Trade-offs

- [**The pictures carry C2PA content credentials, and stripping them removes the record of how they were made.**] → The test forbids APP11 because the owner asked for no text metadata. If the owner wants the AI origin stated, a one-line note on the Characters page (from `labels.py`) is a small follow-up. That is a decision for the owner, not part of this spec.
- [The description is the only non-pack text in `case.py`, and a later edit could slip an argument in.] → The overlap test, and the review reading the seven texts against the pack. The prompts can't be affected (fingerprint test).
- [Moving `_speakers` could change the hearing page's data.] → The regenerated fixture's diff must show only avatar URLs and new words, and the existing page-data tests run unchanged.
- [A second entry card shifts the Past hearings card's test slices.] → `test_start_form.py:412` slices from the first `entry-card`, so that test is updated to slice from the Past hearings title. The before/after comparison of the card's HTML is recorded.
- [Seven pictures on the hearing page.] → Total about 0.5 MB at most, served `no-cache` with ETags, so a repeat visit costs 304s.
- [Likeness pictures of TV characters.] → Decorative only; no names in the files (test D3) or the templates (existing scan).

## Migration Plan

Nothing to migrate. Saved hearings do not store speakers' pictures or descriptions. Rollback is reverting the PR.
