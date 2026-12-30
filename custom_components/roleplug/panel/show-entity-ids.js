/*
 * Entity IDs in a list of plugs: one switch above the list shows them all.
 *
 * WHAT THIS DOES
 *     entityIdsSwitch: "Show entity IDs". The Plugs tab and the list for choosing plugs share the choice.
 *     entityIdOf: the line with a plug's entity ID, if it should show. Two plugs with the same name
 *     always show theirs: it may be the only way to tell them apart.
 * READS
 *     The choice made before, in this browser. Until there is one, the user's own Home Assistant
 *     setting, "Display entity IDs in picker" (hass.userData).
 * WRITES
 *     The choice, in this browser's storage.
 */

import { make } from "./page-parts.js";

const STORED_AS = "roleplugShowEntityIds";
const LABEL = "Show entity IDs";
let chosenNow = null; // for a browser that doesn't store anything

export function showsEntityIds(hass) {
  let chosen = chosenNow;
  try {
    chosen = JSON.parse(localStorage.getItem(STORED_AS)) ?? chosen;
  } catch { /* nothing usable stored */ }
  return Boolean(chosen ?? hass.userData?.showEntityIdPicker);
}

function choose(shows) {
  chosenNow = shows;
  try {
    localStorage.setItem(STORED_AS, JSON.stringify(shows));
  } catch { /* it still counts until the page is closed */ }
}

export function entityIdsSwitch(hass, onChange) {
  const slider = make("button", { className: "slider", attributes: { type: "button", role: "switch", "aria-label": LABEL } }, [make("span", { className: "knob" })]);
  const showState = () => {
    const shows = showsEntityIds(hass);
    slider.classList.toggle("is-on", shows);
    slider.setAttribute("aria-checked", String(shows));
  };
  const flip = () => { choose(!showsEntityIds(hass)); showState(); onChange(); };
  slider.addEventListener("click", flip);
  showState();
  return make("div", { className: "ids-switch" }, [make("span", { text: LABEL, attributes: { "aria-hidden": "true" }, on: { click: flip } }), slider]);
}

export function entityIdOf(plug, everyPlug, hass) {
  const sharesName = everyPlug.some((other) => other.name === plug.name && other.entity_id !== plug.entity_id);
  return sharesName || showsEntityIds(hass) ? make("span", { className: "secondary entity-id", text: plug.entity_id }) : null;
}
