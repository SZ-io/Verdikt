# Proposal

## Why

Today the whole site is either demo (no key) or real (a key), and while a key is set every start is refused (`main.py:216`). The site needs real hearings for the course, but a key with no protection could be spent by strangers, and a spent key must not leave visitors with nothing to run. So the site will offer two kinds of hearing side by side: real ones while there is money, and free offline ones always. Umbrella issue #29 (step 11).

## What Changes

- **Two kinds of hearing.** "Real" uses the OpenRouter key and the configured models. "Offline" is today's demo hearing: ready-made text, no AI, no cost. The kind belongs to each hearing, not to the whole site.
- **Home page.**
  - The existing start box is for real hearings, with the Multi-model and Single-model choices as today.
  - Below it, a new "Offline hearing" box with one button. It always works.
  - When real hearings aren't possible, the whole real box is grey and a bright line says why: the budget is used up, real hearings aren't open, or the budget can't be checked.
  - The page loads without waiting for OpenRouter. The script asks afterwards, and nothing moves when the answer arrives.
- **Spending stop.**
  - The owner sets a $10 total limit on the key. The app reads what is left from `GET /api/v1/key`: at most once a minute for the page, and fresh when a real start is pressed.
  - A real start needs `MIN_CREDIT_PER_HEARING_USD` (new setting, default 1.00) for itself and for each real hearing already running. A key with no limit, or a failed check, refuses the start.
  - The browser gets only open or the reason, never an amount.
  - If the key runs out during a hearing, the hearing ends with a "budget used up" message and keeps what was written.
- **Each kind has its own limit of 3 hearings at once**, so long real hearings never block offline ones.
- **The kind is shown** on the hearing page, in `/hearings` and in the JSON export. An offline hearing shows no model names and no costs. Saved hearings are all offline and still open. **No new database column:** the table already has `simulated`.
- **BREAKING (our own API only):** `POST /hearings` takes `{"kind": "real", "mode": …}` or `{"kind": "offline"}`. The export gains a seventh key, `kind`.
- **B23:** a cost counts only when it is a real number, 0 or more. Any other cost is treated as unknown: the answer is kept and the hearing's total is marked incomplete.
- **Left out on purpose**, with the reason in a short ADR: a limit per visitor, a cap on open streams, a cost ceiling per hearing and a daily cap. `docs/case-pack.md` was checked and requires none of them. This replaces CLAUDE.md lines 148-149.

Not in this change: the estimated and maximum cost display, which moves to issue #31 (step 13). The CSP header and B126 are deferred by the owner: not needed for this course site. Step 11 is finished when this change's PR merges.

## Capabilities

### New Capabilities

- `real-hearings`: when a real hearing may start: the key and the models it needs, the credit check, what the browser is told, and offline hearings being always available.

### Modified Capabilities

- `stream`: a start names its kind; the demo-only rule is removed; the export has the kind.
- `runner`: the app has one runner per kind, so each kind has its own limit.
- `llm`: which refusals mean the key has run out, no amounts in those messages, the cost check (B23), and the pace for offline hearings with or without a key.
- `hearing`: an answer whose cost is unknown is kept, and the totals are marked incomplete (B23).
- `page`: the two boxes, the real box's states, the kind on the hearing page and in the list, no models or costs for an offline hearing.

`storage` and `lineup` don't change: the row already has the simulated flag. The engine already stops on a `credit` failure.

## Impact

- **Code:** new `llm/credit.py` and `real.py`; changed `config.py`, `llm/openrouter.py`, `llm/types.py`, `llm/__init__.py`, `hearing/records.py`, `hearing/engine.py`, `runner.py`, `reopen.py`, `main.py`, `labels.py`, `page/`, the home and hearing templates, `page.css`, `tokens.css`, `static/js/start/` and `static/js/hearing/`.
- **APIs:** `POST /hearings` (body), `GET /real-hearings` (new), the export (one more key).
- **Settings:** new `MIN_CREDIT_PER_HEARING_USD`. `MAX_RUNNING_HEARINGS` now counts per kind.
- **Dependencies:** none. **Database:** no change. **Prompts:** no change, so `PROMPT_VERSION` stays.
- **Docs:** ADR 0012, how-it-works, README, roadmap, intent, architecture, SECURITY, CLAUDE.md, `.env.example`, and the edit to issue #29.
- **Cost of this change:** none. No real call is made in the build or the tests; the real checks are listed for step 13.
