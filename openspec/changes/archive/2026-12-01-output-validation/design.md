# Design

## Context

See proposal.md (Why). Current state (v4):

- `outputs.py` has `Section(key, label, instruction, max_words, min_count, max_count, choices)` and `OutputFormat(name, sections)` with `max_words`. `ADVOCATE_FORMAT` and `JUDGE_FORMAT` hold the pack's wording; every word limit except Closing's 120 is ours, and so is Reasons' upper count of 4.
- `prompts.format_instructions(fmt)` renders the format as "{label}: {instruction}" lines with counts and word limits. `Message = dict[str, str]` (`llm.py`).
- The fake client's `_fake_answer` writes each label on its own line, numbered items as "1. text", one or two pool sentences per item, and `[SIMULATED]` before the first free text. Its Position is two sentences in 200 of 200 samples, so a one-sentence rule would reject every fake hearing.
- Pydantic v2 is installed through pydantic-settings and already imported in `llm.py`, but not declared.
- The fingerprint test hashes every rendered prompt for three rosters (`tests/test_prompts.py`).

## Goals / Non-Goals

**Goals:**
- One format definition still drives everything: prompts, token ceilings, fake client and now the checked data.
- Strict where the pack is strict, forgiving about how a model lays out its answer.
- Results that step 8 can record and show to the model, and step 9 can store as plain data.

**Non-Goals:**
- No retry loop, no spare-model switch, no streaming changes (step 8).
- No storage (step 9) and no display (step 10).
- No checking of what an answer says (facts, side, honesty); only its form.
- No change to the prompts' existing argument and ruling text.

## Decisions

### D1. Pack limits in `Section`
```python
max_sentences: int | None = None  # pack: Position = 1
hard_max_words: int | None = None  # pack: Closing = 120
max_count_is_ours: bool = False  # True for Reasons (pack: "at least two"; 4 is ours)
```
`max_words` stays our word guide for every section (it drives the token ceilings, so nothing about `LIMITS` changes). `min_count` is always the pack's. `__post_init__` also refuses `max_sentences < 1` and a `hard_max_words` outside `1..max_words`.
*Alternative:* a single `source="pack"|"ours"` per section. Rejected: one section mixes both (Reasons: the pack's minimum, our maximum).

### D2. Splitting an answer into sections
Line by line. A line starts a section when it matches one of the format's labels (longest label first, any case) in one of these shapes, after optional spaces:
- optional `#`–`######` heading marks, optional section number (`1.` or `1)`), optional `**` or `__` around the label (the colon may sit inside or outside the bold), then a colon, then optional content;
- or, without a colon, the label alone on its line as a heading (`## Position`) or wrapped in bold (`**Position**`).

A line that starts with a label word but has no colon and no heading or bold marks ("Doubt remains about...") is ordinary content. Text before the first label gives a warning and is otherwise ignored. Each label must appear once, in the format's order; the splitter reports `missing_section`, `duplicate_section`, `out_of_order` and `empty_section` itself, before any model is built.

### D3. Reading list items
In a list section, an item marker is a line beginning with `1.`, `1)`, `(1)`, `-`, `*`, `•` or a bold number (`**1.**`), after optional indentation (tabs count as four spaces). The reference indentation is the smallest indentation among markers that start their own line; content on the label's line ("Argument: 1. ...") does not count, since its indentation says nothing. The very first marker always starts an item, even on the label line. After it, a marker at the reference indentation or less starts a new item, and a marker indented deeper, such as a sub-bullet under "2.", joins the current item, marker and all, so no text is lost and the count is not inflated (B34). Taking the smallest indentation keeps layouts that drift (an indented "1." followed by "2." at the margin, or a label-line "1." followed by indented "2." and "3.") and still puts a sub-bullet right after a label-line "1." inside point 1. Any other non-blank line joins the item before it with a space. Text before the first marker gives a `text_before_first_item` warning and is otherwise ignored. Numbers that do not run 1, 2, 3 give a `numbering` warning. A list section with content but no markers is an error (`no_items`).

### D4. Models built from the format
`model_for(fmt)` calls `pydantic.create_model` once per format at import, with `ConfigDict(frozen=True, extra="forbid")` and one field per section, named by its key:
- section with `choices` → `Literal[*choices]`, after the verdict clean-up (D7);
- list section → `tuple[NonEmptyStr, ...]` with `min_length=min_count`, plus `max_length=max_count` unless `max_count_is_ours`;
- plain section → `NonEmptyStr`;
- `max_sentences` / `hard_max_words` → an `AfterValidator` that raises `PydanticCustomError` with our own code and message.

`ARGUMENT_MODEL = model_for(ADVOCATE_FORMAT)`, `RULING_MODEL = model_for(JUDGE_FORMAT)`. Pydantic errors are mapped to `Problem`s by error type (`literal_error` → `invalid_verdict`, `too_short`/`too_long` → `wrong_count`, our custom codes kept). Tuples rather than lists so the data is immutable all the way down.
*Alternative:* hand-written `Argument` and `Ruling` models with a test that their fields match the sections. Rejected: a second definition, which is what B10 is about. Cost of the choice: fields are invisible to type checkers; `answers.py` documents them and the tests pin the keys.

### D5. The lenient sentence check
A sentence ends only at `.`, `!` or `?` (optionally followed by a closing quote or bracket), then whitespace, then an upper-case letter or an opening quote followed by an upper-case letter. Before counting, the check removes known abbreviations, matched case-sensitively so that "no." or "st." ending a sentence still ends it (`e.g.`, `i.e.`, `etc.`, `vs.`, `Mr.`, `Mrs.`, `Ms.`, `Dr.`, `St.`, `No.`) and single-letter initials (`D.`). A question or exclamation inside quotes followed by a lower-case word does not end a sentence. Decimal points never match (no space). Semicolons and colons never end a sentence. So only a clear second sentence fails, and the tests list each tricky case from the spec.
*Alternative:* a full sentence tokenizer (NLTK, spaCy). Rejected: a heavy dependency for one rule, and still not exact.

### D6. Counting words
`len(text.split())`, the same count the fake client and `Usage` use. A spaced dash counts as a word; that can only push a borderline Closing over 120, which the repair request fixes. List items are counted one by one against `max_words` (warning); plain sections against `max_words` (warning) and `hard_max_words` (error).

### D7. Verdict clean-up
Before validation: drop `*` and `_`, collapse whitespace, strip one trailing `.`, upper-case. "**not justified.**" → "NOT JUSTIFIED". Anything that is then not exactly an allowed value fails (`invalid_verdict`), including extra words.

### D8. Results and problems
```python
class Problem(BaseModel):  # frozen
    section: str | None
    code: ErrorCode | WarningCode  # Literals of the fixed lists below
    message: str  # one plain sentence a model can act on


class ParseResult(BaseModel):  # frozen
    format_name: str  # "argument" | "ruling"
    answer: SerializeAsAny[BaseModel] | None  # the typed, frozen model, or None
    errors: tuple[Problem, ...]
    warnings: tuple[Problem, ...]
    # properties: ok (answer is not None), data (answer.model_dump(), or None)
```
Error codes: `missing_section`, `duplicate_section`, `out_of_order`, `empty_section`, `no_items`, `wrong_count`, `too_many_words`, `not_one_sentence`, `invalid_verdict`. Warning codes: `text_before_first_label`, `text_before_first_item`, `numbering`, `over_word_guide`, `over_count_guide`.

`ParseResult` stores the typed `answer` model itself; `data` is a property that dumps it. `SerializeAsAny` makes `model_dump()` write the answer's own fields, not just a bare `BaseModel`. On load, a `mode="before"` validator sees the answer as a plain dict and rebuilds it with the model of its `format_name` (looked up among the known formats), so `model_dump()` / `model_validate()` and the JSON forms round-trip. A field validator refuses any result that names an unknown format, with or without an answer, with a validation error naming it (B36, B38); so `parse` accepts only the known formats' names.

`parse` never raises on bad model text. It raises only for a programming error: a Pydantic error type that the mapping to problems does not know.

### D9. The verdict count
```python
COUNT_LABEL = "Count of rulings (not the court's verdict)"


class VerdictCount(BaseModel, frozen=True):
    counts: dict[str, int]  # every allowed verdict, in the case's order, zeros included
    not_given: int
    label: str = COUNT_LABEL

    def __str__(self):
        "2 justified, 1 not justified, 0 not given"
```
`count_verdicts(results)` takes ruling results; a result with no data counts as not given. A non-ruling result raises `ValueError`. There is no winner, majority or verdict field.

### D10. Fake client
`_fake_answer` gives a section with `max_sentences` exactly that many pool sentences (one for Position), and puts `[SIMULATED]` at the start of the first free-text section, counted within its word guide. The marker has no full stop, so it never adds a sentence. Every item stays within `max_words`, so there are no warnings. Pool sentences longer than any section's guide are excluded by a test.

### D11. Repair request
```python
def repair_messages(messages, bad_reply, result, fmt) -> list[Message]
```
Returns a new list: the original messages, `{"role": "assistant", "content": bad_reply}`, then one user message: "Your answer could not be read, for these reasons:", one "- {message}" line per error, "Write the whole answer again, in the answer format below. Change only what is needed to fix these problems.", then `format_instructions(fmt)`. Raises `ValueError` if `result.errors` is empty. The repair turn uses the same `LIMITS` as the original turn; step 8 decides how it is run.
*Alternative:* a fresh conversation with only the problems. Rejected: the model needs to see its own answer to fix it with the least change.

### D12. v5 fingerprints
`prompts_fingerprint(case)` also hashes `repair_messages` for one fixed broken argument and one fixed broken ruling (written in the test, with fixed problems). `PROMPT_VERSION = "v5"`; the v5 entry is added to `FINGERPRINTS`, v1–v4 stay.

### D13. Names and layout
`answers.py` holds `parse`, `Problem`, `ParseResult`, the models and the count; it imports `outputs.py` and `case.py` only (no `llm.py`, no `prompts.py`). `prompts.py` imports `ParseResult` for `repair_messages`. CLAUDE.md's layout lists `answers.py` in place of the planned `opinions.py`.

## Risks / Trade-offs

- [A wrongly failed Position costs a repair call] → lenient detector (D5), a test per tricky case, and the codes let batch mode show how often it fires.
- [A model writes "Doubt:" at the start of a line inside another section] → reported as `duplicate_section`; the repair request names it. Accepted rather than guessing.
- [create_model fields are invisible to type checkers] → keys pinned by tests; `ParseResult.data` is a plain dict for callers that do not need the model.
- [Accepting a lower-case verdict is looser than the pack's "exactly"] → owner's decision; only case, bold and one trailing period are forgiven, never extra words.
- [Our word guides warn on most long real answers] → warnings are recorded, never block; the guides can be tuned in `outputs.py` later.

## Migration Plan

No stored hearings exist, so nothing to migrate. `pydantic>=2` is already installed; declaring it changes only `uv.lock` metadata. Rollback is reverting the PR.
