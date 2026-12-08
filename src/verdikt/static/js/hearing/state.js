// The hearing page's starting state, built from the page data the server put in the page.
// Pure: no browser objects. The state is plain data (no Sets, no class instances), so two
// states can be compared with a deep equality check, which the tests rely on.

export const CARD_STATES = [
  "waiting",
  "speaking",
  "retrying",
  "done",
  "failed",
  "not_given",
  "stopped",
];

// A card in one of these states is finished with: later events for its speaker change nothing.
export const TERMINAL_STATES = ["done", "failed", "not_given", "stopped"];

function newCard(speaker, judgeSide) {
  return {
    key: speaker.key,
    name: speaker.name,
    side: speaker.side,
    judge: speaker.side === judgeSide,
    state: "waiting",
    attempt: 0,
    text: "",
    discarded: [],
    model: null,
    switchedFrom: null,
    note: null,
    usage: { input: 0, output: 0, cost: 0, latency: 0, calls: 0, incomplete: false },
    verdict: null,
    sections: null,
    announced: [],
  };
}

export function initialState(pageData) {
  // A judge's side is the one that is not an advocate's seat (the page data lists the seats).
  const isAdvocate = (speaker) => pageData.seats.includes(speaker.side);
  const judgeSide = pageData.speakers.find((speaker) => !isAdvocate(speaker))?.side;
  const speakers = {};
  for (const speaker of pageData.speakers) {
    speakers[speaker.key] = newCard(speaker, judgeSide);
  }
  return {
    page: pageData,
    order: pageData.speakers.map((speaker) => speaker.key),
    advocates: pageData.speakers.filter(isAdvocate).map((speaker) => speaker.key),
    judges: pageData.speakers.filter((speaker) => !isAdvocate(speaker)).map((s) => s.key),
    speakers,
    lastIndex: -1,
    mode: null,
    seed: null,
    promptVersion: null,
    phase: "waiting",
    ended: false,
    connectionLost: false,
    banner: null,
    count: null,
    totals: null,
    announcements: [],
  };
}
