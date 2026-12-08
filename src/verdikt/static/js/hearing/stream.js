// The hearing's event stream (Server-Sent Events). It reports each event with its index and
// says when the stream has closed for good; it decides nothing about what either means.
//
// The server names every event by its type, and named events do not reach onmessage, so there
// is one listener per type. While the stream is reconnecting, the browser retries by itself and
// sends the last index it saw; the reducer skips any event it has already applied.

export function openStream(url, types, { onEvent, onClosed, isFinal }) {
  const source = new EventSource(url);
  for (const type of types) {
    source.addEventListener(type, (message) => {
      onEvent(Number(message.lastEventId), JSON.parse(message.data));
      if (isFinal()) source.close(); // a closed source fires no error, so onClosed is not called
    });
  }
  source.addEventListener("error", () => {
    if (source.readyState === EventSource.CLOSED) onClosed();
  });
  return source;
}
