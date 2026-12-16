# Tasks

**The check chain**, before each commit, with no pipe:

`uv run ruff check . && uv run ruff format --check . && uv run pytest -q && node --test tests/js/`

**Rules:** American spelling, no "tribunal", only `case.py` names the case's people. No prompt text and no `PROMPT_VERSION` change. Fixtures only from `tests/make_event_fixtures.py`. No real API calls. Scratch files only in `~/verdikt-scratch/sides-favicon/`. Nothing is committed on `main`. `#N` is the issue's number, `#M` the PR's.

## 1. Issue, branch and plan

- [x] 1.1 Create the issue "Side-aware demo sentences and the site icon" under umbrella #91, milestone "UI polish", and the branch `side-aware-demo-favicon-N` from an up-to-date `main`. Verify: `gh issue view` shows the milestone.
- [x] 1.2 Commit this change folder alone: "openspec: propose side-aware-demo-and-favicon (#N)". Verify: `openspec validate side-aware-demo-and-favicon --strict` is valid.

## 2. Demo sentences

- [ ] 2.1 Split the fingerprint test in two (design D4) and record plain speech and voiceless arguments on today's code. Verify: `tests/test_llm_fake.py` is green before any source change.
- [ ] 2.2 Add `DemoVoice` to `llm/types.py` and the package's exports, and `voice` to `stream()` in the interface and both clients (D1). Verify: a test shows the real client's request body is the same with and without a voice; `tests/test_packages.py` is green.
- [ ] 2.3 Add `llm/fake_text.py` with the approved sentences from design.md, and use it in `llm/fake.py`: the split (D2) and the rulings' one shuffled list (D3). Verify with tests: each section has enough passages for both places; no sentence is in both halves; every passage fits its section's limits; 200 model names per voice and per format read back clean with no repeats; both verdicts occur; the first fingerprint has not moved.
- [ ] 2.4 Pass each advocate's voice from `hearing/engine.py`, and a voice in `demos/fake.py`. Verify with tests: four different voices and none for the judges; a repair and a spare keep the voice; no advocate sentence shows twice in a hearing (50 seeds, both modes).
- [ ] 2.5 Run `uv run python tests/make_event_fixtures.py` and record the second fingerprint. Verify: only the seven event fixtures changed, and the check chain is green. Commit: "fake client: each side argues its own case, no repeats (#N)".

## 3. Site icon

- [ ] 3.1 Make `icon.svg`, `favicon.ico` and `apple-touch-icon.png` in the scratch folder (D5), and a preview of the SVG and the ICO at 16 px on light and dark. **Show the owner the preview and wait for an OK** before committing the files.
- [ ] 3.2 Put the files in `static/icons/`, add the three links to `base.html` and the root addresses to `main.py`. Verify with tests: every page spec scenario except the browser one, and the ICO and PNG headers say 32 and 180 px.
- [ ] 3.3 In headless Chrome, open each kind of page and the JSON export, and read the server log. Verify: no icon request gets 404. Commit after the check chain: "page: a site icon, also at the root addresses (#N)".

## 4. Docs and the PR

- [ ] 4.1 Retake `docs/verification/screenshots/hearing-finished-desktop.png`: a finished demo hearing at 1280 px, the window as tall as the page, snow on, as last time. Verify: no sentence shows twice on an advocate's card or inside one ruling.
- [ ] 4.2 `docs/verification/ui-polish.md`: a section for this PR (what was built, how the icons were made, checks, test counts, "Merge: see PR #M"), and in it PR #102's live check, word for word: "PR #102 live check done 15 Dec ~22:39 UTC+2, owner's report, no screenshots: it looks good on the website. The labels, Show all / Show less and the judges' cards were not reported one by one."
- [ ] 4.3 Update `docs/how-it-works.md` (the fake client, the icon), `docs/architecture.md`, `docs/roadmap.md`, and the CLAUDE.md layout (`fake_text.py`, `static/icons/`). Log any bug found in `docs/bug-report.md`. Commit after the check chain.
- [ ] 4.4 Push and open the PR ("Closes #N", links #91). Verify: test, docker and secrets are green. Report to the owner and stop.

## Workflow follow-up (not part of the build)

- The owner's Safari check: the tab icon, no icon 404 in the server log, and each side's text.
- The independent review in a fresh session, then the archive as the last commit. The owner merges.
- The live check, recorded in the next PR's section.
