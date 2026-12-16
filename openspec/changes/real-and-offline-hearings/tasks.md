# Tasks

Before each commit, run this as a plain `&&` chain with no pipe: `uv run ruff check . && uv run ruff format --check . && uv run pytest -q && node --test tests/js/`.

- **Half A:** the server: both kinds, the credit check, saving. Then STOP and report.
- **Half B:** the pages, the docs, the screenshots, the PR.

No test reaches the network: `httpx.MockTransport`, fake clients and a fake credit check only. No real API call in the whole change. "Real" hearings in tests use a real-kind runner with a fake client.

## 1. Issue and branch

- [x] 1.1 Create a sub-issue under #29, "Real and offline hearings", step 11 milestone, linking this change. Verify: `gh issue view 109` shows it, and #29 lists it.
- [x] 1.2 Create the branch `real-and-offline-hearings-109` from an up-to-date `main`. Verify: `git status` is clean except for this change's folder.
- [x] 1.3 Commit the change folder alone. Verify: `git show --stat` lists only files in `openspec/changes/real-and-offline-hearings/`.

# Half A: the server

## 2. Settings

- [x] 2.1 `config.py`: `HearingKind`, `min_credit_per_hearing_usd` (default 1.0, above 0, finite) and `offline_settings` (design D2). Add `MIN_CREDIT_PER_HEARING_USD` to `.env.example`, `CLEARED_SETTINGS`, `tests/test_offline_settings.py` and the CI junk values. Verify with tests: the default; `junk`, 0, -1, nan and inf refused; `offline_settings` on real-looking settings gives the made-up lists with both checks off and keeps `DEMO_PACE_S` and `MAX_RUNNING_HEARINGS`.

## 3. OpenRouter: credit, refusals and B23

- [x] 3.1 `llm/credit.py`: `fetch_credit` and `CreditCheck` (design D4), exported from `llm`. Verify with `MockTransport` and a fake clock: every scenario of "The key's remaining credit can be read" and "The page's answer is kept for a minute"; no captured log line holds the key or an amount.
- [x] 3.2 `llm/openrouter.py`: tell the refusals apart, over HTTP and inside the stream, with a fixed text for `credit` (design D7). Verify: every scenario of "The key running out is told apart from other refusals" and "A credit failure never names an amount"; the existing status tests pass unchanged.
- [x] 3.3 B23: the cost is strict, finite and 0 or more; any other cost is unknown and the answer is kept (design D7b), with `cost_complete` false and the card marked incomplete. Verify: the good and bad costs of the spec, read from JSON text as they would arrive; the `hearing` scenarios; the Node test of an unknown cost; B23 ticked in `docs/bug-report.md` only after the review.

## 4. Two runners

- [x] 4.1 `runner.py`: the required `kind` argument; `simulated` comes from it. Replace `test_simulated_follows_demo_mode_like_the_page`. Verify: a real-kind runner with a fake client hands over `simulated` false, an offline one true.
- [x] 4.2 `reopen.py`: look in both runners, then the store; `FoundHearing.kind`; `kind` in the export. Verify: each kind found in memory and after a restart; a row written by the code of `main` before this change opens as offline; the export has exactly seven keys and is byte-equal after a restart.
- [x] 4.3 `real.py`: `state()` and `start()` (design D5). Verify with a fake credit check: every scenario of "Real hearings need a key and real models", "The key's remaining credit decides…" and "A real start checks the credit again", including two starts together with credit for one.
- [x] 4.4 `main.py`: the lifespan with both runners, `POST /hearings` by kind, `GET /real-hearings`; remove `require_demo_mode`, `DEMO_ONLY_MESSAGE` and `Settings.demo_mode`; replace `get_client`. The page data's `demo` becomes `offline`, from the hearing itself (`page/data.py`, `hearing.html`, `view.js`, the fixtures). Verify: the `stream` and `runner` scenarios; three held real hearings leave offline free; shutdown with both kinds held takes no longer than with one; `/real-hearings` answers with a failing database; no reply holds an amount.
- [x] 4.5 The whole path with a spent key: a real-kind hearing whose third advocate gets the mocked 403 ends as `credit`, with no switch, and its export after a restart holds the two finished arguments. Verify: this test, with `MockTransport` under the real client.
- [x] 4.6 Run the full check chain and commit Half A in small commits. Verify: all green; `git diff main -- src/verdikt/storage` is empty.

**STOP: report to the owner (what works, test counts, anything that differed from the design) and wait.**

# Half B: the pages, the docs, the PR

## 5. Home page

- [x] 5.1 `labels.py`, `page/start.py`, `start_form.html`, the new `offline_form.html`, `index.html` (design D10). Verify: the HTML with and without a key, the exact words of the spec, no amount in the page, and the home page answering while a credit check is held.
- [x] 5.2 `static/js/start/real.js` and `reply.js`, both pure. Verify with Node tests: each state's view, unusable replies, a 403 with and without a known reason, one request for both forms, Back asking again.
- [x] 5.3 `static/js/start/main.js`: wire both forms and the state request (10 s timeout). Verify with the stand-in page: the `page` scenarios for checking, refused after a press, the focus on the reason, and no request without a key.
- [x] 5.4 `page.css` and `tokens.css`: the grey box, the line's shared cell, the offline box. Verify: the style tests (tokens only, contrast of the reason at least 4.5 to 1, no `display: none` on the line's texts).

## 6. Hearing page and past hearings

- [x] 6.1 An offline hearing shows the ready-made line, no usage, no totals and "Offline hearing"; a real one shows "Real hearing · <mode>"; the new budget banner (design D9, D7). Verify: the Node replays, one of them with a switch to a spare, hold no model name and no "$" when offline; a credit failure keeps the finished arguments.
- [x] 6.2 `/hearings`: the Kind column and "no cost". Verify: the three kinds of row, and an older saved row.

## 7. Docs

- [x] 7.1 ADR 0012 (the two kinds, the $10 limit, what is left out and why, and that adding money takes BOTH steps by hand: buy credit in the OpenRouter account AND raise the total limit on the key), with dated notes in ADR 0009 and 0010 and the ADR index. Verify: links resolve.
- [x] 7.2 `CLAUDE.md`: lines 148-149 replaced by the spending stop and what is left out, the Layout (`real.py`, `llm/credit.py`, `offline_form.html`, `real.js`, no `budget.py`), the demo mode line. Verify: `wc -l CLAUDE.md` is under 200.
- [x] 7.3 `README.md` (line 123, 124 skipped, 230, 231), `docs/roadmap.md` (lines 8, 13, 48, 49: steps 7-10 done, going live in progress, step 12 skipped), `docs/intent.md` (44-46, 77), `SECURITY.md` (25, 35, 51), `docs/architecture.md` (68, 272, 512-515), `docs/how-it-works.md` (228, 879, 902, 949, 1230, 1254 and a plain section on the two kinds), `docs/design/hearing-page.md` (start refused), `openspec/config.yaml` (no site-wide demo), the comments at `page/past.py:24` and `storage/models.py:39`. Verify: `grep -rnE "budget\.py|step 11|[Bb]atch mode|daily cap|demo mode"` over the docs and `src` shows only accurate or historical lines.
- [x] 7.4 A setup section for the owner, in `README.md` and `.env.example`: the key ($10 total limit, no reset, auto top-up off, at least $10 in the account) and the model lists, for `.env` and for Render. It says what to do when the $10 is used up: BOTH by hand, buy credit in the OpenRouter account AND raise the total limit on the key. Verify: following it locally with a made-up key and real-looking lists gives "We can't check the budget right now", with no model call.
- [x] 7.5 Edit issue #29: the goal becomes the spending stop; what is left out, with the link to ADR 0012; step 11 is finished when this PR merges. Mark CSP (in #29) and B126 (in `docs/bug-report.md`) as "deferred by owner: not needed for this course site". Add to issue #31 (step 13) the estimated and maximum cost display, and the design's list of real checks. Verify: `gh issue view` on both.

## 8. Check, PR and review

- [x] 8.1 Screenshots at 1280 and 375 px, from a local script with fake clients and a fake credit check, kept in `~/verdikt-scratch/real-offline/` (not committed). Only these: the home page with real hearings open; the home page with the budget used up; a finished offline hearing; a real hearing ended by the budget; `/hearings` with both kinds. The other states of the box (checking, not open, can't check, busy) get no screenshots: measure them. Verify: no sideways scrolling, the text fits in every state, and the measured positions below the line are equal in every state.
- [x] 8.2 `docs/verification/step-11-limits.md`: the planning, the checks, the screenshots, what was only tested with mocks, "Merge: see PR #<M>". Verify: links resolve.
- [x] 8.3 Push and open the PR ("Closes #109"), with CI green. Verify: `gh pr checks` is all green, gitleaks included.
- [x] 8.4 The owner's Safari check, locally, before the review. Only: real hearings open, the budget used up, an offline hearing, and `/hearings`. The owner gets one command that starts each state with fake clients and no network. Verify: the owner says so, and it is recorded in the verification file.
- [x] 8.5 An independent fresh-session review, after the Safari check. Its findings go to `docs/bug-report.md`, each with a "Fix at" step, and the ones for this PR are fixed. Verify: no open finding says "Fix at: this PR"; B23 ticked if confirmed.

## Workflow follow-up

- Archive the change (`openspec archive real-and-offline-hearings`) as the last commit of the PR.
- The owner merges. Then tick step 11's box with the PR number in `docs/status.md`.
- Live check with no key: the grey box, an offline hearing, an old saved hearing, and the one-line query of design D8 on Neon.
- Later, not in this change: real hearings with the owner's key in `.env`, then step 13's real checks, with the estimated and maximum cost display (issue #31).
