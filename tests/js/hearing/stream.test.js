// stream.js against a fake EventSource. stream.js reads the global EventSource when the stream
// opens, so the fake is put on globalThis: no change to stream.js is needed to test it.
import assert from "node:assert/strict";
import { afterEach, beforeEach, test } from "node:test";

import { openStream } from "../../../src/verdikt/static/js/hearing/stream.js";

class FakeEventSource {
  static CONNECTING = 0;
  static OPEN = 1;
  static CLOSED = 2;
  static last = null;

  constructor(url) {
    this.url = url;
    this.readyState = FakeEventSource.CONNECTING;
    this.listeners = {};
    this.closed = false;
    FakeEventSource.last = this;
  }

  addEventListener(type, listener) {
    (this.listeners[type] ??= []).push(listener);
  }

  close() {
    this.closed = true;
    this.readyState = FakeEventSource.CLOSED;
  }

  // What the browser does: a named event, or an error in the state it is in.
  send(type, index, data) {
    this.readyState = FakeEventSource.OPEN;
    for (const listener of this.listeners[type] ?? []) {
      listener({ lastEventId: String(index), data: JSON.stringify(data) });
    }
  }

  fail(readyState) {
    this.readyState = readyState;
    for (const listener of this.listeners.error ?? []) listener({});
  }
}

let saved;
beforeEach(() => {
  saved = globalThis.EventSource;
  globalThis.EventSource = FakeEventSource;
});
afterEach(() => {
  globalThis.EventSource = saved;
});

function open({ final = () => false } = {}) {
  const seen = { events: [], closed: 0 };
  openStream("/hearings/x/events", ["text", "hearing_finished"], {
    onEvent: (index, event) => seen.events.push([index, event]),
    onClosed: () => (seen.closed += 1),
    isFinal: final,
  });
  return { source: FakeEventSource.last, seen };
}

test("a temporary drop (an error while reconnecting) is not a lost connection", () => {
  const { source, seen } = open();
  source.send("text", 0, { type: "text" });

  source.fail(FakeEventSource.CONNECTING); // the browser retries by itself
  source.send("text", 1, { type: "text" }); // and picks up where it was

  assert.equal(seen.closed, 0);
  assert.equal(source.closed, false);
  assert.deepEqual(seen.events.map(([index]) => index), [0, 1]);
});

test("an error once the browser has given up (CLOSED) is a lost connection", () => {
  const { source, seen } = open();

  source.fail(FakeEventSource.CLOSED); // e.g. a 404 or 502 on the reconnect

  assert.equal(seen.closed, 1);
});

test("each event type has a listener; events arrive with their index, parsed", () => {
  const { source, seen } = open();

  source.send("text", 7, { type: "text", text: "Hello" });
  source.send("unknown_type", 8, { type: "unknown_type" }); // no listener: never reported

  assert.equal(source.url, "/hearings/x/events");
  assert.deepEqual(Object.keys(source.listeners).sort(), ["error", "hearing_finished", "text"]);
  assert.deepEqual(seen.events, [[7, { type: "text", text: "Hello" }]]);
});

test("the stream closes itself after the final event, and that is not a lost connection", () => {
  let ended = false;
  const { source, seen } = open({ final: () => ended });

  source.send("text", 0, { type: "text" });
  assert.equal(source.closed, false);
  ended = true;
  source.send("hearing_finished", 1, { type: "hearing_finished" });

  assert.equal(source.closed, true);
  assert.equal(seen.closed, 0); // a closed source fires no error
});
