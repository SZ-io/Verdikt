// The hearing page's only script: it wires the parts together and holds no rules of its own.
// stream.js -> reducer.js (the state) -> view.js (what to show) -> render.js (the page).

import { HANDLERS } from "./handlers.js";
import { apply, streamClosed } from "./reducer.js";
import { render, setupPage } from "./render.js";
import { initialState } from "./state.js";
import { openStream } from "./stream.js";

const data = JSON.parse(document.getElementById("page-data").textContent);
const state = initialState(data);
const page = setupPage(document, state);

render(page, state);
openStream(data.events_url, Object.keys(HANDLERS), {
  onEvent(index, event) {
    apply(state, index, event);
    render(page, state);
  },
  onClosed() {
    streamClosed(state);
    render(page, state);
  },
  isFinal: () => state.ended,
});
