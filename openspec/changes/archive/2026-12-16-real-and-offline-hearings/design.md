# Design

## Context

See proposal.md for the why. The facts that shape the design:

- One setting decides everything today: `settings.demo_mode` (`config.py:85`) picks the client (`llm/__init__.py:55`), refuses starts while a key is set (`main.py:216`), marks saved rows (`runner.py:310`) and marks the hearing page (`page/data.py:45`).
- The `hearings` table has had a `simulated` column since its first version (PR #87, `storage/models.py:40`), and `/hearings` already reads it (`page/past.py:100`).
- `HearingRunner` already takes its client, settings and catalog from outside, and counts its own hearings.
- The engine already stops a hearing on a `credit` failure, with no spare (`engine.py:334`), and the page already keeps finished cards.
- OpenRouter's public docs (limits and errors pages, read 2026-12-16; no API call made):
  - a spent key limit is refused with **403** and `error.metadata.limit_source: "openrouter_key_limit"`, though the same docs also list it under 402;
  - a **402** can also be **temporary**: `openrouter_in_flight_budget`, when several requests run at once on a newer or low-balance account. It comes with `Retry-After`;
  - those messages can hold amounts ("$52.00 of $50.00 used").

## Goals / Non-Goals

**Goals:** each hearing has its own kind; money can only be spent after a fresh check; offline never depends on money, the key or the model settings; small enough for one PR in two halves.

**Non-Goals:** showing or estimating costs in advance, a limit per visitor, a cap on streams, a cost ceiling per hearing, a daily cap, CSP, B126, any table change.

## Decisions

### D1. Two runners, one per kind
The app creates two `HearingRunner`s: offline always, real only with a key. Each has its own client, settings, catalog, slots and memory of 20 ended hearings. Both save to the one store. `HearingRunner` gains one required argument, `kind`, and writes `simulated = kind is offline`.

The separate limits (3 real, 3 offline) then cost almost nothing: each runner already counts its own. Shutdown stops both with `asyncio.gather`, so it takes no longer than today and stays inside Render's 30 s.

- *Alternative, one runner with two clients and two counters:* more changes inside the most delicate file, and in most of its tests.
- *Cost:* up to 40 ended hearings in memory instead of 20, about 4 MB at about 95 KB each. ADR 0010 says "one runner per app"; it gets a dated note. Still one process.

`app.state.runner` stays the offline runner, so most tests don't change.

### D2. Offline settings never depend on the model settings
`config.py` gets `HearingKind` (real, offline) and `offline_settings(settings)`: a copy with the three model lists, `require_distinct_families` and `check_catalog` back at their defaults. Without it, setting real model names on Render would put them in offline hearings, and `REQUIRE_DISTINCT_FAMILIES=true` would make every offline start fail, because the made-up names share one family.

Offline hearings always run in multi-model mode, so all seven voices differ. `Settings.demo_mode` goes away: nothing is site-wide any more.

### D3. When real hearings are "not open"
Real needs a key **and** real names in all three lists. A name starting with `fake/` means the setting was forgotten. Without this guard, a key alone would turn the box on, and every real hearing would fail. One startup log line names the missing settings.

### D4. Reading the credit: `llm/credit.py`
- `fetch_credit(key)`: one GET, 5 s, a Pydantic model for `data.limit_remaining` (strict, finite, may be below 0). Anything else raises `CreditUnknown`.
- `CreditCheck`: the last answer, kept 60 s, failures included, behind a lock so visitors asking together cause one request. It works like `ModelCatalog`. `remaining(fresh=True)` skips the kept answer and replaces it.

It is in `llm/` because only that package may talk to OpenRouter. It knows nothing about hearings.

### D5. The decision: `real.py`
A new top-level module, beside `runner.py` and `reopen.py`, because it joins the two: credit (from `llm`) and how many real hearings run (from the runner).

- `state()` for the page: `open`, `budget`, `not_open` or `unchecked`.
- `start(mode)`, all under one lock:
  1. read the credit fresh; unknown gives `unchecked`;
  2. less than one minimum gives `budget`;
  3. less than `(running + 1) × minimum` gives **busy** (503), not "budget used up";
  4. otherwise start.

The lock matters: without it, two presses at the same moment would both see the same last dollar. Step 3 is a small choice of mine: when the money is only held by a running hearing, "The budget … is used up" would be untrue, and the box would turn grey and back. The start is refused either way.

`main.py` only turns results into replies: 403 with `{"reason": …}`, 503, or 201. The planned `budget.py` is dropped.

### D6. The API
- `POST /hearings`: a body chosen by `kind`: real (with `mode`) or offline (without). Extra fields stay refused.
- `GET /real-hearings`: `{"state": …}`, `Cache-Control: no-store`. Its own path, because `/hearings/real` would look like a hearing's id.
- A refused real start is 403 with a reason **code**. The script picks the words from the page words, so the server's text is still never shown. Not 402 or 502: a proxy can send 502 by itself, and that must not turn the box grey.

### D7. The key running out during a hearing
In `llm/openrouter.py`, one function reads `code` and `metadata.limit_source` from an error body, for an HTTP refusal and for an error inside the stream:

| Refusal | Kind | Effect |
|---|---|---|
| 402, or 403 with `openrouter_key_limit` | `credit` | the hearing ends, no other model is tried |
| 402 with `openrouter_in_flight_budget` | `transient` | wait and retry, as for a 429 |
| any other 403 | `provider` | as today |

The second row is an exception to "a 402 ends the hearing". Four advocates start together, on a new account with about $10, which is exactly the case OpenRouter describes. Ending the hearing there would say "budget used up" while money is left.

A `credit` error gets our own fixed text instead of the provider's, because that text goes into the events and the export and can name amounts.

Nothing changes in the engine for this. The banner's words change (`banner_failed_credit`). Text a speaker was still writing stays under "Discarded attempt", as today.

### D7b. A cost that can't be used (B23)
A cost counts only when it is a finite number of 0 or more. Anything else (text, true, negative, NaN, infinity, null, missing) makes the cost **unknown**, and the answer is kept: the answer is already paid for, and throwing it away would pay for a second one.

`cost_usd` in `Usage` and `UsageRecord` becomes a number or None. The token counts stay. The engine leaves an unknown cost out of the sums and sets `cost_complete` false, which the page, the list and the saved row already show. `STORAGE_VERSION` and the storage package don't change: the totals are still numbers.

A reply with no usable token counts still fails as `incomplete`, as today: that is a sign of a reply that was cut short, not a bad cost.

- *Cost:* a saved hearing that holds an unknown cost can't be read by the code from before this change.

### D8. The kind without a new column (the owner's item 12)
**No new column is needed.** `simulated` is already in the live table, is filled for every row and means exactly "offline". Every saved row has it true, because the site has never run with a key able to start a hearing. `HearingRow`, `STORAGE_VERSION` and the whole `storage` package stay as they are. `kind` in the export and on the pages is worked out from it.

The owner can confirm it on Neon: `SELECT simulated, count(*) FROM hearings GROUP BY simulated;` should give one row, true.

- *Alternatives, not needed:* reading the kind out of the events JSON, or `ALTER TABLE` by hand (ADR 0011).

`FoundHearing` gets a `kind`, from the saved row or from the runner that holds the hearing. `find_hearing` asks both runners, then the store.

### D9. An offline hearing shows no models and no costs
Done in the page only, in three places:
- the template and `view.js` write one fixed model line on every card: "Ready-made text, no AI";
- `view.js` gives empty usage and totals lines, which the page already hides while keeping their space;
- the mode chip reads "Offline hearing".

The events, the saved record and the export keep the made-up names (`fake/…`) and zero costs, each already marked simulated, beside `"kind": "offline"`. Removing them would change the event format and break saved hearings.

In `/hearings` the Mode column becomes Kind, so the phone layout keeps its columns. The cost says "no cost". Old offline hearings no longer show multi or single in the list.

### D10. The real box, state by state

| State | Choices | Button | Line under the heading |
|---|---|---|---|
| checking | on | off | "Checking whether real hearings are open…" |
| open | on | on | "Real AI models argue and judge this case, live. It can take a few minutes." |
| budget / not open / can't check | off, grey | off, grey | the reason, in normal bright text |

- **Nothing jumps:** all the possible texts sit in one grid cell. Only one is visible, so the cell is always as tall as the longest at any width, with no fixed height. The button's two labels already work this way.
- **Grey without dimming the reason:** a class on the box changes the colors of the choices and the button, using new tokens. No opacity on the whole box, which would dim the reason too. The controls are really disabled (`fieldset disabled`).
- **Without a key** the server sends the box already grey, since it knows without asking. **Without JavaScript** the line is the "open" text, the button stays hidden and the notice shows, as today.
- Rules in pure modules: new `static/js/start/real.js` (states, which text, what is disabled, reading the reply) and `reply.js` (the request body, a 403 with a reason, one request for both forms). `main.js` only wires them.
- A page opened and left for an hour can be out of date. That is harmless: the press checks again.
- The offline button uses the quiet button style, so "Start the hearing" stays the only solid one.

### D11. Where each piece goes

| Piece | Place |
|---|---|
| `HearingKind`, `offline_settings`, `min_credit_per_hearing_usd` | `config.py` |
| credit fetch and 60 s memory | `llm/credit.py` (new) |
| refusals, fixed credit text | `llm/openrouter.py`, `llm/types.py` |
| an unknown cost (B23) | `llm/openrouter.py`, `llm/types.py`, `hearing/records.py`, `hearing/engine.py`, `static/js/hearing/handlers.js` |
| may a real hearing start | `real.py` (new) |
| `kind` on a runner | `runner.py` |
| both runners, `kind` in the export | `reopen.py` |
| routes and lifespan | `main.py` |
| words | `labels.py` |
| page data | `page/start.py`, `page/data.py`, `page/past.py` |
| offline box | `templates/partials/offline_form.html` (new) |
| colors | `tokens.css`; rules in `page.css` |
| box rules | `static/js/start/real.js` (new), `reply.js` |

### D12. Left out on purpose
ADR 0012 records the two kinds and what is left out: a limit per visitor, a cap on open streams, a cost ceiling per hearing, a daily cap. Reason: a course site with a handful of users. The $10 limit is the protection, and offline keeps working when it is spent. `docs/case-pack.md` was read for all four: it requires none.

## Risks / Trade-offs

- **[One visitor can spend the whole $10]** → Accepted by the owner. The loss is at most about $10, and offline keeps working. The next step, if it happens, would be a limit per visitor.
- **[A hearing costs more than $1]** → The check is a fixed guess. The key's own limit stops it, and the hearing ends with what was written. Step 13 sets the minimum from real costs.
- **[`limit_remaining` may lag behind spending]** → Not documented. The key's limit still holds. Checked at step 13.
- **[The key's limit is not the account's balance]** → `GET /api/v1/key` shows only the key's limit. If the account holds less than $10, the box can say "open" while calls are refused. The owner buys at least $10 of credit; the setup notes say so.
- **[Adding money takes two steps]** → When the $10 is used up, the owner must do BOTH by hand: buy credit in the OpenRouter account AND raise the total limit on the key. Only one of them is not enough: with a spent limit the box stays grey, and with an empty account the box says open while calls are refused. ADR 0012 and the setup notes say so.
- **[402 or 403 differs from the docs]** → Both are covered, with mocks only. Real check at step 13.
- **[A real hearing nobody watches can be cut off when Render sleeps]** → Known (ADR 0010). It is saved as stopped, and its cost is not recorded.
- **[Between the halves, the home page's start button doesn't work]** → Half A changes the request body, Half B the page. Both merge together in one PR.

## Migration Plan

1. Merge with no key on Render. The site shows the grey box ("aren't open right now") and offline works. No database step.
2. At step 13: create the key with a $10 total limit, no reset, auto top-up off; set the three model lists, `REQUIRE_DISTINCT_FAMILIES=true` and the key on Render.
3. To go back to offline only: remove the key. To undo the change: revert the PR. Rows saved meanwhile still open, except one that holds an unknown cost (D7b).

Locally, the same settings go in `.env`.

### Real checks at step 13 (they cost money or need a key)
- `GET /api/v1/key` answers as documented, and how soon `limit_remaining` drops after a hearing.
- A key with a very small limit: is the refusal 402 or 403, with which `limit_source`, and does the hearing end with the budget banner?
- Whether four calls at once ever get `openrouter_in_flight_budget`.
- The real cost of one hearing, then `MIN_CREDIT_PER_HEARING_USD`.
