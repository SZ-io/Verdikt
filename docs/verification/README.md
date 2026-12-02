# Verification

Evidence that each finished piece of work was planned, built, checked and reviewed. One short file
per step or group of PRs, in the order the work was done.

## Format

Each file has:

- **What it delivered:** two or three lines.
- **Planning:** the issue, its milestone, and the OpenSpec change with its archive folder, if any.
- **Branch, PR and merge:** the branch, the pull request(s), the merge commit and the date.
- **Checks at merge:** the test count and the CI result. The count comes from the PR description;
  where none was recorded, it comes from running pytest at the merge commit.
- **Review:** what each independent review found and how it was fixed, with the B-numbers from
  [`docs/bug-report.md`](../bug-report.md). "Not recorded" where a review left no record.
- **Open items carried forward:** bugs found here that have a later "Fix at".

Every line is based on git history, the pull requests, the issues, `docs/bug-report.md` and
[`openspec/changes/archive/`](../../openspec/changes/archive/). Every future step adds its own file
(see the definition of done for each PR in [`CLAUDE.md`](../../CLAUDE.md)).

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
| Docs foundation | [docs-foundation.md](docs-foundation.md) | [#45](https://github.com/SZ-io/Verdikt/pull/45), [#48](https://github.com/SZ-io/Verdikt/pull/48), [#49](https://github.com/SZ-io/Verdikt/pull/49) | Merged 2026-12-02 |
