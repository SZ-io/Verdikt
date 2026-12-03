# 0005. A fake client first: offline tests and no spending until step 13

- **Status:** Accepted
- **Date:** 2026-10-19 (PR [#7](https://github.com/SZ-io/Verdikt/pull/7))

## Context

Every real model call costs money. CLAUDE.md says tests must work offline with a fake model
client, that a demo mode with simulated answers runs when no key is set "so tests and local
runs cost nothing", and that no model credits are spent unless the owner asks. The first
decision note: "currently using fake models so i can test it in a demo, will use actual models
overtime".

## Decision

`llm/` has a `FakeClient` next to the real `OpenRouterClient`. It is offline, free and
deterministic, and marks its text `[SIMULATED]`. With no `OPENROUTER_API_KEY` the app runs in
demo mode with the fake client; every test uses it, and the real client is tested against
`httpx.MockTransport`. Tests are also cut off from the network (PR
[#47](https://github.com/SZ-io/Verdikt/pull/47)). The first hearing with real models is step 13
([#31](https://github.com/SZ-io/Verdikt/issues/31)), together with a hard credit limit on the key.

## Alternatives considered

None recorded.

## Consequences

- Good: the full test suite, the demos and the live site cost nothing, and run the same every
  time.
- Good: the fake client answers in the same format as a real model, so the checker is tested on
  every run (200 fake answers parse cleanly, PR #41).
- Bad: how real models follow the prompts and the format is unknown until step 13 (intent,
  Assumptions).

Note: file paths updated after the package refactor (PRs #63, #64); the decision is unchanged.
