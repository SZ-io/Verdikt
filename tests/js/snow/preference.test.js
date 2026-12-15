import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";
import { browserNames } from "../browser_names.js";
import { STORAGE_KEY, readSnow, saveSnow } from "../../../src/verdikt/static/js/snow/preference.js";

// The snow choice (#99): on unless "off" was stored; storage that is missing or throws means
// on, and a failed save is ignored.
const HERE = dirname(fileURLToPath(import.meta.url));
const SOURCE = join(HERE, "..", "..", "..", "src", "verdikt", "static", "js", "snow", "preference.js");

function memory(start = {}) {
  const items = { ...start };
  return {
    items,
    getItem: (key) => (key in items ? items[key] : null),
    setItem: (key, value) => {
      items[key] = String(value);
    },
  };
}

const throwing = {
  getItem() {
    throw new Error("blocked");
  },
  setItem() {
    throw new Error("full");
  },
};

test("preference.js names no browser object and imports in Node", () => {
  assert.deepEqual(browserNames(readFileSync(SOURCE, "utf8")), []);
  assert.equal(typeof globalThis.localStorage, "undefined");
});

test("a new visitor has the snow on", () => {
  assert.equal(readSnow(memory()), true);
});

test("a stored off turns it off; on and any other value keep it on", () => {
  assert.equal(readSnow(memory({ [STORAGE_KEY]: "off" })), false);
  assert.equal(readSnow(memory({ [STORAGE_KEY]: "on" })), true);
  assert.equal(readSnow(memory({ [STORAGE_KEY]: "OFF!" })), true);
  assert.equal(readSnow(memory({ [STORAGE_KEY]: "" })), true);
});

test("saving stores on or off, and reading it back gives the same choice", () => {
  const storage = memory();
  saveSnow(storage, false);
  assert.equal(storage.items[STORAGE_KEY], "off");
  assert.equal(readSnow(storage), false);
  saveSnow(storage, true);
  assert.equal(storage.items[STORAGE_KEY], "on");
  assert.equal(readSnow(storage), true);
});

test("storage that throws: the snow is on, and saving throws nothing", () => {
  assert.equal(readSnow(throwing), true);
  assert.doesNotThrow(() => saveSnow(throwing, false));
});

test("no storage at all: the snow is on, and saving does nothing", () => {
  assert.equal(readSnow(null), true);
  assert.doesNotThrow(() => saveSnow(null, false));
});
