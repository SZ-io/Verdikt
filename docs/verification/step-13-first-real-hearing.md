# Step 13: First real hearing

**What it delivered so far:** the OpenRouter key with its $10 limit, the first four hearings with
real models (on the owner's computer), and the fixes for what they showed: a numbered list written
on one line is read as separate items, and both turns have a thinking budget of 2000 tokens. Two
more real hearings then ran with these fixes, and both finished with all seven answers. Since 21
December 2026 real hearings are open on the live site, and the first two there finished too. The last
pull request fixed two small bugs and closed the step; the owner skipped the checks listed under
"The checks that were skipped".

## Planning
Issue [#111](https://github.com/SZ-io/Verdikt/issues/111), a sub-issue of
[#31](https://github.com/SZ-io/Verdikt/issues/31), milestone "Step 13: First real hearing".
OpenSpec change `real-model-answers` (`answers` and `prompts` deltas), archived as
[`2026-12-20-real-model-answers`](../../openspec/changes/archive/2026-12-20-real-model-answers/). The plan came from the four
real hearings below.

Issue [#113](https://github.com/SZ-io/Verdikt/issues/113), also a sub-issue of #31: the README, and
the records of 21 December. Docs only, so no OpenSpec change.

Issue [#115](https://github.com/SZ-io/Verdikt/issues/115), also a sub-issue of #31: B152, B162 and
the end of the step. Bug fixes that change no agreed behavior, and docs, so no OpenSpec change.

## The key and the first real hearings (owner's report, 17 Dec 2026)
Everything in this section is the owner's report. The hearings' outcomes, models, token counts and
costs were also compared, read only, with the owner's local database of that day.

### The key
- OpenRouter, $10 of credit, no saved card.
- The key's limit is $10, with no reset. It expires in 180 days.
- The key is only in the owner's local `.env`. It is not on the live site.
- `GET /api/v1/key` answered `limit` 10, `limit_remaining` 10, `limit_reset` null, `usage` 0 and
  `is_free_tier` false.

### The hearings
All four ran locally, with prompts `v6`. All the tests of that day cost about $0.06 together.

- **7006c974, single-model, GPT-6 Luna: finished.** Every answer was good on the first try. $0.0062,
  31 s. Count of rulings (not the court's verdict): 2 justified, 1 not justified, 0 not given.
- **bf4f04be, multi-model: failed.** MiniMax M3.1 Flash refused the call (HTTP 400, reasoning is
  mandatory). Its spare, Gemini 3.1 Flash-Lite, wrote a Closing of 124 words, then one of 121 words
  in the repair; the limit is 120. $0.004.
- **2e2ed8ea, multi-model: finished, with one ruling of three.** Count of rulings (not the court's
  verdict): 0 justified, 1 not justified, 2 not given. $0.023.
  - Judge A: a ruling (NOT JUSTIFIED) from Grok 4.3, its first-choice model, on the first try.
  - Judge B: no ruling. Its first choice, DeepSeek V4.1 Flash, was cut off at 2431 output tokens.
    Its spare, MiniMax M3, was also cut off at 2431, and the limit of 2 models was reached.
  - Judge C: no ruling. Its first choice, MiMo V2.6 Pro, was cut off at 2431 output tokens, and no
    usable spare was left in the judge pool.
  - Advocates: all four arguments were given. Jon Snow's first choice, Gemini 3.1 Flash-Lite, put
    the list on one line, and its repair did the same; the spare, GPT-6 Luna, wrote the argument.
    Daenerys Targaryen's Claude Haiku 5.5 needed one repair.
- **e1a074d0, multi-model: failed.** Grey Worm's first choice, Nemotron 3 Super, was cut off at 1216
  output tokens. The spare, Nova Pro, put the list on one line, and its repair returned the same
  text. $0.006.

### What they showed
- **A list on one line** counted as one point, and the repair didn't help. Fixed in this PR: the
  reader splits it, and the prompts ask for one line per item (`PROMPT_VERSION` `v7`).
- **Thinking** used up the ceiling (1216 for an argument, 2431 for a ruling), or a budget of 0 was
  refused. Changed in this PR: 2000 tokens for both turns, so the ceilings are 3216 and 3431. The
  hearings of 20 Dec below show the result (B47).
- **A Closing over 120 words** is the case pack's own limit, so nothing changes there.

## Two real hearings with the fixes (owner's runs, 20 Dec 2026)
Both ran locally, multi-model, with prompts `v7` and the models from the owner's `.env`. The numbers
were read from the owner's local database, read only.

- **980b03f6: finished, all seven answers given.** Count of rulings (not the court's verdict): 1
  justified, 2 not justified, 0 not given. $0.028.
  - Judge C's MiniMax M3 finished at 3116 output tokens. On 17 Dec it was cut off at 2431.
  - Daenerys Targaryen's Gemini 3.1 Flash-Lite needed one repair: its Closing had 123 words, and 114
    in the repair.
- **337ec04f: finished, all seven answers given.** Count of rulings (not the court's verdict): 1
  justified, 2 not justified, 0 not given. $0.017.
  - Grey Worm's Nemotron 3 Super finished at 2764 output tokens. On 17 Dec it was cut off at 1216.
  - Judge C's MiMo V2.6 Pro was cut off at 3431 output tokens, after 44 s. The spare, DeepSeek V4.1
    Flash, gave the ruling.

**The owner's decision after these runs:** MiMo V2.6 Pro is removed from the judge list, because it
ignores the thinking budget. The lists are settings, so no code changed.

## One more local hearing (owner's run, 21 Dec 2026)
Local, multi-model, prompts `v7`. The numbers were read from the owner's local database, read only.

- **76d30617: finished, all seven answers given.** Count of rulings (not the court's verdict): 1
  justified, 2 not justified, 0 not given. $0.029, 38 s.
  - Grey Worm's Kimi K2.5 was cut off at 3216 output tokens. The spare, Llama 3.3 70B, gave the
    argument.
  - Judge C's MiniMax M3 was cut off at 3431 output tokens. The spare, Claude Haiku 5.5, gave the
    ruling. On 20 Dec the same model had finished, at 3116.

**The owner's decision after this run:** Kimi K2.5 and MiniMax M3 are removed from the lists.

## Real hearings on the live site (21 Dec 2026)

### The settings on Render (owner's report)
At about 14:56 UTC+2 the owner set, by hand, `OPENROUTER_API_KEY`, the three model lists
(`JUDGE_MODELS`, `REPRESENTATIVE_MODELS`, `SINGLE_MODELS`) and `REQUIRE_DISTINCT_FAMILIES=true`.
`MIN_CREDIT_PER_HEARING_USD` stays at its default.

### The first two live hearings
Both ran with prompts `v7`. The numbers were checked against the two JSON files the owner downloaded
from the hearings' pages. The files are not in the repo.

- **5be3fc08, multi-model, 14:58 UTC+2: finished, all seven answers given.** Count of rulings (not
  the court's verdict): 1 justified, 2 not justified, 0 not given. $0.018, 43 s.
  - The seven starting models came from seven different families.
  - Tyrion Lannister's Mistral Small needed one repair: its Closing had 121 words; the limit is 120.
  - Judge B's DeepSeek V4.1 Flash was cut off at 3431 output tokens. The spare, GPT-6 Luna, gave the
    ruling.
- **c93b5969, single-model, GPT-6 Luna, 15:00 UTC+2: finished, all seven answers given.** Count of
  rulings (not the court's verdict): 1 justified, 2 not justified, 0 not given. $0.0063, 45 s. No
  repairs and no switches.

### What the screen showed (owner's report)
- The cards, the costs and the verdicts appeared.
- On desktop, Judge B's model line, "old → new" after the switch, wrapped in the middle of a name
  (added to B152).

**The owner's decision:** no separate pull request for showing costs. The cost already shows on each
card and in total, and the case pack asks for none.

## The checks that were skipped
The owner's decision, 21 Dec 2026: one OpenRouter key is used, and the checks still open in
[#31](https://github.com/SZ-io/Verdikt/issues/31) are not run, nor is the keep-alive check on the live site. **None of the skipped ones was seen for real.**
The tests named here use made-up replies.

| Check | Decision | Why, and what covers it |
|---|---|---|
| `GET /api/v1/key` answers as documented; how soon `limit_remaining` drops after a hearing | First half seen on 17 Dec (owner's report, "The key" above). The delay: skipped | Each start needs $1 left for every hearing running, and a finished one has cost less than $0.03, so a late number matters little. OpenRouter enforces the $10 itself. `test_llm_credit.py` covers the reading |
| A key with a very small limit: 402 or 403, which `limit_source`, and the budget banner | Skipped | Both codes are handled, and the $1 makes running out during a hearing unlikely. `test_a_spent_key_is_a_credit_failure_at_once_with_no_amount`, `test_a_spent_key_ends_the_hearing_and_keeps_what_was_written`, and the banner in `view.test.js` |
| Does a 403 for the key's limit always carry `limit_source`? | Skipped; **not known** | Without it, that hearing would try spare models and could fail with an unclear reason, and the provider's text, perhaps with an amount, could reach its export. The key itself is removed from that text. `test_any_other_403_stays_a_provider_failure` shows that such a 403 is not read as a spent key |
| Do four calls at once ever get `openrouter_in_flight_budget`? | Skipped | The call waits and tries again, then the speaker moves to a spare. `test_too_much_in_flight_waits_and_tries_again`, `test_too_much_in_flight_every_time_is_transient` |
| The real cost of one hearing, and `MIN_CREDIT_PER_HEARING_USD` from it | **Done** | The finished hearings above cost $0.0062 to $0.029. The setting stays at $1, a safe margin; the price is that about the last $1 on the key can't be used |
| A quiet stream on the live site gets its keep-alive note every 15 seconds | Skipped | If a quiet connection is closed, the browser reconnects and carries on. The first two live hearings finished (43 s and 45 s); whether a note was sent in them is not recorded. `test_a_held_hearing_gets_a_keep_alive`, `test_the_keep_alive_interval_is_15_s`, `test_resume_without_repeats_or_gaps` |

## Branches, PRs and merges
| PR | Branch | Merge commit | Date |
|---|---|---|---|
| [#112](https://github.com/SZ-io/Verdikt/pull/112) (inline lists and thinking budgets, #111) | `real-model-answers-111` | Merge: see PR #112 | See PR #112 |
| [#114](https://github.com/SZ-io/Verdikt/pull/114) (README and live real hearings, #113) | `readme-live-hearings-113` | Merge: see PR #114 | See PR #114 |
| [#116](https://github.com/SZ-io/Verdikt/pull/116) (B152, B162 and the end of the step, #115) | `close-step-13-115` | Merge: see PR #116 | See PR #116 |

## Checks

### PR #112
- At the opening of the PR: 1686 pytest tests pass offline, with `ruff check` and
  `ruff format --check`, and 190 Node tests. CI at merge: see PR #112.
- No real API call was made in the build or the tests.
- The text of Nova Pro's answer in e1a074d0 is a test fixture
  (`tests/data/real-answers/nova-pro-inline-list.txt`). Only the answer's text was copied, and a
  search found no key-like string in it. Both of its attempts are the same, byte for byte.
- The sample hearings in `tests/data/events/` were made again, because the fake client picks its
  sentences from the prompt text. The order and the types of the events are unchanged.

### PR #114
- 1686 pytest and 190 Node tests pass, the same as main, with `ruff check`. CI at merge: see PR #114.
- The README's commands were run in a fresh clone on macOS, with no `.env`: the pip and uv
  installs, the server from each, the tests and lint from each, and every offline demo. The Docker
  image was built and run under another name, so that an older local `verdikt` image was kept. Each
  server answered `/healthz` with `ok` and said real hearings are not open, as expected with no key.
  The Windows commands were not run.
- The README's two pictures were taken with headless Chrome, 1280 px wide: the live site's home page
  (opened only, no hearing started) and a finished offline hearing from the fresh clone.
- No real API call was made for this PR.

### PR #116
- 1690 pytest and 192 Node tests pass, with `ruff check` and `ruff format --check`. CI at merge: see
  PR #116.
- **B152**, headless Chrome, a real-kind hearing with the fake client and long model names, no
  network. Before: at 1280 px "deepseek/deepseek-v4.1-" and "flash" were on two lines, and at 375 px
  three of the four bubbles grew 20.8 px when the names arrived. After: at 1280 px no name breaks,
  and at 375 px no bubble grows. No sideways scrolling at 1280, 1000, 375 or 320 px.
  - Still so: a name longer than a whole line breaks inside itself and can take a third line (a
    33-character name at 320 px, a 43-character one in the judges' columns at 1000 px).
  - Before: [desktop](screenshots/b152-before-desktop.png), [phone](screenshots/b152-before-phone.png).
    After: [desktop](screenshots/b152-after-desktop.png), [phone](screenshots/b152-after-phone.png).
- **B162:** with an id that holds "4242", the old test fails; the new one has a fixed id. It still
  fails when "4242" is put into the page.
- The new style and template checks fail with the old files.
- No real API call was made for this PR.

## Review

### PR #116
- **Independent review** (fresh session, 21 Dec 2026): READY TO MERGE. B152 and B162 confirmed as
  fixed. Two new low findings, both about comments and docs, deferred by the owner: B165 and B166.

### PR #114
- **Independent review:** skipped by owner (docs-only; the owner checked the full diff).

### PR #112
- **Independent review** (fresh session, 20 Dec 2026): READY TO MERGE, no findings.
- **Not filed** (seen by the review, not logged as bugs):
  - The split can cut a first item whose text holds "2." or "2)". Accepted and deferred by the owner;
    the cases are in the change's `design.md`, under Risks.
  - Some docs were overtaken by the hearings of 20 Dec. Fixed in the final round of this PR.
  - B47 was still open. Closed in the final round, with the hearings of 20 Dec.
  - Other one-line styles, such as "(1) … (2) …", are not split. The spec doesn't ask for it.

## Open items carried forward
- The split risk above, deferred by the owner.
- B13 (no warning at startup when the "one model per company" rule is off) and B161 (rulings stay in
  raw text when a hearing fails while the judges write): deferred by the owner.
- B165 (comments and lists that PR #116 left behind) and B166 (the B152 notes leave out one case of a
  third line on a phone): deferred by the owner.
- The key expires 180 days after it was made (see "The key"). After that, real hearings need a new one.
