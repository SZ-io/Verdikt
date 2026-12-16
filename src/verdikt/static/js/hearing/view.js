// What the page shows, worked out from the state: one view per card and one for the page.
// Pure: no browser objects. Every word comes from the page data's words (labels.py); render.js
// only writes these views into the page and decides nothing.

import { TERMINAL_STATES } from "./state.js";

// "{name}: argument done." with { name: "..." } -> the words with the values put in.
export function fill(template, values) {
  return template.replace(/\{(\w+)\}/g, (whole, name) =>
    Object.hasOwn(values, name) ? String(values[name]) : whole,
  );
}

const number = (n) => n.toLocaleString("en-US");
const money = (usd) => `$${usd.toFixed(usd > 0 && usd < 0.01 ? 4 : 2)}`;

// An offline hearing ran no model and cost nothing, so its page shows neither (issue 109): the
// events still carry the fake client's made-up names and zero costs, and these three lines are
// where the page leaves them out. render.js hides an empty line; a card keeps its space.
function modelText(card, words, offline) {
  if (offline) return words.model_offline;
  const model = card.model ?? words.model_none;
  return `${words.model_label}: ${card.switchedFrom ? `${card.switchedFrom} → ${model}` : model}`;
}

function usageText(card, words, offline) {
  const u = card.usage;
  if (offline || u.calls === 0) return "";
  const parts = [
    fill(words.usage_line, {
      input: number(u.input),
      output: number(u.output),
      cost: money(u.cost),
      latency: u.latency.toFixed(1),
    }),
  ];
  if (u.calls > 1) parts.push(fill(words.usage_calls, { calls: u.calls }));
  if (u.incomplete) parts.push(words.usage_incomplete);
  return parts.join(" · ");
}

export function cardView(state, key) {
  const card = state.speakers[key];
  const words = state.page.words;
  // The caret says "text is arriving": not once the connection is lost (the label keeps the
  // last state known, since the page cannot know what happened after it).
  const live = (card.state === "speaking" || card.state === "retrying") && !state.connectionLost;
  return {
    stateClass: `s-${card.state.replace("_", "-")}`,
    label: words[`state_${card.state}`],
    modelText: modelText(card, words, state.page.offline),
    usageText: usageText(card, words, state.page.offline),
    noteText: card.note ? words[`note_${card.note}`] : "",
    discarded: card.discarded.map((d) => ({
      summary: fill(words.discarded_attempt, { attempt: d.attempt }),
      text: d.text,
    })),
    // The verdict line shows from ruling_done until the full ruling arrives; then the ruling's
    // own Verdict section holds it (render.js gives that section the verdict's look).
    verdictText: card.state === "done" && card.verdict && !card.sections ? card.verdict : "",
    // "The full ruling appears when the hearing ends": only while that can still happen.
    verdictNote:
      card.state === "done" && card.verdict && !card.sections && !state.ended ? words.verdict_pending : "",
    // A judge's verdict line and its note keep their space until the verdict can no longer
    // arrive, so a judge who rules never moves the cards below (on a phone they are stacked).
    reserveVerdict: card.judge && card.sections === null && !state.ended,
    text: card.text,
    showText: card.sections === null,
    // A page word (section_<key>, issue 101) replaces a heading where one exists: the advocates'
    // "Strongest objection". Every other part keeps the format's heading.
    sections: card.sections && card.sections.map((s) => ({ ...s, label: words[`section_${s.key}`] ?? s.label })),
    // The caret and "typing" (#90) never show together (B151): "typing" while the speaker's
    // current attempt has no text yet, then the caret alone once text comes.
    caret: live && card.text !== "",
    typing: live && card.text === "",
    showMore: card.state === "done" && card.text !== "",
  };
}

const finishedCount = (state, keys) =>
  keys.filter((key) => TERMINAL_STATES.includes(state.speakers[key].state)).length;

function statusText(state, words) {
  if (state.connectionLost) return words.status_connection_lost;
  switch (state.phase) {
    case "arguments":
      return fill(words.status_arguments, {
        done: finishedCount(state, state.advocates),
        total: state.advocates.length,
      });
    case "rulings":
      return fill(words.status_rulings, {
        done: finishedCount(state, state.judges),
        total: state.judges.length,
      });
    case "finished":
      return words.status_finished;
    case "failed":
      return words.status_failed;
    case "stopped":
      return words.status_stopped;
    default:
      return words.status_waiting;
  }
}

const FAILURE_WORDS = {
  advocate_without_argument: "banner_failed_advocate",
  auth: "banner_failed_auth",
  credit: "banner_failed_credit",
};

function bannerView(state, words) {
  if (state.connectionLost) {
    return {
      kind: "connection",
      title: words.banner_connection_title,
      body: words.banner_connection_body,
      actions: ["reload", "home"],
    };
  }
  if (!state.banner) return null;
  if (state.banner.kind === "failed") {
    const body = words[FAILURE_WORDS[state.banner.reason]] ?? "";
    return { kind: "failed", title: words.banner_failed_title, body, actions: [] };
  }
  return { kind: "stopped", title: words.banner_stopped_title, body: state.banner.message, actions: [] };
}

function countView(state, words) {
  if (!state.count) return null;
  const parts = state.count.rows.map(([verdict, n]) => `${n} ${verdict.toLowerCase()}`);
  parts.push(`${state.count.notGiven} ${words.count_not_given}`);
  return { label: state.count.label, text: parts.join(", ") };
}

function totalsText(state, words) {
  const t = state.totals;
  if (!t || state.page.offline) return "";
  const parts = [fill(words.totals, { input: number(t.input), output: number(t.output), cost: money(t.cost) })];
  if (!t.complete) parts.push(words.usage_incomplete);
  return parts.join(" · ");
}

// The kind of hearing, where the mode shows: a real one names its mode.
function kindText(state, words) {
  if (!state.mode) return "";
  if (state.page.offline) return words.kind_offline;
  return fill(words.kind_real, { mode: words[`mode_${state.mode}`] });
}

export function pageView(state) {
  const words = state.page.words;
  return {
    statusText: statusText(state, words),
    modeText: kindText(state, words),
    seedText:
      state.seed === null ? "" : fill(words.seed_label, { seed: state.seed, prompt_version: state.promptVersion }),
    banner: bannerView(state, words),
    connectionLost: state.connectionLost,
    count: countView(state, words),
    totalsText: totalsText(state, words),
    exportShown: state.ended, // the download link (#84): only once a final event is applied
  };
}

// The announcements so far, as the words the one live region reads out.
export function announcements(state) {
  const words = state.page.words;
  return state.announcements.map((a) => {
    const name = a.key ? state.speakers[a.key].name : "";
    return fill(words[`announce_${a.kind}`], { name, verdict: a.verdict ?? "" });
  });
}
