/*
 * The explanations, word for word as Home Assistant's own setup forms show them.
 *
 * WHAT THIS DOES
 *     Every explanation is written once, in strings.json. The page asks Home
 *     Assistant for those texts ("roleplug/texts") instead of repeating them in its
 *     own words, so the guided Add, a switch's page and the forms always agree.
 *     The texts use a little formatting, which showText turns into page elements:
 *         **bold**   *slanted*   `code`   "- " at the start of a line for a list
 *         a blank line between paragraphs   {name} for a value filled in
 * READS
 *     "roleplug/texts" (panel_api.py), once per page load.
 * WRITES
 *     Nothing.
 */

import { make } from "./page-parts.js";

const TEXTS = "roleplug/texts";
const LIST_ITEM = "- ";
const PARAGRAPH_BREAK = /\n\s*\n/;
const INLINE = /(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)/;
const INLINE_TAGS = [["**", "b"], ["*", "i"], ["`", "code"]];

let loading = null;

// The texts, keyed like "step.power.data_description.track_running".
export function loadTexts(hass) {
  if (!loading) {
    loading = hass.callWS({ type: TEXTS, language: hass.language }).then((reply) => reply.texts);
    loading.catch(() => { loading = null; }); // try again next time
  }
  return loading;
}

// One text as page elements: paragraphs and lists, with {placeholders} filled in.
export function showText(text, values = {}) {
  const filled = (text || "").replace(/\{(\w+)\}/g, (whole, key) => (key in values ? values[key] : whole));
  return filled.split(PARAGRAPH_BREAK).map((block) => {
    const lines = block.split("\n");
    const listStart = lines.findIndex((line) => line.startsWith(LIST_ITEM));
    if (listStart === -1) return make("p", {}, inline(block));
    const intro = lines.slice(0, listStart).join(" ");
    const items = lines.slice(listStart).map((line) => make("li", {}, inline(line.slice(LIST_ITEM.length))));
    return make("div", {}, [intro ? make("p", {}, inline(intro)) : null, make("ul", {}, items)]);
  });
}

function inline(text) {
  return text.split(INLINE).filter(Boolean).map((piece) => {
    const found = INLINE_TAGS.find(([mark]) => piece.length > 2 * mark.length && piece.startsWith(mark) && piece.endsWith(mark));
    return found ? make(found[1], { text: piece.slice(found[0].length, -found[0].length) }) : document.createTextNode(piece);
  });
}
