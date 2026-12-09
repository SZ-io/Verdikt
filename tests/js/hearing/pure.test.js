import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

// The modules that decide what the page shows must not touch the browser, so Node can test
// every decision. Only stream.js and render.js (and main.js, which wires them) may.
const HERE = dirname(fileURLToPath(import.meta.url));
const MODULES = join(HERE, "..", "..", "..", "src", "verdikt", "static", "js", "hearing");
const PURE = ["state.js", "handlers.js", "reducer.js", "view.js", "filter.js"];
const BROWSER = /\b(document|window|EventSource|localStorage|sessionStorage|navigator|location)\b/g;

export function browserNames(source) {
  const code = source.replace(/\/\*[\s\S]*?\*\//g, "").replace(/(^|\s)\/\/.*$/gm, "$1");
  return code.match(BROWSER) ?? [];
}

test("the pure modules import in Node, where there is no browser", async () => {
  for (const name of PURE) {
    await assert.doesNotReject(import(join(MODULES, name)), name);
  }
  assert.equal(typeof globalThis.document, "undefined");
});

test("the pure modules name no browser object", () => {
  for (const name of PURE) {
    assert.deepEqual(browserNames(readFileSync(join(MODULES, name), "utf8")), [], name);
  }
});

test("the check finds a browser object in a bad sample, and not in a comment", () => {
  assert.deepEqual(browserNames("const el = document.querySelector('p');"), ["document"]);
  assert.deepEqual(browserNames("new EventSource(url); window.x = 1;"), ["EventSource", "window"]);
  assert.deepEqual(browserNames("// document is not used here\n/* window */ const a = 1;"), []);
});

test("a check that finds nothing fails the bad-sample test", () => {
  const removed = () => [];
  assert.throws(() => assert.deepEqual(removed("document.title = 'x';"), ["document"]));
});
