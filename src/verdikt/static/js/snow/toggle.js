// The snow button (#99): the only module that touches the page for the snow. It puts .snow-on on
// <html> (page.css shows the snow only then) and sets the button's aria-pressed (page.css shows
// the matching word). It writes no words. preference.js decides; this module only applies.

import { readSnow, saveSnow } from "./preference.js";

const SNOW_ON = "snow-on";
const BUTTON = "[data-snow-toggle]";

// A browser that blocks storage can throw on merely reaching localStorage.
export function browserStorage(win) {
  try {
    return win.localStorage;
  } catch {
    return null;
  }
}

export function applySnow(doc, on) {
  doc.documentElement.classList.toggle(SNOW_ON, on);
  const button = doc.querySelector(BUTTON);
  if (button) button.setAttribute("aria-pressed", String(on));
}

export function setupSnowToggle(doc, win) {
  const storage = browserStorage(win);
  let on = readSnow(storage);
  applySnow(doc, on);
  const button = doc.querySelector(BUTTON);
  if (button) {
    button.hidden = false;
    button.addEventListener("click", () => {
      on = !on;
      applySnow(doc, on);
      saveSnow(storage, on);
    });
  }
  // Back to a page kept in the back-forward cache: the choice may have changed elsewhere.
  win.addEventListener("pageshow", (event) => {
    if (!event.persisted) return;
    on = readSnow(storage);
    applySnow(doc, on);
  });
}
