// Shared by the hearing page's Node tests: the event fixtures and the page data, made by
// tests/make_event_fixtures.py from real offline hearings (tests/test_event_fixtures.py keeps
// them up to date), and small helpers to replay them.

import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

import { apply } from "../../../src/verdikt/static/js/hearing/reducer.js";
import { initialState } from "../../../src/verdikt/static/js/hearing/state.js";

const DATA = join(dirname(fileURLToPath(import.meta.url)), "..", "..", "data", "events");

export const FIXTURES = [
  "finished-multi",
  "finished-single-repair",
  "ruling-not-given",
  "advocate-failed",
  "auth-failed",
  "stopped",
];

const read = (name) => JSON.parse(readFileSync(join(DATA, `${name}.json`), "utf8"));

export const pageData = (overrides = {}) => ({ ...read("page-data"), ...overrides });
export const events = (name) => read(name);

// A fresh state with these events applied in order, each with its index in the list.
export function replay(list, data = pageData()) {
  const state = initialState(data);
  list.forEach((event, index) => apply(state, index, event));
  return state;
}

// The events of one speaker, of one type.
export const ofType = (list, type, key = null) =>
  list.filter((e) => e.type === type && (key === null || e.speaker_key === key));

// A small seeded random number generator (mulberry32: exact 32-bit integer steps), so the
// "random" resumes are the same on every run and every machine.
export function seeded(seed) {
  let value = seed >>> 0;
  return () => {
    value = (value + 0x6d2b79f5) >>> 0;
    let t = value;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
