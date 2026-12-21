# Verification

Evidence that each finished piece of work was planned, built, checked and reviewed. One short file
per step or group of PRs, in the order the work was done.

## Format

Each file has:

- **What it delivered:** two or three lines.
- **Planning:** the issue, its milestone, and the OpenSpec change with its archive folder, if any.
- **Branch, PR and merge:** the branch and the pull request(s). A new file writes
  "Merge: see PR #N" instead of a commit hash, because the PR records the merge commit and date.
- **Checks:** the test count from the PR description, and the CI result. A new file writes "CI at
  merge: see PR #N".
- **Review:** what each independent review found and how it was fixed, with the B-numbers from
  [`docs/bug-report.md`](../bug-report.md). "Not recorded" where a review left no record.
- **Open items carried forward:** bugs found here that have a later "Fix at".

Every line is based on git history, the pull requests, the issues, `docs/bug-report.md` and
[`openspec/changes/archive/`](../../openspec/changes/archive/).

## When a file is written

Each piece of work writes its verification file in its own pull request, and the file links that
pull request (see the definition of done for each PR in [`CLAUDE.md`](../../CLAUDE.md)). `main`
accepts changes only through pull requests, so nothing can be filled in after a merge; the merge
commit and date stay on the pull request.

The files for work merged up to PR #49 were backfilled afterward, in PR #50, so they list their
merge commits and dates. Where a PR recorded no test count, the count comes from running pytest at
its merge commit.

## Index

| Step | File | PRs | Status |
|---|---|---|---|
| 1. Skeleton | [step-1-skeleton.md](step-1-skeleton.md) | [#2](https://github.com/SZ-io/Verdikt/pull/2) | Merged 2026-10-19 |
| 2. Deploy | [step-2-deploy.md](step-2-deploy.md) | [#3](https://github.com/SZ-io/Verdikt/pull/3) | Merged 2026-10-19 |
| 3. The case | [step-3-case.md](step-3-case.md) | [#5](https://github.com/SZ-io/Verdikt/pull/5) | Merged 2026-10-19 |
| 4. Model connection | [step-4-model-connection.md](step-4-model-connection.md) | [#7](https://github.com/SZ-io/Verdikt/pull/7) | Merged 2026-10-19 |
| 5. Lineup | [step-5-lineup.md](step-5-lineup.md) | [#9](https://github.com/SZ-io/Verdikt/pull/9) | Merged 2026-10-20 |
| 6. Prompts | [step-6-prompts.md](step-6-prompts.md) | [#12](https://github.com/SZ-io/Verdikt/pull/12) | Merged 2026-10-20 |
| 7. Output formats and validation | [step-7-output-formats.md](step-7-output-formats.md) | [#41](https://github.com/SZ-io/Verdikt/pull/41) | Merged 2026-12-01 |
| Code health check | [health-check.md](health-check.md) | [#14](https://github.com/SZ-io/Verdikt/pull/14) | Merged 2026-10-21 |
| Independent audit | [independent-audit.md](independent-audit.md) | [#16](https://github.com/SZ-io/Verdikt/pull/16) | Merged 2026-10-21 |
| Public roadmap | [roadmap.md](roadmap.md) | [#18](https://github.com/SZ-io/Verdikt/pull/18) | Merged 2026-10-21 |
| OpenSpec setup | [openspec-setup.md](openspec-setup.md) | [#32](https://github.com/SZ-io/Verdikt/pull/32) | Merged 2026-12-01 |
| Case pack | [case-pack.md](case-pack.md) | [#33](https://github.com/SZ-io/Verdikt/pull/33), [#36](https://github.com/SZ-io/Verdikt/pull/36), [#37](https://github.com/SZ-io/Verdikt/pull/37) | Merged 2026-12-01 |
| Security and repo hygiene | [security-hygiene.md](security-hygiene.md) | [#40](https://github.com/SZ-io/Verdikt/pull/40) | Merged 2026-12-01 |
| Pre-step-8 audit | [pre-step-8-audit.md](pre-step-8-audit.md) | [#47](https://github.com/SZ-io/Verdikt/pull/47) | Merged 2026-12-02 |
| Docs foundation | [docs-foundation.md](docs-foundation.md) | [#45](https://github.com/SZ-io/Verdikt/pull/45), [#48](https://github.com/SZ-io/Verdikt/pull/48), [#49](https://github.com/SZ-io/Verdikt/pull/49), [#50](https://github.com/SZ-io/Verdikt/pull/50), [#65](https://github.com/SZ-io/Verdikt/pull/65) (architecture doc), [#106](https://github.com/SZ-io/Verdikt/pull/106) (CLAUDE.md under 200 lines) | #45, #48, #49 merged 2026-12-02; #50: see PR; #65: Merge: see PR #65; #106: Merge: see PR #106 |
| 8. Hearing engine | [step-8-hearing-engine.md](step-8-hearing-engine.md) | [#54](https://github.com/SZ-io/Verdikt/pull/54) (prep), [#55](https://github.com/SZ-io/Verdikt/pull/55) (model failures), [#56](https://github.com/SZ-io/Verdikt/pull/56) (single-model mode), [#57](https://github.com/SZ-io/Verdikt/pull/57) (hearing engine), [#59](https://github.com/SZ-io/Verdikt/pull/59) (docs: pip steps and stale lines), [#60](https://github.com/SZ-io/Verdikt/pull/60) (hearing runner) | Complete; merge dates: see each PR |
| Refactor 1: packages by job | [refactor-1-packages.md](refactor-1-packages.md) | [#63](https://github.com/SZ-io/Verdikt/pull/63) | Merge: see PR #63; review passed, no findings |
| Refactor 2: packages by job | [refactor-2-packages.md](refactor-2-packages.md) | [#64](https://github.com/SZ-io/Verdikt/pull/64) | Merge: see PR #64; review passed, B84 and B85 fixed |
| 10. Hearing page | [step-10-hearing-page.md](step-10-hearing-page.md) | [#69](https://github.com/SZ-io/Verdikt/pull/69) (design mockup), [#70](https://github.com/SZ-io/Verdikt/pull/70) (routes and live stream), [#74](https://github.com/SZ-io/Verdikt/pull/74) (demo pace), [#75](https://github.com/SZ-io/Verdikt/pull/75) (page foundations), [#77](https://github.com/SZ-io/Verdikt/pull/77) (hearing page), [#78](https://github.com/SZ-io/Verdikt/pull/78) (start form), [#80](https://github.com/SZ-io/Verdikt/pull/80) (stale static files), [#81](https://github.com/SZ-io/Verdikt/pull/81) (speaker filter) | Done; merges: see each PR |
| 9. Saving hearings | [step-9-saving.md](step-9-saving.md) | [#86](https://github.com/SZ-io/Verdikt/pull/86) (B50 fix, done); [#87](https://github.com/SZ-io/Verdikt/pull/87) (saving, #83); [#88](https://github.com/SZ-io/Verdikt/pull/88) (reopen and export, #84); [#89](https://github.com/SZ-io/Verdikt/pull/89) (past hearings page, #85); [#108](https://github.com/SZ-io/Verdikt/pull/108) (hosted database on the live site, #107) | Done; merges: see each PR |
| 11. Limits | [step-11-limits.md](step-11-limits.md) | [#110](https://github.com/SZ-io/Verdikt/pull/110) (real and offline hearings, #109) | Merge: see PR #110 |
| 13. First real hearing | [step-13-first-real-hearing.md](step-13-first-real-hearing.md) | [#112](https://github.com/SZ-io/Verdikt/pull/112) (inline lists and thinking budgets, #111); [#114](https://github.com/SZ-io/Verdikt/pull/114) (README and live real hearings, #113); [#116](https://github.com/SZ-io/Verdikt/pull/116) (closing the step, #115) | Merges: see each PR |
| UI polish | [ui-polish.md](ui-polish.md) | [#92](https://github.com/SZ-io/Verdikt/pull/92) (group-chat layout, #90); [#94](https://github.com/SZ-io/Verdikt/pull/94) (Characters page, #93); [#96](https://github.com/SZ-io/Verdikt/pull/96) (layout fixes, #95); [#98](https://github.com/SZ-io/Verdikt/pull/98) (look refresh, #97); [#100](https://github.com/SZ-io/Verdikt/pull/100) (snow and button motion, #99); [#102](https://github.com/SZ-io/Verdikt/pull/102) (advocate arguments in labeled parts, #101); [#104](https://github.com/SZ-io/Verdikt/pull/104) (demo sentences and the site icon, #103) | Merges: see each PR |
