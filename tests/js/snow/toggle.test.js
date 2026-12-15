import assert from "node:assert/strict";
import { test } from "node:test";
import { STORAGE_KEY } from "../../../src/verdikt/static/js/snow/preference.js";
import { applySnow, browserStorage, setupSnowToggle } from "../../../src/verdikt/static/js/snow/toggle.js";

// The snow button (#99) on a fake page: the class on <html>, aria-pressed, the button shown, a
// click that flips and saves, storage that throws, and a page back from the back-forward cache.

function fakePage({ withButton = true } = {}) {
  const classes = new Set();
  const listeners = {};
  const button = {
    hidden: true,
    attributes: { "aria-pressed": "true" },
    setAttribute(name, value) {
      this.attributes[name] = value;
    },
    addEventListener(type, handler) {
      listeners[`button:${type}`] = handler;
    },
    click() {
      listeners["button:click"]();
    },
  };
  const doc = {
    documentElement: {
      classList: {
        toggle: (name, on) => (on ? classes.add(name) : classes.delete(name)),
        contains: (name) => classes.has(name),
      },
    },
    querySelector: (selector) => (selector === "[data-snow-toggle]" && withButton ? button : null),
  };
  return { doc, button, listeners, snowOn: () => classes.has("snow-on") };
}

function fakeWindow(page, storage) {
  return {
    get localStorage() {
      if (storage === "throws") throw new Error("SecurityError");
      return storage;
    },
    addEventListener(type, handler) {
      page.listeners[`window:${type}`] = handler;
    },
  };
}

function memory(start = {}) {
  const items = { ...start };
  return {
    items,
    getItem: (key) => (key in items ? items[key] : null),
    setItem: (key, value) => {
      items[key] = value;
    },
  };
}

test("a new visitor: the snow is on, the button shows, pressed", () => {
  const page = fakePage();
  setupSnowToggle(page.doc, fakeWindow(page, memory()));
  assert.equal(page.snowOn(), true);
  assert.equal(page.button.hidden, false);
  assert.equal(page.button.attributes["aria-pressed"], "true");
});

test("a stored off: the snow starts off and the button is not pressed", () => {
  const page = fakePage();
  setupSnowToggle(page.doc, fakeWindow(page, memory({ [STORAGE_KEY]: "off" })));
  assert.equal(page.snowOn(), false);
  assert.equal(page.button.attributes["aria-pressed"], "false");
});

test("a click flips the snow and saves the choice; the next page starts with it", () => {
  const storage = memory();
  const page = fakePage();
  setupSnowToggle(page.doc, fakeWindow(page, storage));
  page.button.click();
  assert.equal(page.snowOn(), false);
  assert.equal(page.button.attributes["aria-pressed"], "false");
  assert.equal(storage.items[STORAGE_KEY], "off");

  const next = fakePage();
  setupSnowToggle(next.doc, fakeWindow(next, storage));
  assert.equal(next.snowOn(), false);
  next.button.click();
  assert.equal(next.snowOn(), true);
  assert.equal(storage.items[STORAGE_KEY], "on");
});

test("storage that throws when reached: the snow is on and the button still works", () => {
  const page = fakePage();
  const win = fakeWindow(page, "throws");
  assert.equal(browserStorage(win), null);
  assert.doesNotThrow(() => setupSnowToggle(page.doc, win));
  assert.equal(page.snowOn(), true);
  page.button.click();
  assert.equal(page.snowOn(), false);
  assert.equal(page.button.attributes["aria-pressed"], "false");
});

test("back from the back-forward cache: the stored choice is applied again", () => {
  const storage = memory();
  const page = fakePage();
  setupSnowToggle(page.doc, fakeWindow(page, storage));
  storage.items[STORAGE_KEY] = "off"; // changed on another page
  page.listeners["window:pageshow"]({ persisted: false });
  assert.equal(page.snowOn(), true); // a first show changes nothing
  page.listeners["window:pageshow"]({ persisted: true });
  assert.equal(page.snowOn(), false);
  assert.equal(page.button.attributes["aria-pressed"], "false");
});

test("a page without the button still gets the class", () => {
  const page = fakePage({ withButton: false });
  setupSnowToggle(page.doc, fakeWindow(page, memory()));
  assert.equal(page.snowOn(), true);
  assert.doesNotThrow(() => applySnow(page.doc, false));
  assert.equal(page.snowOn(), false);
});
