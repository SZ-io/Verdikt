// The count and money wording the hearing page shares with the past hearings page (#85): both
// are checked against tests/data/count-wording.json (the Python side in
// tests/test_past_hearings.py), so a change in either language fails a test.

import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

import { apply } from "../../../src/verdikt/static/js/hearing/reducer.js";
import { initialState } from "../../../src/verdikt/static/js/hearing/state.js";
import { fill, pageView } from "../../../src/verdikt/static/js/hearing/view.js";
import { pageData } from "./fixtures.js";

const WORDING = JSON.parse(
  readFileSync(join(dirname(fileURLToPath(import.meta.url)), "..", "..", "data", "count-wording.json"), "utf8"),
);

test("the hearing page writes each shared count exactly as the fixture says", () => {
  for (const { counts, not_given: notGiven, text } of WORDING.counts) {
    const state = initialState(pageData());
    apply(state, 0, { type: "count", count: { counts, not_given: notGiven, label: "Count" } });

    assert.equal(pageView(state).count.text, text);
  }
});

test("the hearing page writes each shared amount exactly as the fixture says", () => {
  const data = pageData({ offline: false });
  for (const { usd, text } of WORDING.money) {
    const state = initialState(data);
    state.totals = { input: 0, output: 0, cost: usd, complete: true };

    assert.equal(pageView(state).totalsText, fill(data.words.totals, { input: "0", output: "0", cost: text }));
  }
});
