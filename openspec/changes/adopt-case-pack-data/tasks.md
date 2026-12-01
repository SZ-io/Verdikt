# Tasks

## 1. Source document

- [x] 1.1 In `docs/case-pack.md`, change the heading "Charge sheet: the killing of Daenerys Targaryen" to "Charge sheet: The killing of Daenerys Targaryen", and nothing else; verify `git diff docs/case-pack.md` shows exactly one changed line
- [x] 1.2 Delete `docs/case-dossier.md`; verify `grep -rn "case-dossier" --exclude-dir=.git --exclude-dir=.venv --exclude-dir=openspec .` returns only lines that tasks 4.x will update

## 2. Case data (`case` spec)

- [x] 2.1 Rewrite the types in `src/verdikt/case.py` per design D1 (ChargeSheet, Representative, Book, JudgeProfile, Case), keeping `Seat`, the helpers and `frozen=True`; update the module docstring to point to `docs/case-pack.md`
- [x] 2.2 Fill `CASE` from the pack word for word (design D2, D3): charge sheet, 8 facts, 6 open questions, note to judges, 5 evidence rules, not-allowed text, evidence basis, about-the-judges text, 4 advocate profiles, 3 judge profiles (keys `judge_a`/`judge_b`/`judge_c`)
- [x] 2.3 Update `tests/test_case.py`: read `docs/case-pack.md`; keep the verbatim-substring test (now also walks `Book`); add tests for the charge-sheet values, the allowed verdicts, the 8 facts and their first/last openings, 6 open questions, 5 evidence rules, the about-the-judges opening, the absent texts (Tribunal, Sequence, output lists), all advocate parts filled, thinkers in order, 3 books and 5 questions per judge, unique keys, immutability; remove the Aharon/Aaron test; verify `uv run pytest tests/test_case.py` passes

## 3. Prompts v3 (`prompts` spec)

- [x] 3.1 In `src/verdikt/prompts.py`, render the new case file per design D4 (title, charge lines, facts, question, open questions, evidence section; background removed); note to the judges in judge prompts only
- [x] 3.2 Replace YOUR SEAT and `_seat_rule` with the labeled profile and the YOUR SIDE rule; remove the change-of-position bullet (design D4)
- [x] 3.3 Replace `NO_OUTSIDE_KNOWLEDGE` with `EVIDENCE_RULE` (design D5) in the advocate and judge prompts
- [x] 3.4 Rewrite the judge framing and profile rendering around `thinker` and the profile parts (design D4); no "judicial method" or "published opinions"
- [x] 3.5 Set `PROMPT_VERSION = "v3"` and update the prompts module's comments and docstrings that mention the dossier
- [x] 3.6 Update `tests/test_prompts.py` per the `prompts` spec scenarios: case file and note, own labeled profile only, honest-advocate rule, no change-of-position text, evidence rule and no "Ignore anything you may remember", the not-the-thinker wording, whole judge profile, no other judge's label/thinker/main focus, prompts differing only in the profile, the flow still building; name check per design D6 (with its own test that "Aegon" and "Targaryen" are in and "Judge"/"A"/"Duty"/"and" are out); add the v3 fingerprints (design D7); verify `uv run pytest tests/test_prompts.py` passes
- [ ] 3.7 Switch the demo labels from `judge.name` to `judge.label` in `prompts_demo.py`, `fake_demo.py` and `lineup_demo.py`; verify each `uv run python -m verdikt.<demo>` runs and `uv run pytest tests/test_prompts_demo.py tests/test_fake_demo.py tests/test_lineup_demo.py` passes

## 4. Home page and docs

- [ ] 4.1 Update `src/verdikt/templates/index.html` per design D8 and `tests/test_app.py` per the home-page scenario; verify `uv run pytest tests/test_app.py` passes and `uv run uvicorn verdikt.main:app` shows the new charge sheet at `/`
- [ ] 4.2 Update `CLAUDE.md` to the case pack: what the project is (TRB-JS-001), the judges section (Kant/Mill/Arendt profiles, not the thinkers), hard rules (seat and evidence rules, `docs/case-pack.md` as source of truth), the hearing flow (current flow until #23, pack sequence planned), and "Approach and scope" (a multi-round debate is an optional extra, not in scope); verify `grep -nE "T-001|dossier|Barak|Elon|Shamgar|memory of the TV show|multi-round" CLAUDE.md` returns nothing
- [ ] 4.3 Update the `README.md` case line and source link, and the `pyproject.toml` description; verify `grep -nE "T-001|Realm v|case-dossier" README.md pyproject.toml` returns nothing
- [ ] 4.4 Update `docs/how-it-works.md` (prompts section: profile, side rule, evidence rule, judges based on books, v3; any dossier mention) in plain language, and the step 8 wording in `docs/roadmap.md`; verify `grep -niE "dossier|Barak|Elon|Shamgar" docs/how-it-works.md docs/roadmap.md` returns nothing
- [ ] 4.5 In `docs/bug-report.md`, add "Fixed in: PR #<n>" to B26 and leave it unticked until the independent review confirms it

## 5. Integration check

- [ ] 5.1 Run `uv run ruff check . && uv run ruff format --check . && uv run pytest` unpiped; all pass
- [ ] 5.2 Run `openspec validate adopt-case-pack-data --strict`; it passes

## Workflow follow-up

- Commit in small commits on `feat/case-pack-data`, push, and open a PR that closes #22 (label `step`, milestone "Case pack"). Never commit to main directly.
- After the independent review passes: tick B26 and move it to "Fixed", then run `openspec archive adopt-case-pack-data` on this branch as the last commit, so main gets the code and the specs together. Push.
- The owner merges. After merge: update the personal `docs/status.md`.
