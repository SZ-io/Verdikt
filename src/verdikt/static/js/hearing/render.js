// Writes the views (view.js) into the page. It decides nothing about the hearing: it only finds
// the page's parts, writes text with textContent, switches classes and the hidden flag, and
// builds the few repeated parts with createElement. Never innerHTML (a test checks this).

import { placeOnShow } from "./filter.js";
import { announcements, cardView, pageView } from "./view.js";

const field = (root, name) => root.querySelector(`[data-field="${name}"]`);

// A text box counts as "at the bottom" within this many pixels, so it keeps following new text.
const FOLLOW_SLACK_PX = 4;

const atEnd = (box) => box.scrollHeight - box.scrollTop - box.clientHeight <= FOLLOW_SLACK_PX;

// Is the card inside a column or section the speaker filter hides?
const isFilteredOut = (card) => card.element.closest(".is-filtered-out") !== null;

function setText(element, text) {
  if (element.textContent !== text) element.textContent = text;
}

// The model line, each word in its own span (.model-word), so a line breaks between two models'
// names and not inside one (B152). The text itself stays exactly the view's.
export function writeModel(element, text) {
  if (element.textContent === text) return;
  const words = text.split(" ").map((word) => {
    const span = element.ownerDocument.createElement("span");
    span.className = "model-word";
    span.textContent = word;
    return span;
  });
  element.replaceChildren(...words.flatMap((span, i) => (i === 0 ? [span] : [" ", span])));
}

function show(element, visible) {
  element.hidden = !visible;
}

function setupCard(element, words) {
  const card = {
    element,
    label: field(element, "label"),
    model: field(element, "model"),
    usage: field(element, "usage"),
    note: field(element, "note"),
    discarded: field(element, "discarded"),
    verdict: field(element, "verdict"),
    verdictNote: field(element, "verdict-note"),
    sections: field(element, "sections"),
    text: field(element, "text"),
    typing: field(element, "typing"),
    more: field(element, "more"),
    baseClass: [...element.classList].filter((name) => !name.startsWith("s-")).join(" "),
    shownText: "",
    last: null,
    lastText: null,
    // While the speaker filter (#73) hides a card, its box has no layout and reads as all zeros,
    // so these keep what is needed to place it when it is shown again (filter.js placeOnShow).
    following: true, // was the box at its end when last seen?
    savedScroll: 0, // where it was when hidden
    finishedWhileHidden: false,
  };
  card.text.addEventListener("scroll", () => {
    if (!isFilteredOut(card)) card.following = atEnd(card.text);
  });
  // "Show all" opens the box to its full height and back: presentation only. It acts on the
  // content that shows: an advocate's labeled parts (issue 101) once they replace the text, else
  // the text box. A labeled card switches at the same event that first shows the button.
  card.more.setAttribute("aria-expanded", "false");
  card.more.addEventListener("click", () => {
    const shown = card.sections && !card.sections.hidden ? card.sections : card.text;
    const open = shown.classList.toggle("is-open");
    card.more.setAttribute("aria-expanded", String(open));
    setText(card.more, open ? words.show_less : words.show_all);
  });
  return card;
}

// The page's parts, found once.
export function setupPage(document, state) {
  const words = state.page.words;
  const cards = {};
  for (const key of state.order) {
    cards[key] = setupCard(document.getElementById(`card-${key}`), words);
  }
  const banners = {};
  for (const element of document.querySelectorAll("[data-banner]")) {
    banners[element.dataset.banner] = element;
  }
  const reload = document.querySelector('[data-action="reload"]');
  if (reload) reload.addEventListener("click", () => document.location.reload());
  return {
    cards,
    banners,
    filter: setupFilter(document),
    status: field(document, "status"),
    mode: field(document, "mode"),
    seed: field(document, "seed"),
    count: field(document, "count"),
    countText: field(document, "count-text"),
    totals: field(document, "totals"),
    exportLink: field(document, "export"),
    announce: field(document, "announce"),
    announced: 0,
    lastPage: null,
  };
}

// The speaker filter's parts (#73): the button group, its buttons by key, the side columns by
// seat and the two sections by part. The filter's classes go on these only, never on a card:
// writeCard rewrites a card's whole className.
function setupFilter(document) {
  const byData = (selector, name) =>
    Object.fromEntries([...document.querySelectorAll(selector)].map((el) => [el.dataset[name], el]));
  return {
    group: field(document, "filter"),
    buttons: byData("[data-filter]", "filter"),
    seats: byData("[data-seat]", "seat"),
    parts: byData("[data-part]", "part"),
  };
}

// Show the filter and write its view (filter.js): which button is pressed, which parts hide.
// A card being hidden keeps its scroll; a card shown again is placed by placeOnShow.
export function renderFilter(page, view) {
  const { group, buttons, seats, parts } = page.filter;
  const cards = Object.values(page.cards);
  const wasHidden = new Map(cards.map((card) => [card, isFilteredOut(card)]));
  for (const card of cards) {
    if (!wasHidden.get(card)) card.savedScroll = card.text.scrollTop;
  }
  group.classList.remove("js-reveal");
  for (const { key, pressed } of view.buttons) {
    buttons[key].setAttribute("aria-pressed", String(pressed));
  }
  for (const [seat, hide] of Object.entries(view.hideSeats)) {
    seats[seat].classList.toggle("is-filtered-out", hide);
  }
  parts.arguments.classList.toggle("is-filtered-out", view.hideArguments);
  parts.rulings.classList.toggle("is-filtered-out", view.hideRulings);
  for (const card of cards) {
    if (wasHidden.get(card) && !isFilteredOut(card)) placeShown(card);
  }
}

function placeShown(card) {
  const box = card.text;
  const place = placeOnShow({
    following: card.following,
    finishedWhileHidden: card.finishedWhileHidden,
  });
  if (place === "end") box.scrollTop = box.scrollHeight;
  else if (place === "start") box.scrollTop = 0;
  else box.scrollTop = card.savedScroll;
  card.finishedWhileHidden = false;
  card.following = atEnd(box);
}

// Text that grew is added as its new tail, so a long speech is never rewritten whole. A box the
// filter hides has no layout, so its scroll is neither read nor set until it is shown again.
function writeText(card, text) {
  const box = card.text;
  const hidden = isFilteredOut(card);
  if (!hidden) card.following = atEnd(box);
  if (text.startsWith(card.shownText)) {
    if (text.length > card.shownText.length) {
      box.append(box.ownerDocument.createTextNode(text.slice(card.shownText.length)));
    }
  } else {
    box.textContent = text;
  }
  card.shownText = text;
  if (!hidden && card.following) box.scrollTop = box.scrollHeight; // unless the reader scrolled up
}

function writeDiscarded(card, discarded) {
  const doc = card.element.ownerDocument;
  card.discarded.replaceChildren(
    ...discarded.map((attempt) => {
      const details = doc.createElement("details");
      const summary = doc.createElement("summary");
      const text = doc.createElement("p");
      summary.textContent = attempt.summary;
      text.textContent = attempt.text;
      details.append(summary, text);
      return details;
    }),
  );
  show(card.discarded, discarded.length > 0);
}

function writeSections(card, sections) {
  if (!card.sections) return;
  const doc = card.element.ownerDocument;
  card.sections.replaceChildren(
    ...(sections ?? []).flatMap((section) => {
      const term = doc.createElement("dt");
      const value = doc.createElement("dd");
      term.textContent = section.label;
      if (section.items) {
        const list = doc.createElement("ol");
        for (const item of section.items) {
          const entry = doc.createElement("li");
          entry.textContent = item;
          list.append(entry);
        }
        value.append(list);
      } else {
        value.textContent = section.text;
      }
      if (section.key === "verdict") value.className = "verdict";
      return [term, value];
    }),
  );
  show(card.sections, Boolean(sections));
}

function writeVerdict(card, view) {
  setText(card.verdict, view.verdictText);
  show(card.verdict, view.verdictText !== "");
  card.verdict.classList.toggle("keep-space", view.reserveVerdict);
  if (!card.verdictNote) return; // advocates have no verdict note
  setText(card.verdictNote, view.verdictNote);
  show(card.verdictNote, view.verdictNote !== "");
  card.verdictNote.classList.toggle("keep-space", view.reserveVerdict);
}

function writeCard(card, view) {
  const last = card.last ?? {};
  card.element.className = `${card.baseClass} ${view.stateClass}`;
  setText(card.label, view.label);
  writeModel(card.model, view.modelText);
  setText(card.usage, view.usageText);
  show(card.usage, view.usageText !== "");
  setText(card.note, view.noteText);
  show(card.note, view.noteText !== "");
  if (JSON.stringify(last.discarded) !== JSON.stringify(view.discarded)) {
    writeDiscarded(card, view.discarded);
  }
  writeVerdict(card, view);
  if (JSON.stringify(last.sections) !== JSON.stringify(view.sections)) {
    writeSections(card, view.sections);
  }
  writeText(card, view.text);
  // A finished speech is read from its start: the box goes back to the top once, when the
  // card turns Done (it followed the end while the text streamed in).
  if (view.stateClass === "s-done" && last.stateClass !== "s-done") {
    if (isFilteredOut(card)) card.finishedWhileHidden = true;
    else card.text.scrollTop = 0;
  }
  show(card.text, view.showText);
  // A box is a tab stop only when it holds text to scroll through: an empty one is noise.
  if (view.text) card.text.setAttribute("tabindex", "0");
  else card.text.removeAttribute("tabindex");
  card.text.classList.toggle("is-live", view.caret);
  show(card.typing, view.typing); // over the empty box, in the same cell: nothing moves
  show(card.more, view.showMore);
}

function writePage(page, view) {
  setText(page.status, view.statusText);
  setText(page.mode, view.modeText);
  show(page.mode, view.modeText !== "");
  setText(page.seed, view.seedText);
  show(page.seed, view.seedText !== "");
  for (const [kind, element] of Object.entries(page.banners)) {
    const shown = view.banner !== null && view.banner.kind === kind;
    if (shown) setText(field(element, "body"), view.banner.body);
    show(element, shown);
  }
  show(page.count, view.count !== null);
  if (view.count) setText(page.countText, view.count.text);
  setText(page.totals, view.totalsText);
  show(page.totals, view.totalsText !== "");
  show(page.exportLink, view.exportShown);
}

// New announcements go into the one live region one by one, each as its own line.
function writeAnnouncements(page, said) {
  for (const line of said.slice(page.announced)) {
    const entry = page.announce.ownerDocument.createElement("span");
    entry.textContent = `${line} `;
    page.announce.append(entry);
  }
  page.announced = said.length;
}

// Write the state into the page, touching only the cards whose view changed.
export function render(page, state) {
  for (const key of state.order) {
    const card = page.cards[key];
    const view = cardView(state, key);
    const text = JSON.stringify(view);
    if (text === card.lastText) continue;
    writeCard(card, view);
    card.last = view;
    card.lastText = text;
  }
  const view = pageView(state);
  const text = JSON.stringify(view);
  if (text !== page.lastPage) {
    writePage(page, view);
    page.lastPage = text;
  }
  writeAnnouncements(page, announcements(state));
}
