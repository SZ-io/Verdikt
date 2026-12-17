// The event-type -> handler table: what each of the 13 event types (the engine's 12 and the
// runner's hearing_stopped) does to the page state. Pure: no browser objects, no words (the
// view turns the state into text). The event-to-page contract is in docs/design/hearing-page.md
// and the hearing-page change's design (D3).

import { TERMINAL_STATES } from "./state.js";

const isTerminal = (card) => TERMINAL_STATES.includes(card.state);

// Screen-reader announcements are kept as plain records; view.js words them. Each kind is
// announced at most once per card (or once per hearing), so a repeat never announces twice.
export function announce(state, kind, card = null, verdict = null) {
  if (card) {
    if (card.announced.includes(kind)) return;
    card.announced.push(kind);
  }
  state.announcements.push({ kind, key: card ? card.key : null, verdict });
}

function addUsage(card, usage) {
  card.usage.calls += 1;
  if (!usage) {
    card.usage.incomplete = true; // a call that reported no usage: the cost is not complete
    return;
  }
  card.usage.input += usage.input_tokens;
  card.usage.output += usage.output_tokens;
  if (usage.cost_usd === null) card.usage.incomplete = true; // the call's cost is unknown (B23)
  else card.usage.cost += usage.cost_usd;
  card.usage.latency += usage.latency_s;
}

// A checked answer as the card's labeled parts, under the format's headings from the page data:
// one part per heading, in order, a list as items. Shared by the advocates (argument_done, issue 101)
// and the judges (hearing_finished). view.js puts in a page word where one replaces a heading.
export function sectionsFrom(headings, answer) {
  return headings.map((heading) =>
    heading.is_list
      ? { key: heading.key, label: heading.label, items: [...answer[heading.key]] }
      : { key: heading.key, label: heading.label, text: answer[heading.key] },
  );
}

function totalsFrom(result) {
  return {
    input: result.total_input_tokens,
    output: result.total_output_tokens,
    cost: result.total_cost_usd,
    complete: result.cost_complete,
  };
}

// No card may stay Speaking, Retrying or Waiting once the hearing has ended.
function stopTheRest(state) {
  for (const card of Object.values(state.speakers)) {
    if (!isTerminal(card)) {
      card.state = "stopped";
      card.text = "";
    }
  }
}

function end(state, phase, kind) {
  state.phase = phase;
  state.ended = true;
  announce(state, kind);
}

export const HANDLERS = {
  hearing_started(state, event) {
    state.mode = event.mode;
    state.seed = event.seed;
    state.promptVersion = event.prompt_version;
    for (const [key, model] of Object.entries(event.models)) {
      if (state.speakers[key]) state.speakers[key].model = model;
    }
    state.phase = "arguments";
  },

  attempt_started(state, event) {
    const card = state.speakers[event.speaker_key];
    if (!card || isTerminal(card)) return;
    card.state = "speaking";
    card.attempt = event.attempt;
    card.text = "";
    // The model is not read here: it comes only from hearing_started and substitution (the
    // page spec). The engine runs every attempt on the model it last announced for that
    // speaker (tests/test_event_fixtures.py checks this), so the line never goes stale.
    if (event.purpose === "repair") card.note = "repair";
    if (card.judge && state.phase === "arguments") state.phase = "rulings";
  },

  text(state, event) {
    const card = state.speakers[event.speaker_key];
    // Only the speaker's current attempt counts: text from an older one is ignored.
    if (card && card.state === "speaking" && event.attempt === card.attempt) {
      card.text += event.text;
    }
  },

  attempt_finished(state, event) {
    const card = state.speakers[event.speaker_key];
    if (card) addUsage(card, event.usage);
  },

  attempt_failed(state, event) {
    const card = state.speakers[event.speaker_key];
    if (!card) return;
    if (event.attempt === card.attempt && card.text) {
      card.discarded.push({ attempt: event.attempt, text: card.text });
    }
    if (event.attempt === card.attempt) card.text = "";
    addUsage(card, event.usage);
    if (isTerminal(card)) return;
    if (event.outcome === "cancelled") {
      card.state = "stopped";
      card.note = "cancelled";
    } else {
      card.state = "retrying";
    }
  },

  repair_requested(state, event) {
    const card = state.speakers[event.speaker_key];
    if (card) card.note = "repair";
  },

  substitution(state, event) {
    const card = state.speakers[event.speaker_key];
    if (!card) return;
    card.switchedFrom = event.old_model;
    card.model = event.new_model;
    card.note = "switched";
  },

  argument_done(state, event) {
    const card = state.speakers[event.speaker_key];
    if (!card) return;
    card.state = event.given ? "done" : "failed";
    if (!event.given) card.note = "failed";
    // The labeled parts come only from here (issue 101): an event saved before the answer existed
    // has none, and the card keeps its plain text. The text stays in the state either way.
    if (event.given && event.answer) card.sections = sectionsFrom(state.page.headings.argument, event.answer);
    announce(state, event.given ? "argument_done" : "argument_failed", card);
  },

  ruling_done(state, event) {
    const card = state.speakers[event.speaker_key];
    if (!card) return;
    card.verdict = event.verdict;
    card.state = event.verdict === null ? "not_given" : "done";
    if (event.verdict === null) card.note = null; // "asking again" is over; the label says the rest
    announce(state, event.verdict === null ? "ruling_not_given" : "ruling_done", card, event.verdict);
  },

  count(state, event) {
    state.count = {
      label: event.count.label,
      rows: Object.entries(event.count.counts),
      notGiven: event.count.not_given,
    };
  },

  hearing_finished(state, event) {
    // The judges' full rulings. The advocates' parts came with their own argument_done.
    const headings = state.page.headings.ruling;
    for (const record of event.result.speakers) {
      const card = state.speakers[record.key];
      const answer = record.result && record.result.answer;
      if (!card || !card.judge || !answer) continue;
      card.sections = sectionsFrom(headings, answer);
      card.text = "";
    }
    state.totals = totalsFrom(event.result);
    stopTheRest(state);
    end(state, "finished", "finished");
  },

  hearing_failed(state, event) {
    state.banner = { kind: "failed", reason: event.failure.reason };
    const failed = state.speakers[event.failure.speaker_key];
    if (failed) {
      failed.state = "failed";
      failed.note = "failed";
      failed.text = "";
    }
    for (const record of event.result.speakers) {
      const card = state.speakers[record.key];
      if (card && ["cancelled", "not_run"].includes(record.status) && card !== failed) {
        card.state = "stopped";
        card.text = "";
      }
    }
    state.totals = totalsFrom(event.result);
    stopTheRest(state);
    end(state, "failed", "failed");
  },

  hearing_stopped(state, event) {
    state.banner = { kind: "stopped", message: event.message };
    stopTheRest(state);
    end(state, "stopped", "stopped");
  },
};
