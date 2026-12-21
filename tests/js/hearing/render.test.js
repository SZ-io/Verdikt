// The model line's writer (render.js, B152), with a small fake element. The rest of render.js is
// checked in the browser.

import assert from "node:assert/strict";
import { test } from "node:test";

import { writeModel } from "../../../src/verdikt/static/js/hearing/render.js";

class FakeElement {
  children = [];
  className = "";
  writes = 0;
  ownerDocument = { createElement: () => new FakeElement() };
  get textContent() {
    return this.children.map((c) => (typeof c === "string" ? c : c.textContent)).join("");
  }
  set textContent(text) {
    this.children = [text];
  }
  replaceChildren(...children) {
    this.children = children;
    this.writes += 1;
  }
}

const SWITCHED = "Model: openai/gpt-6-luna → deepseek/deepseek-v4.1-flash";

test("each word of the model line is its own span, and the text is unchanged", () => {
  const line = new FakeElement();

  writeModel(line, SWITCHED);

  assert.equal(line.textContent, SWITCHED);
  const spans = line.children.filter((c) => typeof c !== "string");
  assert.deepEqual(spans.map((s) => s.textContent), SWITCHED.split(" "));
  assert.ok(spans.every((s) => s.className === "model-word"));
  assert.ok(line.children.filter((c) => typeof c === "string").every((c) => c === " "));
});

test("the same text is not written twice, and a new one replaces it", () => {
  const line = new FakeElement();

  writeModel(line, "Model: openai/gpt-6-luna");
  writeModel(line, "Model: openai/gpt-6-luna");
  assert.equal(line.writes, 1);

  writeModel(line, SWITCHED);
  assert.equal(line.textContent, SWITCHED);
});
