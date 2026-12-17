// The home page's only script (#76, issue 109): it wires the two start forms and the real box to
// reply.js and real.js and decides nothing itself. It writes text with textContent, switches the
// disabled flags and three classes, moves the focus and scrolls when a view asks, and goes to the
// hearing's page for a good reply.
//
// Everything is inside startForms, which takes the page, the window, the request function, the
// navigation and the timeout, so tests/js/start/main.test.js can run it with stand-ins and no
// real waiting. The last lines run it with the real ones, only in a browser.

import { CHECK_TIMEOUT_MS, beginCheck, checked, readState, realView } from "./real.js";
import {
  KINDS,
  START_TIMEOUT_MS,
  begin,
  failed,
  finish,
  outcome,
  pageShown,
  startBody,
  startState,
  takeRequests,
  view,
} from "./reply.js";
import { setupSnowToggle } from "../snow/toggle.js";

const field = (root, name) => root.querySelector(`[data-field="${name}"]`);

// A reply's JSON, or undefined when it holds none.
const jsonOf = (response) => response.json().catch(() => undefined);

function setText(element, text) {
  if (element.textContent !== text) element.textContent = text;
}

function findForm(doc, kind) {
  const form = doc.querySelector(`[data-start="${kind}"]`);
  return {
    form,
    button: field(form, "button"),
    banner: field(form, "banner"),
    oldBanner: field(form, "old-banner"),
    status: field(form, "status"),
  };
}

export function startForms({ doc, win, request, assign, timeout }) {
  const data = JSON.parse(doc.getElementById("page-data").textContent);
  const forms = Object.fromEntries(KINDS.map((kind) => [kind, findForm(doc, kind)]));
  const realBox = field(doc, "real-box");
  const modes = field(doc, "modes");
  const line = field(doc, "real-line");
  const texts = [...doc.querySelectorAll("[data-real]")];
  const state = startState(data.real_not_open);

  function renderForm(kind) {
    const { button, banner, oldBanner, status } = forms[kind];
    const shown = view(state, kind, data.words);
    button.disabled = shown.disabled;
    button.classList.toggle("is-busy", shown.busy);
    setText(status, shown.status);
    setText(banner, shown.banner ?? "");
    setText(oldBanner, shown.oldBanner ?? "");
    if (shown.focus) button.focus();
    // After the focus: the banner sits under the button and may still be below the window.
    if (shown.scroll) banner.scrollIntoView({ block: "nearest" });
  }

  function renderReal() {
    const shown = realView(state.real);
    realBox.classList.toggle("is-closed", shown.closed);
    modes.disabled = shown.closed;
    for (const text of texts) text.classList.toggle("is-shown", text.dataset.real === shown.shown);
    if (!shown.focus) return;
    line.focus();
    line.scrollIntoView({ block: "nearest" });
  }

  function render() {
    for (const kind of KINDS) renderForm(kind);
    renderReal();
    takeRequests(state);
  }

  // Ask whether real hearings are open, and show "checking" until the answer is here.
  async function check() {
    const number = beginCheck(state.real);
    render();
    if (number === null) return; // the server already said they are not
    let name;
    try {
      const response = await request(data.state_url, {
        headers: { Accept: "application/json" },
        signal: timeout(CHECK_TIMEOUT_MS),
        cache: "no-store",
      });
      name = readState(response.status, await jsonOf(response));
    } catch {
      name = readState(null); // no reply: the network failed or the timeout stopped the request
    }
    checked(state.real, number, name);
    render();
  }

  async function send(kind, token, mode) {
    let result;
    try {
      const response = await request(data.start_url, {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify(startBody(kind, mode)),
        signal: timeout(START_TIMEOUT_MS),
        cache: "no-store",
      });
      const body = await jsonOf(response);
      result = outcome(kind, response.status, response.headers.get("Retry-After"), body);
    } catch {
      failed(state, token); // no reply: the network failed or the timeout stopped the request
      render();
      return;
    }
    const url = finish(state, token, result);
    render();
    if (url !== null) assign(url);
  }

  // A form's submit covers its button and Enter on a radio. A native submission is never
  // wanted: it would only reload the home page.
  for (const kind of KINDS) {
    const { form } = forms[kind];
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      const token = begin(state, kind);
      if (token === null) return; // a request is in flight, or real hearings are not open
      render();
      send(kind, token, form.elements.mode?.value);
    });
  }

  // Back after a start shows this page from the back-forward cache, as it was left.
  win.addEventListener("pageshow", (event) => {
    if (!event.persisted) return;
    pageShown(state, true);
    check();
  });

  // A first load writes the idle view, so a state the browser restored (Firefox keeps a
  // button's disabled flag on a reload) cannot stick (B119).
  check();
  for (const kind of KINDS) forms[kind].button.classList.remove("js-reveal");
}

if (typeof document !== "undefined") {
  setupSnowToggle(document, window); // the snow button (#99), as every page's one script does
  startForms({
    doc: document,
    win: window,
    request: (url, init) => fetch(url, init),
    assign: (url) => location.assign(url),
    timeout: (ms) => AbortSignal.timeout(ms),
  });
}
