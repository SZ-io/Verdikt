// The hearing page's only script: it wires the parts together and holds no rules of its own.
// It also sets up the snow button (#99), as every page's one script does.
// stream.js -> reducer.js (the state) -> view.js (what to show) -> render.js (the page).
// The speaker filter (#73) is apart from that: filter.js decides, render.js shows; the choice
// is the one variable below, never part of the hearing state, and events never change it.

import { DEFAULT_FILTER, filterView } from "./filter.js";
import { HANDLERS } from "./handlers.js";
import { apply, streamClosed } from "./reducer.js";
import { setupSnowToggle } from "../snow/toggle.js";
import { render, renderFilter, setupPage } from "./render.js";
import { initialState } from "./state.js";
import { openStream } from "./stream.js";

setupSnowToggle(document, window); // the snow button (#99), first, so the snow fades in at once

const data = JSON.parse(document.getElementById("page-data").textContent);
const state = initialState(data);
const page = setupPage(document, state);

render(page, state);

let choice = DEFAULT_FILTER;
renderFilter(page, filterView(data, choice));
page.filter.group.addEventListener("click", (event) => {
  const button = event.target.closest("button[data-filter]");
  if (!button) return;
  choice = button.dataset.filter;
  renderFilter(page, filterView(data, choice));
});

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
