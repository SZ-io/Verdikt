# Step 8: Hearing engine

**What it delivers:** a full hearing run in order: the four advocates each write one argument,
then the three judges each read all four and write one ruling. Built in five pull requests, each
adding its section below: the prep PR, model failures, single-model mode, the engine itself, and
the hearing runner.

Plan: issues [#51](https://github.com/SZ-io/Verdikt/issues/51) (prep),
[#52](https://github.com/SZ-io/Verdikt/issues/52) (model failures),
[#34](https://github.com/SZ-io/Verdikt/issues/34) (single-model mode),
[#26](https://github.com/SZ-io/Verdikt/issues/26) (hearing engine, core) and
[#53](https://github.com/SZ-io/Verdikt/issues/53) (hearing runner), all in the milestone
"Step 8: Hearing engine".

## Prep: spec wording and roadmap order

**What it delivered:** two spec lines fixed and the roadmap reordered. The outputs spec names the
checker as built (B65). The prompts spec says the version is the one recorded in `PROMPT_VERSION`
in prompts.py instead of naming "v6", so a version bump no longer needs a spec edit (B66). The
roadmap shows step 10 before step 9, and step 8 in progress.

### Planning
- Issue: [#51](https://github.com/SZ-io/Verdikt/issues/51), milestone "Step 8: Hearing engine".
- OpenSpec change: none (docs and spec wording only; no behavior changes).

### Branch, PR and merge
- Branch `docs/step-8-prep`, PR [#54](https://github.com/SZ-io/Verdikt/pull/54).
- Merge: see PR #54.

### Checks
- Tests: 468 passed (no test changed). ruff check and ruff format --check pass.
- CI at merge: see PR #54.

### Review
- The review of PR #54 confirmed B65 and B66; no new findings.

### Open items carried forward
- B11, B21, B22, B24, B25, B45, B46 and the scripted fake client from B48: later PRs of step 8
  (#52, #53).
