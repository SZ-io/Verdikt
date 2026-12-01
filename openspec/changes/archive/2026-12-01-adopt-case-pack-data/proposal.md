# Proposal

## Why

The course has published the official Jon Snow Case Asset Pack (`docs/case-pack.md`). It replaces our draft dossier: a new case ID, eight agreed facts, open questions, evidence rules, structured advocate profiles and three judge profiles based on Kant, Mill and Arendt. The case data in code and the prompts that render it must match the pack before the hearing engine is built on top of them. The pack's new hearing flow and output formats are a separate change (issue #23, prompts v4).

## What Changes

- `docs/case-pack.md` becomes the canonical source. Fix one heading ("Charge sheet: The killing of Daenerys Targaryen", the conversion lowercased it); change nothing else. **BREAKING**: delete `docs/case-dossier.md`.
- Replace the case data in `case.py` with the pack's data, copied word for word:
  - charge sheet: case ID TRB-JS-001, title "The killing of Daenerys Targaryen", source, defendant, deceased, what happened, question, allowed verdicts, type of judgment
  - the 8 agreed facts, 6 open questions, the note to the judges, 5 evidence rules and the "not allowed as evidence" text
  - the pack's "What counts as evidence" text, and its "About the judges" text, which replaces the disclaimer
  - four advocate profiles split into the pack's labeled parts (task, background, values, key evidence, how to argue, must admit, blind spots, tone, must not)
  - three judge profiles: label, thinker, main focus, three books with what the judge takes from each, five questions, what matters most, limits and ruling
  - **BREAKING**: the old background, scope note, simulation rule and the Barak/Elon/Shamgar profiles are removed
  - not stored: the pack's Purpose text (it says "Tribunal"), the Sequence text (#23) and the required output lists (#23 and step 7)
- Adapt `prompts.py` to the new data. The flow (openings, exchange rounds, closings, JSON opinions) and the rest of the template wording stay the same. `PROMPT_VERSION` becomes v3.
  - New seat rule: each advocate argues the side the pack assigns, honestly: states the strongest point against them, admits what the profile says to admit, names a real doubt. "May change position" is dropped.
  - New evidence rule, replacing "ignore anything you may remember": only the agreed facts and the HBO series up to Season 8, Episode 6; Jon is judged by what he could know at the time; every guess or "what if" is labeled as a guess; novels, interviews, fan theories and criminal law are not evidence.
  - Judges follow principles drawn from three books by a thinker, are not that thinker, and do not predict that thinker's decision.
- The home page shows the new charge sheet.
- The name check in the tests bans only real person names, stripped of punctuation; judge labels such as "Judge A — Duty and Right" are not names.
- Update CLAUDE.md to the case pack (fixes B26), the README, the pyproject description, `docs/how-it-works.md`, and the roadmap's step 8 wording.

## Capabilities

### New Capabilities
- `case`: the canonical case data (charge sheet, facts, open questions, evidence rules, advocate and judge profiles), its fidelity to the case pack, and how it is shown on the home page.
- `prompts`: what each advocate and judge is told about their role, the evidence they may use, how a judge relates to the thinker behind the profile, and how prompt versions are tracked.

### Modified Capabilities
None. No specs exist yet.

## Impact

- Code: `src/verdikt/case.py` (rewritten data and types), `src/verdikt/prompts.py` (reads the new fields; seat, evidence and judge wording), `src/verdikt/templates/index.html`, and the judge labels in `prompts_demo.py`, `fake_demo.py` and `lineup_demo.py`.
- Not affected: `lineup.py`, `llm.py`, `config.py`, `main.py`. They only use keys and counts, or nothing from the case.
- Tests: `test_case.py`, `test_prompts.py` (including the new v3 fingerprints and the name check), and `test_app.py`.
- Docs: `docs/case-pack.md` (one heading), `docs/case-dossier.md` (deleted), `CLAUDE.md`, `README.md`, `pyproject.toml`, `docs/how-it-works.md`, `docs/roadmap.md`, `docs/bug-report.md` (B26).
- No new dependencies. No model calls and no cost. No hearings have been stored yet, so nothing needs migrating.
