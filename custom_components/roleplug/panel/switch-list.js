/*
 * The RolePlug page's front view: every virtual switch and how it is right now.
 *
 * WHAT THIS DOES
 *     Shows each switch's name, entity id, area, plugs, and whether it's on, off,
 *     unavailable or out of service. Clicking one opens its own page (switch-page.js).
 *     "Add virtual switch" opens the guided Add.
 * READS
 *     "roleplug/switches" (panel_api.py) for the list, when the view opens.
 *     Live on/off state straight from Home Assistant, every time it changes.
 * WRITES
 *     Nothing.
 */

import { goTo, keepFocus, make } from "./page-parts.js";
import { iconOf } from "./setup-summary.js";

const LIST_SWITCHES = "roleplug/switches";
const SWITCH_PAGE = "/roleplug/switch/";

const STATE_ON = "on";
const STATE_OFF = "off";
const STATE_UNAVAILABLE = "unavailable";
const ONE_PLUG = 1;
const ONE_SWITCH = 1;

const STATUS = {
  on: { label: "On", look: "on" },
  off: { label: "Off", look: "off" },
  unavailable: { label: "Unavailable", look: "trouble" },
  outOfService: { label: "Out of service", look: "packed" },
  starting: { label: "Starting", look: "off" },
};

export class SwitchList {
  constructor(hass, { onAdd }) {
    this.hass = hass;
    this.switches = null; // null until the list arrives
    this.problem = null;
    this.list = make("div", { className: "card", attributes: { role: "list" } });
    this.element = make("div", {}, [
      make("div", { className: "top" }, [
        make("div", {}, [
          make("h2", { text: "Virtual switches" }),
          make("p", {
            className: "hint",
            text:
              "Named switches your automations, dashboards and voice assistants use. " +
              "The plugs behind them can change without breaking anything.",
          }),
        ]),
        make("button", { className: "main", text: "Add virtual switch", attributes: { type: "button" }, on: { click: onAdd } }),
      ]),
      this.list,
    ]);
    this.load();
  }

  // Home Assistant's state changed: refresh the status chips.
  update(hass) {
    this.hass = hass;
    this.draw();
  }

  async load() {
    this.draw();
    try {
      const reply = await this.hass.callWS({ type: LIST_SWITCHES });
      this.switches = reply.switches;
      this.problem = null;
    } catch (error) {
      this.problem = error.message || String(error);
    }
    this.draw();
  }

  draw() {
    keepFocus(this.list, () => this.drawList());
  }

  drawList() {
    this.list.replaceChildren();
    if (this.problem) {
      this.list.append(make("p", { className: "message", text: `Couldn't load your virtual switches: ${this.problem}` }));
    } else if (this.switches === null) {
      this.list.append(make("p", { className: "message", text: "Loading…" }));
    } else if (this.switches.length === 0) {
      this.list.append(
        make("p", { className: "empty", text: "No virtual switches yet. Add one for each job, such as Porch Lights or Dehumidifier." })
      );
    } else {
      for (const virtualSwitch of this.switches) this.list.append(this.drawRow(virtualSwitch));
    }
  }

  drawRow(virtualSwitch) {
    const status = this.statusOf(virtualSwitch);
    const icon = make("ha-icon");
    icon.icon = iconOf(virtualSwitch.icon, virtualSwitch.show_as);
    const row = make(
      "button",
      {
        className: "row",
        attributes: { type: "button" },
        on: { click: () => goTo(SWITCH_PAGE + virtualSwitch.id) },
      },
      [
        icon,
        make("span", { className: "name" }, [
          make("b", { text: virtualSwitch.name }),
          make("span", { className: "entity", text: virtualSwitch.entity_id || "" }),
        ]),
        make("span", { className: "detail", text: describe(virtualSwitch) }),
        make("span", { className: `chip ${status.look}`, text: status.label }),
      ]
    );
    // The list item goes around the button, so screen readers announce both.
    return make("div", { className: "row-item", attributes: { role: "listitem" } }, [row]);
  }

  statusOf(virtualSwitch) {
    const states = this.hass.states;
    const inService = states[virtualSwitch.in_service_entity_id];
    if (inService && inService.state === STATE_OFF) return STATUS.outOfService;
    const theSwitch = states[virtualSwitch.entity_id];
    if (!theSwitch) return STATUS.starting;
    if (theSwitch.state === STATE_ON) return STATUS.on;
    if (theSwitch.state === STATE_UNAVAILABLE) return STATUS.unavailable;
    return STATUS.off;
  }
}

// "Basement · 1 plug · running · energy"
function describe(virtualSwitch) {
  const plugCount = virtualSwitch.plugs.length;
  const switchCount = virtualSwitch.switch_count;
  const parts = [];
  if (plugCount || !switchCount) parts.push(plugCount === 0 ? "No plugs" : plugCount === ONE_PLUG ? "1 plug" : `${plugCount} plugs`);
  if (switchCount) parts.push(switchCount === ONE_SWITCH ? "1 virtual switch" : `${switchCount} virtual switches`);
  if (virtualSwitch.area) parts.unshift(virtualSwitch.area);
  if (virtualSwitch.track_running) parts.push("running");
  if (virtualSwitch.track_energy) parts.push("energy");
  return parts.join(" · ");
}
