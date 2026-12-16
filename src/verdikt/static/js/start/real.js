// The real box's rules (issue 109), with no browser access: which state real hearings are in, reading
// the server's answer about it, and what the box shows. A state is "checking", "open", or one of
// the reasons below; each has its own text in the page (labels.py, real_<state>).

// How long the script waits to hear whether real hearings are open.
export const CHECK_TIMEOUT_MS = 10000;

// Why a real hearing can't start: the server's reason codes (verdikt.real.RealState).
export const REASONS = ["budget", "not_open", "unchecked"];

// `notOpen`: the server already knows that real hearings are not open (no key), so nothing is
// asked. `check` is the number of the last question, so a late answer to an older one is ignored.
export function realState(notOpen) {
  return { notOpen, name: notOpen ? "not_open" : "checking", check: 0, focus: false };
}

// A new question to the server: its number, or null when there is nothing to ask.
export function beginCheck(real) {
  if (real.notOpen) return null;
  Object.assign(real, { name: "checking", check: real.check + 1, focus: false });
  return real.check;
}

// The state in a reply. `body` is the parsed JSON, or undefined when it could not be parsed.
// Anything but a 200 with a known state counts as "unchecked".
export function readState(status, body) {
  const state = status === 200 ? body?.state : undefined;
  return state === "open" || REASONS.includes(state) ? state : "unchecked";
}

// The answer to question number `check`, or "unchecked" when none came.
export function checked(real, check, name) {
  if (check === real.check) real.name = name;
}

// A start was refused with a reason: the box closes, and the focus goes to the reason, because
// the button that had it is now disabled.
export function refuse(real, reason) {
  Object.assign(real, { name: reason, focus: true });
}

export function realView(real) {
  return {
    shown: real.name, // which of the line's texts
    closed: REASONS.includes(real.name), // grey, with the mode choices disabled
    canStart: real.name === "open",
    focus: real.focus,
  };
}
