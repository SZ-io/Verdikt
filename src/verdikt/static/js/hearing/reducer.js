// Applying events to the page state. Pure: no browser objects.
//
// Every event is applied once, by its index (the stream's event id): an index at or below the
// last one applied changes nothing, so a reconnect or a replay never repeats text. An event
// after a gap is still applied. An unknown type changes nothing but the last index, so new
// event types (events only grow) never break the page. The same list of events gives the same
// state whether it arrives live, all at once, or with repeats.

import { announce, HANDLERS } from "./handlers.js";

export function apply(state, index, event) {
  if (index <= state.lastIndex) return state;
  state.lastIndex = index;
  const handler = Object.hasOwn(HANDLERS, event.type) ? HANDLERS[event.type] : null;
  if (handler) handler(state, event);
  return state;
}

// The stream closed for good. Before a final event that means the connection is lost: the page
// cannot know why, so it says only that. After a final event it means nothing.
export function streamClosed(state) {
  if (state.ended || state.connectionLost) return state;
  state.connectionLost = true;
  announce(state, "connection_lost");
  return state;
}
