// main.js against a fake page, a fake request function and a fake timeout (page spec, #76):
// "The page's script applies the start rules" and "A failed start's banner is in view".
// Nothing waits for real: the test settles each request when it chooses.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

import { startForm } from "../../../src/verdikt/static/js/start/main.js";

const HERE = dirname(fileURLToPath(import.meta.url));
const startData = JSON.parse(
  readFileSync(join(HERE, "..", "..", "data", "events", "start-data.json"), "utf8"),
);
const words = startData.words;
const GOOD = "/hearings/0123456789abcdef0123456789abcdef";

// --- The fakes ---------------------------------------------------------------------------------

class FakeElement {
  constructor(name, page) {
    this.name = name;
    this.page = page;
    this.textContent = "";
    this.disabled = false;
    this.listeners = {};
    this.scrolls = [];
    const classes = new Set();
    this.classes = classes;
    this.classList = {
      add: (c) => classes.add(c),
      remove: (c) => classes.delete(c),
      contains: (c) => classes.has(c),
      toggle: (c, force) => (force ? classes.add(c) : classes.delete(c), force),
    };
  }

  addEventListener(type, listener) {
    (this.listeners[type] ??= []).push(listener);
  }

  dispatch(type, event) {
    for (const listener of this.listeners[type] ?? []) listener(event);
  }

  focus() {
    this.page.activeElement = this;
    this.page.log.push(`focus ${this.name}`);
  }

  scrollIntoView(options) {
    this.scrolls.push(options);
    this.page.log.push(`scroll ${this.name}`);
  }
}

// A page with the start form's parts, a window, a request function whose replies the test
// settles, a navigation that only records, and a timeout that the test fires. `restored` starts
// the page as a browser might restore it on a reload (Firefox keeps a disabled button, B119).
function setup({ mode = "multi", restored = false } = {}) {
  const page = { activeElement: null, log: [] };
  const parts = {};
  for (const name of ["form", "button", "banner", "old-banner", "status"]) {
    parts[name] = new FakeElement(name, page);
  }
  parts.button.classes.add("js-reveal");
  if (restored) {
    parts.button.disabled = true;
    parts.button.classes.add("is-busy");
    parts.status.textContent = words.starting;
    parts.banner.textContent = words.start_network;
    parts["old-banner"].textContent = words.start_error;
  }
  parts.form.elements = { mode: { value: mode } };
  const doc = {
    getElementById: (id) => (id === "page-data" ? { textContent: JSON.stringify(startData) } : null),
    querySelector: (selector) => parts[/^\[data-field="([\w-]+)"\]$/.exec(selector)[1]],
  };
  const win = new FakeElement("window", page);
  const requests = [];
  const request = (url, init) =>
    new Promise((resolve, reject) => {
      requests.push({ url, init, resolve, reject });
      init.signal?.addEventListener("abort", () => reject(init.signal.reason));
    });
  const assigned = [];
  const timeouts = [];
  const timeout = (ms) => {
    const controller = new AbortController();
    timeouts.push({ ms, controller });
    return controller.signal;
  };
  startForm({ doc, win, request, assign: (url) => assigned.push(url), timeout });
  return { ...parts, oldBanner: parts["old-banner"], page, win, requests, assigned, timeouts };
}

function submit(form) {
  const event = { defaultPrevented: false, preventDefault: () => (event.defaultPrevented = true) };
  form.dispatch("submit", event);
  return event;
}

const reply = (status, { retryAfter = null, body } = {}) => ({
  status,
  headers: { get: (name) => (name === "Retry-After" ? retryAfter : null) },
  json: async () => {
    if (body === undefined) throw new SyntaxError("not JSON");
    return body;
  },
});

// Let the page's promise chain run (the request, then its JSON).
const settle = () => new Promise((done) => setImmediate(done));

function assertIdle(f) {
  assert.equal(f.button.disabled, false);
  assert.equal(f.button.classList.contains("is-busy"), false);
  assert.equal(f.status.textContent, "");
}

function assertInFlight(f) {
  assert.equal(f.button.disabled, true);
  assert.equal(f.button.classList.contains("is-busy"), true);
  assert.equal(f.status.textContent, words.starting);
}

// --- The script ---------------------------------------------------------------------------------

test("the button is shown once the script runs", () => {
  const f = setup();

  assert.equal(f.button.classList.contains("js-reveal"), false);
});

test("a first load writes the idle view over a restored state", () => {
  const f = setup({ restored: true });

  assertIdle(f);
  assert.equal(f.banner.textContent, "");
  assert.equal(f.oldBanner.textContent, "");
  assert.deepEqual(f.page.log, [], "no focus and no scroll on a first load");
});

test("one request for two submits", () => {
  const f = setup({ mode: "single" });
  const first = submit(f.form);
  const second = submit(f.form);

  assert.equal(f.requests.length, 1);
  const { url, init } = f.requests[0];
  assert.equal(url, "/hearings");
  assert.equal(init.method, "POST");
  assert.equal(init.headers["Content-Type"], "application/json");
  assert.deepEqual(JSON.parse(init.body), { mode: "single" });
  assert.ok(first.defaultPrevented && second.defaultPrevented);
});

test("the page while in flight", () => {
  const f = setup();
  submit(f.form);

  assertInFlight(f);
  assert.equal(f.banner.textContent, "");
});

test("the page after a banner", async () => {
  const cases = [
    [reply(503, { retryAfter: "30" }), words.start_busy.replace("{seconds}", "30")],
    [reply(403), words.start_demo_only],
    [reply(500), words.start_setup_failed],
    [new TypeError("Failed to fetch"), words.start_network],
  ];
  for (const [answer, text] of cases) {
    const f = setup();
    submit(f.form);
    if (answer instanceof Error) f.requests[0].reject(answer);
    else f.requests[0].resolve(answer);
    await settle();

    assertIdle(f);
    assert.equal(f.page.activeElement, f.button, text);
    assert.equal(f.banner.textContent, text);
  }
});

test("a new try clears the banner", async () => {
  const f = setup();
  submit(f.form);
  f.requests[0].resolve(reply(500));
  await settle();
  assert.equal(f.banner.textContent, words.start_setup_failed);

  submit(f.form);
  assert.equal(f.requests.length, 2);
  assert.equal(f.banner.textContent, "");
  assert.equal(f.oldBanner.textContent, words.start_setup_failed, "hidden, keeping its space");
  assertInFlight(f);

  f.requests[1].resolve(reply(403));
  await settle();
  assert.equal(f.banner.textContent, words.start_demo_only);
  assert.equal(f.oldBanner.textContent, "", "the new banner takes its place");
});

test("the timeout", async () => {
  const f = setup();
  submit(f.form);

  assert.equal(f.timeouts.length, 1);
  assert.equal(f.timeouts[0].ms, 60000);
  assert.equal(f.requests[0].init.signal, f.timeouts[0].controller.signal);

  f.timeouts[0].controller.abort(new DOMException("timed out", "TimeoutError"));
  await settle();
  assert.equal(f.banner.textContent, words.start_network);
  assertIdle(f);
});

test("navigation only for a good page URL", async () => {
  const good = setup();
  submit(good.form);
  good.requests[0].resolve(reply(201, { body: { id: "x", url: GOOD } }));
  await settle();
  assert.deepEqual(good.assigned, [GOOD]);
  assert.equal(good.banner.textContent, "");

  for (const body of [{ url: "//evil.example/x" }, undefined]) {
    const bad = setup();
    submit(bad.form);
    bad.requests[0].resolve(reply(201, { body }));
    await settle();
    assert.deepEqual(bad.assigned, []);
    assert.equal(bad.banner.textContent, words.start_error);
  }
});

test("Back resets the page; a first load changes nothing", async () => {
  const back = setup();
  submit(back.form);
  back.win.dispatch("pageshow", { persisted: true });
  assertIdle(back);
  assert.equal(back.banner.textContent, "");

  const first = setup();
  submit(first.form);
  first.win.dispatch("pageshow", { persisted: false });
  assertInFlight(first);
});

test("Back clears a banner", async () => {
  const f = setup();
  submit(f.form);
  f.requests[0].resolve(reply(403));
  await settle();
  submit(f.form);
  f.win.dispatch("pageshow", { persisted: true });

  assert.equal(f.banner.textContent, "");
  assert.equal(f.oldBanner.textContent, "");
});

test("a late reply after Back is ignored", async () => {
  for (const settleIt of [
    (r) => r.resolve(reply(201, { body: { url: GOOD } })),
    (r) => r.resolve(reply(503, { retryAfter: "30" })),
    (r) => r.reject(new TypeError("Failed to fetch")),
  ]) {
    const f = setup();
    submit(f.form);
    f.win.dispatch("pageshow", { persisted: true });
    settleIt(f.requests[0]);
    await settle();

    assert.deepEqual(f.assigned, []);
    assert.equal(f.banner.textContent, "");
    assertIdle(f);
  }
});

test("a late reply during a newer start is ignored", async () => {
  const f = setup();
  submit(f.form);
  f.win.dispatch("pageshow", { persisted: true });
  submit(f.form);
  f.requests[0].resolve(reply(201, { body: { url: GOOD } }));
  await settle();

  assert.deepEqual(f.assigned, []);
  assertInFlight(f);
  f.requests[1].resolve(reply(403));
  await settle();
  assert.equal(f.banner.textContent, words.start_demo_only);
});

// --- A failed start's banner is in view ------------------------------------------------------

test("a failed start scrolls the banner into view, after the focus", async () => {
  const f = setup();
  submit(f.form);
  f.requests[0].resolve(reply(503));
  await settle();

  assert.deepEqual(f.banner.scrolls, [{ block: "nearest" }]);
  assert.deepEqual(f.page.log, ["focus button", "scroll banner"]);
});

test("no scroll without a banner", async () => {
  const f = setup();
  submit(f.form);
  assert.deepEqual(f.page.log, [], "nothing while in flight");

  f.requests[0].resolve(reply(201, { body: { url: GOOD } }));
  await settle();
  assert.deepEqual(f.page.log, [], "nothing for a good start");
});

test("the focus and scroll happen once, not on every render", async () => {
  // A late reply to an older request still renders the page; it must not move the focus or
  // scroll again.
  const f = setup();
  submit(f.form);
  f.win.dispatch("pageshow", { persisted: true });
  submit(f.form);
  f.requests[1].resolve(reply(500));
  await settle();
  assert.deepEqual(f.page.log, ["focus button", "scroll banner"]);

  f.requests[0].reject(new TypeError("Failed to fetch"));
  await settle();
  assert.deepEqual(f.page.log, ["focus button", "scroll banner"]);
  assert.equal(f.banner.textContent, words.start_setup_failed);
});
