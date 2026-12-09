// The start form's rules (#76), with no browser access, so Node can test every decision: one
// request at a time, reading the start reply, the page URL and Retry-After checks, the banner,
// the reset after Back, and what the button, the status region and the banner show.
// main.js wires the page to these and decides nothing itself.

// A sleeping site on the free plan takes about 17 s to wake, so a click has to wait for it.
export const START_TIMEOUT_MS = 60000;

// The only page a started hearing may lead to: the runner's ids are 32 lowercase hex characters
// (uuid4().hex; tests/test_start_form.py pins that on the server side).
export const PAGE_URL = /^\/hearings\/[0-9a-f]{32}$/;

const MAX_WAIT_S = 3600;

// The banner for each refused status; any other status is the generic start error.
const BANNER_BY_STATUS = { 503: "busy", 403: "demo_only", 500: "setup_failed" };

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

// What a reply means: {go: url}, or {banner: kind} (with the seconds for "busy"). `body` is the
// parsed JSON of a 201, or undefined when it could not be parsed. The reply's own message
// (`detail`) is never read: banner text comes only from the page words.
export function outcome(status, retryAfter, body) {
  if (status === 201) {
    const url = pageUrl(body);
    return url === null ? { banner: "error" } : { go: url };
  }
  const banner = BANNER_BY_STATUS[status] ?? "error";
  return banner === "busy" ? { banner, seconds: retrySeconds(retryAfter) } : { banner };
}

// The form's state. `current` is the token of the request in flight (null when idle); every
// request gets a new token, so a late reply to an older request cannot decide a newer one.
// `old` is the banner a new try hid: it stays in the page, invisible, to keep its space (B122).
export function startState() {
  return {
    current: null,
    next: 1,
    banner: null,
    seconds: null,
    old: null,
    focus: false,
    scroll: false,
  };
}

// A submit: a new token, or null when a request is already in flight (the second submit).
// A banner on show becomes the hidden old banner.
export function begin(state) {
  if (state.current !== null) return null;
  const token = state.next;
  const old = state.banner === null ? state.old : { banner: state.banner, seconds: state.seconds };
  Object.assign(state, { current: token, next: token + 1, banner: null, seconds: null, old });
  Object.assign(state, { focus: false, scroll: false });
  return token;
}

// A reply's outcome, for the request with this token. Returns the URL to go to, else null.
// A good start stays in flight until the page is left, so nothing can start a second one. A
// banner ends the request and asks for the focus on the button and the banner in view.
export function finish(state, token, result) {
  if (token === null || token !== state.current) return null; // a late reply: nothing changes
  if (result.go !== undefined) return result.go;
  Object.assign(state, { current: null, banner: result.banner, seconds: result.seconds ?? null });
  state.old = null; // the new banner takes the place of the old one
  Object.assign(state, { focus: true, scroll: true });
  return null;
}

// A request that got no reply: the network failed, or the timeout stopped it.
export function failed(state, token) {
  return finish(state, token, { banner: "network" });
}

// The page is shown again. From the back-forward cache (persisted), it is reset: whatever was
// in flight is dropped. A first load changes nothing.
export function pageShown(state, persisted) {
  if (!persisted) return;
  Object.assign(state, startState(), { next: state.next });
}

// main.js has moved the focus and scrolled: clear the one-time requests.
export function takeRequests(state) {
  state.focus = false;
  state.scroll = false;
}

function bannerText({ banner, seconds }, words) {
  if (banner === null) return null;
  if (banner !== "busy") return words[`start_${banner}`];
  if (seconds === null) return words.start_busy_soon;
  if (seconds === 1) return words.start_busy_one;
  return words.start_busy.replace("{seconds}", String(seconds));
}

// What the page shows. Every text comes from the page words.
export function view(state, words) {
  const busy = state.current !== null;
  return {
    disabled: busy,
    busy,
    label: busy ? words.starting : words.start_button,
    status: busy ? words.starting : "",
    banner: bannerText(state, words),
    oldBanner: state.old === null ? null : bannerText(state.old, words),
    focus: state.focus,
    scroll: state.scroll,
  };
}
