// A saved hearing reopened after a restart (#84) replays to the same page as the live one.
// reopened-finished-multi.json is finished-multi's hearing saved to a SQLite file and read back
// by a new, empty runner (tests/make_event_fixtures.py), so its events came from the store.

import assert from "node:assert/strict";
import { test } from "node:test";

import { cardView } from "../../../src/verdikt/static/js/hearing/view.js";
import { events, replay } from "./fixtures.js";

test("a reopened hearing replays to the same page as the live hearing", () => {
  const reopened = events("reopened-finished-multi");
  const live = events("finished-multi");

  assert.ok(reopened.length > 0);
  assert.equal(reopened.at(-1).type, "hearing_finished");
  assert.deepEqual(replay(reopened), replay(live));
});

test("a reopened hearing shows the advocates' labeled parts as the live one does (#101)", () => {
  const reopened = replay(events("reopened-finished-multi"));
  const live = replay(events("finished-multi"));

  for (const key of live.advocates) {
    assert.ok(reopened.speakers[key].sections, key);
    assert.deepEqual(cardView(reopened, key), cardView(live, key), key);
  }
});
