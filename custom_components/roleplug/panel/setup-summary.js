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
export const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
export const DAYS_IN_MONTH = [31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]; // February 29 falls on March 1 in other years (season_dates.py)
// How long a plug may be offline (settings_keys.WARN_OFFLINE_CHOICES).
export const WARN_OFFLINE = { 1: "After 1 hour", 8: "After 8 hours", 24: "After 24 hours", never: "Never" };
const SHORT_MONTH = 3;
const LIGHT_ICON = "mdi:lightbulb";
const SWITCH_ICON = "mdi:toggle-switch-variant";

// The icon a virtual switch shows: its own, or Home Assistant's standard one for a light or a switch.
export function iconOf(icon, showAs) {
  return icon || (showAs === SHOW_AS_LIGHT ? LIGHT_ICON : SWITCH_ICON);
}

// "12-01" (as saved) -> "Dec 1"
export function showDay(saved) {
  const [month, day] = saved.split("-").map(Number);
  return `${MONTHS[month - 1].slice(0, SHORT_MONTH)} ${day}`;
}

// In service dates, in words: "Dec 1 to Jan 6", "From Dec 1", "Until Jan 6".
export function showDates(starts, ends) {
  if (starts && ends) return `${showDay(starts)} to ${showDay(ends)}`;
  return starts ? `From ${showDay(starts)}` : `Until ${showDay(ends)}`;
}

// null without dates.
export function showDatesEveryYear(starts, ends) {
  return starts || ends ? `${showDates(starts, ends)}, every year` : null;
}

/*
 * answers  the guided Add's answers
 * look     { showAs, entityId, scheduleEntityId, areaName, friendlyName, isGroup, switchName, offerSwitches }  (showAs: "light" or "switch")
 * change   (step, extra) => open that question; extra carries answers to set first
 * options  { created: the switch exists already;  withoutPlugs: the page lists the plugs itself }
 * Running is left out for lights unless it's already on.
 */
export function summaryRows(answers, look, change, { created = false, withoutPlugs = false } = {}) {
  const a = answers;
  const row = (label, value, step, note) => make("div", {}, [
    make("span", { className: "label", text: label }),
    make("span", { className: "value" }, [typeof value === "string" ? document.createTextNode(value) : value, note ? make("small", { text: note }) : null]),
    step ? make("button", { className: "plain", text: "Change", attributes: { type: "button", "aria-label": `Change ${label}` }, on: { click: () => change(step) } }) : null,
  ]);
  const rows = [
    row("Name", a.name.trim(), "name"),
    created ? row("Entity ID", wrappableId(look.entityId || "None"), look.entityId ? "entityIds" : null) : null,
    row("Shows as", look.showAs === SHOW_AS_LIGHT ? "Light" : "Switch", created ? null : "kind", created ? null : look.entityId),
    row("Area", look.areaName || "No area", "name"),
    iconRow(a.icon, look.showAs, () => change("name")),
  ].filter(Boolean);
  if (!withoutPlugs) rows.push(row("Plugs", a.plugs.length ? a.plugs.map(look.friendlyName).join(", ") : "None yet", "plugs"));
  if (!withoutPlugs && (look.offerSwitches || a.virtualSwitches.length)) {
    rows.push(row("Virtual switches", a.virtualSwitches.length ? a.virtualSwitches.map(look.switchName).join(", ") : "None", "switches"));
  }
  if (severalPlugs(a, look.isGroup)) rows.push(row("Counts as on", a.showsOnWhen === SHOWS_ON_WHEN_ALL ? "When every plug is on" : "When any plug is on", "onWhen"));
  if (hasPower(a)) {
    if (asksRunning(a)) rows.push(row("Running", a.trackRunning ? runningInWords(a) : "Not shown", "running"));
    rows.push(row("Energy use", a.trackEnergy ? "Tracked" : "Not tracked", "energy"));
    // Those of the switches in it aren't chosen here, so without plugs of its own there's nothing to change.
    rows.push(row("Power readings", everySensor(a).map(look.friendlyName).join(", ") || "None now", a.plugs.length || a.powerSensors.length ? "pickSensor" : null));
  } else {
    rows.push(row(a.kind === LIGHTS ? "Energy use" : "Running and energy", "Not available", "pickSensor", noPowerReason(a, look.friendlyName)));
  }
  // Named as the entity it is, so it isn't mistaken for an automation or a schedule.
  rows.push(row("Automatic schedule switch", a.schedule ? wrappableId(look.scheduleEntityId) : "None", "schedule"));
  const [starts, ends] = chosenDates(a);
  rows.push(row("In service dates", showDatesEveryYear(starts, ends) || "Off", "season"));
  // Only about its own plugs: the switches in it have their own setting.
  if (a.plugs.length) rows.push(row("Offline plugs", a.warnOfflineAfter === "never" ? "No warning" : `Warning ${WARN_OFFLINE[a.warnOfflineAfter].toLowerCase()}`, "offline"));
  return make("div", { className: "summary" }, rows);
}

// "Shown: above 20 W for 5 s, until below that for 180 s"
function runningInWords({ aboveWatts, forSeconds, stoppedForSeconds }) {
  const until = stoppedForSeconds ? `, until below that for ${stoppedForSeconds} s` : "";
  return `Shown: above ${aboveWatts} W for ${forSeconds} s${until}`;
}

// ── Power: its own sensors, and those of the virtual switches in it ───────
export function everySensor(a) {
  return [...new Set([...a.powerSensors, ...a.fromSwitches.sensors])];
}

export function hasPower(a) {
  return everySensor(a).length > 0 || a.keepsTracking;
}

// Running is about one appliance, so it's asked only for sensors of its own. If it's on already, it stays on offer.
export function asksRunning(a) {
  return (a.powerSensors.length > 0 && a.kind !== LIGHTS) || (hasPower(a) && Boolean(a.wasRunning));
}

export function tracksRunning(a) {
  return asksRunning(a) && Boolean(a.trackRunning);
}

export function tracksEnergy(a) {
  return hasPower(a) && Boolean(a.trackEnergy);
}

// The sensors to save: null if nothing uses them, or all of them belong to the switches in it.
export function chosenSensors(a) {
  return a.powerSensors.length && (tracksRunning(a) || tracksEnergy(a)) ? a.powerSensors : null;
}

// Icon: the icon itself and its name, "(standard)" when it's Home Assistant's own.
function iconRow(icon, showAs, change) {
  const shown = make("ha-icon");
  shown.icon = iconOf(icon, showAs);
  return make("div", {}, [
    make("span", { className: "label", text: "Icon" }),
    make("span", { className: "value with-icon" }, [shown, document.createTextNode(icon ? shown.icon : `${shown.icon} (standard)`)]),
    make("button", { className: "plain", text: "Change", attributes: { type: "button", "aria-label": "Change Icon" }, on: { click: change } }),
  ]);
}

// The dates the answers come to: [first day, last day], each "MM-DD" or null.
export function chosenDates(a) {
  if (!a.seasonOn) return [null, null];
  return [a.seasonUsesFrom ? a.seasonFrom : null, a.seasonUsesUntil ? a.seasonUntil : null];
}

// An entity ID that wraps only after a "." or "_", never mid-word: switch.porch_lights_automatic_schedule
function wrappableId(entityId) {
  return make("span", {}, entityId.split(/(?<=[._])/).flatMap((piece) => [document.createTextNode(piece), make("wbr")]));
}

// Why there's no Running or Energy, under "Not available": "Plug 04 doesn't report power".
function noPowerReason({ plugs, virtualSwitches }, friendlyName) {
  if (virtualSwitches.length) return "Nothing assigned reports power";
  if (plugs.length === 0) return "No plug assigned yet";
  if (plugs.length === ONE_PLUG) return `${friendlyName(plugs[0])} doesn't report power`;
  return "These plugs don't report power";
}

// Whether "any" and "all" mean different things: two or more plugs, or something with
// plugs of its own: a group, or another virtual switch.
export function severalPlugs({ plugs, virtualSwitches }, isGroup) {
  return virtualSwitches.length > 0 || plugs.length > ONE_PLUG || plugs.some(isGroup);
}
