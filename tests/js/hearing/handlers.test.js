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
    }
  }
});

// --- A finished advocate's labeled parts (#101) ---------------------------------------------

const ARGUMENT_KEYS = pageData().headings.argument.map((h) => h.key);

// The events with the answer removed from every argument_done: a hearing saved before #101.
const withoutAnswers = (list) =>
  list.map((e) => {
    if (e.type !== "argument_done") return e;
    const { answer, ...rest } = e;
    return rest;
  });

function assertParts(card, answer, label) {
  assert.deepEqual(card.sections.map((s) => s.key), ARGUMENT_KEYS, label);
  for (const section of card.sections) {
    if (section.items) assert.deepEqual(section.items, answer[section.key], label);
    else assert.equal(section.text, answer[section.key], label);
  }
}

test("the first advocate to finish shows its parts while the others still speak", () => {
  // The unpaced fixture runs the advocates one after another; here the other three start, and
  // write their first piece, before the first advocate's argument_done (real events, reordered).
  const list = events("finished-multi");
  const first = list.findIndex((e) => e.type === "argument_done");
  const done = list[first];
  const advocates = initialState(pageData()).advocates;
  const othersStart = list.filter(
    (e, i) =>
      i > first &&
      e.speaker_key !== done.speaker_key &&
      advocates.includes(e.speaker_key) &&
      (e.type === "attempt_started" || (e.type === "text" && list[i - 1].type === "attempt_started")),
  );
  const state = replay([...list.slice(0, first), ...othersStart, done]);
  const card = state.speakers[done.speaker_key];

  assert.equal(card.state, "done");
  assertParts(card, done.answer, done.speaker_key);
  assert.equal(card.sections.find((s) => s.key === "argument").items.length, 3);
  assert.notEqual(card.text, ""); // kept in the state; the view hides it
  const others = state.advocates.filter((key) => key !== done.speaker_key);
  assert.ok(others.some((key) => state.speakers[key].state === "speaking"));
  for (const key of others) assert.equal(state.speakers[key].sections, null, key);
});

test("each finished advocate's parts are its argument_done answer, in every fixture", () => {
  for (const name of FIXTURES) {
    const list = events(name);
    const state = replay(list);
    for (const done of ofType(list, "argument_done")) {
      const card = state.speakers[done.speaker_key];
      if (done.given) assertParts(card, done.answer, `${name}: ${done.speaker_key}`);
      else assert.equal(card.sections, null, `${name}: ${done.speaker_key}`);
    }
  }
});

test("hearing_finished does not change an advocate's card", () => {
  const list = events("finished-multi");
  const before = replay(list.slice(0, -1));
  const after = replay(list);

  for (const key of before.advocates) assert.deepEqual(after.speakers[key], before.speakers[key], key);
});

test("without an answer (a hearing saved before #101) an advocate keeps its plain text", () => {
  const list = withoutAnswers(events("finished-multi"));
  const state = replay(list);

  for (const key of state.advocates) {
    assert.equal(state.speakers[key].state, "done");
    assert.equal(state.speakers[key].sections, null, key);
    assert.notEqual(state.speakers[key].text, "", key);
  }
});

test("a failed advocate, and one stopped before finishing, have no parts; the others keep theirs", () => {
  const list = events("advocate-failed");
  const state = replay(list);
  const given = new Set(ofType(list, "argument_done").filter((e) => e.given).map((e) => e.speaker_key));

  for (const key of state.advocates) {
    const card = state.speakers[key];
    if (given.has(key)) assert.ok(card.sections, key);
    else {
      assert.ok(["failed", "stopped"].includes(card.state), key);
      assert.equal(card.sections, null, key);
    }
  }
  assert.ok(state.advocates.some((key) => state.speakers[key].state === "stopped"));
});

test("parts once shown stay when the hearing is stopped or fails later", () => {
  for (const name of ["stopped", "auth-failed"]) {
    const state = replay(events(name));
    for (const key of state.advocates) {
      assert.equal(state.speakers[key].state, "done", `${name}: ${key}`);
      assert.ok(state.speakers[key].sections, `${name}: ${key}`);
    }
  }
});

test("a repaired advocate shows its parts, and its discarded attempt stays plain text", () => {
  const list = events("finished-single-repair");
  const state = replay(list);
  const repaired = state.advocates.filter((key) => state.speakers[key].discarded.length > 0);

  assert.ok(repaired.length > 0);
  for (const key of repaired) {
    const card = state.speakers[key];
    assert.ok(card.sections, key);
    assert.equal(typeof card.discarded[0].text, "string");
    assert.notEqual(card.discarded[0].text, "");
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

test("attempt_started never changes a card's model: only hearing_started and substitution do", () => {
  const state = initialState(pageData());
  const key = state.advocates[0];
  apply(state, 0, { type: "hearing_started", mode: "multi", seed: 1, prompt_version: "v6", models: { [key]: "m/announced" } });
  apply(state, 1, { type: "attempt_started", speaker_key: key, attempt: 1, model: "m/other", purpose: "first" });

  assert.equal(state.speakers[key].model, "m/announced");
  assert.equal(state.speakers[key].switchedFrom, null);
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

test("a call with an unknown cost keeps its tokens and marks the cost incomplete (B23)", () => {
  const state = initialState(pageData());
  const key = state.advocates[0];
  const usage = (cost) => ({ input_tokens: 10, output_tokens: 5, cost_usd: cost, latency_s: 1 });
  apply(state, 0, { type: "attempt_finished", speaker_key: key, attempt: 1, usage: usage(0.5) });
  apply(state, 1, { type: "attempt_finished", speaker_key: key, attempt: 2, usage: usage(null) });

  assert.deepEqual(state.speakers[key].usage, {
    input: 20, output: 10, cost: 0.5, latency: 2, calls: 2, incomplete: true,
  });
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

// --- Cards still waiting when the hearing ends early (B114) -----------------------------------

// The arguments are under way: one advocate is done, one is speaking, the other two and the
// three judges are still waiting.
function duringTheArguments() {
  const state = initialState(pageData());
  const [done, speaking] = state.advocates;
  const list = [
    { type: "hearing_started", mode: "multi", seed: 1, prompt_version: "v6", models: {} },
    { type: "attempt_started", speaker_key: done, attempt: 1, model: "m/a", purpose: "first" },
    { type: "text", speaker_key: done, attempt: 1, text: "An argument." },
    { type: "argument_done", speaker_key: done, given: true },
    { type: "attempt_started", speaker_key: speaking, attempt: 1, model: "m/b", purpose: "first" },
    { type: "text", speaker_key: speaking, attempt: 1, text: "Half an argu" },
  ];
  list.forEach((event, index) => apply(state, index, event));
  return { state, next: list.length, done };
}

// Every way a hearing can end early. The failed endings carry no "not run" records, so only the
// rule "nothing may stay waiting" can stop the waiting cards.
const result = { ...events("auth-failed").at(-1).result, speakers: [] };
const EARLY_ENDINGS = {
  "hearing stopped": () => ({ type: "hearing_stopped", reason: "shutdown", message: "Shut down." }),
  ...Object.fromEntries(
    ["advocate_without_argument", "auth", "credit"].map((reason) => [
      `hearing failed (${reason})`,
      () => ({ type: "hearing_failed", failure: { reason, speaker_key: null, message: "x" }, result }),
    ]),
  ),
};

for (const [name, ending] of Object.entries(EARLY_ENDINGS)) {
  test(`${name} during the arguments: every waiting or speaking card is Stopped`, () => {
    const { state, next, done } = duringTheArguments();
    const waiting = state.order.filter((key) => state.speakers[key].state === "waiting");
    assert.equal(waiting.length, 5); // two advocates and the three judges

    apply(state, next, ending());

    for (const key of state.order) {
      const expected = key === done ? "done" : "stopped";
      assert.equal(state.speakers[key].state, expected, key);
    }
  });
}

test("the stopped fixture: every card that was not Done, Failed or Not given ends Stopped", () => {
  const list = events("stopped");
  const before = replay(list.slice(0, -1));
  const after = replay(list);

  for (const key of after.order) {
    const was = before.speakers[key].state;
    const kept = ["done", "failed", "not_given"].includes(was);
    assert.equal(after.speakers[key].state, kept ? was : "stopped", `${key} was ${was}`);
  }
});

test("attempt_started for a finished card changes nothing", () => {
  const { state, next, done } = duringTheArguments();
  const before = structuredClone(state.speakers[done]);

  apply(state, next, { type: "attempt_started", speaker_key: done, attempt: 2, model: "m/x", purpose: "repair" });

  assert.deepEqual(state.speakers[done], before);
});

test("attempt_failed for a finished card does not make it Retrying or Stopped", () => {
  for (const outcome of ["unreadable", "call_failed", "cancelled"]) {
    const { state, next, done } = duringTheArguments();
    apply(state, next, {
      type: "attempt_failed",
      speaker_key: done,
      attempt: 2,
      outcome,
      failure_kind: null,
      problems: [],
      usage: null,
    });
    assert.equal(state.speakers[done].state, "done", outcome);
    assert.equal(state.speakers[done].note, null, outcome);
    assert.equal(state.speakers[done].text, "An argument.", outcome);
  }
});
