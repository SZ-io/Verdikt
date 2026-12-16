# Proposal

## Why

In demo mode all four advocates draw from one pool of 8 sentences, so the Prosecution can argue a Defense point, and every argument and ruling repeats itself (500 of 500 checked of each). The site also has no icon: the browser tab is blank and icon requests get 404. These are UI polish items 6 and 7, under umbrella #91.

## What Changes

- **Each side has its own demo sentences**, written per part of the argument: 34 sentences a side, as the owner approved them (design.md lists them all). `[SIMULATED]` still opens every answer.
- **No advocate sentence shows twice in one hearing.** Each side's sentences are split between its two advocates, and nothing repeats inside one argument.
- **The fake client is told who is speaking.** The engine passes a small "demo voice" (the side, and which of its advocates) with each advocate's call. The real client ignores it and never sends it.
- **The judges' pool grows from 6 to 14 neutral sentences**, so a ruling never repeats itself.
- **A site icon:** brass scales on the dark home background, as `icon.svg`, `favicon.ico` (32 px) and `apple-touch-icon.png` (180 px), with three link tags on every page, and the root addresses browsers ask for by themselves.
- **Docs:** a new README screenshot, and PR #102's live check in `docs/verification/ui-polish.md`.

Not changed: prompts and `PROMPT_VERSION`, answer formats, events, saved hearings, the real client's requests, `case.py`. Hearings saved earlier keep their old text. B162 stays at step 13.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `llm`: "Without a script, the fake client is unchanged" is renamed and reworded, because the replies change and now also depend on the demo voice. New: the demo voice, which the real client never sends.
- `outputs`: new: a simulated argument argues its own side, no advocate sentence shows twice in a hearing, and a simulated ruling does not repeat itself.
- `page`: new: a site icon on every page and at the root addresses.

## Impact

- **Code:** `llm/fake_text.py` (new), `llm/fake.py`, `llm/types.py`, `llm/openrouter.py`, `llm/__init__.py`, `hearing/engine.py`, `demos/fake.py`, `main.py`, `templates/base.html`, `static/icons/` (new, three files).
- **Tests:** the fake client, the engine, the real client, static files and public names; seven event fixtures made again by the generator.
- **Docs:** how-it-works, architecture, roadmap, ui-polish, the CLAUDE.md layout, the README screenshot.
- No new dependency, no database change.
