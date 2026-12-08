# Proposal

## Why

The site has a hearing page (PR #77), but nothing on the site leads to it: the home page still says "Hearings are not available yet.", and the only way to start a hearing is to POST to `/hearings` by hand. The Definition of done says a visitor opens the live site and runs a hearing with no setup. This change adds the start form that does that. Issue #76, step 10 part 6 of 7, split off from #68. It also fixes B101 (the mockup's fixed "about 60 seconds" wait).

## What Changes

- **A start form on the home page**, after the charge sheet. It has two mode radio buttons (multi-model, single-model), and the `HEARING_MODE` setting is checked by default. Visitors choose the mode only, never a model. The form is `action="/" method="get"`, so with JavaScript off, pressing Enter only reloads the home page.
- **`static/js/start/`**, plain ES modules with no build step, laid out like `static/js/hearing/`:
  - `reply.js` is pure and has no browser access. It holds the form's state (idle, in flight), the in-flight flag that refuses a second submit, the reading of the start reply, the strict page URL check (`/hearings/` plus 32 lowercase hex characters), the strict `Retry-After` reading (a whole number from 1 to 3600, otherwise "in a moment"), the choice of banner, the reset after Back (`pageshow` with `persisted`), and what the button, the status region and the banner show.
  - `main.js` is thin. It reads the page data, listens to the form's `submit` event (so the button and Enter both start a hearing), sends `fetch` POST `/hearings` with `{"mode": ...}` and a 60 s timeout, writes the views as text, moves focus back to the button after an error, and goes to the hearing's page with `location.assign`.
- **While the request is in flight**, the button is disabled and reads "Starting…" without changing size, and a polite status region announces it.
- **Banners**, each written into one `role="alert"` region that is already in the page. Their text comes only from `labels.py`, never from the server's `detail`:
  - 503: too busy, with the wait from `Retry-After` (B101);
  - 403: demo mode only;
  - 500: the hearing could not be set up;
  - a network failure or the 60 s timeout;
  - any other status, or a 201 whose body has a bad or missing page URL: a generic start error.

  After any banner, the button is enabled again and gets focus.
- **JavaScript off:** a `<noscript>` notice on the home page. The start button is hidden with a `visibility: hidden` class that keeps its space, and `main.js` removes that class.
- **The page data:** `build_start_data` in a new module `src/verdikt/page/start.py` gives the mode choices, the default mode, the start URL and the page words. It goes into the home page as a JSON `#page-data` block, like the hearing page.
- **`labels.py`:** `hearings_unavailable` goes. In come the form's words, "Starting…", the home page's noscript notice and the banner texts.
- **B101:** the mockup's "about 60 seconds" is corrected to say the wait comes from `Retry-After`.
- **Issue #76's wording** is updated: `static/js/start/reply.js` and `main.js` instead of `static/js/start.js`, and the 60 s timeout.
- **Docs:**
  - the stale lines in README, `docs/architecture.md`, `docs/intent.md`, `docs/how-it-works.md`, `docs/roadmap.md`, the step 10 verification file and the mockup;
  - the CLAUDE.md Layout (`page/start.py`, `static/js/start/`, `tests/js/start/`);
  - the step 10 verification file records PR #77's live check.
- **Not in this change:** the speaker filter (#73), choosing a model, any change to `POST /hearings` or its `Retry-After` value, saving hearings (step 9), and limits per visitor (step 11).

## Capabilities

### New Capabilities
None.

### Modified Capabilities
- `page`: adds the start form's requirements: the form and its default mode, the start data block, the JavaScript-off fallback, the in-flight state, the reply handling (page URL check, `Retry-After`, every banner, timeout), focus and announcements, the reset after Back, and the start scripts under the existing JS checks.
- `case`: the requirement "The home page shows the charge sheet" also covers the start form, the hidden start button and the `<noscript>` notice, and the home page no longer says hearings are unavailable.

The `stream` spec does not change: `POST /hearings` keeps its replies, including `Retry-After: 30`.

## Impact

- **Code:**
  - New: `src/verdikt/page/start.py`, `templates/partials/start_form.html`, `static/js/start/reply.js` and `static/js/start/main.js`.
  - Changed:
    - `main.py`: `index()` passes the start data;
    - `page/__init__.py`: re-exports `build_start_data`;
    - `labels.py`;
    - `templates/index.html`;
    - `templates/partials/noscript.html`: it takes its notice as a variable, so the hearing page and the home page each pass their own;
    - `page.css`.
  - The runner, the engine and the stream routes do not change.
- **Tests:**
  - New: `tests/test_start_form.py` and `tests/js/start/reply.test.js`.
  - Changed:
    - `tests/test_app.py`: the "unavailable" test is replaced;
    - `tests/test_page_style.py`: the JS checks must read the start modules;
    - `tests/test_architecture.py`, if the import graph changes;
    - the regenerated `tests/data/events/page-data.json`, because its `words` lose `hearings_unavailable` and gain the new words.
- **CI:** no change. `node --test tests/js/` already runs every subfolder.
- **APIs:** none. The home page's HTML changes.
- **Dependencies:** none.
- **Risks:**
  - The page URL pattern couples the JS to the runner's id format (`uuid4().hex`). A pytest pins the format on the server side and a Node test pins it on the JS side.
  - A cold start on Render's free plan takes about 17 s, under the 60 s timeout.
- No prompt text changes, so `PROMPT_VERSION` stays.
