/*
 * What kind of plug it is, shown the same way on the Plugs tab and when choosing plugs.
 *
 * WHAT THIS DOES
 *     featuresOf: its protocol, whether it measures power and whether it can dim, as icons with their
 *     names. Each has its own place, so they line up from row to row.
 *     makerOf: "Zooz ZEN15".
 *     matches: whether every word typed is somewhere in what's known about it ("z-wave power").
 * READS
 *     A plug as plug_details.py describes it, and its state for dimming.
 * WRITES
 *     Nothing.
 */

import { canDim, make, makeIcon } from "./page-parts.js";

const POWER_ICON = "mdi:meter-electric-outline";
const MEASURES_POWER = "Measures power";
const DIM_ICON = "mdi:brightness-6";
const DIMMABLE = "Dimmable";
// The protocols plug_protocol.py names. "matter" and "mqtt" are Home Assistant's own additions to ha-icon.
const PROTOCOL_ICONS = { "Z-Wave": "mdi:z-wave", Zigbee: "mdi:zigbee", "Wi-Fi": "mdi:wifi", Matter: "mdi:matter", MQTT: "mdi:mqtt" };

// Without an icon, the name shows where there's only room for icons too.
function feature(name, iconName) {
  return make("span", { className: "feature", attributes: { title: name } }, [iconName ? makeIcon(iconName) : null, make("span", { text: name })]);
}

// onlyIcons: leaves out a protocol without an icon, as its name would push the rest out of line.
export function featuresOf(plug, states, { onlyIcons = false } = {}) {
  const dims = canDim(states, plug.entity_id);
  const protocol = onlyIcons && !PROTOCOL_ICONS[plug.protocol] ? null : plug.protocol;
  if (!protocol && !plug.measures_power && !dims) return null;
  return make("span", { className: "secondary features" }, [
    protocol ? feature(protocol, PROTOCOL_ICONS[protocol]) : make("span"),
    plug.measures_power ? feature(MEASURES_POWER, POWER_ICON) : make("span"),
    dims ? feature(DIMMABLE, DIM_ICON) : null,
  ]);
}

export function makerOf(plug) {
  return [plug.manufacturer, plug.model].filter(Boolean).join(" ");
}

export function matches(plug, states, typed) {
  const known = [plug.name, plug.entity_id, plug.manufacturer, plug.model, plug.model_id, plug.protocol,
    plug.measures_power ? MEASURES_POWER : "", canDim(states, plug.entity_id) ? DIMMABLE : ""].join(" ").toLowerCase();
  return typed.trim().toLowerCase().split(/\s+/).every((word) => known.includes(word));
}
