// real.js: the real box's rules (page spec, #109): its states, reading the server's answer, and
// what the box shows in each.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

import {
  CHECK_TIMEOUT_MS,
  REASONS,
  beginCheck,
  checked,
  readState,
  realState,
  realView,
  refuse,
} from "../../../src/verdikt/static/js/start/real.js";
import { browserNames } from "../browser_names.js";

const HERE = dirname(fileURLToPath(import.meta.url));
const SOURCE = join(HERE, "..", "..", "..", "src", "verdikt", "static", "js", "start", "real.js");
const DATA = join(HERE, "..", "..", "data", "events", "start-data.json");
const words = JSON.parse(readFileSync(DATA, "utf8")).words;

test("real.js names no browser object", () => {
  assert.deepEqual(browserNames(readFileSync(SOURCE, "utf8")), []);
});

test("what the box shows in each state", () => {
  const real = realState(false);
  const view = (name) => realView({ ...real, name });

  assert.deepEqual(view("checking"), { shown: "checking", closed: false, canStart: false, focus: false });
  assert.deepEqual(view("open"), { shown: "open", closed: false, canStart: true, focus: false });
  for (const reason of REASONS) {
    assert.deepEqual(view(reason), { shown: reason, closed: true, canStart: false, focus: false });
  }
});

test("every state has its own words", () => {
  const texts = ["checking", "open", ...REASONS].map((name) => words[`real_${name}`]);
  assert.ok(texts.every(Boolean));
  assert.equal(new Set(texts).size, 5);
});

test("the server's answer is read strictly", () => {
  for (const name of ["open", ...REASONS]) assert.equal(readState(200, { state: name }), name);

  const unusable = [undefined, null, "open", {}, { state: null }, { state: "checking" }, { state: "x" }];
  for (const body of unusable) assert.equal(readState(200, body), "unchecked", JSON.stringify(body));
  for (const status of [500, 503, 404, 204, null]) {
    assert.equal(readState(status, { state: "open" }), "unchecked", String(status));
  }
});

test("the check waits 10 seconds", () => {
  assert.equal(CHECK_TIMEOUT_MS, 10000);
});

test("with no key there is nothing to ask", () => {
  const real = realState(true);

  assert.equal(realView(real).shown, "not_open");
  assert.equal(beginCheck(real), null);
  assert.equal(realView(real).closed, true);
});

test("only the newest question's answer counts", () => {
  const real = realState(false);
  const first = beginCheck(real);
  const second = beginCheck(real);

  checked(real, first, "budget");
  assert.equal(real.name, "checking");
  checked(real, second, "open");
  assert.equal(real.name, "open");
});

test("a refused start closes the box and asks for the focus; a check never does", () => {
  const real = realState(false);
  checked(real, beginCheck(real), "budget");
  assert.equal(realView(real).focus, false);

  checked(real, beginCheck(real), "open");
  refuse(real, "budget");
  assert.deepEqual(realView(real), { shown: "budget", closed: true, canStart: false, focus: true });
});
