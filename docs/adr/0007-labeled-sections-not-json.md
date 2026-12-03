# 0007. Labeled sections instead of JSON for answers

- **Status:** Accepted
- **Date:** 2026-12-01 (format: PR [#36](https://github.com/SZ-io/Verdikt/pull/36); reading back:
  PR [#41](https://github.com/SZ-io/Verdikt/pull/41))

## Context

The first prompts asked judges for a JSON opinion, sent with OpenRouter's `response_format`.
PR [#7](https://github.com/SZ-io/Verdikt/pull/7) already noted that some real models do not
support JSON mode. The case pack defines its answers as labeled parts: for advocates Position,
Argument, Strongest point against you, Doubt, Closing; for judges Verdict, Main principle,
Reasons, Strongest objection, Doubt.

## Decision

Advocates and judges answer in the pack's labeled sections, never JSON. `outputs.py` holds the
one definition of both formats (labels, the pack's wording, limits). The prompts, the token
ceilings, the fake client and the checker all use it. `answers/` reads an answer back into a
Pydantic model built from that definition, forgives layout noise (bold, headings, any case),
treats the pack's rules as errors and our own limits as warnings. A broken answer gets one
repair request.

## Alternatives considered

- JSON with `response_format`: dropped; "never reliable across seven providers anyway", while
  sections stream readably, which the live hearing page needs (design of `case-pack-prompts-v4`).
- Hand-written answer models next to the format: rejected, because they would be a second
  definition (B10) (design of `output-validation`).
- A full sentence tokenizer (NLTK, spaCy) for the one-sentence rule: rejected, "a heavy
  dependency for one rule, and still not exact".

## Consequences

- Good: one definition drives the prompts, the limits, the fake client and the checker, so they
  cannot drift apart.
- Bad: nothing forces the structure at the provider; models may add markdown around labels. The
  lenient reader and the repair request handle this.
- Bad: models built with `create_model` are invisible to type checkers; tests pin the field keys.

Note: file paths updated after the package refactor (PRs #63, #64); the decision is unchanged.
