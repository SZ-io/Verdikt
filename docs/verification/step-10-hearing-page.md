# Step 10: Hearing page

**What it delivered:** step 10 is eight pull requests (#28). So far, the design mockup of the
hearing page (#66): a static HTML mockup with its labels fixed to the case pack, desktop and
phone screenshots, and the event-to-page contract, in `docs/design/`. Docs only. Then the routes
and live stream (#67): `POST /hearings` and `GET /hearings/{id}/events` (Server-Sent Events),
with fixes for B12, B87 and B91. Then the demo pace (#71): the fake client pauses between pieces
of text (`DEMO_PACE_S`, 0.1 s in the Docker image), so a demo hearing visibly streams. Then the
page foundations (#72): design tokens (`static/tokens.css`), `static/page.css`, a base layout
and partials, the home page on the dark theme with the same content, `labels.py`, and checks
that keep names, speaker ids, colors, fonts and lengths out of the page files. Then the hearing
page itself (#68): `/hearings/{id}` with one card per speaker, live text, the seven states, the
rulings in the pack's five parts, the plain count, banners for a failed, stopped or lost
hearing, and an HTML not-found page; its script is split into pure modules tested in Node
against recorded hearings. Then the start form (#76): on the home page a visitor picks the
mode and starts a hearing, then goes to its page; every refused start has its own banner, with
the wait from `Retry-After`. Then a bug fix found at that deploy (#79, B125): every static file
says `Cache-Control: no-cache`, so a returning visitor gets the new stylesheet and scripts
right after a deploy. Last, the speaker filter (#73): four buttons above the cards (Everyone,
Defense, Prosecution, Judges) that show one group of cards; on a wide screen each side keeps its
place. With the speaker filter (PR #81), step 10 is done.

## Planning
| PR | Issue | Milestone | OpenSpec change |
|---|---|---|---|
| [#69](https://github.com/SZ-io/Verdikt/pull/69) | [#66](https://github.com/SZ-io/Verdikt/issues/66) Hearing page mockup | Step 10: Hearing page | None (design and docs only) |
| [#70](https://github.com/SZ-io/Verdikt/pull/70) | [#67](https://github.com/SZ-io/Verdikt/issues/67) Hearing routes and live stream | Step 10: Hearing page | `hearing-stream` |
| [#74](https://github.com/SZ-io/Verdikt/pull/74) | [#71](https://github.com/SZ-io/Verdikt/issues/71) Demo pace | Step 10: Hearing page | `demo-pace` |
| [#75](https://github.com/SZ-io/Verdikt/pull/75) | [#72](https://github.com/SZ-io/Verdikt/issues/72) Page foundations | Step 10: Hearing page | None (look only, no behavior change) |
| [#77](https://github.com/SZ-io/Verdikt/pull/77) | [#68](https://github.com/SZ-io/Verdikt/issues/68) Hearing page | Step 10: Hearing page | `hearing-page` |
| [#78](https://github.com/SZ-io/Verdikt/pull/78) | [#76](https://github.com/SZ-io/Verdikt/issues/76) Start form | Step 10: Hearing page | `start-form` |
| [#80](https://github.com/SZ-io/Verdikt/pull/80) | [#79](https://github.com/SZ-io/Verdikt/issues/79) Stale CSS/JS after a deploy | Step 10: Hearing page | None (bug fix B125, no change to agreed behavior) |
| [#81](https://github.com/SZ-io/Verdikt/pull/81) | [#73](https://github.com/SZ-io/Verdikt/issues/73) Speaker filter | Step 10: Hearing page | `speaker-filter` |

## Branches, PRs and merges
| PR | Branch | Merge commit | Date |
|---|---|---|---|
| #69 (mockup) | `docs/hearing-page-mockup` | Merge: see PR #69 | See PR #69 |
| #70 (routes and live stream) | `feat/hearing-stream` | Merge: see PR #70 | See PR #70 |
| #74 (demo pace) | `feat/demo-pace` | Merge: see PR #74 | See PR #74 |
| #75 (page foundations) | `feat/page-foundations` | Merge: see PR #75 | See PR #75 |
| #77 (hearing page) | `feat/hearing-page` | Merge: see PR #77 | See PR #77 |
| #78 (start form) | `feat/start-form` | Merge: see PR #78 | See PR #78 |
| #80 (stale static files) | `fix/static-cache` | Merge: see PR #80 | See PR #80 |
| #81 (speaker filter) | `feat/speaker-filter` | Merge: see PR #81 | See PR #81 |

## Checks at merge
- Mockup PR: the test count and ruff results are in the PR description (no code changed). CI at
  merge: see PR #69.
- The mockup was opened in headless Chrome in all eleven of its states; each speaker state
  (waiting, speaking, retrying, done, failed, not given, stopped) shows where expected. The
  screenshots were taken the same way.
- Routes and live stream PR: 754 tests pass offline (701 on main before it), with
  `ruff check`, `ruff format --check` and `openspec validate hearing-stream --strict`. CI at
  merge: see PR #70. `git diff main` is empty for `src/verdikt/runner.py`,
  `src/verdikt/hearing/engine.py` and `src/verdikt/prompts/`; `PROMPT_VERSION` is unchanged
  (no prompt text changed).
- Tests per requirement (OpenSpec change `hearing-stream`):
  - Started over HTTP with a mode only; 503 with `Retry-After`; demo mode only:
    `tests/test_stream.py` (multi and single starts, five bad bodies refused, a lineup that
    cannot be drawn gives 500, too busy, shutting down, 403 with a key set through the lifespan).
  - SSE unchanged, resume, not found, keep-alive, a client leaving: `tests/test_stream.py`
    (every event's id, type and data equal to the runner's events; headers; events while
    running; a crash ends with `hearing_stopped`; resume with no repeats or gaps; 400 for six
    bad `Last-Event-ID` values with no reader opened (19 and 5000 digits among them), 400 before
    404 for 5000 digits, 18 digits still accepted; 204 for N - 1 and N + 5; the 204 closes
    its reader; 200 for N - 3; a running hearing read up to date stays open; 404 for a never
    started and a dropped hearing; keep-alive with `KEEPALIVE_S` patched; the 15 s value;
    disconnect mid-hearing; 20 early disconnects with no error logged; `/openapi.json` builds and
    `/docs` answers).
  - Events only grow: `tests/test_event_fields.py` and `tests/data/event_fields.json` (13 types,
    212 paths). A scratch edit that removed a field and one that added a field without a
    default each failed it, with the path in the message; reverted.
  - Usage and attempts (B12): `tests/test_llm_openrouter.py` (a fake clock moved by a fake
    sleep: one attempt; a 5 s retry wait left out; a failure after a retry),
    `tests/test_llm_fake.py`, `tests/test_hearing.py` (every usage has `client_attempts` 1; old data
    without it reads back).
  - Two different single models (B87): `tests/test_lineup.py` and `tests/test_app.py` (the app
    does not start with one model, or the same model twice).
- FastAPI's built-in `fastapi.sse` was dropped during the build (design D6): in FastAPI 0.148
  it logged a `BrokenResourceError` traceback whenever a client left while events were queued.
  Under real uvicorn, 10 early disconnects gave 12 tracebacks; with our own response, 10 gave
  none, and the reply had `text/event-stream`, `Cache-Control: no-cache` and
  `X-Accel-Buffering: no`.
- `uvicorn --timeout-graceful-shutdown 10` was checked locally: the app started and stopped
  cleanly on SIGTERM. The image itself is built and checked by CI's docker job (no Docker on the
  build machine).
- Pre-merge: Render's environment `SINGLE_MODELS` must be unset or hold two or more different
  ids, or the app will not start (B87). Checked by the owner on 2026-12-03: Render has no
  environment variables set at all, so `SINGLE_MODELS` takes its default (two fake models) and
  there is no `OPENROUTER_API_KEY` (demo mode, so starting hearings is allowed). Also checked by
  the owner: Render's Docker Command field is empty, so Render runs the Dockerfile's `CMD`, with
  `--timeout-graceful-shutdown 10`; Auto-Deploy is "On Commit".
- Live check of PR #70 after merge (3 Dec, on the live site, recorded in PR #74): `POST
  /hearings` returned 201 with a `Location` header and a body of exactly `{"id", "url"}`.
  `curl -N` on its events streamed ids 0 to 494 and ended with `hearing_finished`. The count's
  label was correct ("Count of rulings (not the court's verdict)"), and `client_attempts` was
  present in the usage. The headers seen at Render's edge were `content-type: text/event-stream`
  and `cache-control: no-cache`. `x-accel-buffering` was not shown, most likely consumed by
  Render's proxy. Unbuffered delivery was still unproven, because a demo hearing ended in
  milliseconds, so every event arrived at once whatever the proxy did; the demo pace (#71) was
  added to check it. The true 15 s keep-alive check on the live site moved to step 13.

### Demo pace (#71, PR #74)
- 777 tests pass offline (754 on main), with `ruff check`, `ruff format --check` and
  `openspec validate demo-pace --strict`. CI at merge: see PR #74. With CI's nine junk values
  exported, all 777 pass; with `DEMO_PACE_S` taken out of the `conftest.py` fixture (a scratch
  edit, reverted), 158 fail, so CI notices if the fixture stops clearing it. `PROMPT_VERSION` is
  unchanged (no prompt text changed). `git diff main` is empty for `src/verdikt/runner.py`,
  `src/verdikt/hearing/`, `src/verdikt/llm/openrouter.py` and `src/verdikt/prompts/`.
- No test measures time. A recording sleep counts the pauses; the shutdown test uses a sleep
  that never returns until cancelled, inside the hang guard, with a wait limit far beyond it.
- Tests per requirement (OpenSpec change `demo-pace`):
  - The fake client can pace its pieces: `tests/test_llm_fake.py` (N pieces give N - 1 calls of
    0.1; none at pace 0; a scripted `Reply` and a `Fail` with text before it are paced, and the
    failure keeps its kind; -1, `inf` and `nan` refused).
  - `DEMO_PACE_S` sets the demo pace: `tests/test_app.py` (default 0; 0, 0.1 and 1 accepted;
    `junk`, `-0.1`, `nan`, `inf` and `1.5` refused; the app does not start with -1; demo mode's
    client has pace 0.1; with a key, the real client and no pace; the `Dockerfile`'s `ENV
    DEMO_PACE_S` line loads as 0.1, and a scratch edit to 1.5 failed it, reverted),
    `tests/test_offline_settings.py` (a terminal value never reaches the tests).
  - Without a script, the fake client is unchanged: `tests/test_llm_fake.py` (the same pieces
    and usage apart from latency at pace 0.1; the unscripted fingerprint still matches).
  - Shutdown during a pause: `tests/test_runner.py` (multi and single; every advocate mid-pause;
    the hearing is "stopped", the reader's last event is `hearing_stopped` with reason shutdown,
    all four running attempts are cancelled, no task left running).
- Timeouts and limits, in both modes: reviewed in the change's design.md ("What was checked").
  Nothing times out a 14 s demo hearing: the real client's 120 s deadline is not on this path,
  the engine has no timeout around a call, events arrive every 0.1 s so the 15 s keep-alive never
  fires, a hearing holds one of three running slots for about 14 s (`Retry-After: 30` is
  longer), and the runner's shutdown cancels a pause at once (tested). uvicorn's 10 s graceful
  shutdown can now cut the stream of a hearing started in the last few seconds before a
  redeploy (the documented trade-off). CI's docker job is unchanged: it starts the image, whose
  `DEMO_PACE_S=0.1` applies, and `/healthz` answers only if the app accepted it; it runs no
  hearing (decided with the owner: a paced hearing there would add about 15 s to every run).
- Render: no environment variables and an empty Docker Command (checked by the owner on 3 Dec,
  above), so the image's `ENV DEMO_PACE_S=0.1` and its `CMD` apply on the live site.
- Local paced run before merge (`DEMO_PACE_S=0.1 uv run uvicorn verdikt.main:app`, then
  `POST /hearings` and `curl -N` on the events, each line stamped on arrival with
  `perl -MTime::HiRes=time -ne 'printf "%.3f %s", time, $_'`): both starts gave 201 with
  `Location` and `{"id", "url"}`; the stream had `text/event-stream`, `cache-control: no-cache`
  and `x-accel-buffering: no`.

  | Mode | Events | First to last | Largest gap | Arguments done | Last ruling |
  |---|---|---|---|---|---|
  | multi | 474 (ids 0-473) | 13.82 s | 0.104 s | +6.24 to +6.55 s | +13.82 s |
  | single | 470 (ids 0-469) | 13.84 s | 0.103 s | +6.05 to +6.76 s | +13.84 s |

  Events arrived in every one of the 14 seconds (13 to 49 a second), each run ending with
  `hearing_finished`. Locally there is no proxy, so this shows the app sends the pieces over
  time; whether Render passes them on one by one is the live check below.
- Live paced check: it can only run after merge (Render deploys from main), so its result is
  recorded in #72's PR (below, under "Page foundations").
- Bugs: B101 found during the build (the mockup's "Too busy" state hard-codes "about 60
  seconds"; the app sends `Retry-After: 30`), logged for #68. Nothing in this change.

### Page foundations (#72, PR #75)
- 817 tests pass offline (777 on main), with `ruff check` and `ruff format --check`. CI at
  merge: see PR #75. No OpenSpec change (the look changes, the behavior does not), and
  `PROMPT_VERSION` is unchanged (no prompt text changed). `git diff main` touches no Python
  module except `main.py` (one import, and `labels` passed to the home template) and the new
  `labels.py`.
- The home page keeps its content: the existing home page tests in `tests/test_app.py` are
  unchanged in what they check, including "Hearings are not available yet." (it stays until
  #68), and the case spec's home page requirement still holds. `test_stylesheet_is_served` now
  runs for `tokens.css` and `page.css`, each with status 200 and a `text/css` content type; a
  new test checks the old `style.css` gives 404, and another that the page links both sheets and
  has the viewport and `color-scheme` tags.
- Viewport tag: today's `index.html` already had `<meta name="viewport"
  content="width=device-width, initial-scale=1">`; `base.html` keeps it, with a test.
- Checks, each run on the real files and on a bad sample it must catch
  (`tests/test_prompts.py`, `tests/test_page_style.py`):
  - Names and speaker ids: every text file in `templates/` and `static/` (`.html`, `.css`, `.js`,
    `.svg`, `.json`, `.txt`) is checked for the case's names, its title, the banned words and
    the seven speaker ids as whole words. Any other file must be a known image or font type, so a
    new kind of text file cannot be skipped. An SVG avatar's `<title>` naming its character
    would fail (tested), so avatars stay decorative and the name comes from the template.
  - Every file in `templates/` and `static/` is listed except `.DS_Store` and `Thumbs.db`, which
    the operating system leaves in folders; they are skipped by name, so any other unknown file
    (a dotfile included) still fails (B108, tested with a scratch folder).
  - No `style=` in templates and no `.style` in JS (no JS files yet; the check is ready).
  - No CSS or JS inside a template (B105): no `<style>` element, and a `<script>` only with `src`
    and nothing inside, or with `type="application/json"` (data for #68). Bad samples: a
    `<style>` block, an inline script with code, `el.style` inside an inline script, a `src`
    script with code inside; a JSON data block passes.
  - No color values (hex, `rgb()` and the other color functions, the 148 named colors in
    `tests/data/css_named_colors.txt`) and no font families outside `tokens.css`, in `.css`,
    `.html` and `.js` files. `static/avatars/` (from #68) is left out on purpose: avatars are
    images, not styles.
  - No lengths in px, rem, em, vh or vw outside `tokens.css`, except `1px` and the widths in
    `@media` conditions; 0, % and plain numbers are allowed. Custom property names are removed
    before the scan, so a minus sign is always read: `-12px`, `-0.5rem` and `-1px` are caught
    (B104; only a positive `1px` is a hairline).
  - WCAG AA contrast, read from `tokens.css`: ink and muted text on the page background and on
    panels at 4.5:1 (lowest 7.73, muted on panel), the brass focus ring on both at 3:1 (lowest
    8.43). Every text color `page.css` uses must have a declared 4.5:1 pair, so brass used as
    text would fail until it gets one. A bad pair (2.31) is caught. (Since #68 brass is also a
    text color, the verdict and "Show all", with its own pair: 8.43:1 on a panel.)
- UI checks:
  - Phone layout at 375 px: headless Chrome on macOS lays narrow windows out at 500 px at least
    (`innerWidth` reported 500 for a 375 px window), so the phone shots load the page in a 375
    px wide iframe (whose `innerWidth` and `(max-width: 375px)` media query were checked first),
    then crop the image to exactly 375 px (the exact method is below). Every phone PNG is 375 px
    wide. The text wraps inside the column with no sideways scroll, and the 600 px breakpoint's
    smaller padding applies.
  - Contrast: the test above.
  - Keyboard focus: the `:focus-visible` rule (3 px brass ring) is in `page.css`, but the home
    page has nothing that takes focus yet (no links, buttons or fields), so there is nothing to
    tab to. The real-browser keyboard check comes with #68's controls.
  - No layout jumps: system fonts only (nothing downloaded to swap in), no images, and the page
    is rendered on the server, so nothing moves after the first paint.
  - Reduced motion: the page has no animation or transition. The `prefers-reduced-motion` rule
    comes with #68's live caret.
- Screenshots. Before: today's page followed the system theme, so both themes are shown. After:
  dark only. Each shot shows the whole page, down to the status line: a script that finds the
  last row differing from the background color gives 86 px of background below the content in
  the after phone shot, 245 px in both before phone shots, and 65 to 69 px in the desktop shots.

  How they were taken, so #68 can repeat it (the app running on `127.0.0.1:8765`; `C` is
  `/Applications/Google Chrome.app/Contents/MacOS/Google Chrome`; scheme `0` is dark, `1` is
  light, and must be given because headless Chrome follows the Mac's own theme):

  ```sh
  # Desktop: a 1280 px window, tall enough for the whole page (1500 before, 1680 after).
  "$C" --headless=new --hide-scrollbars --blink-settings=preferredColorScheme=0 \
    --window-size=1280,1680 --screenshot=desktop.png http://127.0.0.1:8765/

  # Phone: headless Chrome lays out at least 500 px wide, so the page goes in a 375 px iframe,
  # 63 px from the left of a 501 px window. H is the height (2300 before, 2200 after); the
  # iframe is H tall too, or the page scrolls inside it and the shot is cut.
  H=2200
  printf '<!doctype html><html><body style="margin:0;padding-left:63px"><iframe src="http://127.0.0.1:8765/" width="375" height="%s" style="border:0;display:block"></iframe></body></html>' $H > phone.html
  "$C" --headless=new --hide-scrollbars --blink-settings=preferredColorScheme=0 \
    --window-size=501,$H --screenshot=phone-raw.png "file://$PWD/phone.html"
  # sips always crops from the center (it ignores --cropOffset): (501 - 375) / 2 = 63.
  sips -c $H 375 phone-raw.png --out phone.png
  sips -g pixelWidth phone.png   # must say 375
  ```

  The wrapper page is a scratch file outside the repo, so its `style=` is not under the page
  checks.

  | | Desktop (1280 px) | Phone (375 px) |
  |---|---|---|
  | Before, light | ![Home page before, light theme, desktop](screenshots/home-before-light-desktop.png) | ![Home page before, light theme, phone](screenshots/home-before-light-phone.png) |
  | Before, dark | ![Home page before, dark theme, desktop](screenshots/home-before-dark-desktop.png) | ![Home page before, dark theme, phone](screenshots/home-before-dark-phone.png) |
  | After | ![Home page after, dark theme with panels, desktop](screenshots/home-after-desktop.png) | ![Home page after, dark theme with panels, phone](screenshots/home-after-phone.png) |

- Live paced check of PR #74 (6 Dec, after its merge commit `166841b` showed as Live on Render,
  confirmed by the owner). `GET /` answered 200 in 0.30 s (already awake, no wait). `POST
  /hearings {"mode":"multi"}` returned 201 with `location: /hearings/<id>` and a body of
  exactly `{"id", "url"}`. `curl -N` on its events, each line stamped on arrival in
  milliseconds by a `python3` one-liner reading stdin: 200 with `content-type:
  text/event-stream; charset=utf-8` and `cache-control: no-cache` (`x-accel-buffering` again
  not shown at Render's edge).

  | Mode | Events | First to last | Largest gap | Arguments done | Last ruling |
  |---|---|---|---|---|---|
  | multi (live) | 475 (ids 0-474) | 12.92 s | 0.183 s | +5.80 to +6.40 s | +12.92 s |

  Each event is timed by its `id:` line, from event 0. "First to last" is event 0 to event 474
  (`hearing_finished`), whose `id:` line arrived at +12.92 s, just after the count; its large
  `data:` line (the whole record) finished arriving at +12.95 s, and the stream closed at once.
  All numbers were rechecked against the stamped lines in the scratch copy kept outside the
  repo.

  Events per second, in order: 61, 44, 40, 40, 40, 37, 38, 30, 30, 30, 30, 30, 25. They arrived
  spread over the whole run, not in one burst at the end: Render passes the events on
  unbuffered. The stream ended with `count` (2 justified, 1 not justified, 0 not given, under
  "Count of rulings (not the court's verdict)") and `hearing_finished`. No real model was
  called (the live site runs in demo mode).
- Bugs: B103 was found during the build (the README's step 10 row and the verification index
  were still as of PR #74's start) and fixed in this PR.

### Hearing page (#68, PR #77)
- 908 Python tests pass offline (817 on main), and 67 Node tests (`node --test tests/js/`,
  Node 26.13.1 from `.node-version`), with `ruff check` and `ruff format --check`. CI at merge:
  see PR #77; its test job now also runs the Node tests. `PROMPT_VERSION` is unchanged (no
  prompt text changed). The engine and the runner are unchanged; `main.py` gains the page route.
- The PR #75 live check, run before this build (6 Dec, 13:22 UTC, Render Live commit 8b4ca90,
  confirmed by the owner): `GET /` 200 `text/html`, linking `tokens.css` and `page.css`, with
  `<meta name="color-scheme" content="dark">` and no `style.css` reference; both stylesheets
  200 `text/css` and byte-identical to `main`; `/static/style.css` 404. This PR's own live
  check goes into #76's PR.
- The contract: six real offline hearings, made by `tests/make_event_fixtures.py`, are the
  events the page is tested against. `tests/test_event_fixtures.py` regenerates them byte for
  byte (a changed byte fails it), validates every event and checks that all 13 types are used.
- The Node tests replay them through the four pure modules: every event type's effect on the
  cards; replay equals live (in one go, one by one, every event twice, and seeded resumes from
  random earlier indexes, all `deepEqual`); two speakers cancelled at the same moment, in both
  orders, then `hearing_stopped` or `hearing_failed`, give equal states (a temporary
  order-dependent handler made both fail); connection lost; the views and the announcements;
  and that the deciding modules name no browser object. `stream.test.js` runs `stream.js`
  against a fake `EventSource` on `globalThis` (no change to `stream.js`): an error while the
  browser is reconnecting (`CONNECTING`) is not a lost connection, an error once it has given up
  (`CLOSED`) is; with the `readyState` check removed, the first test fails.
- New page-file checks, each with bad samples and a test that fails if the check is emptied: no
  `on…=` handler or `javascript:` URL in a template (B109), no `innerHTML`, `outerHTML`,
  `insertAdjacentHTML`, `document.write`, `eval` or `new Function` in a script, one
  reduced-motion rule, and every check reading subfolders.
- Browser checks, all with the fake client, from a scratch launcher outside the repo that runs
  the real app: its replay route serves a committed fixture's events up to a chosen index and
  then holds the stream open, so each state can be shot; its live route and a plain
  `curl -X POST /hearings` start paced hearings.
- Screenshots, by the method above (desktop 1280 px; phone 375 px in a 501 px window and a
  `sips` center crop). Headless Chrome shoots at the load event, which an open stream does not
  delay, so each page was shown in a same-origin frame holding an image the server sends 2.5 s
  late; each page's height was measured first. `sips` reports every desktop file 1280 px wide
  and every phone file 375 px wide.

| State | Desktop | Phone | What it shows |
|---|---|---|---|
| Waiting | ![Waiting, desktop](screenshots/hearing-waiting-desktop.png) | ![Waiting, phone](screenshots/hearing-waiting-phone.png) | Arguments about to start: every card Waiting, with its model |
| Speaking | ![Speaking, desktop](screenshots/hearing-speaking-desktop.png) | ![Speaking, phone](screenshots/hearing-speaking-phone.png) | One argument done, the next arriving (the cursor at its end) |
| Retrying | ![Retrying, desktop](screenshots/hearing-retrying-desktop.png) | ![Retrying, phone](screenshots/hearing-retrying-phone.png) | An unreadable first answer: Retrying, the note, the discarded attempt folded away |
| Rulings live | ![Rulings live, desktop](screenshots/hearing-rulings-live-desktop.png) | ![Rulings live, phone](screenshots/hearing-rulings-live-phone.png) | A judge has ruled (the verdict shows at once); the next judge is speaking |
| Finished | ![Finished, desktop](screenshots/hearing-finished-desktop.png) | ![Finished, phone](screenshots/hearing-finished-phone.png) | Every ruling in its five parts, and the count of rulings, not a verdict |
| Failed (advocate) | ![Failed (advocate), desktop](screenshots/hearing-advocate-failed-desktop.png) | ![Failed (advocate), phone](screenshots/hearing-advocate-failed-phone.png) | An advocate gave no argument: Failed, the others Stopped, the failed banner, no count |
| Failed (refused key) | ![Failed (refused key), desktop](screenshots/hearing-auth-failed-desktop.png) | ![Failed (refused key), phone](screenshots/hearing-auth-failed-phone.png) | The key was refused: that judge Failed, the failed banner with the reason |
| Not given | ![Not given, desktop](screenshots/hearing-not-given-desktop.png) | ![Not given, phone](screenshots/hearing-not-given-phone.png) | A judge gave no ruling; the hearing finished and the count says 1 not given |
| Stopped | ![Stopped, desktop](screenshots/hearing-stopped-desktop.png) | ![Stopped, phone](screenshots/hearing-stopped-phone.png) | The app shut down: the stopped banner, the writing judge Stopped, no count |
| Connection lost | ![Connection lost, desktop](screenshots/hearing-connection-lost-desktop.png) | ![Connection lost, phone](screenshots/hearing-connection-lost-phone.png) | The stream ended and the hearing is gone: the banner with Reload and Back to the case |
| Not found | ![Not found, desktop](screenshots/hearing-not-found-desktop.png) | ![Not found, phone](screenshots/hearing-not-found-phone.png) | An unknown hearing id: the HTML not-found page (the API's 404s stay JSON) |

- Keyboard focus, in a visible Chrome window driven over the DevTools protocol (key events go
  through Chrome's own input): Tab goes Reload, Back to the case, the discarded attempt, then
  each text box and its "Show all", in reading order; every stop showed the 3 px brass ring
  (`:focus-visible` true). An empty text box is no tab stop. The arrow keys scrolled a text box
  (scrollTop 0 to 160). Enter on "Show all" opened the box and set `aria-expanded="true"`.

  ![The brass focus ring on a text box](screenshots/hearing-focus-ring.png)
- No layout jumps: every card's position and size read four times a second through a full
  paced hearing (`DEMO_PACE_S` 0.1, started with `curl -X POST /hearings`), at 1280 px (55
  samples over 14.2 s) and at 375 px (51 samples over 13.2 s): no card's top or left moved and no
  card changed size while text streamed. The first run did not pass: see B111.
- Reconnecting, checked live by the re-check of PR #77 through a proxy in front of the app: the
  proxy cut the stream after 6000 bytes; the browser reconnected with `Last-Event-ID`, the
  page picked up where it was with no repeated text, and no "connection lost" showed. When the
  proxy answered the reconnect with 502, the page showed "connection lost".
- Long words (B117, found by the re-check): a finished hearing with a 300-character word in
  every place model text lands (an accepted text, a discarded attempt, opened, two model lines,
  three judges' sections), measured inside a 1280 px and a 375 px iframe: `scrollWidth` 1280 =
  `clientWidth` 1280, and 375 = 375; no card is wider than its box. Before the fix: 5871 and
  5035.

  | Desktop | Phone |
  |---|---|
  | ![A 300-character word wrapping in every card, desktop](screenshots/hearing-long-word-desktop.png) | ![A 300-character word wrapping in every card, phone](screenshots/hearing-long-word-phone.png) |
- Reduced motion: with `prefers-reduced-motion: reduce` emulated, the speaking card's cursor
  has `animation-name: none`; without it, `caret-blink` 1 s.
- Manual Safari check by the owner (macOS Safari, local demo mode with `DEMO_PACE_S=0.1`):
  the text streamed live; at phone width in Responsive Design Mode the page had no sideways
  scroll; Tab showed the focus ring on the text boxes and on "Show all" / "Show less".
- Known look, not a bug: a finished advocate argument shows as plain lines with the labels
  inline ("Position:", "Argument:"), while a finished ruling gets labeled sections. Showing the
  arguments in labeled parts is a planned follow-up ("Advocate arguments in labeled parts"),
  not part of this PR.
- Bugs found during the build and fixed in this PR: B110 (`display: grid` beat `hidden`), B111
  (cards moved while others were writing), B112 (a finished ruling showed its verdict twice) and
  B113 (stale words after a speaker or the hearing ended). B109 is fixed here too. The review
  and its two re-checks found B114-B118, also fixed here. All are under "Fixed" in
  `docs/bug-report.md`, confirmed by the re-checks.

### Start form (#76, PR #78)
- 954 Python tests pass offline (908 on main), and 104 Node tests (67 on main; `node --test
  tests/js/`, Node 26.13.1 from `.node-version`), with `ruff check` and `ruff format --check`.
  CI at merge: see PR #78. `PROMPT_VERSION` is unchanged (no prompt text changed). The engine,
  the runner and the stream routes are unchanged; `index()` in `main.py` passes the start data.
- **PR #77's live check**, run at 2026-12-08T19:56:30Z on https://verdikt-r1dx.onrender.com
  (raw output kept outside the repo):

  ```sh
  BASE=https://verdikt-r1dx.onrender.com
  curl -sS --max-time 180 -o /dev/null -w "%{http_code} in %{time_total}s\n" "$BASE/healthz"
  curl -sS --max-time 60 -i -X POST -H "Content-Type: application/json" -d '{"mode":"multi"}' "$BASE/hearings"
  curl -sS --max-time 60 -i "$BASE/hearings/<id from the reply>"
  curl -sS --max-time 60 -i "$BASE/hearings/nope"
  ```

  - The warm-up `GET /healthz` gave 200 in 17.5 s (the cold start of the sleeping free plan).
  - `POST /hearings` with `{"mode":"multi"}` gave 201 `application/json`,
    `{"id":"9d45aee86b684bcdac6ecb997e0f584e","url":"/hearings/9d45aee86b684bcdac6ecb997e0f584e"}`,
    with `location` equal to `url`.
  - `GET` of that URL gave 200 `text/html`: title "Hearing · Verdikt", the demo notice, the
    noscript notice, the `events_url` in the page data and the `js/hearing/main.js` script.
  - `GET /hearings/nope` gave 404 `text/html`: "Hearing not found" with a link to `/`.
  - The owner's Safari check, 2026-12-08: `/hearings/9d45aee86b684bcdac6ecb997e0f584e` showed
    the finished hearing, and `/hearings/nope` showed the "not found" page.
- Node tests: `reply.test.js` has one test or table per scenario of the page spec's start rules
  (the nine bad page URLs, every status, both network failures, a `Retry-After` of `30`, `1`,
  `3600` and `030` against ten unusable values, the reset after Back, and late replies after the
  reset or during a newer start), plus a check that `reply.js` names no browser object.
  `main.test.js` runs `startForm` with a stand-in page, request function and timeout, with no
  real waiting. Mutation checks, re-run on 2026-12-09 before the PR: a page URL check of only
  "starts with `/hearings/`", a `Retry-After` limit of 99999, and the template without the
  radio's `checked`, without `js-reveal` or without the alert region each made a test fail.
- Browser checks, all with the fake client, from a scratch launcher outside the repo: the real
  app plus a small middleware that answers `POST /hearings` with a chosen reply (503 with
  `Retry-After: 30`, `1`, `0` or none; 403; 500; 422; a 201 with a bad `url`; a 201 whose body is
  not JSON; a reply held for 65 s), and otherwise passes it to the real route. A headless Chrome
  script ran 29 checks, and all 29 passed:
  - JavaScript off: the button is invisible and the noscript notice shows. JavaScript on: the
    button is shown, in the same box as before the script ran (no jump).
  - In flight: the button is disabled and reads "Starting…", the status region says
    "Starting…", and the button's box is unchanged. Three submits and a click while in flight
    sent one POST.
  - The held reply gave the network banner after the 60 s timeout.
  - Every banner's text, as approved in `labels.py`: busy with 30 seconds, with 1 second
    ("1 second"), with `Retry-After: 0` and with none ("in a moment"); turned off (403); set-up
    failed (500); the generic error for 422, a bad `url` and a body that is not JSON; the network
    banner with the server stopped. After a banner the button's box is unchanged, the banner's
    top (1925) is below the button's bottom (1909), and a second click sends a new request.
  - Keyboard: Tab reaches the radios, the arrow keys switch them, Enter on a radio starts one
    hearing (one POST), and after a banner the focus is on the button with the brass ring
    (`rgb(214, 176, 79) solid`).
  - At 375 px: no sideways scroll (scroll width 375), the radios stacked, and with the button at
    the bottom of the window a refusal brings the whole banner into view (its bottom at 740, the
    window's height).
  - Back after a start (to `/hearings/ca3a190e070940f3af77e59b3554b7a8`, then Back): the form is
    idle, the button enabled with its idle label.
- Screenshots, by the method above (desktop 1280 px; phone 375 px through the iframe and a
  `sips` crop): [the home page with the start form, desktop](screenshots/start-home-desktop.png),
  [the same at phone width](screenshots/start-home-phone.png) and
  [a refused start at phone width, the banner in view](screenshots/start-banner-phone.png). The
  other states (JavaScript off, "Starting…", each banner) were checked by the script above,
  through the page's text and boxes, not by screenshot.
- The owner's Safari check, local app, 2026-12-08, all passed: Start opened the hearing page;
  after Back the button was ready again and started a new hearing, with no banner. The busy
  banner sat right under the button with the right text. At 375 px the whole banner was in view,
  its text wrapped cleanly, nothing cut off. With a held request the button showed "Starting…",
  then the network banner appeared and the button was ready again.
- B101 (the mockup's fixed "about 60 seconds"): the start form shows the wait from
  `Retry-After`, and the mockup's busy state now says 30 seconds with a note that 30 is an
  example from the header. No new bugs were found in the build.
- **After the review (B119-B122, all fixed in this PR):**
  - B119 (Firefox can keep the start button disabled after a reload): the form and the button
    carry `autocomplete="off"`, and `startForm` writes the idle view on load (enabled, idle
    label, banner and status empty). Tests: `test_the_browser_restores_no_form_state` and the
    Node test "a first load writes the idle view over a restored state". Not tested in Firefox:
    it is not installed on the build machine.
  - B120 (the empty alert region was `display: none`): the `role="alert"` region has no box of
    its own and is never `display: none`; its banners have margin, padding and border 0 while
    empty, so it takes no space. Test: `test_the_empty_alert_region_takes_no_space_and_stays_in_the_tree`,
    with bad samples. Checked in headless Chrome through the DevTools accessibility tree: on load
    the reviewed commit (8348e79) had no alert node in the tree, the fix has one; the region is
    0 px tall in both.
  - B121 (no test for the label swap's CSS): `test_the_label_swap_keeps_the_size` reads the
    inline grid, `grid-area: 1 / 1` and the visibility swap, with bad samples and a test that
    fails when each of the five rules is removed. CSS checks only; the swap itself was already
    measured in the browser (the button's box while "Starting…", above).
  - B122 (a new try near the page's end made the button jump): a new try moves the banner into
    an invisible, `aria-hidden` copy in the same grid cell, which keeps its space until the next
    reply replaces it; the live banner is still emptied, so the next one is announced. Tests: the
    Node tests "a new try hides the old banner", "the next banner takes the old banner's place"
    and "a new try clears the banner", and `test_a_new_try_keeps_the_old_banners_space` with a
    test per rule removed and a collapsing-copy sample. Checked in headless Chrome at 375 x 740,
    the page scrolled to its end, a 503, then a second tap with the reply held: the reviewed
    commit moved the button 77 px down the screen (top 603.1 to 680.1, page 2571 to 2470 px,
    scrollY 1807 to 1730), the fix moved it 0 px (top 603.1, page 2571 px, scrollY 1807 both
    times).
  - Each new test was checked in a scratch copy outside the repo, with its fix undone one part
    at a time (14 undos: each `autocomplete`, the load render, `display: none` or padding back on
    the empty banner, each label-swap rule, the old banner dropped by `begin`, not written by
    `main.js`, not hidden, collapsed, or not sharing the cell): every undo made at least one test
    fail, and the untouched copy passed all tests.
  - What was re-run in the browser after these fixes: the same 29-check script (headless
    Chrome), which passed 29 of 29 with the same button boxes, banner position and page heights
    (1957 px desktop, 2470 px phone); the B122 retry measurement and the B120 accessibility-tree
    check above. The script reads text, boxes and the button's state, not how the retry state
    looks, and no screenshot of the retry state was taken, so it missed B123. The Safari check
    was not repeated.
- **After the re-check (B123, fixed in this PR):** during a new try the empty live banner was
  stretched to the hidden copy's row, a 101 px tinted box with no text under the "Starting…"
  button (grid items stretch by default). Fix: `align-self: start` on `.start-banner > .banner`.
  Checked in headless Chrome at 375 x 740, the page scrolled to its end, a 503, then a second tap
  with the reply held: the empty banner is 0 px and the hidden copy holds the old banner's
  85 px; the button stays at top 603.1 px, the page at 2571 px and scrollY at 1807 before and
  during the retry. A screenshot of the retry state (kept outside the repo) shows no box under
  the button. The second re-check found that no test guarded it (B124): the banner CSS check
  now requires `align-self: start`, with a stretched-banner sample, and fails in a scratch copy
  with the line removed.

### Stale static files (#79, PR #80)
- **The incident (B125):** after the PR #78 deploy, the owner's normal Safari showed the new
  home page with the old `page.css`, so the start form looked broken; a Private window was fine.
- **The survey, 2026-12-09** (read only; raw headers kept outside the repo). Locally (uvicorn,
  `DEMO_PACE_S=0.1`) and on https://verdikt-r1dx.onrender.com, `curl -sI` on `tokens.css`,
  `page.css` and all nine page scripts gave the right `Content-Type`, an `ETag` and a
  `Last-Modified`, and no `Cache-Control`. The HTML pages, the JSON replies and the HTML 404 sent
  no `Cache-Control` either; only the event stream did (`no-cache`). `If-None-Match` and
  `If-Modified-Since` gave 304, locally and live. Live, every reply had `cf-cache-status:
  DYNAMIC` and no `age`, also on repeat requests, so Cloudflare stores nothing and the stale copy
  was only in the browser. Cloudflare compresses the files and turns the `ETag` into a weak one
  (`W/"..."`); a 304 still works. The live `Last-Modified` (06:25:02 UTC on every file) is the
  image build, 15 s after PR #78 merged, so the dates are not old. Cause: with no
  `Cache-Control`, the browser guesses how long to keep each file and reuses it without asking,
  while the HTML, which has no `ETag` or date, is fetched fresh every time.
- **The fix:** `NoCacheStaticFiles` (`src/verdikt/page/static_files.py`, re-exported from
  `verdikt.page`) overrides `file_response`, calls `super()` and sets `Cache-Control: no-cache`
  on what it returns, so the file and the 304 both carry it. `main.py` mounts it at `/static` in
  place of the plain `StaticFiles`. No change to the HTML pages, and no `no-store` (it would turn
  off the back-forward cache the start form's reset uses). Not chosen: version strings on the
  links (the scripts import each other by relative URL, so a version would not reach them) and
  hashed file names with an import map (too much for this project). No OpenSpec change: no spec
  line covers static files or their headers, and the fix restores what a deploy should do.
- **Tests:** `tests/test_static_files.py`, 16 tests: `no-cache` with the `ETag` and
  `Last-Modified` kept on both stylesheets, both entry scripts and a module only reached by an
  import (`hearing/state.js`); the content types; a 304 with `no-cache` by `If-None-Match` and by
  `If-Modified-Since`, for a stylesheet and a script; a changed `ETag` gets the file again; a
  missing file is still 404; an `.svg` and a `.png` avatar, served by a small app that mounts
  the subclass on a scratch folder (no avatar file is committed), with their 304s; and that
  `main.py` mounts `NoCacheStaticFiles`. The tests import the app but read no setting at import
  time; the lifespan reads them inside each request's `TestClient`.
- **The tests fail without the fix:** in a scratch copy outside the repo with today's `main.py`
  (the plain `StaticFiles`), 11 of the 16 fail: every header test on the real app and the mount
  check. The avatar tests mount the subclass directly, so they pass there.
- 971 Python tests pass offline (954 on main; the 17 new ones are the 16 above plus the name
  check's new case for `page/static_files.py` in `tests/test_prompts.py`), and 104 Node tests
  (unchanged), with `ruff check` and `ruff format --check`. CI at merge: see PR #80.
  `PROMPT_VERSION` is unchanged (no prompt text changed). B126 (a HEAD request to a page or
  `/healthz` gets 405), found by the survey, is logged for step 11 and not fixed here.
- **Not tested manually before merge:** there was no Safari check of this PR. The live check,
  `curl -sI` on the live CSS and scripts for `cache-control: no-cache`, plus the owner's return
  visit in their normal Safari without clearing its cache, comes after the merge and deploy, so
  it cannot be part of the PR it checks: it is recorded in #73's PR.

### Speaker filter (#73, PR #81)
- 988 Python tests pass offline (971 on main), and 122 Node tests (104 on main; 119 before the B129 fix), with
  `ruff check` and `ruff format --check`. CI at merge: see PR #81. `PROMPT_VERSION` is unchanged
  (no prompt text changed). The engine, the runner, the stream routes, the hearing state and the
  event handlers are unchanged. The 17 new Python tests: 13 written for the filter (three in
  `tests/test_page_data.py`, ten in `tests/test_hearing_page.py`) and four new cases of the
  existing per-file checks, which now also read `partials/speaker_filter.html` and
  `static/js/hearing/filter.js`. The 18 new Node tests (three of them for B129) are in `tests/js/hearing/filter.test.js`.
- The page data gains `filters` (`everyone`, each seat from `case.py`, `judges`), and
  `labels.py` five words. `tests/data/events/page-data.json` and `start-data.json` were
  regenerated with the committed generator (`uv run python tests/make_event_fixtures.py`); the
  diff adds only `filters` and the five words, the event files did not change, and the
  regenerate-and-compare test passes.
- Tests per requirement (OpenSpec change `speaker-filter`):
  - Four group buttons: `test_four_filter_buttons_in_order_everyone_pressed`,
    `test_the_filter_sits_after_the_banners_and_before_the_arguments`,
    `test_every_seat_has_its_filter_word`, `test_the_filters_are_everyone_each_seat_then_judges`,
    `test_every_filter_has_a_word`; Node: exactly one pressed for every choice, an unknown choice
    (`"nope"`, `undefined`, `""`, `null`, `"toString"`, `"judge"`) means Everyone.
  - Each filter shows one group: Node, one test per choice (pressed flag, hidden columns and
    sections), and the view has no key for the status line, banners, count or totals.
  - Filtering keeps every card up to date: Node, the state deeply equal before and after working
    out all four views, in every fixture; half a fixture, Judges, the rest, Everyone gives the
    same card views as the plain replay; a hidden advocate's finish is announced and a click
    adds no announcement.
  - Each side keeps its place: `test_the_right_column_is_pinned_only_on_a_wide_screen` (the pin
    is inside `@media (min-width: 761px)` and nowhere else) and the browser measurements below.
  - A box shown again follows its text: Node, `placeOnShow` (following: end; scrolled up: keep;
    finished while hidden: start; done before hiding: kept, or the end, the same place), three
    cases from a recorded hearing where a following box's speaker stops without finishing while
    hidden (connection lost, hearing stopped, hearing failed: the end, B129), and the paced
    browser checks below.
  - Without JavaScript: `test_the_filter_is_hidden_without_javascript_and_nothing_else_is`, and
    the browser check below.
  - Phone and keyboard: `test_the_filters_look` (wrapping row, `--tap-min` buttons, the pressed
    button filled brass with dark text, a declared contrast pair) and the browser checks below.
- Mutation checks, each run and then reverted:
  - removing `filter_prosecution` from `labels.py` failed two tests;
  - removing `js-reveal`, the `data-seat` hook or the pressed flag from the template each failed
    one test;
  - in `filter.js`: no fallback for an unknown choice, Judges also hiding the rulings,
    `placeOnShow` always "keep", and `filterView` writing into the page data each failed at
    least one test. A version that kept adding to the page data's filter list first made a test
    loop forever (stopped by hand); the tests now loop over a fixed copy, and that mutation fails
    three tests. As a backstop, the CI step that runs the Node tests has a 5-minute limit, since a
    test's own timeout cannot stop a module that loops forever;
  - in `page.css`: the bare `.is-filtered-out` rule (B128), the pin moved out of the media query,
    and a pressed button that is only outlined each failed a test.
- **B128, found in this build:** the first hiding rule was a bare `.is-filtered-out { display:
  none; }`. `.side { display: grid; }` comes later in `page.css` with the same weight, so it won:
  the first screenshots showed both columns under Prosecution. Fixed in this PR with
  `.side.is-filtered-out, .hearing-part.is-filtered-out`, and a test that refuses a bare rule.
  Logged in docs/bug-report.md, confirmed fixed by the review of PR #81.
- Browser checks, headless Chrome over the DevTools protocol, from a scratch launcher outside the
  repo (the real app with the fake client, plus a scratch-only page on the same origin that loads
  a hearing in an iframe and clicks a filter button, for the screenshots):
  - **Scroll-follow, during a paced live hearing** (`DEMO_PACE_S=0.15`), 12 of 12 passed. A
    speaking advocate's box followed its text (gap 0 px); hidden under Judges for 1.5 s, it got
    544 to 704 characters; shown again with Everyone it was at the end (gap 0) and kept
    following (800 characters, gap 0). A box the reader had scrolled to 20 px kept 20 px. All
    four advocates finished while hidden and showed their start (`scrollTop` 0). A finished box
    scrolled to 30 px, hidden and shown again, kept 30 px. While hidden, Chrome reports
    `scrollTop` and `scrollHeight` as 0. With `render.js` from before the fix, 6 of the 12
    failed: the shown-again live box stayed 81 px short of the end and stopped following, and the
    four boxes that finished while hidden stayed where they were (Chrome kept their scroll, but
    nothing sent them to the start).
  - **Layout, at 1280 px**, on a finished hearing, 37 of 37 passed (with the keyboard, phone and
    JavaScript-off checks below). Under Defense, each Defense card's box (top, left, width,
    height) equals its box under Everyone (left 36), and the same for Prosecution (left 648):
    nothing shows in the other column and no card moves. Under Judges the Rulings section starts
    24 px under the filter (filter bottom 428, rulings top 452), with the three judges in one row
    (top 533 each) and the same widths as under Everyone (392 px).
  - **Hover and the pressed look:** hovering an unpressed button turns its border brass
    (`rgb(59, 49, 40)` to `rgb(214, 176, 79)`); the pressed button is `rgb(214, 176, 79)` with
    `rgb(18, 14, 11)` text, the others `rgb(31, 25, 20)` with `rgb(240, 231, 216)` text.
  - **Keyboard:** Tab reaches the first button, the next Tab the next one, Enter chooses it and
    the focus stays, Space chooses the next one; the focused button shows the 3 px brass ring
    (`:focus-visible`). Screenshot kept outside the repo.
  - **At 375 px** (a real 375 px viewport): under each filter the shown cards are in one column,
    no hidden part leaves a gap (16 px between cards; 106 px only between the two sections under
    Everyone), no sideways scroll (scroll width 375); the four buttons wrap onto two rows, all
    fully visible, each 44 px tall.
  - **JavaScript off:** the filter is `visibility: hidden`, the Arguments section sits as far
    below it as with JavaScript (68 px), nothing is filtered and all seven cards show.
- Screenshots (desktop 1280 px; phone 375 px through the iframe and the `sips` crop; a finished
  demo hearing):
  [Prosecution, desktop: the column stays on the right](screenshots/hearing-filter-prosecution-desktop.png),
  [Judges, desktop: the rulings moved up](screenshots/hearing-filter-judges-desktop.png),
  [Prosecution, phone](screenshots/hearing-filter-prosecution-phone.png) and
  [Everyone, phone](screenshots/hearing-filter-everyone-phone.png). The other four (Everyone and
  Defense on desktop, Defense and Judges on the phone) were taken and checked the same way and
  are kept outside the repo.
- **After the review (B129, fixed in this PR):** a box that was following when hidden came back
  short of the end if its speaker stopped without finishing while hidden (the reviewer: 109 px
  short after a lost connection), because `placeOnShow` sent a box to the end only while it was
  still live. Now a box that was following goes to the end unless its speaker finished while
  hidden (then its start, as before); a box the reader scrolled in keeps its place. A stopped or
  failed hearing empties an unfinished card's text, so a lost connection is the case where it
  shows. Node: three new tests built from `finished-multi` (an advocate hidden while speaking,
  ten more text events, then `streamClosed`, `stopped`'s `hearing_stopped` or `auth-failed`'s
  `hearing_failed`), each expecting the end; with the old live-only rule they fail (with the two
  existing cases that expect the end). Headless Chrome, the reviewer's way (`DEMO_PACE_S=0.1`, a
  following box hidden under Judges, the server killed and restarted after 1.5 s, "Connection
  lost", then Everyone): 5 of 5 passed, the box at the end of its text (544 to 784 characters,
  gap 0); with the committed `filter.js` and `render.js` from before the fix the box was 136 px
  short. The 12-check scroll-follow script passed 12 of 12 again.
- **The owner's Safari check, locally on the branch before merge:** passed. The filters on a
  live hearing and on a finished one, each side in its own place (Defense left, Prosecution
  right), the phone width, and Tab with the focus ring were all fine. Not tested in Firefox. The
  check on the live site after this PR's deploy is under "Live checks" (recorded in PR #86).

### Live checks
- **PR #78's live check (the start form), 9 Dec, about 18:30 (UTC+2):** `curl -X POST /hearings`
  on https://verdikt-r1dx.onrender.com returned a hearing id, and its page showed the finished
  hearing. In the owner's normal Safari, Start then Back reset the form, and Start worked again.
- **The cache incident (B125) and its fix:** after the PR #78 deploy, the owner's normal Safari
  showed the new home page with the old `page.css`. Cause and fix (PR #80, `Cache-Control:
  no-cache` on every `/static` reply) are in "Stale static files (#79, PR #80)" above.
- **PR #80's live check, 9 Dec, the owner's normal Safari, cache not emptied:** every static file
  came back 304; `page.css` had `Cache-Control: no-cache` and `cf-cache-status: DYNAMIC`. The
  owner kept screenshots.
- **PR #81's live check, 9 Dec, 20:01 (UTC+2), recorded in PR #86:** done. As the owner
  reported it (issue #82): on the live site, the owner's normal Safari (no Private window, caches
  not emptied) showed the four filter buttons right away on a finished demo hearing, and
  `page.css` returned `Cache-Control: no-cache` and `cf-cache-status: DYNAMIC`. Screenshots:
  [response headers reported by the owner as page.css's](screenshots/hearing-live-check-cache-headers.png)
  and [the four filter buttons on a finished demo hearing](screenshots/hearing-live-check-filters-desktop.png).

## Review
- Mockup PR: the survey compared the draft (made outside the repo) with `case.py`,
  `outputs.py`, `hearing/events.py`, the engine and the runner, and fixed every difference in
  the PR (listed in its description): role lines, judge labels, verdicts, the count and its
  label, the section headings, a "stopped" state, the usage line and the contract table.
- Independent review of PR #69: found B92 (medium: after an `auth` or `credit` failure the
  contract left the failing speaker in "Retrying"; it now shows "Failed", and no card is left
  "Speaking" or "Retrying" when a hearing fails or stops), B93 (minor: a speaker cancelled
  mid-turn does get `attempt_failed` with outcome `cancelled`; only one that never started
  depends on the end), B94 (minor: the "Ruling not given" sample counted two calls for two
  models with a repair each; now four) and B95 (minor: Jon's sample stated a prediction as
  certain; now labeled as his guess). All fixed in PR #69. The re-taken
  screenshots were pixel-identical, so none changed. B12 was moved to #67 in this PR.
- Re-check of PR #69: passed (ready to merge), no new findings. B92-B95 confirmed fixed. B12
  moved to #67; B87 and B91 carried forward to #67.
- Independent review of PR #70: found B96 (medium: a `Last-Event-ID` of more than 4300 digits
  reached `int()`, which refuses it, and gave 500 with a traceback, even before the 404 of an
  unknown id; the header is now capped at 18 digits, so it gets 400), B97 (minor: the
  architecture doc linked to the change's spec, which the archive moves, and said the hearing
  page already shows the usage), B98 (minor: the README said a hearing cannot be run on the live
  site; over the API it now can) and B99 (minor: no test of `/docs`). All four fixed in PR #70,
  awaiting re-check. B12, B87 and B91 were confirmed by this review.
- Re-check of PR #70: confirmed B96-B99 fixed (b4b64bf). For B96, bad headers got 400 for both
  a known and an unknown id, before `int()` and before the id is looked up: through TestClient
  (19 digits, 5000 nines, 4301 zeros, an empty value, `+1`, `-0`, `0x1`, `1_0`, spaces, a tab, a
  newline) and through real uvicorn over a raw socket (19 and 5000 digits, an empty value,
  trailing spaces, non-ASCII digits), with no traceback in the log. 18 nines gives 204 on an
  ended hearing and 404 on an unknown one. With the old regex restored, three tests fail. B12, B87, B91 and B96-B99 are now under "Fixed" in `docs/bug-report.md`. It found
  B100 (minor, docs only: the change's proposal still stated the 400 rule without the 18-digit
  cap). Fixed in PR #70.
- Second re-check of PR #70: passed (ready to merge), no new findings. B100 confirmed fixed
  (14a4615) and moved to "Fixed" in `docs/bug-report.md`.
- Independent review of PR #74: passed (ready to merge), 777 tests. One finding, B102 (low, docs
  only: the roadmap's step 10 row did not link PR #74, and B101's "Found" line named issue #71 as
  the PR). Fixed in PR #74 (8b359a3): the row now links PR #74 like the others, and B101 says
  "build of PR #74 (#71)".
- Re-check of PR #74: passed (ready to merge), no new findings. B102 confirmed fixed and moved to
  "Fixed" in `docs/bug-report.md`.
- Independent review of PR #75: found B104 (the length check let negative lengths through), B105
  (a `<style>` or inline `<script>` in a template escaped the style checks), B106 (this file
  said no bugs were found in the build, and "First to last" measured to the end of the stream),
  B107 (the after phone shot was cut off, and the method was not written down) and B108 (a
  `.DS_Store` failed the page file test on a Mac). All five fixed in PR #75 (652d06f..abc935f).
- Re-check of PR #75: passed (ready to merge), 817 tests. B103-B108 confirmed fixed and moved to
  "Fixed" in `docs/bug-report.md`. One new finding, B109 (an inline event-handler attribute such
  as `onclick=`, or a `javascript:` URL, in a template still escapes the template script and
  `.style` checks): no template has one today, so it is deferred to #68, where the page's
  controls and script arrive.
- Independent review of PR #77: not ready, three minor findings, all fixed in PR #77: B114 (no test for a card still Waiting turning Stopped when a hearing
  ends early, nor for the finished-card guards), B115 (the page also took a speaker's model
  from `attempt_started`, which the spec does not allow; removed after checking that the engine
  runs every attempt on the model it last announced for that speaker, now a pytest over the
  fixtures and two extra hearings) and B116 (docs still called the page's count and usage
  planned).
- Re-check of PR #77: B109-B116 confirmed fixed and moved to "Fixed" in `docs/bug-report.md`.
  It checked reconnecting live through a proxy (above) and found two more: B117 (medium: a
  300-character word in a judge's finished ruling made the page scroll sideways; now
  `overflow-wrap: anywhere` is on `.card`, so every piece of model text inherits it) and B118
  (minor, docs: the mockup's copy of the contract table still said `attempt_started` sets the
  model line). Both fixed in PR #77.
- Second re-check of PR #77: passed (ready to merge), no new findings. B117 and B118 confirmed
  fixed and moved to "Fixed" in `docs/bug-report.md`. 908 pytest and 67 Node tests.
- Independent review of PR #78: not ready, four findings, all fixed in PR #78 (details in the
  start form section above): B119 (Firefox can keep the start button
  disabled after a reload), B120 (the empty alert region was `display: none`), B121 (no test for
  the CSS of the label swap) and B122 (a new try near the end of the page made the button jump).
- Re-check of PR #78: B101 and B119-B122 confirmed fixed and moved to "Fixed" in
  `docs/bug-report.md`. One new finding, B123 (medium, visual: during a new try the empty banner
  was stretched into a tinted box under the button). Fixed in PR #78 with `align-self: start`.
- Second re-check of PR #78: B123 confirmed fixed. One new finding, B124 (low, test coverage: no
  test guarded the B123 fix). Fixed in PR #78 with one line in the banner CSS check and a
  bad sample; with the CSS line removed in a scratch copy the check fails. The owner skipped a
  third re-check because the change was test-only, checked the diff, and approved the PR.
  954 pytest and 104 Node tests.
- Not tested manually: the owner's Safari check of the final fixed version is deferred to the
  live site after merge (Start, then Back), with PR #78's live check in #73's PR. The Firefox
  restore case (B119) was not tested in Firefox, and screen readers were not tested manually;
  both rest on the automated tests and the Chrome checks above.
- Independent review of PR #80: one finding, B127 (low, docs only: this file said main had 955
  pytest tests; it had 954, and the PR adds 17, the 16 in `tests/test_static_files.py` plus the
  name check's new case for `page/static_files.py`). Fixed in PR #80 (dcc6f86), also in the PR
  description.
- Re-check of PR #80: passed (ready to merge). B125 and B127 confirmed fixed and moved to
  "Fixed" in `docs/bug-report.md`; B126 stays open for step 11. 971 pytest and 104 Node tests.
- Not tested manually: no Safari check before merge; PR #80's live check (`cache-control:
  no-cache` on the live CSS and scripts, and the owner's normal-Safari return visit without
  clearing the cache) is recorded in #73's PR.
- Independent review of PR #81: B128 (found in the build) confirmed fixed and moved to "Fixed"
  in `docs/bug-report.md`. One new finding, B129 (low: a box hidden while following its text
  came back short of the end if its speaker stopped without finishing, 109 px after a lost
  connection). Fixed in PR #81 (d8ab767): see "After the review (B129)" above.
- Re-check of PR #81: passed (ready to merge). B129 confirmed fixed and moved to "Fixed" (the
  three new Node tests fail with the old rule, and the box is at the end in headless Chrome after
  a lost connection). One new finding, B130 (low, docs only: "Open items carried forward" still
  said B128 was open until the review confirmed it). Fixed in PR #81's final round, without a
  re-check (owner's decision; the owner checked the diff).

## Open items carried forward
- B100 (the proposal's 400 rule): fixed in PR #70, confirmed by the second re-check.
- The live-site `curl -N` check of PR #70: done on 3 Dec (above); unbuffered delivery still to
  be shown by the live paced check.
- B102 (the roadmap link and B101's wording): fixed in PR #74, confirmed by the re-check.
- The live paced check (events one by one through Render): done on 6 Dec, recorded in PR #75
  (above).
- B103-B108: fixed in PR #75, confirmed by the re-check.
- B109 (inline event handlers and `javascript:` URLs in templates must fail the template
  checks): fixed in PR #77, confirmed by the re-check.
- B101 (the mockup's fixed 60-second wait) and B119-B122 (the review of PR #78): fixed in
  PR #78, confirmed by the re-check.
- B123 (the stretched empty banner during a new try): fixed in PR #78, confirmed by the second
  re-check.
- B124 (no test for the B123 fix): fixed in PR #78 (test only), no third re-check (owner's
  decision).
- The owner's Safari check of PR #78's final version (Start, then Back): done on the live site,
  9 Dec, recorded in "Live checks" above.
- The 15 s keep-alive check on the live site: step 13.
- The screenshot of a real hearing for the README (B41): added in PR #77 (a finished demo
  hearing).
- B110-B118: fixed in PR #77, confirmed by the re-checks.
- PR #77's live check (the hearing page on the live site, `/hearings/nope` included): recorded
  in PR #78 (above).
- PR #78's live check (the start form on the live site: a start, then the hearing page): done,
  recorded in "Live checks" above.
- B125 (stale static files after a deploy) and B127 (the wrong test count for main): fixed in
  PR #80, confirmed by the re-check.
- PR #80's live check (`cache-control` on the live CSS and scripts, and the owner's normal-Safari
  return visit without clearing the cache): done, recorded in "Live checks" above.
- B128 (the hidden side column still showed): fixed in PR #81, confirmed by the review of
  PR #81.
- B129 (a box hidden while following came back short of the end if its speaker stopped without
  finishing): fixed in PR #81, confirmed by the re-check of PR #81.
- B130 (this list still called B128 open): fixed in PR #81's final round, no re-check (owner's
  decision; the owner checked the diff).
- PR #81's live check (the new look in a normal Safari right after the deploy): done, recorded
  in PR #86 ("Live checks" above).
- B126 (HEAD gets 405 on the pages and `/healthz`): open, fix at step 11.
- A finished advocate argument in labeled parts, like the rulings: the planned follow-up
  "Advocate arguments in labeled parts".
