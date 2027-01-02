/*
 * The RolePlug page's front view: every virtual switch and how it is right now.
 *
 * WHAT THIS DOES
 *     Shows each switch's name, entity id, area, plugs, and whether it's on, off or
 *     unavailable. Those out of service are in a section of their own, below. Clicking one opens its own page (switch-page.js).
 *     "Create virtual switch" opens the guided questions.
 * READS
 *     "roleplug/switches" (panel_api.py) for the list, when the view opens, and which of them the
 *     Energy dashboard counts twice. Their own pages say what to do about it.
 *     Live on/off state straight from Home Assistant, every time it changes.
 * WRITES
 *     Nothing.
 */

import { aboutTab, anyChanged, goTo, inServiceFirst, isOutOfService, keepFocus, loadCountedTwice, make, problemBox, whatFailed } from "./page-parts.js";
import { iconOf } from "./setup-summary.js";

const LIST_SWITCHES = "roleplug/switches";
const SWITCH_PAGE = "/roleplug/switch/";

const STATE_ON = "on";
const STATE_UNAVAILABLE = "unavailable";
const OUT_OF_SERVICE = "Out of service";
const ONE_PLUG = 1;
const ONE_SWITCH = 1;

const STATUS = {
  on: { label: "On", look: "on" },
  off: { label: "Off", look: "off" },
  unavailable: { label: "Unavailable", look: "trouble" },
  starting: { label: "Starting", look: "off" },
};

export class SwitchList {
  constructor(hass, { onAdd }) {
    this.hass = hass;
    this.switches = null; // null until the list arrives
    this.countedTwice = [];
    this.problem = null;
    this.list = make("div");
    this.addButton = () => make("button", { className: "main", text: "Create virtual switch", attributes: { type: "button" }, on: { click: onAdd } });
    this.addAtTop = this.addButton();
    this.element = make("div", {}, [
      make("div", { className: "list-top" }, [
        aboutTab("Virtual switches", [
          "You can create virtual switches to represent roles in your home.",
          "RolePlug lets you change which plugs play each role without changing your automations.",
        ]),
        this.addAtTop,
      ]),
      this.list,
    ]);
    this.load();
  }

  // Home Assistant's state changed: refresh the status chips.
  update(hass) {
    const before = this.hass;
    this.hass = hass;
    if (this.problem || !this.switches) return; // again and again, screen readers would repeat the problem each time
    const shown = this.switches.flatMap((each) => [each.entity_id, each.in_service_entity_id, ...each.in_service_entity_ids_inside]);
    if (anyChanged(shown, before.states, hass.states)) this.draw();
  }

  async load() {
    this.draw();
    loadCountedTwice(this.hass).then((found) => { this.countedTwice = found.flatMap((each) => each.switch_ids); if (!this.problem) this.draw(); });
    try {
      const reply = await this.hass.callWS({ type: LIST_SWITCHES });
      this.switches = reply.switches;
      this.problem = null;
    } catch (error) {
      this.problem = whatFailed("Couldn't load your virtual switches", error);
    }
    this.draw();
  }

  draw() {
    keepFocus(this.list, () => this.drawList());
  }

  drawList() {
    this.list.replaceChildren();
    this.addAtTop.hidden = !this.problem && this.switches?.length === 0; // then the button is in the middle
    if (this.problem) {
      this.list.append(problemBox(this.problem, { tryAgain: () => { this.problem = null; this.load(); } }));
    } else if (this.switches === null) {
      this.list.append(message("Loading…"));
    } else if (this.switches.length === 0) {
      this.list.append(make("div", { className: "card" }, [
        make("div", { className: "message" }, [make("p", { text: "You don't have any virtual switches yet." }), this.addButton()]),
      ]));
    } else {
      const sorted = inServiceFirst(this.switches, this.hass.states);
      const inService = sorted.filter((virtualSwitch) => !isOutOfService(virtualSwitch, this.hass.states));
      const outOfService = sorted.filter((virtualSwitch) => isOutOfService(virtualSwitch, this.hass.states));
      if (inService.length) this.list.append(this.drawRows(inService, "In service"));
      if (outOfService.length) {
        this.list.append(make("h3", { className: "list-heading", text: OUT_OF_SERVICE }), this.drawRows(outOfService, OUT_OF_SERVICE));
      }
    }
  }

  drawRows(switches, label) {
    return make("div", { className: "card", attributes: { role: "list", "aria-label": label } }, switches.map((each) => this.drawRow(each)));
  }

  drawRow(virtualSwitch) {
    const outOfService = isOutOfService(virtualSwitch, this.hass.states);
    const status = outOfService ? null : this.statusOf(virtualSwitch);
    const icon = make("ha-icon");
    icon.icon = iconOf(virtualSwitch.icon, virtualSwitch.show_as);
    const row = make(
      "button",
      {
        className: "row",
        // The id keeps a keyboard user on this switch when it moves between the sections.
        attributes: { type: "button", id: `switch-${virtualSwitch.id}` },
        on: { click: () => goTo(SWITCH_PAGE + virtualSwitch.id) },
      },
      [
        icon,
        make("span", { className: "name" }, [
          make("b", { text: virtualSwitch.name }),
          make("span", { className: "entity", text: virtualSwitch.entity_id || "" }),
        ]),
        make("span", { className: "detail", text: describe(virtualSwitch, this.hass.states, this.countedTwice.includes(virtualSwitch.id)) }),
        status ? make("span", { className: `chip ${status.look}`, text: status.label }) : null,
      ]
    );
    // The list item goes around the button, so screen readers announce both.
    return make("div", { className: `row-item ${outOfService ? "out-of-service" : ""}`, attributes: { role: "listitem" } }, [row]);
  }

  statusOf(virtualSwitch) {
    const theSwitch = this.hass.states[virtualSwitch.entity_id];
    if (!theSwitch) return STATUS.starting;
    if (theSwitch.state === STATE_ON) return STATUS.on;
    if (theSwitch.state === STATE_UNAVAILABLE) return STATUS.unavailable;
    return STATUS.off;
  }
}

// In place of the switches.
function message(text) {
  return make("div", { className: "card" }, [make("p", { className: "message", text })]);
}

// "Basement · 1 plug · running · energy", or "2 of 3 virtual switches in service" when some aren't
// the way the switch itself is.
function describe(virtualSwitch, states, countedTwice) {
  const plugCount = virtualSwitch.plugs.length;
  const switchCount = virtualSwitch.switch_count;
  const inside = virtualSwitch.in_service_entity_ids_inside;
  const inService = inside.filter((entityId) => !isOutOfService({ in_service_entity_id: entityId }, states)).length;
  const partly = inService !== (isOutOfService(virtualSwitch, states) ? 0 : inside.length);
  const parts = [];
  if (plugCount || !switchCount) parts.push(plugCount === 0 ? "No plugs" : plugCount === ONE_PLUG ? "1 plug" : `${plugCount} plugs`);
  if (partly) parts.push(`${inService} of ${inside.length} virtual ${inside.length === ONE_SWITCH ? "switch" : "switches"} in service`);
  else if (switchCount) parts.push(switchCount === ONE_SWITCH ? "1 virtual switch" : `${switchCount} virtual switches`);
  if (virtualSwitch.area) parts.unshift(virtualSwitch.area);
  if (virtualSwitch.track_running) parts.push("running");
  if (virtualSwitch.track_energy) parts.push(countedTwice ? "energy counted twice" : "energy");
  return parts.join(" · ");
}
