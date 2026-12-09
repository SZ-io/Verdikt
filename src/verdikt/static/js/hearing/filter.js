// The speaker filter (#73): which parts of the page show for each choice. Pure: no browser
// objects, and no hearing state. The filter only shows or hides parts; it never changes the
// state, the events applied or the announcements, so a hidden card keeps updating.
//
// The choices come from the page data's "filters" (everyone, each seat from case.py, judges),
// so this module names no seat. render.js carries the view out; main.js holds the choice.

export const DEFAULT_FILTER = "everyone";
const JUDGES = "judges";

// The view of one choice. An unknown choice is Everyone. Everyone hides nothing; a seat hides
// the other seats' columns and the rulings; Judges hides the arguments. The status line, the
// banners, the count and the totals are never part of the filter, so nothing here names them.
export function filterView(pageData, choice) {
  const known = pageData.filters.includes(choice) ? choice : DEFAULT_FILTER;
  const seat = pageData.seats.includes(known) ? known : null;
  return {
    choice: known,
    buttons: pageData.filters.map((key) => ({ key, pressed: key === known })),
    hideArguments: known === JUDGES,
    hideRulings: seat !== null,
    hideSeats: Object.fromEntries(pageData.seats.map((s) => [s, seat !== null && s !== seat])),
  };
}

// Where a text box goes when its part is shown again, as if it had stayed shown: "start" for a
// speaker that finished while hidden (a finished speech is read from its start); "end" for a box
// that was following its text, whether its speaker is still writing or stopped without finishing
// (a lost connection keeps the text that came while hidden, B129); "keep" for a box the reader
// had scrolled in.
export function placeOnShow({ following, finishedWhileHidden }) {
  if (finishedWhileHidden) return "start";
  if (following) return "end";
  return "keep";
}
