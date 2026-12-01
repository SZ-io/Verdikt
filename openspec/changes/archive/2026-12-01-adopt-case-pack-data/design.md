# Design

## Context

See proposal.md (Why). Current state:

- `case.py` holds frozen dataclasses (`ChargeSheet`, `Representative`, `JudgeProfile`, `Case`) built from the draft dossier. `lineup.py` uses only keys and counts. `prompts.py` reads `case_number`, `title`, `act_alleged`, `base_premises`, `issue`, `simulation_rule`, `profile`, `character_signal` and `judicial_character`.
- `tests/test_prompts.py` fingerprints the fully rendered prompts, case text included. Any change to the case data therefore changes the fingerprint, which is why this change bumps the prompt version to v3 (decided in the survey: option 1).
- `tests/test_case.py` already checks that every stored string appears verbatim in the source document. It walks dataclasses and tuples and skips `key` / `*_key` fields.

## Goals / Non-Goals

**Goals:**
- `case.py` mirrors the pack's structure closely enough that every stored text is an exact substring of `docs/case-pack.md`.
- `prompts.py` stays case-agnostic: it names no person, the case or the series. Everything case-specific comes from `CASE`.
- The smallest prompt change that renders the new data and states the new seat and evidence rules.

**Non-Goals:**
- No change to the flow, `Turn`, `Speech`, `LIMITS`, the transcript block or the JSON opinion format (#23, step 7).
- No storing of the required output lists, the Sequence text or the Purpose text.
- No change to `lineup.py`, `llm.py`, `config.py` or `main.py`.

## Decisions

### D1. Case types follow the pack's labels
- `ChargeSheet`: `case_id`, `title`, `source`, `defendant`, `deceased`, `what_happened`, `question`, `allowed_verdicts: tuple[str, ...]`, `type_of_judgment`, `deceased_key`.
- `Representative`: `key`, `name`, `seat`, `role_line`, `task`, `background`, `values`, `key_evidence`, `how_to_argue`, `must_admit`, `blind_spots`, `tone`, `must_not`.
- `Book`: `title`, `takeaway`.
- `JudgeProfile`: `key`, `label`, `thinker`, `main_focus`, `books: tuple[Book, ...]`, `questions: tuple[str, ...]`, `what_matters_most`, `limits`, `ruling`.
- `Case`: `about_the_judges`, `evidence_basis` (the pack's "What counts as evidence"), `charge_sheet`, `agreed_facts`, `open_questions`, `note_to_judges`, `evidence_rules`, `not_allowed_as_evidence`, `representatives`, `judges`. The helpers `seats`, `representatives_for()` and `deceased_representative` are kept unchanged.

Alternative considered: keep the old field names and pour the new text into them (for example `issue` = question, `profile` = joined parts). Rejected: the old names misdescribe the content, and joined profiles would not be exact substrings of the pack.

The labels a prompt shows ("Task", "Must admit", "Main focus", …) live in `prompts.py`, not in the data. They are generic words, not names. Keys stay the same for advocates; the judges get new keys (`judge_a`, `judge_b`, `judge_c`) so that no key names a thinker.

### D2. Thinker names: the bare surname
`thinker` is "Kant", "Mill", "Arendt". That is how the pack writes them in the judge headings and in "About the judges". Every stored string must be a substring of the pack, and "Kant" in "based on Kant" satisfies this. Full names appear only in the pack's Sources section, which is not stored.

### D3. Exact substrings, with the pack's punctuation
Texts are copied with the pack's curly quotes (’ “ ”) and em dashes. Profile parts drop the bold label ("**Task**") and keep the text after it. Open questions keep their leading word ("Urgency: …"). Book takeaways are the table cell text, trimmed. The title "The killing of Daenerys Targaryen" becomes a substring only after the one approved heading fix in the pack.

### D4. What prompts render (v3)
- `_case_title`: `"{case_id}: {title}"`.
- `_case_file`: THE CHARGE (Case, Source, Defendant, Deceased, What happened); AGREED FACTS (the existing "do not dispute them" line); THE QUESTION BEFORE THE COURT; OPEN QUESTIONS; EVIDENCE (the `evidence_basis` text, the evidence rules as a numbered list, then "Not allowed as evidence: …"). The BACKGROUND section is removed: the pack has none.
- The note to the judges is added only to judge prompts, after the case file. It is addressed to them.
- Allowed verdicts and type of judgment are stored and shown on no prompt in v3. The JSON format already limits the verdict; #23 brings the pack's output formats.
- Advocate: YOUR PROFILE becomes the role line, then one labeled line per part. YOUR SEAT is replaced by YOUR SIDE, a rule written in `prompts.py`: argue the side your task assigns, honestly; state the strongest point against you fairly and answer it; admit everything your profile says you must admit; name a real doubt. In HOW TO SPEAK, the "seat fixes your role, not your opinion … change your position" bullet is removed, and the outside-knowledge bullet becomes the evidence bullet (D5). The other bullets and every TASKS text stay as they are.
- Judge: YOUR METHOD becomes YOUR PROFILE. "You follow the profile below. It turns principles from three books by {thinker} into working rules. You are not {thinker} and do not speak for {thinker}. Do not predict, claim or imply how {thinker} would have decided this case. Apply the principles openly yourself." Then the label, main focus, each book as "Title: takeaway", the questions, what matters most, limits and ruling. The pack's ruling text ("Give one of the two allowed verdicts…") is compatible with the JSON format: its principle, objection and doubt go into "reasons".

### D5. Evidence rule wording
`NO_OUTSIDE_KNOWLEDGE` is replaced by a case-agnostic constant, `EVIDENCE_RULE`: "Use only the evidence the case file allows: the agreed facts and the source named in the charge, up to the point it names. Judge the decision by what could be known at that moment. Label every guess or "what if" clearly as a guess." The case-specific details (HBO, Season 8 Episode 6, the not-allowed list, judging Jon by what he knew) reach the model through the rendered case data: the Source line, `evidence_basis`, evidence rule 1 and `not_allowed_as_evidence`. This keeps `prompts.py` free of the case and the series. Advocates get the rule in HOW TO SPEAK, judges in YOUR TASK.

Alternative considered: hard-code "HBO series up to Season 8, Episode 6" in `prompts.py`. Rejected: it would tie the prompt module to this case, against the one-module rule.

### D6. Name check
`name_parts()` collects advocate names, the defendant, the deceased and each judge's `thinker`, splits them on whitespace and strips punctuation (so "(Aegon" → "Aegon"). Judge labels and the title are not split into words. The title is still checked as a whole string. The "tribunal" ban stays.

### D7. Fingerprints
Add `"v3"` to `FINGERPRINTS` for the three rosters. Keep v1 and v2 as history. The sample transcript is built from roster positions, so it still fits.

### D8. Home page
The template shows `case_id`, `title`, `about_the_judges` (in place of the disclaimer), Defendant, Deceased, What happened, the facts and the question, using the pack's labels. Source and open questions are left off the page in this change to keep it focused; adding them later is a template-only change.

## Risks / Trade-offs

- [The pack's cell text has padding, and its quotes are curly] → Every stored string is checked as a verbatim substring of the pack, so copy mistakes fail tests at once.
- [The prompts are longer: open questions, evidence rules, books] → They stay well within context limits. Speech `max_tokens` is unaffected, because only the input grows.
- [An advocate's Task fixes a position; that is a change from the old hard rule] → This is decided. CLAUDE.md is updated in this change so that the rules and the code agree (B26).
- [v3 is short-lived, because #23 brings v4] → Acceptable. No hearing has been stored or run with real models yet.
- [Advocate prompts tell them to argue a side, while the flow still has exchange rounds that reply to each other] → Compatible: replies still argue the assigned side. #23 removes the rounds.
