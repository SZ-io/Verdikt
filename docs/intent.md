# Project intent

Why Verdikt exists, who it is for, what it must do, and how we will know it is done.
The rules behind every line are in [`CLAUDE.md`](../CLAUDE.md) and the official case pack,
[`docs/case-pack.md`](case-pack.md). If this file and the case pack ever disagree, the case pack wins.

## The problem

Ask one AI model whether Jon Snow was justified in killing Daenerys Targaryen and you get one
answer. It sounds settled, and it hides how much the answer depends on who is asked and what
they care about most.

Verdikt puts the same question, case TRB-JS-001 from the course pack, through a structured
hearing instead. Four advocates, played in character by Jon Snow, Tyrion Lannister, Daenerys
Targaryen and Grey Worm, each argue the side the pack gives them. Three judges, each following a
profile built on a different thinker (Kant, Mill, Arendt), each write their own ruling. In
multi-model mode every speaker is a different language model.

The same arguments can lead the judges to different rulings, because they weigh different
things. That disagreement is the point, not a bug, so the rulings stay apart and are never
merged into one answer.

## Who it's for

| Reader | What they need |
|---|---|
| The course lecturer and graders | A working site, and a repository that shows real engineering: history, issues, pull requests, CI, tests and docs that match the code |
| Visitors to the live site | A hearing they can run and follow with no setup and no API key |
| The owner | A project built in small, reviewed steps, with every decision and bug written down |

## Goals

A finished Verdikt:

- Runs a full hearing of the one case from the pack: four arguments, then three rulings.
- Lets a visitor start a hearing on the live site with no setup and no key, and watch the
  arguments appear live.
- Shows the three rulings side by side, each in the pack's format, with a plain count that is
  labeled as not the court's verdict.
- Shows the tokens, cost and time of every call and in total.
- Runs in multi-model mode (a different model per speaker) or single-model mode (one model for
  all seven), chosen by the visitor on the home page.
- Saves every finished hearing, so it can be reopened without running it again.
- Keeps spending bounded: the key has a $10 total limit, and a real hearing starts only while
  enough of it is left. Offline hearings, with ready-made text, are free and always work.

## Principles

- **The AI writes only arguments and rulings.** Code does everything else: choosing the models,
  building the prompts, checking each answer against the format, counting the verdicts, saving
  and showing the hearing.
- **Rulings are never merged.** No model and no code produces a winner or a majority verdict.
  Only a plain count is shown, computed in code and labeled "Count of rulings (not the court's
  verdict)".
- **A failure shows as a failure.** A model that fails after retries is replaced (by a spare, or
  by the next model in single-model mode) and the swap is recorded; an answer that cannot be read
  back gets one repair request. Output is never made up.
- **Cost and tokens are visible.** Every call records its tokens, cost and time, and every call
  has a token ceiling.
- **The case pack is the source of truth.** The facts, profiles, evidence rules and answer
  formats are copied from it word for word, and tests check this.

## Course requirements and where each one is met

| Requirement | Source | Met by | Status |
|---|---|---|---|
| The agreed facts are canonical, copied word for word | Case pack, Asset 01 | `case.py` and its fidelity tests (step 3, PR #5; case pack PRs #33, #36, #37) | Built |
| Advocates argue separately from the same charge sheet; judges rule separately and never see another ruling | Case pack, "Sequence" | Prompts (`prompts/`, step 6, PR #12; case pack flow, PR #36); running the flow: hearing engine (`hearing/`, step 8, PR #57) | Built |
| The advocate and judge output formats | Case pack, "Required advocate output" and "Required judge output" | `outputs.py` (case pack PR #36) and `answers/` (step 7, PR #41); the repair turn runs in the hearing engine (step 8, PR #57) | Built |
| Separate rulings, never merged; only a count | Case pack, "Purpose"; CLAUDE.md | `count_verdicts` in `answers/` (step 7, PR #41); shown on the hearing page under "Count of rulings (not the court's verdict)" (step 10, PR #77) | Built |
| The evidence rules (agreed facts and the HBO series only; guesses labeled; judged by what Jon could know) | Case pack, "What counts as evidence" and "Rules for using evidence" | Stated in every advocate and judge prompt (`prompts/`; case pack PRs #33, #36) | Built |
| Judges follow a profile and do not pretend to be the thinker | Case pack, "About the judges" | Judge prompts (`prompts/`; case pack PR #33) | Built |
| Multi-model mode: a different model per speaker, drawn with a recorded seed | CLAUDE.md, Models | `lineup/` (step 5, PR #9); used by the hearing engine (step 8, PR #57) | Built |
| Single-model mode: all seven on one model | Lecturer requirement; CLAUDE.md and [#34](https://github.com/SZ-io/Verdikt/issues/34) | `lineup/` (step 8, PR #56); run by the hearing engine (PR #57) | Built |
| Tokens, cost and latency tracked per call and in total | CLAUDE.md, Cost and abuse protection | Per call: `llm/` (step 4, PR #7); in the UI: each speaker's tokens, cost and latency and the hearing's totals on the hearing page (step 10, PR #77) | Built |
| A spending stop: a $10 limit on the key, and a fresh check before every real hearing | CLAUDE.md, Cost and abuse protection | `real.py` and `llm/credit.py` (step 11, [#109](https://github.com/SZ-io/Verdikt/issues/109)); the key and its limit: step 13 ([#31](https://github.com/SZ-io/Verdikt/issues/31)). A cost ceiling per hearing, a limit per visitor, a cap on open streams and a daily cap are left out on purpose ([ADR 0012](adr/0012-real-and-offline-hearings.md)) | Built; the key is on the live site since 2026-12-21. A key that runs out is tested only with made-up replies |
| Every finished hearing saved and reopened without re-running | CLAUDE.md, Memory rules | Step 9 ([#27](https://github.com/SZ-io/Verdikt/issues/27)): saving every ended hearing, `storage/` ([#83](https://github.com/SZ-io/Verdikt/issues/83)); reopening and export ([#84](https://github.com/SZ-io/Verdikt/issues/84)): `reopen.py`; past hearings page ([#85](https://github.com/SZ-io/Verdikt/issues/85)): `GET /hearings`, `page/past.py` | Saving and reopening built (when `DATABASE_URL` is set; it is set on the live site since 2026-12-16); export built; past hearings page built |
| A live site that works on the first try, with no setup and no key | CLAUDE.md, Definition of done | Live and auto-deployed since step 2 (PR #3); the hearing page (step 10, PR #77); starting a hearing from the site: the start form ([#76](https://github.com/SZ-io/Verdikt/issues/76), PR #78) | Site live; hearing page and start form built |

## Assumptions

- All models are reached through OpenRouter, from one package (`llm/`). Model ids live only in
  settings.
- The site is hosted on Render's free plan, so the first load after a quiet spell is slow.
- No model credits were spent before step 13. Since 21 December 2026 the live site has a key and runs
  real hearings next to the offline ones.
- Models will mostly follow the answer format, and the one repair request is expected to fix
  most broken answers. When an answer still fails after the repair, the speaker moves to a spare
  model, at most two models per speaker. If both fail, an advocate stops the hearing and a judge
  counts as "not given" ([ADR 0009](adr/0009-how-a-hearing-handles-failure.md)).
- Models have no memory: every call carries everything that speaker may see, and every hearing
  is independent.

## Out of scope

- Any case other than TRB-JS-001.
- Personalities or profiles that visitors can configure: the advocates and judges are the
  pack's.
- A majority or merged verdict.
- PDF export.
- A debate round where advocates answer each other: an optional extra, not planned.
- "Bring your own key" for visitors: possible later, not planned.

## Success criteria

The project is done when it meets the definition of done in
[`CLAUDE.md`](../CLAUDE.md#definition-of-done): the live site works on the first try with no
setup, the repository shows real engineering, and the README lets a newcomer understand and run
the project in minutes. Each pull request has its own definition of done in the same section.
Progress against it is tracked in [`docs/roadmap.md`](roadmap.md).
