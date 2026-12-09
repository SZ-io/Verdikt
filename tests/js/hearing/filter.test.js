import assert from "node:assert/strict";
import { test } from "node:test";

import {
  DEFAULT_FILTER,
  filterView,
  placeOnShow,
} from "../../../src/verdikt/static/js/hearing/filter.js";
import { apply, streamClosed } from "../../../src/verdikt/static/js/hearing/reducer.js";
import { initialState } from "../../../src/verdikt/static/js/hearing/state.js";
import { announcements, cardView } from "../../../src/verdikt/static/js/hearing/view.js";
import { events, FIXTURES, pageData, replay } from "./fixtures.js";

// The page data's filters are everyone, each seat (from case.py), then judges.
const DATA = pageData();
const [FIRST_SEAT, SECOND_SEAT] = DATA.seats;
// A copy, so a bug that changed the page data could never make a loop below run forever.
const CHOICES = [...DATA.filters];
const pressed = (view) => view.buttons.filter((b) => b.pressed).map((b) => b.key);

// --- Each filter shows one group of cards --------------------------------------------------

test("the filters come from the page data: everyone, each seat, judges", () => {
  assert.deepEqual(DATA.filters, ["everyone", ...DATA.seats, "judges"]);
  assert.equal(DEFAULT_FILTER, "everyone");
});

test("Everyone hides nothing", () => {
  const view = filterView(DATA, "everyone");

  assert.deepEqual(pressed(view), ["everyone"]);
  assert.equal(view.hideArguments, false);
  assert.equal(view.hideRulings, false);
  assert.deepEqual(view.hideSeats, { [FIRST_SEAT]: false, [SECOND_SEAT]: false });
});

test("the first seat (Defense) shows its column only: the other column and the rulings hide", () => {
  const view = filterView(DATA, FIRST_SEAT);

  assert.deepEqual(pressed(view), [FIRST_SEAT]);
  assert.equal(view.hideArguments, false);
  assert.equal(view.hideRulings, true);
  assert.deepEqual(view.hideSeats, { [FIRST_SEAT]: false, [SECOND_SEAT]: true });
});

test("the second seat (Prosecution) shows its column only: the other column and the rulings hide", () => {
  const view = filterView(DATA, SECOND_SEAT);

  assert.deepEqual(pressed(view), [SECOND_SEAT]);
  assert.equal(view.hideArguments, false);
  assert.equal(view.hideRulings, true);
  assert.deepEqual(view.hideSeats, { [FIRST_SEAT]: true, [SECOND_SEAT]: false });
});

test("Judges shows the rulings only: the arguments hide", () => {
  const view = filterView(DATA, "judges");

  assert.deepEqual(pressed(view), ["judges"]);
  assert.equal(view.hideArguments, true);
  assert.equal(view.hideRulings, false);
  assert.deepEqual(view.hideSeats, { [FIRST_SEAT]: false, [SECOND_SEAT]: false });
});

test("exactly one button is pressed for every choice, in the page data's order", () => {
  for (const choice of CHOICES) {
    const view = filterView(DATA, choice);
    assert.deepEqual(
      view.buttons.map((b) => b.key),
      CHOICES,
    );
    assert.deepEqual(pressed(view), [choice]);
    assert.equal(view.choice, choice);
  }
});

test("an unknown choice means Everyone", () => {
  const everyone = filterView(DATA, "everyone");
  for (const choice of ["nope", undefined, "", null, "toString", "judge"]) {
    assert.deepEqual(filterView(DATA, choice), everyone, String(choice));
  }
});

test("never hidden: the view has no key for the status line, banners, count or totals", () => {
  for (const choice of CHOICES) {
    assert.deepEqual(Object.keys(filterView(DATA, choice)).sort(), [
      "buttons",
      "choice",
      "hideArguments",
      "hideRulings",
      "hideSeats",
    ]);
  }
});

// --- Filtering keeps every card up to date -------------------------------------------------

test("the filter leaves the state alone, in every fixture", () => {
  for (const name of FIXTURES) {
    const state = replay(events(name));
    const before = structuredClone(state);

    for (const choice of CHOICES) filterView(state.page, choice);

    assert.deepEqual(state, before, name);
  }
});

test("hidden cards keep updating: half, Judges, the rest, Everyone equals no filter", () => {
  for (const name of FIXTURES) {
    const list = events(name);
    const half = Math.floor(list.length / 2);
    const state = initialState(pageData());
    list.slice(0, half).forEach((event, i) => apply(state, i, event));
    let view = filterView(state.page, "judges");
    list.slice(half).forEach((event, i) => apply(state, half + i, event));
    view = filterView(state.page, "everyone");

    const plain = replay(list);
    assert.equal(view.hideArguments || view.hideRulings, false);
    for (const key of plain.order) {
      assert.deepEqual(cardView(state, key), cardView(plain, key), `${name} ${key}`);
    }
  }
});

test("a hidden speaker's finish is announced, and a click is not", () => {
  const list = events("finished-multi");
  const firstDone = list.findIndex((e) => e.type === "argument_done");
  const state = initialState(pageData());
  list.slice(0, firstDone).forEach((event, i) => apply(state, i, event));
  const said = announcements(state).length;

  filterView(state.page, "judges"); // the advocates are hidden now
  assert.equal(announcements(state).length, said, "choosing a filter announces nothing");

  apply(state, firstDone, list[firstDone]);
  const name = state.speakers[list[firstDone].speaker_key].name;
  assert.equal(announcements(state).length, said + 1);
  assert.ok(announcements(state).at(-1).includes(name));

  assert.deepEqual(announcements(state), announcements(replay(list.slice(0, firstDone + 1))));
});

// --- A text box shown again follows its text -----------------------------------------------

test("placeOnShow: a live box that was following goes to the end", () => {
  assert.equal(placeOnShow({ following: true, finishedWhileHidden: false }), "end");
});

test("placeOnShow: a box the reader scrolled up in keeps its place", () => {
  assert.equal(placeOnShow({ following: false, finishedWhileHidden: false }), "keep");
});

test("placeOnShow: a speaker that finished while hidden shows its start", () => {
  assert.equal(placeOnShow({ following: true, finishedWhileHidden: true }), "start");
  assert.equal(placeOnShow({ following: false, finishedWhileHidden: true }), "start");
});

test("placeOnShow: a box that was done before it was hidden stays where it was", () => {
  // Scrolled by the reader: kept. At its end: the end, which is the same place, since a finished
  // speech no longer grows.
  assert.equal(placeOnShow({ following: false, finishedWhileHidden: false }), "keep");
  assert.equal(placeOnShow({ following: true, finishedWhileHidden: false }), "end");
});

// B129: a box that was following when hidden, whose speaker then stopped without finishing.
// From a real hearing: an advocate is speaking (its box following) when the filter hides it, more
// text arrives, then the hearing ends for it in one of three ways; the box is shown again.
function hiddenWhileSpeaking(end) {
  const list = events("finished-multi");
  const key = list.find((e) => e.type === "text").speaker_key;
  const texts = list.map((e, i) => [e, i]).filter(([e]) => e.type === "text" && e.speaker_key === key);
  const hideAt = texts[4][1];
  const showAt = texts[14][1];
  const state = replay(list.slice(0, hideAt + 1));
  const before = { state: state.speakers[key].state, length: state.speakers[key].text.length };
  list.slice(hideAt + 1, showAt + 1).forEach((event, i) => apply(state, hideAt + 1 + i, event));
  end(state, showAt + 1);
  const card = state.speakers[key];
  return {
    card,
    view: cardView(state, key),
    before,
    place: placeOnShow({
      following: true,
      finishedWhileHidden: card.state === "done" && before.state !== "done",
    }),
  };
}

test("placeOnShow: was following, connection lost while hidden: the end of the text", () => {
  const { card, view, before, place } = hiddenWhileSpeaking((state) => streamClosed(state));

  assert.equal(before.state, "speaking");
  assert.equal(view.caret, false, "no longer live");
  assert.notEqual(card.state, "done");
  assert.ok(card.text.length > before.length, "text arrived while hidden");
  assert.equal(place, "end");
});

test("placeOnShow: was following, hearing stopped while hidden: the end", () => {
  const stop = events("stopped").at(-1);
  const { card, view, place } = hiddenWhileSpeaking((state, i) => apply(state, i, stop));

  assert.equal(stop.type, "hearing_stopped");
  assert.equal(card.state, "stopped");
  assert.equal(view.caret, false);
  assert.equal(place, "end");
});

test("placeOnShow: was following, hearing failed while hidden: the end", () => {
  const fail = events("auth-failed").at(-1);
  const { card, view, place } = hiddenWhileSpeaking((state, i) => apply(state, i, fail));

  assert.equal(fail.type, "hearing_failed");
  assert.ok(["stopped", "failed"].includes(card.state), card.state);
  assert.equal(view.caret, false);
  assert.equal(place, "end");
});
