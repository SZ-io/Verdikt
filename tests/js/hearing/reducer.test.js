import assert from "node:assert/strict";
import { test } from "node:test";

import { apply, streamClosed } from "../../../src/verdikt/static/js/hearing/reducer.js";
import { initialState } from "../../../src/verdikt/static/js/hearing/state.js";
import { events, FIXTURES, pageData, replay, seeded } from "./fixtures.js";

// --- Each event is applied once, in index order ---------------------------------------------

test("an unknown event type changes nothing but the last index", () => {
  const list = events("finished-multi").slice(0, 5);
  const state = replay(list);
  const before = structuredClone(state);

  apply(state, 5, { type: "something_new", whatever: 1 });

  assert.deepEqual(state, { ...before, lastIndex: 5 });
});

test("a type that is an object property name, such as toString, is unknown too", () => {
  const state = initialState(pageData());

  assert.doesNotThrow(() => apply(state, 0, { type: "toString" }));
  assert.equal(state.lastIndex, 0);
});

test("a repeated index changes nothing", () => {
  const list = events("finished-multi");
  const at = list.findIndex((e) => e.type === "text");
  const state = replay(list.slice(0, at + 1));
  const before = structuredClone(state);

  apply(state, at, list[at]);

  assert.deepEqual(state, before);
});

test("an event after a gap is still applied", () => {
  const list = events("finished-multi");
  const state = replay(list.slice(0, 6));
  const started = list.find((e, i) => i > 6 && e.type === "attempt_started");
  const key = started.speaker_key;

  apply(state, 9, { ...started });

  assert.equal(state.lastIndex, 9);
  assert.equal(state.speakers[key].state, "speaking");
});

// --- Replay gives the same page as live -----------------------------------------------------

test("all at once and one by one give the same state, for every fixture", () => {
  for (const name of FIXTURES) {
    const list = events(name);
    const allAtOnce = replay(list);
    const oneByOne = initialState(pageData());
    for (let i = 0; i < list.length; i++) {
      apply(oneByOne, i, list[i]);
      structuredClone(oneByOne); // a pause between events, as live: nothing may depend on it
    }
    assert.deepEqual(oneByOne, allAtOnce, name);
  }
});

test("every event sent twice gives the same state", () => {
  for (const name of FIXTURES) {
    const list = events(name);
    const state = initialState(pageData());
    list.forEach((event, i) => {
      apply(state, i, event);
      apply(state, i, event);
    });
    assert.deepEqual(state, replay(list), name);
  }
});

test("resumes from random earlier indexes give the same state (seeded)", () => {
  const random = seeded(68);
  for (const name of FIXTURES) {
    const list = events(name);
    for (let round = 0; round < 5; round++) {
      // Three reconnects at random points, each starting again from a random earlier index.
      const breaks = [0, 1, 2].map(() => 1 + Math.floor(random() * (list.length - 1))).sort((a, b) => a - b);
      const state = initialState(pageData());
      let i = 0;
      for (const at of [...breaks, list.length]) {
        for (; i < at; i++) apply(state, i, list[i]);
        i = Math.floor(random() * i);
      }
      assert.deepEqual(state, replay(list), `${name}, round ${round}`);
    }
  }
});

// --- Speakers cancelled at the same moment, in either order ----------------------------------

function cancelledTogether(ending) {
  // Two judges are writing when the hearing ends. The real app can send their "cancelled"
  // events in either order (the fixtures avoid it, so their files are stable).
  const data = pageData();
  const [first, second] = initialState(data).judges;
  const start = [
    { type: "hearing_started", mode: "multi", seed: 1, prompt_version: "v6", models: {} },
    ...[first, second].flatMap((key) => [
      { type: "attempt_started", speaker_key: key, attempt: 1, model: `m/${key}`, purpose: "first" },
      { type: "text", speaker_key: key, attempt: 1, text: `words of ${key}` },
    ]),
  ];
  const cancel = (key) => ({
    type: "attempt_failed",
    speaker_key: key,
    attempt: 1,
    outcome: "cancelled",
    failure_kind: null,
    problems: [],
    usage: null,
  });
  const inOrder = replay([...start, cancel(first), cancel(second), ending(first, second)], data);
  const swapped = replay([...start, cancel(second), cancel(first), ending(first, second)], data);
  return { inOrder, swapped, first, second };
}

test("two cancellations in either order, then hearing_stopped, give the same state", () => {
  const { inOrder, swapped, first, second } = cancelledTogether(() => ({
    type: "hearing_stopped",
    reason: "shutdown",
    message: "The app shut down before the hearing ended.",
  }));

  assert.deepEqual(swapped, inOrder);
  assert.equal(inOrder.speakers[first].state, "stopped");
  assert.equal(inOrder.speakers[second].state, "stopped");
});

test("two cancellations in either order, then hearing_failed, give the same state", () => {
  const list = events("auth-failed");
  const result = list.at(-1).result;
  const { inOrder, swapped, first, second } = cancelledTogether((a, b) => ({
    type: "hearing_failed",
    failure: { reason: "auth", speaker_key: initialState(pageData()).judges[2], message: "refused" },
    result: {
      ...result,
      speakers: result.speakers.map((s) =>
        [a, b].includes(s.key) ? { ...s, status: "cancelled" } : s,
      ),
    },
  }));

  assert.deepEqual(swapped, inOrder);
  assert.equal(inOrder.speakers[first].state, "stopped");
  assert.equal(inOrder.speakers[second].state, "stopped");
});

// --- Connection lost ------------------------------------------------------------------------

test("a stream closed before a final event means the connection is lost, once", () => {
  const state = replay(events("finished-multi").slice(0, 40));

  streamClosed(state);
  streamClosed(state);

  assert.equal(state.connectionLost, true);
  assert.equal(state.announcements.filter((a) => a.kind === "connection_lost").length, 1);
});

test("a stream closed after a final event means nothing", () => {
  for (const name of FIXTURES) {
    const state = replay(events(name));
    const before = structuredClone(state);
    streamClosed(state);
    assert.deepEqual(state, before, name);
  }
});
