import assert from "node:assert/strict";
import { test } from "node:test";

import { HANDLERS } from "../../../src/verdikt/static/js/hearing/handlers.js";
import { apply } from "../../../src/verdikt/static/js/hearing/reducer.js";
import { initialState } from "../../../src/verdikt/static/js/hearing/state.js";
import { events, FIXTURES, ofType, pageData, replay } from "./fixtures.js";

const LIVE = ["speaking", "retrying"];

test("there is a handler for each of the 13 event types in the fixtures, and no other", () => {
  const types = new Set(FIXTURES.flatMap((name) => events(name).map((e) => e.type)));

  assert.equal(types.size, 13);
  assert.deepEqual(Object.keys(HANDLERS).sort(), [...types].sort());
});

test("waiting, speaking, done: an advocate's text is its pieces in order", () => {
  const list = events("finished-multi");
  const state = initialState(pageData());
  const key = state.advocates[0];
  const states = [state.speakers[key].state];

  list.forEach((event, index) => {
    apply(state, index, event);
    const now = state.speakers[key].state;
    if (now !== states.at(-1)) states.push(now);
  });

  assert.deepEqual(states, ["waiting", "speaking", "done"]);
  const pieces = ofType(list, "text", key).map((e) => e.text).join("");
  assert.equal(state.speakers[key].text, pieces);
});

function speakerWithAttempts(list, outcome) {
  const failed = list.find((e) => e.type === "attempt_failed" && e.outcome === outcome);
  return failed && failed.speaker_key;
}

test("an unreadable attempt is dropped and kept as discarded; the card retries", () => {
  const list = events("finished-single-repair");
  const key = speakerWithAttempts(list, "unreadable");
  const at = list.findIndex((e) => e.type === "attempt_failed" && e.speaker_key === key);
  const state = replay(list.slice(0, at + 1));
  const card = state.speakers[key];

  assert.equal(card.state, "retrying");
  assert.equal(card.text, "");
  const firstText = ofType(list.slice(0, at), "text", key)
    .filter((e) => e.attempt === 1)
    .map((e) => e.text)
    .join("");
  assert.deepEqual(card.discarded, [{ attempt: 1, text: firstText }]);
});

test("a failed call (call_failed) retries too", () => {
  const list = events("finished-single-repair");
  const key = speakerWithAttempts(list, "call_failed");
  const at = list.findIndex(
    (e) => e.type === "attempt_failed" && e.speaker_key === key && e.outcome === "call_failed",
  );

  assert.equal(replay(list.slice(0, at + 1)).speakers[key].state, "retrying");
});

test("text tagged with an older attempt is ignored", () => {
  const list = events("finished-single-repair");
  const key = speakerWithAttempts(list, "unreadable");
  const start2 = list.findIndex(
    (e) => e.type === "attempt_started" && e.speaker_key === key && e.attempt === 2,
  );
  const state = replay(list.slice(0, start2 + 1));
  apply(state, start2 + 1, { type: "text", speaker_key: key, attempt: 1, text: "stale" });

  assert.equal(state.speakers[key].text, "");
  assert.equal(state.speakers[key].attempt, 2);
});

test("a cancelled attempt stops the card and drops its text", () => {
  const list = events("advocate-failed");
  const key = speakerWithAttempts(list, "cancelled");
  const at = list.findIndex(
    (e) => e.type === "attempt_failed" && e.speaker_key === key && e.outcome === "cancelled",
  );
  const card = replay(list.slice(0, at + 1)).speakers[key];

  assert.equal(card.state, "stopped");
  assert.equal(card.text, "");
  assert.equal(card.note, "cancelled");
});

test("an argument not given fails the card", () => {
  const list = events("advocate-failed");
  const done = list.find((e) => e.type === "argument_done" && !e.given);
  const at = list.indexOf(done);

  assert.equal(replay(list.slice(0, at + 1)).speakers[done.speaker_key].state, "failed");
});

test("a ruling not given stays not given, with no sections", () => {
  const list = events("ruling-not-given");
  const notGiven = list.find((e) => e.type === "ruling_done" && e.verdict === null);
  const card = replay(list).speakers[notGiven.speaker_key];

  assert.equal(card.state, "not_given");
  assert.equal(card.sections, null);
  assert.equal(card.note, null); // no stale "asking the same model again"
});

test("an advocate failing the hearing: failed, stopped, the banner, no count", () => {
  const list = events("advocate-failed");
  const last = list.at(-1);
  const state = replay(list);

  assert.equal(state.speakers[last.failure.speaker_key].state, "failed");
  for (const record of last.result.speakers) {
    if (["cancelled", "not_run"].includes(record.status)) {
      assert.equal(state.speakers[record.key].state, "stopped", record.key);
    }
  }
  assert.deepEqual(state.banner, { kind: "failed", reason: "advocate_without_argument" });
  assert.equal(state.count, null);
});

test("a refused key: the speaker named shows failed, not retrying", () => {
  const list = events("auth-failed");
  const key = list.at(-1).failure.speaker_key;
  const before = replay(list.slice(0, -1));

  assert.equal(before.speakers[key].state, "retrying"); // its last own event was attempt_failed
  const state = replay(list);
  assert.equal(state.speakers[key].state, "failed");
  assert.deepEqual(state.banner, { kind: "failed", reason: "auth" });
});

test("the hearing stopped: the banner has the message; unfinished cards stop; no count", () => {
  const list = events("stopped");
  const state = replay(list);

  assert.deepEqual(state.banner, { kind: "stopped", message: list.at(-1).message });
  assert.equal(state.count, null);
  assert.ok(Object.values(state.speakers).some((card) => card.state === "stopped"));
});

test("after a final event, no card is speaking or retrying, in every fixture", () => {
  for (const name of FIXTURES) {
    const state = replay(events(name));
    assert.equal(state.ended, true, name);
    for (const card of Object.values(state.speakers)) {
      assert.ok(!LIVE.includes(card.state), `${name}: ${card.key} is ${card.state}`);
    }
  }
});

test("rulings: each given ruling's text is replaced by the five sections in order", () => {
  const list = events("finished-multi");
  const state = replay(list);
  const headings = pageData().headings.ruling;
  const result = list.at(-1).result;

  for (const key of state.judges) {
    const card = state.speakers[key];
    const answer = result.speakers.find((s) => s.key === key).result.answer;
    assert.equal(card.text, "");
    assert.deepEqual(
      card.sections,
      headings.map((h) =>
        h.is_list
          ? { key: h.key, label: h.label, items: answer[h.key] }
          : { key: h.key, label: h.label, text: answer[h.key] },
      ),
    );
    assert.ok(card.sections.find((s) => s.items).items.length >= 2); // the reasons, as a list
  }
});

test("a verdict shows before the end", () => {
  const list = events("finished-multi");
  const ruling = list.find((e) => e.type === "ruling_done");
  const card = replay(list.slice(0, list.indexOf(ruling) + 1)).speakers[ruling.speaker_key];

  assert.equal(card.state, "done");
  assert.equal(card.verdict, ruling.verdict);
  assert.equal(card.sections, null);
  assert.notEqual(card.text, "");
});

test("advocates keep the text of their accepted attempt", () => {
  for (const name of ["finished-multi", "finished-single-repair"]) {
    const list = events(name);
    const state = replay(list);
    for (const key of state.advocates) {
      const accepted = ofType(list, "attempt_finished", key).at(-1).attempt;
      const text = ofType(list, "text", key)
        .filter((e) => e.attempt === accepted)
        .map((e) => e.text)
        .join("");
      assert.equal(state.speakers[key].text, text, `${name}: ${key}`);
      assert.equal(state.speakers[key].sections, null);
    }
  }
});

test("the count comes from the count event", () => {
  const list = events("finished-multi");
  const count = ofType(list, "count")[0].count;
  const state = replay(list);

  assert.deepEqual(state.count, {
    label: count.label,
    rows: Object.entries(count.counts),
    notGiven: count.not_given,
  });
  assert.equal(state.count.label, pageData().count_label);
});

test("models come from hearing_started, and a switch shows old then new", () => {
  const list = events("finished-single-repair");
  const started = list[0];
  const state = replay(list.slice(0, 1));
  for (const [key, model] of Object.entries(started.models)) {
    assert.equal(state.speakers[key].model, model);
  }
  assert.equal(state.mode, started.mode);
  assert.equal(state.seed, started.seed);
  assert.equal(state.promptVersion, started.prompt_version);

  const swap = ofType(list, "substitution")[0];
  const card = replay(list).speakers[swap.speaker_key];
  assert.equal(card.switchedFrom, swap.old_model);
  assert.equal(card.model, swap.new_model);
});

test("usage adds up the failed and the accepted attempts", () => {
  const state = initialState(pageData());
  const key = state.advocates[0];
  const usage = (input, output, cost) => ({
    model: "m",
    input_tokens: input,
    output_tokens: output,
    cost_usd: cost,
    latency_s: 1.5,
    simulated: true,
    client_attempts: 1,
  });
  apply(state, 0, { type: "attempt_started", speaker_key: key, attempt: 1, model: "m", purpose: "first" });
  apply(state, 1, {
    type: "attempt_failed",
    speaker_key: key,
    attempt: 1,
    outcome: "unreadable",
    failure_kind: null,
    problems: [],
    usage: usage(100, 20, 0.001),
  });
  apply(state, 2, { type: "attempt_started", speaker_key: key, attempt: 2, model: "m", purpose: "repair" });
  apply(state, 3, { type: "attempt_finished", speaker_key: key, attempt: 2, usage: usage(150, 30, 0.002) });

  const u = state.speakers[key].usage;
  assert.deepEqual(
    { ...u, cost: Number(u.cost.toFixed(6)) },
    { input: 250, output: 50, cost: 0.003, latency: 3, calls: 2, incomplete: false },
  );
});

test("a call with no usage marks the cost incomplete", () => {
  const state = initialState(pageData());
  const key = state.advocates[0];
  apply(state, 0, { type: "attempt_finished", speaker_key: key, attempt: 1, usage: null });

  assert.equal(state.speakers[key].usage.incomplete, true);
  assert.equal(state.speakers[key].usage.calls, 1);
});

test("the totals come from the final event's result", () => {
  const list = events("finished-multi");
  const result = list.at(-1).result;

  assert.deepEqual(replay(list).totals, {
    input: result.total_input_tokens,
    output: result.total_output_tokens,
    cost: result.total_cost_usd,
    complete: result.cost_complete,
  });
});
