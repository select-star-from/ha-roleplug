/*
 * The Plugs tab: the relationships the other way round, from each plug's side.
 *
 * WHAT THIS DOES
 *     One row per plug: its icon, name (a link to its device page) and entity ID; Unavailable when it's
 *     offline; the virtual switches it's assigned to, one per line; whether
 *     automations or scripts switch it directly; and whether it's assignable.
 *         Switched directly   an automation or script that names the plug itself
 *                             goes around its virtual switch: In service doesn't
 *                             stop it. Flagged ⚠; the row opens to list them.
 *         Assignable          whether the plug is offered when choosing plugs for a
 *                             virtual switch. Turning it off never takes a plug away
 *                             from a switch it's already assigned to.
 *     Search, and filters: All, Not assigned, Switched directly, Not assignable.
 * READS
 *     "roleplug/plugs" (panel_api.py); live states from Home Assistant.
 * WRITES
 *     "roleplug/set_assignable": whether one plug is assignable.
 */

import { goTo, make } from "./page-parts.js";

const LIST_PLUGS = "roleplug/plugs";
const SET_ASSIGNABLE = "roleplug/set_assignable";
const SWITCH_PAGE = "/roleplug/switch/";
const DEVICE_PAGE = "/config/devices/device/";
const ONLINE = ["on", "off"];
const STATE_OFF = "off";
const ONE = 1;
const SHOW_AS_LIGHT = "light";
const LIGHT_ICON = "mdi:lightbulb";
const SWITCH_ICON = "mdi:toggle-switch-variant";
const AUTOMATION_ICON = "mdi:robot";
const SCRIPT_ICON = "mdi:script-text";
const SCRIPT = "script";

const FILTERS = {
  all: { label: "All", keep: () => true },
  unassigned: { label: "Not assigned", keep: (plug) => plug.switches.length === 0 },
  direct: { label: "Switched directly", keep: (plug) => plug.used_by.length > 0 },
  hidden: { label: "Not assignable", keep: (plug) => !plug.assignable },
};

export class PlugList {
  constructor(hass) {
    this.hass = hass;
    this.plugs = null; // null until the list arrives
    this.problem = null;
    this.saveProblem = "";
    this.filter = "all";
    this.words = "";
    this.open = new Set();
    this.explaining = false;
    this.filters = make("div", { className: "filters", attributes: { role: "radiogroup", "aria-label": "Show" } });
    this.list = make("div", { className: "card plug-table", attributes: { role: "list" } });
    this.element = make("div", {}, [
      make("div", { className: "plug-tools" }, [
        make("input", { className: "text search", attributes: { type: "search", placeholder: "Search plugs", "aria-label": "Search plugs", autocomplete: "off" },
          on: { input: (event) => { this.words = event.target.value.trim().toLowerCase(); this.draw(); } } }),
        this.filters,
      ]),
      this.list,
    ]);
    this.load();
  }

  // Home Assistant's state changed: refresh which plugs are unavailable.
  update(hass) {
    this.hass = hass;
    this.draw();
  }

  async load() {
    this.draw();
    try {
      this.plugs = (await this.hass.callWS({ type: LIST_PLUGS })).plugs;
      this.problem = null;
    } catch (error) {
      this.problem = error.message || String(error);
    }
    this.draw();
  }

  // ── Drawing ────────────────────────────────────────────────────────────
  draw() {
    this.drawFilters();
    this.list.replaceChildren();
    if (this.problem) return this.list.append(make("p", { className: "message", text: `Couldn't load your plugs: ${this.problem}` }));
    if (this.plugs === null) return this.list.append(make("p", { className: "message", text: "Loading…" }));
    const shown = this.plugs.filter(FILTERS[this.filter].keep).filter((plug) =>
      !this.words || `${plug.name} ${plug.entity_id}`.toLowerCase().includes(this.words));
    if (this.saveProblem) this.list.append(make("p", { className: "problem message", text: this.saveProblem, attributes: { role: "alert" } }));
    this.list.append(this.headings());
    if (this.explaining) this.list.append(make("div", { className: "explain column-help" }, [
      make("p", { text: "Assignable plugs are offered when choosing plugs for a virtual switch. Turning this off doesn't take the plug away from a switch it's already assigned to." }),
    ]));
    if (shown.length === 0) return this.list.append(make("p", { className: "message", text: "No plugs match." }));
    for (const plug of shown) this.list.append(this.drawRow(plug));
  }

  drawFilters() {
    const counts = this.plugs ? Object.fromEntries(Object.entries(FILTERS).map(([key, f]) => [key, this.plugs.filter(f.keep).length])) : {};
    this.filters.replaceChildren(...Object.entries(FILTERS).map(([key, f]) => make("button", {
      className: `filter ${key === this.filter ? "chosen" : ""}`,
      text: key in counts ? `${f.label} (${counts[key]})` : f.label,
      attributes: { type: "button", role: "radio", "aria-checked": String(key === this.filter) },
      on: { click: () => { this.filter = key; this.draw(); } },
    })));
  }

  headings() {
    return make("div", { className: "plug-row headings", attributes: { "aria-hidden": "true" } }, [
      make("span", { text: "Plug" }),
      make("span", { text: "Assigned to" }),
      make("span", { text: "Switched directly" }),
      make("span", { className: "with-info" }, [
        document.createTextNode("Assignable"),
        make("button", { className: "info", text: "ⓘ", attributes: { type: "button", "aria-label": "About Assignable", "aria-expanded": String(this.explaining) },
          on: { click: () => { this.explaining = !this.explaining; this.draw(); } } }),
      ]),
    ]);
  }

  drawRow(plug) {
    const expandable = plug.used_by.length > 0;
    const isOpen = expandable && this.open.has(plug.entity_id);
    const toggleOpen = () => {
      if (isOpen) this.open.delete(plug.entity_id); else this.open.add(plug.entity_id);
      this.draw();
    };
    const row = make("div", {
      className: "plug-row",
      attributes: { role: "listitem" },
    }, [
      this.plugCell(plug),
      this.assignedTo(plug),
      make("span", { className: `c-direct ${expandable ? "" : "empty-cell"}` }, [expandable ? make("button", {
        className: "warn-pill",
        attributes: { type: "button", "aria-expanded": String(isOpen), "aria-label": `${countOf(plug.used_by)} switch ${plug.name} directly. ${isOpen ? "Hide" : "Show"} them` },
        on: { click: toggleOpen },
      }, [document.createTextNode(`⚠ ${countOf(plug.used_by)}`), make("span", { className: "chevron", text: isOpen ? "▴" : "▾" })]) : null]),
      make("span", { className: "c-toggle" }, [make("span", { className: "narrow-label secondary", text: "Assignable" }), this.assignableToggle(plug)]),
    ]);
    if (!isOpen) return row;
    return make("div", { className: "plug-block" }, [row, this.directUses(plug)]);
  }

  plugCell(plug) {
    const stateObj = this.hass.states[plug.entity_id];
    const icon = make("ha-state-icon");
    icon.hass = this.hass;
    icon.stateObj = stateObj;
    const offline = !stateObj || !ONLINE.includes(stateObj.state);
    return make("span", { className: "c-plug cell-with-icon" }, [
      icon,
      make("span", { className: "two-lines" }, [
        make("span", { className: "primary" }, [this.plugName(plug),
          offline ? make("span", { className: "chip problem small-chip", text: "Unavailable" }) : null]),
        make("span", { className: "secondary", text: plug.entity_id }),
      ]),
    ]);
  }

  // The plug's name, linked to its device page when it has a device.
  plugName(plug) {
    if (!plug.device_id) return make("span", { text: plug.name });
    const address = DEVICE_PAGE + plug.device_id;
    return make("a", { className: "device-link", text: plug.name, attributes: { href: address },
      on: { click: (event) => { event.preventDefault(); goTo(address); } } });
  }

  assignedTo(plug) {
    if (plug.switches.length === 0) return make("span", { className: "c-assigned empty-cell secondary", text: "—" });
    return make("span", { className: "c-assigned stack" }, plug.switches.map((owner) => {
      const outOfService = this.hass.states[owner.in_service_entity_id]?.state === STATE_OFF;
      const icon = make("ha-icon");
      icon.icon = owner.icon || (owner.show_as === SHOW_AS_LIGHT ? LIGHT_ICON : SWITCH_ICON);
      return make("a", {
        className: `switch-link ${outOfService ? "out-of-service" : ""}`,
        attributes: { href: SWITCH_PAGE + owner.id },
        on: { click: (event) => { event.preventDefault(); goTo(SWITCH_PAGE + owner.id); } },
      }, [icon, make("span", { text: owner.name }), outOfService ? make("span", { className: "secondary", text: "Out of service" }) : null]);
    }));
  }

  directUses(plug) {
    const goesAround = plug.switches.length
      ? `They go around ${plug.switches.map((owner) => owner.name).join(" and ")}, so In service doesn't stop them.`
      : null;
    return make("div", { className: "direct-uses" }, [
      make("div", { className: "direct-heading" }, [
        make("span", { className: "primary", text: `Switched directly by` }),
        goesAround ? make("span", { className: "secondary", text: goesAround }) : null,
      ]),
      ...plug.used_by.map((item) => {
        const icon = make("ha-icon");
        icon.icon = item.kind === SCRIPT ? SCRIPT_ICON : AUTOMATION_ICON;
        const label = make("span", { text: item.name });
        return item.edit_path
          ? make("a", { className: "use-link", attributes: { href: item.edit_path },
              on: { click: (event) => { event.preventDefault(); goTo(item.edit_path); } } }, [icon, label])
          : make("span", { className: "use-link" }, [icon, label]);
      }),
    ]);
  }

  assignableToggle(plug) {
    return make("button", {
      className: `slider ${plug.assignable ? "is-on" : ""}`,
      attributes: { type: "button", role: "switch", "aria-checked": String(plug.assignable), "aria-label": `${plug.name} assignable` },
      on: { click: () => this.setAssignable(plug, !plug.assignable) },
    }, [make("span", { className: "knob" })]);
  }

  async setAssignable(plug, assignable) {
    plug.assignable = assignable;
    this.saveProblem = "";
    this.draw();
    try {
      await this.hass.callWS({ type: SET_ASSIGNABLE, entity_id: plug.entity_id, assignable });
    } catch (error) {
      plug.assignable = !assignable;
      this.saveProblem = `Couldn't change ${plug.name}: ${error.message || error}`;
      this.draw();
    }
  }
}

// "1 automation", "2 automations", "1 automation, 1 script"
function countOf(items) {
  const scripts = items.filter((item) => item.kind === SCRIPT).length;
  const automations = items.length - scripts;
  const say = (count, word) => `${count} ${word}${count === ONE ? "" : "s"}`;
  return [automations ? say(automations, "automation") : null, scripts ? say(scripts, "script") : null].filter(Boolean).join(", ");
}
