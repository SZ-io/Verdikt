// main.js against a fake page, a fake request function and a fake timeout (page spec, #76, #109):
// "The page's script applies the start rules" and "A failed start's banner is in view".
// Nothing waits for real: the test settles each request when it chooses.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

import { startForms } from "../../../src/verdikt/static/js/start/main.js";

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
    this.dataset = {};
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

// The selector's attribute and value: [data-field="button"] -> ["field", "button"].
const parse = (selector) => /^\[data-(\w+)(?:="([\w-]+)")?\]$/.exec(selector).slice(1);

function fakeForm(kind, page, restored) {
  const form = new FakeElement(`${kind} form`, page);
  const parts = {};
  for (const name of ["button", "banner", "old-banner", "status"]) {
    parts[name] = new FakeElement(kind === "real" ? name : `${kind} ${name}`, page);
  }
  form.querySelector = (selector) => parts[parse(selector)[1]];
  form.elements = {};
  parts.button.classes.add("js-reveal");
  if (restored) {
    parts.button.disabled = true;
    parts.button.classes.add("is-busy");
    parts.status.textContent = words.starting;
    parts.banner.textContent = words.start_network;
    parts["old-banner"].textContent = words.start_error;
  }
  return { form, ...parts, oldBanner: parts["old-banner"] };
}

// A page with both start forms and the real box, a window, a request function whose replies the
// test settles, a navigation that only records, and a timeout that the test fires. `restored`
// starts the page as a browser might restore it on a reload (Firefox keeps a disabled button,
// B119). `notOpen` is the server's word that there is no key. The real form's parts are at the top
// of the result, the other form's in `offline`; the state requests are in `checks`, apart from
// the starts in `requests`.
function page({ mode = "multi", restored = false, notOpen = false } = {}) {
  const page = { activeElement: null, log: [] };
  const real = fakeForm("real", page, restored);
  const offline = fakeForm("offline", page, restored);
  real.form.elements.mode = { value: mode };
  const box = {};
  for (const name of ["real-box", "modes", "real-line"]) box[name] = new FakeElement(name, page);
  const texts = ["checking", "open", "budget", "not_open", "unchecked"].map((name) => {
    const text = new FakeElement(`text ${name}`, page);
    text.dataset.real = name;
    return text;
  });
  const data = { ...startData, real_not_open: notOpen };
  const doc = {
    getElementById: (id) => (id === "page-data" ? { textContent: JSON.stringify(data) } : null),
    querySelector: (selector) => {
      const [name, value] = parse(selector);
      return name === "start" ? { real, offline }[value].form : box[value];
    },
    querySelectorAll: (selector) => (parse(selector)[0] === "real" ? texts : []),
  };
  const win = new FakeElement("window", page);
  const requests = [];
  const checks = [];
  const request = (url, init) =>
    new Promise((resolve, reject) => {
      (url === "/real-hearings" ? checks : requests).push({ url, init, resolve, reject });
      init.signal?.addEventListener("abort", () => reject(init.signal.reason));
    });
  const assigned = [];
  const timeouts = [];
  const timeout = (ms) => {
    const controller = new AbortController();
    timeouts.push({ ms, controller });
    return controller.signal;
  };
  startForms({ doc, win, request, assign: (url) => assigned.push(url), timeout });
  const shownTexts = () => texts.filter((x) => x.classes.has("is-shown")).map((x) => x.dataset.real);
  return {
    ...real,
    offline,
    box: box["real-box"],
    modes: box.modes,
    line: box["real-line"],
    shownTexts,
    page,
    win,
    requests,
    checks,
    assigned,
    timeouts,
  };
}

// The page once the server has said that real hearings are open.
async function setup(options) {
  const f = page(options);
  await open(f);
  return f;
}

async function open(f) {
  f.checks.at(-1).resolve(reply(200, { body: { state: "open" } }));
  await settle();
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

test("the button is shown once the script runs", async () => {
  const f = await setup();

  assert.equal(f.button.classList.contains("js-reveal"), false);
});

test("a first load writes the idle view over a restored state", async () => {
  const f = await setup({ restored: true });

  assertIdle(f);
  assert.equal(f.banner.textContent, "");
  assert.equal(f.oldBanner.textContent, "");
  assert.deepEqual(f.page.log, [], "no focus and no scroll on a first load");
});

test("one request for two submits", async () => {
  const f = await setup({ mode: "single" });
  const first = submit(f.form);
  const second = submit(f.form);

  assert.equal(f.requests.length, 1);
  const { url, init } = f.requests[0];
  assert.equal(url, "/hearings");
  assert.equal(init.method, "POST");
  assert.equal(init.headers["Content-Type"], "application/json");
  assert.deepEqual(JSON.parse(init.body), { kind: "real", mode: "single" });
  assert.ok(first.defaultPrevented && second.defaultPrevented);
});

test("the page while in flight", async () => {
  const f = await setup();
  submit(f.form);

  assertInFlight(f);
  assert.equal(f.banner.textContent, "");
});

test("the page after a banner", async () => {
  const cases = [
    [reply(503, { retryAfter: "30" }), words.start_busy.replace("{seconds}", "30")],
    [reply(403), words.start_error],
    [reply(500), words.start_setup_failed],
    [new TypeError("Failed to fetch"), words.start_network],
  ];
  for (const [answer, text] of cases) {
    const f = await setup();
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
  const f = await setup();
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
  assert.equal(f.banner.textContent, words.start_error);
  assert.equal(f.oldBanner.textContent, "", "the new banner takes its place");
});

test("the timeout", async () => {
  const f = await setup();
  submit(f.form);

  assert.deepEqual(f.timeouts.map((t) => t.ms), [10000, 60000]); // the state request, the start
  assert.equal(f.requests[0].init.signal, f.timeouts[1].controller.signal);

  f.timeouts[1].controller.abort(new DOMException("timed out", "TimeoutError"));
  await settle();
  assert.equal(f.banner.textContent, words.start_network);
  assertIdle(f);
});

test("navigation only for a good page URL", async () => {
  const good = await setup();
  submit(good.form);
  good.requests[0].resolve(reply(201, { body: { id: "x", url: GOOD } }));
  await settle();
  assert.deepEqual(good.assigned, [GOOD]);
  assert.equal(good.banner.textContent, "");

  for (const body of [{ url: "//evil.example/x" }, undefined]) {
    const bad = await setup();
    submit(bad.form);
    bad.requests[0].resolve(reply(201, { body }));
    await settle();
    assert.deepEqual(bad.assigned, []);
    assert.equal(bad.banner.textContent, words.start_error);
  }
});

test("Back resets the page; a first load changes nothing", async () => {
  const back = await setup();
  submit(back.form);
  back.win.dispatch("pageshow", { persisted: true });
  assertIdle(back.offline);
  assert.equal(back.checks.length, 2, "the real box asks again");
  assert.deepEqual(back.shownTexts(), ["checking"]);
  assert.equal(back.button.disabled, true);
  await open(back);
  assertIdle(back);
  assert.equal(back.banner.textContent, "");

  const first = await setup();
  submit(first.form);
  first.win.dispatch("pageshow", { persisted: false });
  assertInFlight(first);
  assert.equal(first.checks.length, 1);
});

test("Back clears a banner", async () => {
  const f = await setup();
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
    const f = await setup();
    submit(f.form);
    f.win.dispatch("pageshow", { persisted: true });
    await open(f);
    settleIt(f.requests[0]);
    await settle();

    assert.deepEqual(f.assigned, []);
    assert.equal(f.banner.textContent, "");
    assertIdle(f);
  }
});

test("a late reply during a newer start is ignored", async () => {
  const f = await setup();
  submit(f.form);
  f.win.dispatch("pageshow", { persisted: true });
  await open(f);
  submit(f.form);
  f.requests[0].resolve(reply(201, { body: { url: GOOD } }));
  await settle();

  assert.deepEqual(f.assigned, []);
  assertInFlight(f);
  f.requests[1].resolve(reply(403));
  await settle();
  assert.equal(f.banner.textContent, words.start_error);
});

// --- A failed start's banner is in view ------------------------------------------------------

test("a failed start scrolls the banner into view, after the focus", async () => {
  const f = await setup();
  submit(f.form);
  f.requests[0].resolve(reply(503));
  await settle();

  assert.deepEqual(f.banner.scrolls, [{ block: "nearest" }]);
  assert.deepEqual(f.page.log, ["focus button", "scroll banner"]);
});

test("no scroll without a banner", async () => {
  const f = await setup();
  submit(f.form);
  assert.deepEqual(f.page.log, [], "nothing while in flight");

  f.requests[0].resolve(reply(201, { body: { url: GOOD } }));
  await settle();
  assert.deepEqual(f.page.log, [], "nothing for a good start");
});

test("the focus and scroll happen once, not on every render", async () => {
  // A late reply to an older request still renders the page; it must not move the focus or
  // scroll again.
  const f = await setup();
  submit(f.form);
  f.win.dispatch("pageshow", { persisted: true });
  await open(f);
  submit(f.form);
  f.requests[1].resolve(reply(500));
  await settle();
  assert.deepEqual(f.page.log, ["focus button", "scroll banner"]);

  f.requests[0].reject(new TypeError("Failed to fetch"));
  await settle();
  assert.deepEqual(f.page.log, ["focus button", "scroll banner"]);
  assert.equal(f.banner.textContent, words.start_setup_failed);
});

// --- The offline form (#109) -------------------------------------------------------------------

test("the offline form starts an offline hearing, whatever the real box says", async () => {
  const checking = page();
  const closed = page();
  closed.checks[0].resolve(reply(200, { body: { state: "budget" } }));
  await settle();
  const noKey = page({ notOpen: true });

  for (const f of [checking, closed, noKey]) {
    assertIdle(f.offline);
    assert.equal(f.offline.button.classList.contains("js-reveal"), false);
    assert.ok(submit(f.offline.form).defaultPrevented);
    assert.deepEqual(JSON.parse(f.requests[0].init.body), { kind: "offline" });
    assertInFlight(f.offline);

    f.requests[0].resolve(reply(201, { body: { id: "x", url: GOOD } }));
    await settle();
    assert.deepEqual(f.assigned, [GOOD]);
  }
});

test("one request for the two forms", async () => {
  for (const [first, second] of [["real", "offline"], ["offline", "real"]]) {
    const f = await setup();
    const forms = { real: f, offline: f.offline };
    submit(forms[first].form);
    const ignored = submit(forms[second].form);

    assert.equal(f.requests.length, 1);
    assert.equal(JSON.parse(f.requests[0].init.body).kind, first);
    assert.ok(ignored.defaultPrevented);
    assertInFlight(forms[first]);
    assertIdle(forms[second]);
  }
});

test("a failed offline start shows its banner in its own form", async () => {
  const f = await setup();
  submit(f.offline.form);
  f.requests[0].resolve(reply(503, { retryAfter: "30" }));
  await settle();

  assert.equal(f.offline.banner.textContent, words.start_busy.replace("{seconds}", "30"));
  assert.equal(f.banner.textContent, "");
  assert.deepEqual(f.page.log, ["focus offline button", "scroll offline banner"]);
});

// --- The real box (#109) -------------------------------------------------------------------------

test("while checking: the choices are on, the button is off, the line says so", () => {
  const f = page();

  assert.equal(f.checks.length, 1);
  assert.equal(f.checks[0].init.method, undefined); // a plain GET
  assert.equal(f.timeouts[0].ms, 10000);
  assert.deepEqual(f.shownTexts(), ["checking"]);
  assert.equal(f.modes.disabled, false);
  assert.equal(f.button.disabled, true);
  assert.equal(f.box.classes.has("is-closed"), false);
  submit(f.form);
  assert.equal(f.requests.length, 0);
});

test("open: the choices and the button are on", async () => {
  const f = await setup();

  assert.deepEqual(f.shownTexts(), ["open"]);
  assert.equal(f.modes.disabled, false);
  assert.equal(f.button.disabled, false);
  assert.equal(f.box.classes.has("is-closed"), false);
});

function assertClosed(f, reason) {
  assert.deepEqual(f.shownTexts(), [reason]);
  assert.equal(f.modes.disabled, true);
  assert.equal(f.button.disabled, true);
  assert.equal(f.box.classes.has("is-closed"), true);
}

test("each reason closes the box, and takes no focus on a load", async () => {
  for (const reason of ["budget", "not_open", "unchecked"]) {
    const f = page();
    f.checks[0].resolve(reply(200, { body: { state: reason } }));
    await settle();

    assertClosed(f, reason);
    assert.deepEqual(f.page.log, []);
  }
});

test("no usable answer is 'can't check'", async () => {
  for (const settleIt of [
    (f) => f.checks[0].reject(new TypeError("Failed to fetch")),
    (f) => f.timeouts[0].controller.abort(new DOMException("timed out", "TimeoutError")),
    (f) => f.checks[0].resolve(reply(500, { body: { state: "open" } })),
    (f) => f.checks[0].resolve(reply(200)),
    (f) => f.checks[0].resolve(reply(200, { body: { state: "maybe" } })),
  ]) {
    const f = page();
    settleIt(f);
    await settle();
    assertClosed(f, "unchecked");
  }
});

test("with no key nothing is asked, on a load or after Back", () => {
  const f = page({ notOpen: true });
  f.win.dispatch("pageshow", { persisted: true });

  assert.equal(f.checks.length, 0);
  assertClosed(f, "not_open");
  assertIdle(f.offline);
});

test("a start refused with a reason moves the focus to the reason", async () => {
  const f = await setup();
  submit(f.form);
  f.requests[0].resolve(reply(403, { body: { detail: { reason: "budget" } } }));
  await settle();

  assertClosed(f, "budget");
  assert.equal(f.status.textContent, "");
  assert.equal(f.banner.textContent, "");
  assert.equal(f.page.activeElement, f.line);
  assert.deepEqual(f.page.log, ["focus real-line", "scroll real-line"]);
  assert.deepEqual(f.line.scrolls, [{ block: "nearest" }]);
});

test("a late answer to the first state request is ignored after Back", async () => {
  const f = page();
  f.win.dispatch("pageshow", { persisted: true });
  f.checks[0].resolve(reply(200, { body: { state: "budget" } }));
  await settle();
  assert.deepEqual(f.shownTexts(), ["checking"]);

  await open(f);
  assert.deepEqual(f.shownTexts(), ["open"]);
});
