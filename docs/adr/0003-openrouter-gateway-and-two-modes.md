# 0003. OpenRouter as the one model gateway, with multi-model and single-model modes

- **Status:** Accepted
- **Date:** 2026-10-19 (OpenRouter, PR [#7](https://github.com/SZ-io/Verdikt/pull/7));
  2026-12-02 (two modes written into CLAUDE.md, PR [#47](https://github.com/SZ-io/Verdikt/pull/47))
- **Status note (2026-12-02):** single-model mode moved from planned to built in step 8 PR 2
  (issue [#34](https://github.com/SZ-io/Verdikt/issues/34), PR [#56](https://github.com/SZ-io/Verdikt/pull/56)): the `HEARING_MODE` and
  `SINGLE_MODELS` settings, and a single-model lineup in `lineup/`. The decision below is
  unchanged.

## Context

A hearing has seven speakers. Each needs a language model, and the cost, tokens and latency of
every call must be recorded. The first version of CLAUDE.md left open "Is a separate model per
entity required, or is one shared model also acceptable?". The lecturer's answer is that a
hearing runs in two modes (issue [#34](https://github.com/SZ-io/Verdikt/issues/34)).

## Decision

- All models are reached through OpenRouter, from one package, `llm/` (streaming, retries,
  usage and cost). The key lives only on the server.
- Multi-model mode (built, the default): each of the seven speakers gets a different model,
  drawn from a judge pool and a representative pool with a recorded seed (`lineup/`, PR
  [#9](https://github.com/SZ-io/Verdikt/pull/9)). A failed model moves to a spare from the same
  pool, and the swap is recorded.
- Single-model mode (planned, #34): all seven use one model from a short `SINGLE_MODELS` list;
  a failed model moves to the next one in the list, and the swap is recorded.
- Model ids live only in settings. OpenRouter's live catalog is used only to drop configured
  models that no longer exist; it never adds models.

## Alternatives considered

- Reading OpenRouter's live catalog and picking recent, cheap models automatically: the first
  CLAUDE.md rule, replaced by configured pools when the lineup was designed (commit `c5446bf`).
  No reason recorded.
- For the gateway itself: None recorded.

## Consequences

- Good: only one module talks to the models, so tests swap in a fake client there
  ([0005](0005-fake-client-first.md)), and the key stays in one place.
- Good: the prompts are the same in both modes, and every hearing records its mode.
- Bad: None recorded.

Note: file paths updated after the package refactor (PRs #63, #64); the decision is unchanged.
