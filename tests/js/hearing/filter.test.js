import assert from "node:assert/strict";
import { test } from "node:test";

import {
  DEFAULT_FILTER,
  filterView,
  placeOnShow,
} from "../../../src/verdikt/static/js/hearing/filter.js";
import { apply } from "../../../src/verdikt/static/js/hearing/reducer.js";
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
  assert.equal(placeOnShow({ live: true, following: true, finishedWhileHidden: false }), "end");
});

test("placeOnShow: a live box the reader scrolled up in keeps its place", () => {
  assert.equal(placeOnShow({ live: true, following: false, finishedWhileHidden: false }), "keep");
});

test("placeOnShow: a speaker that finished while hidden shows its start", () => {
  assert.equal(placeOnShow({ live: false, following: true, finishedWhileHidden: true }), "start");
  assert.equal(placeOnShow({ live: false, following: false, finishedWhileHidden: true }), "start");
});

test("placeOnShow: a box that was already done before it was hidden keeps its place", () => {
  assert.equal(placeOnShow({ live: false, following: true, finishedWhileHidden: false }), "keep");
  assert.equal(placeOnShow({ live: false, following: false, finishedWhileHidden: false }), "keep");
});
