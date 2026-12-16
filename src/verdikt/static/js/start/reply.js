// The two start forms' rules (#76, issue 109), with no browser access, so Node can test every decision:
// one request at a time for both forms, the request's body, reading the start reply, the page URL
// and Retry-After checks, the banners, the reset after Back, and what each form's button, status
// region and banner show. real.js has the real box's own states.
// main.js wires the page to these and decides nothing itself.

import { REASONS, realState, realView, refuse } from "./real.js";

// The two forms, by the kind of hearing each one starts.
export const KINDS = ["real", "offline"];

// A sleeping site on the free plan takes about 17 s to wake, so a click has to wait for it.
export const START_TIMEOUT_MS = 60000;

// The only page a started hearing may lead to: the runner's ids are 32 lowercase hex characters
// (uuid4().hex; tests/test_start_form.py pins that on the server side).
export const PAGE_URL = /^\/hearings\/[0-9a-f]{32}$/;

const MAX_WAIT_S = 3600;

// The banner for each refused status; any other status is the generic start error.
const BANNER_BY_STATUS = { 503: "busy", 500: "setup_failed" };

// The wait in a Retry-After header: digits only, a whole number from 1 to 3600, else null
// ("in a moment"). An HTTP date, a decimal or a sign is not used, and no number is ever made up
// (B101).
export function retrySeconds(header) {
  if (typeof header !== "string" || !/^[0-9]+$/.test(header)) return null;
  const seconds = Number(header);
  return seconds >= 1 && seconds <= MAX_WAIT_S ? seconds : null;
}

// The page URL in a 201's parsed body, only if it is exactly a hearing's page; else null.
export function pageUrl(body) {
  if (body === null || typeof body !== "object") return null;
  return typeof body.url === "string" && PAGE_URL.test(body.url) ? body.url : null;
}

// The JSON body of a start: a real hearing has a mode, an offline one has nothing to choose.
export function startBody(kind, mode) {
  return kind === "real" ? { kind, mode } : { kind };
}

// What a reply means: {go: url}, {refused: reason} (a real start only), or {banner: kind} (with
// the seconds for "busy"). `body` is the parsed JSON, or undefined when it could not be parsed.
// Only the page URL and a known reason code are read from it, never a message: every text comes
// from the page words.
export function outcome(kind, status, retryAfter, body) {
  if (status === 201) {
    const url = pageUrl(body);
    return url === null ? { banner: "error" } : { go: url };
  }
  const reason = body?.detail?.reason;
  if (kind === "real" && status === 403 && REASONS.includes(reason)) return { refused: reason };
  const banner = BANNER_BY_STATUS[status] ?? "error";
  return banner === "busy" ? { banner, seconds: retrySeconds(retryAfter) } : { banner };
}

const noBanner = () => ({ banner: null, seconds: null, old: null, focus: false, scroll: false });

// The state of both forms. `current` is the token of the request in flight (null when idle) and
// `kind` the form it came from; every request gets a new token, so a late reply to an older
// request cannot decide a newer one. Each form has its own banner; `old` is the one a new try
// hid: it stays in the page, invisible, to keep its space (B122).
export function startState(notOpen) {
  return {
    current: null,
    kind: null,
    next: 1,
    forms: { real: noBanner(), offline: noBanner() },
    real: realState(notOpen),
  };
}

// A submit of one form: a new token, or null when a request of either form is already in flight,
// or when real hearings are not open. A banner on show in that form becomes its old banner.
export function begin(state, kind) {
  if (state.current !== null) return null;
  if (kind === "real" && !realView(state.real).canStart) return null;
  const token = state.next;
  const form = state.forms[kind];
  const old = form.banner === null ? form.old : { banner: form.banner, seconds: form.seconds };
  state.forms[kind] = { ...noBanner(), old };
  Object.assign(state, { current: token, kind, next: token + 1 });
  return token;
}

// A reply's outcome, for the request with this token. Returns the URL to go to, else null.
// A good start stays in flight until the page is left, so nothing can start a second one. A
// refusal with a reason ends the request and closes the real box. A banner ends it and asks for
// the focus on the form's button and the banner in view.
export function finish(state, token, result) {
  if (token === null || token !== state.current) return null; // a late reply: nothing changes
  if (result.go !== undefined) return result.go;
  state.current = null;
  if (result.refused !== undefined) {
    refuse(state.real, result.refused);
    return null;
  }
  const { banner, seconds = null } = result;
  // The new banner takes the place of the old one.
  state.forms[state.kind] = { banner, seconds, old: null, focus: true, scroll: true };
  return null;
}

// A request that got no reply: the network failed, or the timeout stopped it.
export function failed(state, token) {
  return finish(state, token, { banner: "network" });
}

// The page is shown again. From the back-forward cache (persisted), both forms are reset and
// whatever was in flight is dropped; the caller then asks for the real state again. A first load
// changes nothing. The token and the check number go on, so late replies stay late.
export function pageShown(state, persisted) {
  if (!persisted) return;
  const { next, real } = state;
  Object.assign(state, startState(real.notOpen), { next });
  state.real.check = real.check;
}

// main.js has moved the focus and scrolled: clear the one-time requests.
export function takeRequests(state) {
  for (const form of Object.values(state.forms)) Object.assign(form, { focus: false, scroll: false });
  state.real.focus = false;
}

function bannerText({ banner, seconds }, words) {
  if (banner === null) return null;
  if (banner !== "busy") return words[`start_${banner}`];
  if (seconds === null) return words.start_busy_soon;
  if (seconds === 1) return words.start_busy_one;
  return words.start_busy.replace("{seconds}", String(seconds));
}

// What one form shows. Every text comes from the page words; the button's two labels are in the
// page already, so main.js only shows the one that `busy` picks.
export function view(state, kind, words) {
  const form = state.forms[kind];
  const busy = state.current !== null && state.kind === kind;
  const idle = kind === "real" ? words.start_button : words.offline_button;
  return {
    disabled: busy || (kind === "real" && !realView(state.real).canStart),
    busy,
    label: busy ? words.starting : idle,
    status: busy ? words.starting : "",
    banner: bannerText(form, words),
    oldBanner: form.old === null ? null : bannerText(form.old, words),
    focus: form.focus,
    scroll: form.scroll,
  };
}
