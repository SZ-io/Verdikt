// The home page's only script (#76): it wires the start form to reply.js and decides nothing
// itself. It writes text with textContent, switches the disabled flag and one class, moves the
// focus and scrolls when the view asks, and goes to the hearing's page for a good reply.
//
// Everything is inside startForm, which takes the page, the window, the request function, the
// navigation and the timeout, so tests/js/start/main.test.js can run it with stand-ins and no
// real waiting. The last lines run it with the real ones, only in a browser.

import {
  START_TIMEOUT_MS,
  begin,
  failed,
  finish,
  outcome,
  pageShown,
  startState,
  takeRequests,
  view,
} from "./reply.js";
import { setupSnowToggle } from "../snow/toggle.js";

const field = (root, name) => root.querySelector(`[data-field="${name}"]`);

function setText(element, text) {
  if (element.textContent !== text) element.textContent = text;
}

export function startForm({ doc, win, request, assign, timeout }) {
  const data = JSON.parse(doc.getElementById("page-data").textContent);
  const form = field(doc, "form");
  const button = field(doc, "button");
  const banner = field(doc, "banner");
  const oldBanner = field(doc, "old-banner");
  const status = field(doc, "status");
  const state = startState();

  function render() {
    const shown = view(state, data.words);
    button.disabled = shown.disabled;
    button.classList.toggle("is-busy", shown.busy);
    setText(status, shown.status);
    setText(banner, shown.banner ?? "");
    setText(oldBanner, shown.oldBanner ?? "");
    if (shown.focus) button.focus();
    // After the focus: the banner sits under the button and may still be below the window.
    if (shown.scroll) banner.scrollIntoView({ block: "nearest" });
    takeRequests(state);
  }

  async function send(token, mode) {
    let result;
    try {
      const response = await request(data.start_url, {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify({ mode }),
        signal: timeout(START_TIMEOUT_MS),
        cache: "no-store",
      });
      const body = response.status === 201 ? await response.json().catch(() => undefined) : null;
      result = outcome(response.status, response.headers.get("Retry-After"), body);
    } catch {
      failed(state, token); // no reply: the network failed or the timeout stopped the request
      render();
      return;
    }
    const url = finish(state, token, result);
    render();
    if (url !== null) assign(url);
  }

  // The form's submit covers the button and Enter on a radio. A native submission is never
  // wanted: it would only reload the home page.
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const token = begin(state);
    if (token === null) return; // a request is already in flight
    render();
    send(token, form.elements.mode.value);
  });

  // Back after a start shows this page from the back-forward cache, as it was left.
  win.addEventListener("pageshow", (event) => {
    if (!event.persisted) return;
    pageShown(state, true);
    render();
  });

  // A first load writes the idle view, so a state the browser restored (Firefox keeps a
  // button's disabled flag on a reload) cannot stick (B119).
  render();
  button.classList.remove("js-reveal");
}

if (typeof document !== "undefined") {
  setupSnowToggle(document, window); // the snow button (#99), as every page's one script does
  startForm({
    doc: document,
    win: window,
    request: (url, init) => fetch(url, init),
    assign: (url) => location.assign(url),
    timeout: (ms) => AbortSignal.timeout(ms),
  });
}
