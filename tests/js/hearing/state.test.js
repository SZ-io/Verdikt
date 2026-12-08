import assert from "node:assert/strict";
import { test } from "node:test";

import { CARD_STATES, initialState } from "../../../src/verdikt/static/js/hearing/state.js";
import { pageData } from "./fixtures.js";

test("every card starts waiting, in the page data's order", () => {
  const data = pageData();
  const state = initialState(data);

  assert.deepEqual(state.order, data.speakers.map((s) => s.key));
  for (const key of state.order) {
    assert.equal(state.speakers[key].state, "waiting");
    assert.equal(state.speakers[key].text, "");
    assert.equal(state.speakers[key].model, null);
  }
  assert.equal(state.lastIndex, -1);
  assert.equal(state.phase, "waiting");
});

test("advocates are the speakers on a seat; the rest are judges", () => {
  const data = pageData();
  const state = initialState(data);

  assert.equal(state.advocates.length, 4);
  assert.equal(state.judges.length, 3);
  for (const key of state.advocates) assert.ok(data.seats.includes(state.speakers[key].side));
  for (const key of state.judges) assert.equal(state.speakers[key].judge, true);
});

test("there are seven card states, and each has a word", () => {
  const words = pageData().words;

  assert.equal(CARD_STATES.length, 7);
  for (const name of CARD_STATES) assert.ok(words[`state_${name}`], name);
});

test("the state is plain data", () => {
  const state = initialState(pageData());

  assert.deepEqual(JSON.parse(JSON.stringify(state)), state);
});
