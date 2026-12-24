/*
 * The setup summary: one row per answer, each with Change.
 *
 * WHAT THIS DOES
 *     Draws the same rows wherever a setup is summed up: the guided Add's last
 *     step, and the Setup card on a switch's page. Change on a row opens that one
 *     question (add-switch.js). Shows as has no Change once the switch exists:
 *     it decides the entity ID, which must never change.
 * READS
 *     The answers, in the guided Add's shape (answersFrom in add-switch.js turns a
 *     saved switch into them), and lookups for names.
 * WRITES
 *     Nothing. Change calls back.
 */

import { make } from "./page-parts.js";

export const SHOWS_ON_WHEN_ANY = "any";
export const SHOWS_ON_WHEN_ALL = "all";
export const LIGHTS = "lights";
export const SHOW_AS_LIGHT = "light";
const ONE_PLUG = 1;

/*
 * answers  the guided Add's answers
 * look     { showAs, entityId, areaName, friendlyName }  (showAs: "light" or "switch")
 * change   (step, extra) => open that question; extra carries answers to set first
 * options  { created: the switch exists already;  withoutPlugs: the page lists the plugs itself }
 */
export function summaryRows(answers, look, change, { created = false, withoutPlugs = false } = {}) {
  const a = answers;
  const row = (label, value, step, note) => make("div", {}, [
    make("span", { className: "label", text: label }),
    make("span", { className: "value" }, [document.createTextNode(value), note ? make("small", { text: note }) : null]),
    step ? make("button", { className: "plain", text: "Change", attributes: { type: "button", "aria-label": `Change ${label}` }, on: { click: () => change(step) } }) : null,
  ]);
  const rows = [
    row("Name", a.name.trim(), "name"),
    row("Shows as", look.showAs === SHOW_AS_LIGHT ? "Light" : "Switch", created ? null : "kind", created ? "Fixed when created" : look.entityId),
    row("Area", look.areaName || "No area", "name"),
  ];
  if (!withoutPlugs) rows.push(row("Plugs", a.plugs.length ? a.plugs.map(look.friendlyName).join(", ") : "None yet", "plugs"));
  if (a.plugs.length > ONE_PLUG) rows.push(row("Counts as on", a.showsOnWhen === SHOWS_ON_WHEN_ALL ? "When every plug is on" : "When any plug is on", "onWhen"));
  if (a.powerSensor) {
    if (a.kind !== LIGHTS || created) rows.push(row("Running", a.trackRunning ? `Shown: above ${a.aboveWatts} W for ${a.forSeconds} s` : "Not shown", "running"));
    rows.push(row("Energy use", a.trackEnergy ? "Tracked" : "Not tracked", "energy"));
    rows.push(row("Power readings", look.friendlyName(a.powerSensor), "pickSensor"));
  } else {
    rows.push(make("div", {}, [
      make("span", { className: "label", text: "Running and energy" }),
      make("span", { className: "value", text: a.plugs.length ? "Not available: these plugs don't report power" : "Not available until a plug is assigned" }),
      make("button", { className: "plain", text: "Use another sensor", attributes: { type: "button" },
        on: { click: () => change("pickSensor", { wantsAnotherSensor: true }) } }),
    ]));
  }
  rows.push(row("Automatic schedule", a.schedule ? "Added" : "Not added", "schedule"));
  return make("div", { className: "summary" }, rows);
}
