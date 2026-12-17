import assert from "node:assert/strict";
import { test } from "node:test";

import { apply, streamClosed } from "../../../src/verdikt/static/js/hearing/reducer.js";
import { CARD_STATES, initialState } from "../../../src/verdikt/static/js/hearing/state.js";
import { announcements, cardView, fill, pageView } from "../../../src/verdikt/static/js/hearing/view.js";
import { events, FIXTURES, pageData, replay } from "./fixtures.js";

const words = pageData().words;

test("fill puts values into the words and leaves unknown names alone", () => {
  assert.equal(fill("{name}: argument done.", { name: "X" }), "X: argument done.");
  assert.equal(fill("{a} and {b}", { a: 1 }), "1 and {b}");
});

test("each of the seven states has its own label from the words and a state class", () => {
  const state = initialState(pageData());
  const key = state.advocates[0];
  const seen = CARD_STATES.map((name) => {
    state.speakers[key].state = name;
    const view = cardView(state, key);
    assert.equal(view.label, words[`state_${name}`]);
    return [view.label, view.stateClass];
  });

  assert.equal(new Set(seen.map(([label]) => label)).size, 7);
  assert.deepEqual(
    seen.map(([, cls]) => cls),
    ["s-waiting", "s-speaking", "s-retrying", "s-done", "s-failed", "s-not-given", "s-stopped"],
  );
});

test("the caret shows only while speaking or retrying; Show all only when done with text", () => {
  const state = initialState(pageData());
  const key = state.advocates[0];
  state.speakers[key].text = "Some text.";
  for (const name of CARD_STATES) {
    state.speakers[key].state = name;
    const view = cardView(state, key);
    assert.equal(view.caret, ["speaking", "retrying"].includes(name), name);
    assert.equal(view.showMore, name === "done", name);
  }
});

// --- A finished advocate's labeled parts (#101) ---------------------------------------------

test("a finished advocate's view shows its parts under the page's labels, with Show all", () => {
  const state = replay(events("finished-multi"));
  for (const key of state.advocates) {
    const view = cardView(state, key);
    assert.deepEqual(
      view.sections.map((s) => s.label),
      ["Position", "Argument", "Strongest objection", "Doubt", "Closing"],
      key,
    );
    assert.equal(view.sections[2].label, words.section_strongest_point_against);
    assert.equal(view.showText, false, key);
    assert.equal(view.showMore, true, key);
  }
});

test("the judges' labels stay the format's headings", () => {
  const state = replay(events("finished-multi"));
  const headings = pageData().headings.ruling.map((h) => h.label);
  for (const key of state.judges) {
    const view = cardView(state, key);
    assert.deepEqual(view.sections.map((s) => s.label), headings, key);
    assert.equal(view.showMore, false, key); // no Show all on a judge's full ruling
  }
});

test("without an answer the advocate's view is the same as before #101", () => {
  const list = events("finished-multi").map((e) => {
    if (e.type !== "argument_done") return e;
    const { answer, ...rest } = e;
    return rest;
  });
  const state = replay(list);
  for (const key of state.advocates) {
    const view = cardView(state, key);
    assert.equal(view.sections, null, key);
    assert.equal(view.showText, true, key);
    assert.equal(view.showMore, true, key);
  }
});

test("the caret stops when the connection is lost; the label keeps the last state", () => {
  const list = events("finished-multi");
  const state = replay(list.slice(0, 100));
  const key = list[99].speaker_key;
  assert.equal(cardView(state, key).caret, true);

  streamClosed(state);

  assert.equal(cardView(state, key).caret, false);
  assert.equal(cardView(state, key).label, words.state_speaking);
});

test("a real hearing's model line, before and after a switch", () => {
  const list = events("finished-single-repair");
  const swap = list.find((e) => e.type === "substitution");

  const real = pageData({ offline: false });

  assert.equal(cardView(initialState(real), swap.speaker_key).modelText, `${words.model_label}: ${words.model_none}`);
  assert.equal(
    cardView(replay(list, real), swap.speaker_key).modelText,
    `${words.model_label}: ${swap.old_model} → ${swap.new_model}`,
  );
});

// --- The two kinds (issue 109) ------------------------------------------------------------------

test("the kind shows in the mode's place", () => {
  const list = events("finished-multi");
  const real = pageData({ offline: false });

  assert.equal(pageView(replay(list)).modeText, "Offline hearing");
  assert.equal(pageView(replay(list, real)).modeText, "Real hearing · Multi-model");
  assert.equal(
    pageView(replay(events("finished-single-repair"), real)).modeText,
    "Real hearing · Single-model",
  );
  assert.equal(pageView(initialState(real)).modeText, "");
});

// Every text of a card and of the page that could name a model, a token count or a cost.
function figures(state) {
  const page = pageView(state);
  const cards = state.order.map((key) => cardView(state, key));
  return [page.totalsText, page.modeText, ...cards.flatMap((c) => [c.modelText, c.usageText, c.noteText])];
}

test("an offline hearing never shows a model, a token count or a cost, at any event", () => {
  for (const name of FIXTURES) {
    const list = events(name);
    const models = new Set(Object.values(list[0].models));
    for (const e of list) if (e.type === "substitution") models.add(e.new_model);
    const state = initialState(pageData());
    const check = (where) => {
      for (const key of state.order) {
        assert.equal(cardView(state, key).modelText, words.model_offline, where);
        assert.equal(cardView(state, key).usageText, "", where);
      }
      assert.equal(pageView(state).totalsText, "", where);
      for (const text of figures(state)) {
        assert.ok(![...models].some((model) => text.includes(model)), where);
        assert.ok(!/[$\d]/.test(text), `${where}: ${text}`);
      }
    };
    check(`${name}, before the first event`);
    list.forEach((event, index) => {
      apply(state, index, event);
      check(`${name} #${index}`);
    });
  }
});

test("one of those hearings switches to a spare, and a real page would name it", () => {
  const list = events("finished-single-repair");
  const swap = list.find((e) => e.type === "substitution");
  const texts = figures(replay(list, pageData({ offline: false })));

  assert.ok(texts.some((text) => text.includes(swap.new_model)));
  assert.ok(texts.some((text) => text.includes("$")));
});

test("a real hearing shows its usage and totals", () => {
  const list = events("finished-multi");
  const state = replay(list, pageData({ offline: false }));

  for (const key of state.order) assert.ok(cardView(state, key).usageText.includes("$"), key);
  assert.ok(pageView(state).totalsText.includes("$"));
  assert.equal(cardView(initialState(pageData({ offline: false })), state.order[0]).usageText, "");
});

test("a hearing stopped by the budget says so and keeps the finished arguments", () => {
  // The first two arguments of a real run, then the third advocate's refusal for the key.
  const list = events("finished-multi");
  const done = list.filter((e) => e.type === "argument_done").slice(0, 2);
  const kept = done.map((e) => e.speaker_key);
  const before = list.slice(0, list.indexOf(done[1]) + 1);
  const refused = initialState(pageData()).advocates.find((key) => !kept.includes(key));
  const failure = events("auth-failed").at(-1);
  const end = {
    ...failure,
    failure: { ...failure.failure, reason: "credit", speaker_key: refused },
    result: { ...failure.result, speakers: [] },
  };
  const state = replay([...before, end], pageData({ offline: false }));

  assert.equal(pageView(state).banner.body, words.banner_failed_credit);
  assert.equal(pageView(state).count, null);
  for (const key of kept) {
    const view = cardView(state, key);
    assert.equal(view.label, words.state_done);
    assert.ok(view.sections.length > 0 && view.sections.every((s) => s.text || s.items.length));
  }
  assert.equal(cardView(state, refused).label, words.state_failed);
});

test("an incomplete cost is said on the card and in the totals", () => {
  const list = events("finished-single-repair"); // a failed call there reported no usage
  const state = replay(list, pageData({ offline: false }));
  const key = list.find((e) => e.type === "attempt_failed" && e.usage === null).speaker_key;

  assert.ok(cardView(state, key).usageText.includes(words.usage_incomplete));
  assert.ok(pageView(state).totalsText.includes(words.usage_incomplete));
});

test("a verdict shows with the 'full ruling later' note until the sections arrive", () => {
  const list = events("finished-multi");
  const ruling = list.find((e) => e.type === "ruling_done");
  const during = cardView(replay(list.slice(0, list.indexOf(ruling) + 1)), ruling.speaker_key);
  const after = cardView(replay(list), ruling.speaker_key);

  assert.equal(during.verdictText, ruling.verdict);
  assert.equal(during.verdictNote, words.verdict_pending);
  assert.equal(during.showText, true);
  assert.equal(after.verdictText, ""); // the Verdict section holds it now, not shown twice
  assert.equal(after.verdictNote, "");
  assert.equal(after.sections[0].key, "verdict");
  assert.equal(after.sections[0].text, ruling.verdict);
  assert.equal(after.showText, false);
  assert.equal(after.sections.length, pageData().headings.ruling.length);
});

test("a hearing that stopped promises no full ruling; its verdicts still show", () => {
  const state = replay(events("stopped"));
  const given = state.judges.filter((key) => state.speakers[key].verdict);

  assert.ok(given.length > 0);
  for (const key of given) {
    assert.equal(cardView(state, key).verdictText, state.speakers[key].verdict);
    assert.equal(cardView(state, key).verdictNote, "");
  }
});

test("a judge's verdict keeps its space until the full ruling or the end; an advocate's never", () => {
  const list = events("finished-multi");
  const start = replay(list.slice(0, 1));
  const ruling = list.find((e) => e.type === "ruling_done");
  const during = replay(list.slice(0, list.indexOf(ruling) + 1));

  for (const key of start.judges) assert.equal(cardView(start, key).reserveVerdict, true, key);
  for (const key of start.advocates) assert.equal(cardView(start, key).reserveVerdict, false, key);
  assert.equal(cardView(during, ruling.speaker_key).reserveVerdict, true);
  for (const key of start.judges) assert.equal(cardView(replay(list), key).reserveVerdict, false, key);
  const stopped = replay(events("stopped"));
  for (const key of stopped.judges) assert.equal(cardView(stopped, key).reserveVerdict, false, key);
});

test("the status line follows the phases", () => {
  const list = events("finished-multi");
  const firstJudge = list.findIndex(
    (e) => e.type === "attempt_started" && initialState(pageData()).judges.includes(e.speaker_key),
  );

  assert.equal(pageView(initialState(pageData())).statusText, words.status_waiting);
  assert.equal(pageView(replay(list.slice(0, 1))).statusText, fill(words.status_arguments, { done: 0, total: 4 }));
  assert.equal(pageView(replay(list.slice(0, firstJudge + 1))).statusText, fill(words.status_rulings, { done: 0, total: 3 }));
  assert.equal(pageView(replay(list)).statusText, words.status_finished);
  assert.equal(pageView(replay(events("advocate-failed"))).statusText, words.status_failed);
  assert.equal(pageView(replay(events("stopped"))).statusText, words.status_stopped);
});

test("the mode and seed chips come from hearing_started", () => {
  const list = events("finished-single-repair");
  const view = pageView(replay(list.slice(0, 1)));

  assert.equal(view.modeText, "Offline hearing");
  assert.equal(view.seedText, fill(words.seed_label, { seed: list[0].seed, prompt_version: list[0].prompt_version }));
  assert.equal(pageView(initialState(pageData())).seedText, "");
});

test("the count reads as a plain count under its label, never a verdict", () => {
  const list = events("finished-multi");
  const count = list.find((e) => e.type === "count").count;
  const view = pageView(replay(list)).count;
  const expected = [
    ...Object.entries(count.counts).map(([verdict, n]) => `${n} ${verdict.toLowerCase()}`),
    `${count.not_given} ${words.count_not_given}`,
  ].join(", ");

  assert.deepEqual(view, { label: "Count of rulings (not the court's verdict)", text: expected });
  assert.equal(pageView(replay(events("stopped"))).count, null);
});

test("banners: failed per reason, stopped with the event's message, connection lost", () => {
  assert.deepEqual(pageView(replay(events("advocate-failed"))).banner, {
    kind: "failed",
    title: words.banner_failed_title,
    body: words.banner_failed_advocate,
    actions: [],
  });
  assert.equal(pageView(replay(events("auth-failed"))).banner.body, words.banner_failed_auth);
  assert.ok(words.banner_failed_credit.startsWith("The budget for real hearings is used up"));
  const stopped = events("stopped");
  assert.equal(pageView(replay(stopped)).banner.body, stopped.at(-1).message);
  assert.equal(pageView(replay(events("finished-multi"))).banner, null);

  const lost = streamClosed(replay(events("finished-multi").slice(0, 30)));
  const view = pageView(lost);
  assert.equal(view.connectionLost, true);
  assert.deepEqual(view.banner.actions, ["reload", "home"]);
  assert.equal(view.statusText, words.status_connection_lost);
  assert.ok(!`${view.banner.title} ${view.banner.body}`.toLowerCase().includes("restart"));
});

test("announcements: four arguments, then three rulings, then the end; never text", () => {
  const list = events("finished-multi");
  const state = replay(list);
  const name = (key) => state.speakers[key].name;
  const firstStarts = replay(list.filter((e) => ["hearing_started", "attempt_started", "text"].includes(e.type)));

  assert.deepEqual(firstStarts.announcements, []);
  const kinds = state.announcements.map((a) => a.kind);
  assert.deepEqual(kinds, [
    ...Array(4).fill("argument_done"),
    ...Array(3).fill("ruling_done"),
    "finished",
  ]);
  const said = announcements(state);
  const rulings = state.announcements.filter((a) => a.kind === "ruling_done");
  assert.equal(said[4], fill(words.announce_ruling_done, { name: name(rulings[0].key), verdict: rulings[0].verdict }));
  assert.equal(said.at(-1), words.announce_finished);
  const texts = list.filter((e) => e.type === "text").map((e) => e.text.trim()).filter((t) => t.length > 12);
  for (const line of said) assert.ok(!texts.some((t) => line.includes(t)), line);
});

test("announcements are not repeated when events are", () => {
  const list = events("ruling-not-given");
  const once = replay(list);
  const state = initialState(pageData());
  list.forEach((event, i) => {
    apply(state, i, event);
    apply(state, i, event);
  });

  assert.deepEqual(state.announcements, once.announcements);
  assert.ok(once.announcements.some((a) => a.kind === "ruling_not_given"));
});

// --- The download link (#84): shown only once a final event is applied ----------------------

test("the download link shows after each end: finished, failed and stopped", () => {
  for (const name of ["finished-multi", "advocate-failed", "auth-failed", "stopped"]) {
    assert.equal(pageView(replay(events(name))).exportShown, true, name);
  }
});

test("the download link is hidden before each fixture's final event", () => {
  for (const name of ["finished-multi", "advocate-failed", "stopped"]) {
    assert.equal(pageView(replay(events(name).slice(0, -1))).exportShown, false, name);
  }
  assert.equal(pageView(initialState(pageData())).exportShown, false);
});

test("the download link stays hidden after a connection lost before the end", () => {
  const state = replay(events("finished-multi").slice(0, 10));
  streamClosed(state);

  assert.equal(state.connectionLost, true);
  assert.equal(pageView(state).exportShown, false);
});

// --- "typing" (group-chat-layout, #90) ------------------------------------------------------

// One advocate's attempts, by hand: the fields the handlers read.
const started = (key, attempt) => ({ type: "attempt_started", speaker_key: key, attempt, model: "m", purpose: "argue" });
const piece = (key, attempt, text) => ({ type: "text", speaker_key: key, attempt, text });
const failed = (key, attempt) => ({ type: "attempt_failed", speaker_key: key, attempt, outcome: "error", usage: null });

test("typing shows after a speaker starts, before any text, without the caret", () => {
  const state = initialState(pageData());
  const key = state.advocates[0];
  assert.equal(cardView(state, key).typing, false); // waiting

  apply(state, 0, started(key, 1));

  assert.equal(cardView(state, key).typing, true);
  assert.equal(cardView(state, key).caret, false);
});

test("typing and the caret never show together: typing while empty, the caret once text comes (B151)", () => {
  const state = initialState(pageData());
  const key = state.advocates[0];
  apply(state, 0, started(key, 1));
  const empty = cardView(state, key);
  assert.deepEqual([empty.typing, empty.caret], [true, false]);

  apply(state, 1, piece(key, 1, "First words."));

  const writing = cardView(state, key);
  assert.deepEqual([writing.typing, writing.caret], [false, true]);
});

test("typing hides once text comes; the caret stays", () => {
  const state = initialState(pageData());
  const key = state.advocates[0];
  apply(state, 0, started(key, 1));

  apply(state, 1, piece(key, 1, "First words."));

  assert.equal(cardView(state, key).typing, false);
  assert.equal(cardView(state, key).caret, true);
});

test("typing shows again on a retry after an attempt with text failed, until the new text", () => {
  const state = initialState(pageData());
  const key = state.advocates[0];
  [started(key, 1), piece(key, 1, "Lost words."), failed(key, 1)].forEach((e, i) => apply(state, i, e));
  assert.equal(state.speakers[key].state, "retrying");
  assert.equal(cardView(state, key).typing, true);

  apply(state, 3, started(key, 2));
  assert.equal(cardView(state, key).typing, true);
  apply(state, 4, piece(key, 2, "New words."));
  assert.equal(cardView(state, key).typing, false);
});

test("typing only while speaking or retrying with no text, never after a lost connection", () => {
  const state = initialState(pageData());
  const key = state.advocates[0];
  for (const name of CARD_STATES) {
    state.speakers[key].state = name;
    state.speakers[key].text = "";
    assert.equal(cardView(state, key).typing, ["speaking", "retrying"].includes(name), name);
  }
  state.speakers[key].state = "speaking";
  streamClosed(state);
  assert.equal(cardView(state, key).typing, false);
});

test("typing follows the events one by one in every fixture, and is off for every card at the end", () => {
  for (const name of FIXTURES) {
    const list = events(name);
    const state = initialState(pageData());
    list.forEach((event, index) => {
      apply(state, index, event);
      for (const key of state.order) {
        const view = cardView(state, key);
        const card = state.speakers[key];
        const live = (card.state === "speaking" || card.state === "retrying") && !state.connectionLost;
        const where = `${name} #${index} ${key}`;
        assert.equal(view.typing, live && card.text === "", where);
        assert.equal(view.caret, live && card.text !== "", where);
        assert.ok(!(view.typing && view.caret), where); // never both (B151)
      }
    });
    const whole = replay(list);
    for (const key of state.order) {
      assert.equal(cardView(state, key).typing, false, `${name} ${key}`);
      assert.deepEqual(cardView(whole, key), cardView(state, key), `${name} ${key}`);
    }
  }
});

test("typing adds no announcement", () => {
  const state = initialState(pageData());
  const key = state.advocates[0];
  apply(state, 0, started(key, 1));
  assert.deepEqual(announcements(state), []);
});
