# Roadmap

Verdikt runs a simulated courtroom hearing in which AI models argue a case and AI judges write
their rulings; it is built one small step at a time.

```mermaid
flowchart LR
  A["Foundation<br/>steps 1–3"] --> B["Building blocks<br/>steps 4–6"] --> C["The hearing<br/>steps 7–10"] --> D["Going live<br/>steps 11–13"]
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef current fill:#0969da,stroke:#0550ae,color:#ffffff,stroke-width:3px
  class A,B,C done
  class D current
```

Green = done, blue = in progress. Step 12 was skipped.

Steps 9 and 10 swapped places: the hearing page (step 10) comes before saving hearings (step 9).

## Steps

| # | Step | What it delivers | Status | PR |
|---|---|---|---|---|
| 1 | Skeleton | A minimal web app with automatic checks and a container, so it runs the same everywhere. | ✅ Done | [#2](https://github.com/SZ-io/Verdikt/pull/2) |
| 2 | Deploy | A live website that updates by itself whenever new work is merged. | ✅ Done | [#3](https://github.com/SZ-io/Verdikt/pull/3) |
| 3 | The case | The case file in code, and a home page that shows the charge and the agreed facts. | ✅ Done | [#5](https://github.com/SZ-io/Verdikt/pull/5) |
| 4 | Model connection | One place that talks to the AI models, plus a free offline stand-in for testing. | ✅ Done | [#7](https://github.com/SZ-io/Verdikt/pull/7) |
| 5 | Lineup | A fair, repeatable draw that gives each of the seven speakers a different model, with spares. | ✅ Done | [#9](https://github.com/SZ-io/Verdikt/pull/9) |
| 6 | Prompts | The exact instructions each character and judge receives, kept under version control. | ✅ Done | [#12](https://github.com/SZ-io/Verdikt/pull/12) |
| — | Code health check | A review of everything built so far, and fixes for what it found. | ✅ Done | [#14](https://github.com/SZ-io/Verdikt/pull/14) |
| — | Independent audit | An outside review of the code, and fixes for what it found. | ✅ Done | [#16](https://github.com/SZ-io/Verdikt/pull/16) |
| — | Planning with OpenSpec | A short written plan for each piece of work, kept next to the code. | ✅ Done | [#32](https://github.com/SZ-io/Verdikt/pull/32) |
| — | Case pack | The official case pack adopted word for word: case data, prompts and answer formats, with tests that check every text sits in its place. | ✅ Done | [#33](https://github.com/SZ-io/Verdikt/pull/33), [#36](https://github.com/SZ-io/Verdikt/pull/36), [#37](https://github.com/SZ-io/Verdikt/pull/37) |
| — | Security and repo hygiene | A license, a security policy, templates for issues and pull requests, and an automatic check that no secret is ever saved in the project. | ✅ Done | [#40](https://github.com/SZ-io/Verdikt/pull/40) |
| 7 | Output formats and validation | Every argument and ruling is read back and checked against the case pack's format; step 7 builds the repair request for a broken answer, and step 8 runs it; the verdicts are counted, never merged. | ✅ Done | [#41](https://github.com/SZ-io/Verdikt/pull/41) |
| — | README rewrite | A README for graders and visitors: what the project is, how a hearing works, what is built and what is planned, how to run and test it, and a map of every document. | ✅ Done | [#45](https://github.com/SZ-io/Verdikt/pull/45) |
| — | Pre-step-8 audit fixes | A check of everything before the hearing engine: two modes written into the project rules, tests cut off from the network, a sentence-counting fix, five missing tests and one word for the judges' decision (a "ruling") everywhere. | ✅ Done | [#47](https://github.com/SZ-io/Verdikt/pull/47) |
| — | Project intent | One page on why the project exists, who it is for, its goals and principles, where each course requirement is met, what is out of scope and how we will know it is done. | ✅ Done | [#48](https://github.com/SZ-io/Verdikt/pull/48) |
| — | Decision records | One short record per key decision (why it was made, what else was considered, what it costs), replacing the early decision notes. | ✅ Done | [#49](https://github.com/SZ-io/Verdikt/pull/49) |
| — | Verification evidence | One short file per finished piece of work: how it was planned, which checks passed and what each review found. | ✅ Done | [#50](https://github.com/SZ-io/Verdikt/pull/50) |
| 8 | Hearing engine | A full hearing run in order: each advocate argues on their own, then each judge reads all four arguments and rules. Built in five pull requests: wording fixes, model failures, single-model mode, the engine itself, and running hearings safely in the app. | ✅ Done | [#54](https://github.com/SZ-io/Verdikt/pull/54) (prep); [#55](https://github.com/SZ-io/Verdikt/pull/55) (model failures, #52, done); [#56](https://github.com/SZ-io/Verdikt/pull/56) (single-model mode, #34, done); [#57](https://github.com/SZ-io/Verdikt/pull/57) (hearing engine, #26, done); [#59](https://github.com/SZ-io/Verdikt/pull/59) (docs: pip install steps and stale lines, #58, done); [#60](https://github.com/SZ-io/Verdikt/pull/60) (hearing runner, #53, done) |
| — | Refactor: packages by job | The three biggest files (the model connection, the lineup and the hearing engine) become folders with one file per job, then the prompts, answer checks and demos. Nothing the app does changes. Two pull requests. | ✅ Done | [#63](https://github.com/SZ-io/Verdikt/pull/63) (Refactor 1: llm, lineup, hearing, #61, done); [#64](https://github.com/SZ-io/Verdikt/pull/64) (Refactor 2: prompts, answers, demos, #62, done) |
| — | Architecture and testing doc | One page for engineers: how the parts of the code depend on each other (with two rules that keep it that way, checked by seven new tests), one hearing step by step, how failures are handled, what a hearing records and how the project is tested. | ✅ Done | [#65](https://github.com/SZ-io/Verdikt/pull/65) (#39) |
| 10 | Hearing page | A web page where you watch the speeches appear live and read the rulings. Comes before step 9, so the site gets a real hearing page sooner; it shows only offline hearings until step 13. Eight pull requests: the design mockup, the routes and live stream, a pause between pieces of simulated text so a demo hearing visibly streams (demo pace), the page foundations, the page itself, the start form, a fix so a returning visitor gets the new stylesheet and scripts after a deploy (stale static files, B125), and a speaker filter. | ✅ Done | [#69](https://github.com/SZ-io/Verdikt/pull/69) (design mockup, #66, done); [#70](https://github.com/SZ-io/Verdikt/pull/70) (routes and live stream, #67, done); [#74](https://github.com/SZ-io/Verdikt/pull/74) (demo pace, #71, done); [#75](https://github.com/SZ-io/Verdikt/pull/75) (page foundations, #72, done); [#77](https://github.com/SZ-io/Verdikt/pull/77) (hearing page, #68, done); [#78](https://github.com/SZ-io/Verdikt/pull/78) (start form, #76, done); [#80](https://github.com/SZ-io/Verdikt/pull/80) (stale static files, #79, done); [#81](https://github.com/SZ-io/Verdikt/pull/81) (speaker filter, #73, done) |
| 9 | Saving hearings | Every finished hearing is stored, so it can be reopened without running it again. Four pull requests: a fix so a checked answer can never hold contradictory states once saved (B50), saving every ended hearing, reopening a saved hearing and exporting it as JSON, and a past hearings page. | ✅ Done | [#86](https://github.com/SZ-io/Verdikt/pull/86) (B50 fix, #82, done); [#87](https://github.com/SZ-io/Verdikt/pull/87) (saving every ended hearing, #83, done); [#88](https://github.com/SZ-io/Verdikt/pull/88) (reopening and export, #84, done); [#89](https://github.com/SZ-io/Verdikt/pull/89) (past hearings page, #85, done) |
| — | UI polish | The site made easier and nicer to use, one small piece per pull request ([#91](https://github.com/SZ-io/Verdikt/issues/91)). First: the hearing page reads like a group chat (each side's bubbles on its own side, "typing" before the first words) and links back to the case. Second: a Characters page with the seven speakers' pictures and descriptions, reached from a card at the top of the home page. Third: small layout fixes (the cards no longer move when the mode and seed labels arrive, the judges' text lines up, every bubble head is the same height, and the past hearings rows on a phone lose their dots). Fourth: a look refresh: three dark page moods in one slate blue with a soft glow, cards that sit above the page, the mode choice as two tiles, every role line in two fixed lines, and no jump of the cards at medium widths. Fifth: falling snow (a light snowfall on most pages, a blizzard on a hearing's page) with a button to turn it off, calm button motion, and strips and halos that keep the text readable over the snow. Sixth: each advocate's finished argument in labeled parts (Position, Argument, Strongest objection, Doubt, Closing), switched in the moment that advocate finishes, in a closed box with a soft fade and "Show all"; no card moves, and the text boxes hold whole lines. Seventh: in demo mode each side argues its own case and no advocate sentence shows twice in a hearing, and the site has an icon, brass scales. | ✅ Done | [#92](https://github.com/SZ-io/Verdikt/pull/92) (group-chat layout, #90: ✅ done); [#94](https://github.com/SZ-io/Verdikt/pull/94) (Characters page, #93: ✅ done); [#96](https://github.com/SZ-io/Verdikt/pull/96) (layout fixes, #95: ✅ done); [#98](https://github.com/SZ-io/Verdikt/pull/98) (look refresh, #97: ✅ done); [#100](https://github.com/SZ-io/Verdikt/pull/100) (snow and button motion, #99: ✅ done); [#102](https://github.com/SZ-io/Verdikt/pull/102) (advocate arguments in labeled parts, #101: ✅ done); [#104](https://github.com/SZ-io/Verdikt/pull/104) (each side's own demo sentences and the site icon, #103: ✅ done) |
| 11 | Limits | Two kinds of hearing side by side: real ones, which start only after a check that there is money left, and free offline ones, which always work. The most that can be spent is the key's own $10 limit. A cost ceiling per hearing, a limit per visitor, a cap on open streams and a daily cap were left out on purpose ([why](adr/0012-real-and-offline-hearings.md)). | ✅ Done | [#110](https://github.com/SZ-io/Verdikt/pull/110) (#109) |
| 12 | Batch mode (optional) | Many hearings in a row, with a report on how the outcomes vary by model and role. | Skipped | |
| 13 | First real hearing | The first hearing with real AI models, the OpenRouter key with its $10 limit, the checks that need a real key, and a complete README. Also checks on the live site that a quiet live stream gets its keep-alive note every 15 seconds (moved here from step 10: a demo hearing is never quiet that long). First pull request: fixes for what the first real hearings showed (numbered lists written on one line, and a thinking budget for both turns). Second: a README that matches the app, and the records of the first real hearings on the live site (21 December 2026). Still open: the other checks that need a real key ([#31](https://github.com/SZ-io/Verdikt/issues/31)). | 🚧 In progress | [#112](https://github.com/SZ-io/Verdikt/pull/112) (inline lists and thinking budgets, #111, done); [#114](https://github.com/SZ-io/Verdikt/pull/114) (README and live real hearings, #113) |

## Try it yourself

Set up once, with pip (a virtual environment and `pip install -e . --group dev`) or with
[uv](https://docs.astral.sh/uv/) (`uv sync`), as the README's
["Run it locally"](../README.md#run-it-locally) shows. Then run any of these; with uv, put
`uv run` in front. They work offline and cost nothing, because they use simulated answers
instead of real models.

- `python -m verdikt.demos.hearing`: a full hearing, with the lineup, the four arguments, the
  three rulings and the count of rulings. Add `--failures` to see a repair request and a switch
  to a spare model.
- `python -m verdikt.demos.fake`: one simulated argument and three simulated rulings,
  each followed by a small receipt (length, cost, time) and checked against its format, then
  the count of rulings.
- `python -m verdikt.demos.lineup`: which model is drawn for each speaker, how the same
  draw can be repeated, and how a spare takes over when a model fails.
- `python -m verdikt.demos.prompts`: the full instructions every character and judge
  receives.

## How this project is built

1. An issue describes one piece of work.
2. The work happens on its own branch.
3. It is saved in small commits, each with a clear message.
4. A pull request proposes the change.
5. Automatic checks (CI) run the code style check, the tests and a Docker build.
6. An independent review checks the change.
7. Only then is it merged.

Bugs found along the way are listed in [bug-report.md](bug-report.md). How each part works is
explained in plain language in [how-it-works.md](how-it-works.md).

---

This roadmap is updated whenever a step is merged.
