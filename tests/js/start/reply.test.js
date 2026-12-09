// reply.js: the start form's rules (page spec, #76). Pure, so no fake page is needed; the words
// are the real ones, from the start data fixture (made from labels.py).
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

import {
  START_TIMEOUT_MS,
  begin,
  failed,
  finish,
  outcome,
  pageShown,
  retrySeconds,
  startState,
  takeRequests,
  view,
} from "../../../src/verdikt/static/js/start/reply.js";

const HERE = dirname(fileURLToPath(import.meta.url));
const SOURCE = join(HERE, "..", "..", "..", "src", "verdikt", "static", "js", "start", "reply.js");
const DATA = join(HERE, "..", "..", "data", "events", "start-data.json");
const words = JSON.parse(readFileSync(DATA, "utf8")).words;

const HEX = "0123456789abcdef0123456789abcdef";
const GOOD = `/hearings/${HEX}`;
const BUSY_SOON = words.start_busy_soon;

// A state with a start begun, and its token.
function started() {
  const state = startState();
  const token = begin(state);
  return { state, token };
}

// The banner text after a start that ended with this reply.
function bannerFor(status, retryAfter = null, body = undefined) {
  const { state, token } = started();
  finish(state, token, outcome(status, retryAfter, body));
  return view(state, words).banner;
}

// --- No browser in the rules -----------------------------------------------------------------

test("reply.js names no browser object", () => {
  const code = readFileSync(SOURCE, "utf8")
    .replace(/\/\*[\s\S]*?\*\//g, "")
    .replace(/(^|\s)\/\/.*$/gm, "$1");
  assert.deepEqual(code.match(/\b(document|window|fetch|location|navigator)\b/g) ?? [], []);
});

// --- Only one start request at a time ----------------------------------------------------------

test("a second submit is refused", () => {
  const state = startState();

  assert.equal(begin(state), 1);
  assert.equal(begin(state), null);
});

test("the in-flight view", () => {
  const { state } = started();

  assert.deepEqual(view(state, words), {
    disabled: true,
    busy: true,
    label: words.starting,
    status: words.starting,
    banner: null,
    oldBanner: null,
    focus: false,
    scroll: false,
  });
});

test("the idle view before any start", () => {
  const shown = view(startState(), words);

  assert.equal(shown.disabled, false);
  assert.equal(shown.label, words.start_button);
  assert.equal(shown.status, "");
  assert.equal(shown.banner, null);
});

// --- A started hearing opens its page --------------------------------------------------------

test("a good reply", () => {
  assert.deepEqual(outcome(201, null, { id: HEX, url: GOOD }), { go: GOOD });

  const { state, token } = started();
  assert.equal(finish(state, token, outcome(201, null, { url: GOOD })), GOOD);
  assert.equal(view(state, words).disabled, true, "stays in flight until the page is left");
});

test("a bad page URL", () => {
  const bad = [
    {},
    { url: null },
    { url: "/x" },
    { url: `//evil.example/hearings/${HEX}` },
    { url: `https://evil.example/hearings/${HEX}` },
    { url: "/hearings/../x" },
    { url: `/hearings/${HEX.toUpperCase()}` },
    { url: `/hearings/${HEX.slice(1)}` },
    { url: `/hearings/${HEX}/events` },
  ];
  for (const body of bad) {
    assert.deepEqual(outcome(201, null, body), { banner: "error" }, JSON.stringify(body));
    assert.equal(bannerFor(201, null, body), words.start_error);
  }
});

test("a body that is not JSON", () => {
  assert.deepEqual(outcome(201, null, undefined), { banner: "error" });
  assert.deepEqual(outcome(201, null, null), { banner: "error" });
  assert.deepEqual(outcome(201, null, "/hearings/" + HEX), { banner: "error" });
});

// --- A refused or failed start shows a banner --------------------------------------------------

test("each status has its banner", () => {
  assert.equal(bannerFor(503), BUSY_SOON);
  assert.equal(bannerFor(403), words.start_demo_only);
  assert.equal(bannerFor(500), words.start_setup_failed);
  for (const status of [422, 404, 502]) assert.equal(bannerFor(status), words.start_error);
});

test("a network failure, by a rejection or a timeout", () => {
  // main.js calls failed() for any rejected request: a network error or the timeout's abort.
  const { state, token } = started();

  assert.equal(failed(state, token), null);
  assert.equal(view(state, words).banner, words.start_network);
});

test("the server's message is never shown", () => {
  const body = { detail: "SECRET from the server" };
  for (const status of [503, 403, 500]) {
    const { state, token } = started();
    finish(state, token, outcome(status, "30", body));
    const shown = JSON.stringify(view(state, words));
    assert.ok(!shown.includes("SECRET"), String(status));
  }
});

// --- The busy banner's wait comes from Retry-After ---------------------------------------------

test("a usable wait", () => {
  const sentence = (n) => words.start_busy.replace("{seconds}", String(n));

  assert.equal(bannerFor(503, "30"), sentence(30));
  assert.equal(bannerFor(503, "3600"), sentence(3600));
  assert.equal(bannerFor(503, "030"), sentence(30));
  assert.equal(bannerFor(503, "1"), words.start_busy_one);
  assert.equal(retrySeconds("30"), 30);
});

test("an unusable wait", () => {
  const bad = [null, undefined, "", "0", "3601", "30.0", " 30", "-5", "1e3", "+30"];
  bad.push("Wed, 21 Oct 2026 07:28:00 GMT");
  for (const header of bad) {
    assert.equal(retrySeconds(header), null, JSON.stringify(header));
    assert.equal(bannerFor(503, header), BUSY_SOON, JSON.stringify(header));
  }
  assert.ok(!/\d/.test(BUSY_SOON), "names no number");
});

// --- After a banner the button is ready and has focus ------------------------------------------

test("ready again after any banner", () => {
  for (const status of [503, 403, 500, 422]) {
    const { state, token } = started();
    finish(state, token, outcome(status, null, undefined));
    const shown = view(state, words);
    assert.equal(shown.disabled, false);
    assert.equal(shown.label, words.start_button);
    assert.equal(shown.status, "");
    assert.ok(shown.banner);
    assert.equal(shown.focus, true);
    assert.equal(shown.scroll, true);

    takeRequests(state);
    assert.equal(view(state, words).focus, false, "the focus request is read once");
    assert.equal(view(state, words).scroll, false, "the scroll request is read once");
    assert.ok(view(state, words).banner, "the banner stays");
  }
});

test("a new try hides the old banner", () => {
  const { state, token } = started();
  finish(state, token, outcome(503, "30", undefined));

  assert.equal(begin(state), 2);
  const shown = view(state, words);
  assert.equal(shown.banner, null);
  // Hidden, not gone: the old words stay in the hidden copy, which keeps the space (B122).
  assert.equal(shown.oldBanner, words.start_busy.replace("{seconds}", "30"));
});

test("the next banner takes the old banner's place", () => {
  const { state, token } = started();
  finish(state, token, outcome(503, null, undefined));
  const second = begin(state);
  finish(state, second, outcome(403, null, undefined));

  const shown = view(state, words);
  assert.equal(shown.banner, words.start_demo_only);
  assert.equal(shown.oldBanner, null);
});

// --- A start request that never answers times out ---------------------------------------------

test("the timeout length", () => {
  assert.equal(START_TIMEOUT_MS, 60000);
});

test("a timeout is a network failure, and the button is ready again", () => {
  const { state, token } = started();
  failed(state, token);
  const shown = view(state, words);

  assert.equal(shown.banner, words.start_network);
  assert.equal(shown.disabled, false);
});

// --- Coming back to the home page resets the form ----------------------------------------------

test("Back after a start", () => {
  const { state } = started();
  pageShown(state, true);
  const shown = view(state, words);

  assert.equal(state.current, null);
  assert.equal(shown.disabled, false);
  assert.equal(shown.label, words.start_button);
  assert.equal(shown.banner, null);
  assert.equal(shown.status, "");
  assert.notEqual(begin(state), null, "a new start can begin");
});

test("Back after a banner clears it", () => {
  const { state, token } = started();
  finish(state, token, outcome(500, null, undefined));
  begin(state);
  pageShown(state, true);

  assert.equal(view(state, words).banner, null);
  assert.equal(view(state, words).oldBanner, null);
});

test("a first load", () => {
  const { state } = started();
  const before = structuredClone(state);
  pageShown(state, false);

  assert.deepEqual(state, before);
});

test("a late reply after the reset is ignored", () => {
  for (const result of [outcome(201, null, { url: GOOD }), outcome(503, "30", undefined)]) {
    const { state, token } = started();
    pageShown(state, true);

    assert.equal(finish(state, token, result), null, "no navigation");
    assert.equal(view(state, words).banner, null);
    assert.equal(state.current, null);
  }
  const { state, token } = started();
  pageShown(state, true);
  failed(state, token);
  assert.equal(view(state, words).banner, null);
});

test("a late reply during a newer start is ignored", () => {
  const { state, token: first } = started();
  pageShown(state, true);
  const second = begin(state);

  assert.notEqual(second, first);
  assert.equal(finish(state, first, outcome(201, null, { url: GOOD })), null);
  finish(state, first, outcome(503, "30", undefined));
  assert.equal(view(state, words).disabled, true, "the second start is still in flight");
  assert.equal(view(state, words).banner, null);

  finish(state, second, outcome(403, null, undefined));
  assert.equal(view(state, words).banner, words.start_demo_only);
});
