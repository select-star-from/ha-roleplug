/*
 * The Plugs tab: the relationships the other way round, from each plug's side.
 *
 * WHAT THIS DOES
 *     One row per plug:
 *         its icon and name (a link to its device page), and Unavailable when it's offline (red when
 *         a virtual switch depends on it); maker and model, or the entity ID when neither is known;
 *         protocol, whether it measures power and whether it can dim (icons alone on a narrow page);
 *         the virtual switches it's assigned to, one per line, those out of service last;
 *         whether automations or scripts use the plug itself (a column shown only when any do);
 *         whether it's assignable.
 *         Switched directly   an automation or script that switches the plug itself
 *                             goes around its virtual switch: In service doesn't
 *                             stop it. Flagged ⚠; the row opens to list them, and shows what
 *                             changes if one uses the virtual switch instead, saves that, and
 *                             can undo it (move-automation.js).
 *         Assignable          whether the plug is offered when choosing plugs for a
 *                             virtual switch. Turning it off never takes a plug away
 *                             from a switch it's already assigned to.
 *         Also watched by     an automation or script that only has the plug in a trigger or a
 *                             condition. No warning, but it needs changing when the plug is replaced.
 *     Search: names, entity IDs, makers, models, protocols, power and dimming, words in any order ("z-wave dim").
 *     Filters: Assignable (first shown), Not assigned, Switched directly, Not assignable, All.
 *     A plug changed with its toggle stays in view until the filter changes, so rows don't jump away.
 *     When Node-RED is set up, says its flows can't be shown.
 * READS
 *     "roleplug/plugs" (panel_api.py); live states from Home Assistant.
 * WRITES
 *     "roleplug/set_assignable": whether one plug is assignable.
 */

import { DIMMABLE, NODE_RED_NOTE, byName, canDim, dimmableFeature, feature, goTo, inServiceFirst, infoButton, isOutOfService, keepFocus, make, makeIcon, problemBox, whatFailed } from "./page-parts.js";
import { MoveAutomation, MovedAutomations } from "./move-automation.js";
import { iconOf } from "./setup-summary.js";

const LIST_PLUGS = "roleplug/plugs";
const SET_ASSIGNABLE = "roleplug/set_assignable";
const SWITCH_PAGE = "/roleplug/switch/";
const DEVICE_PAGE = "/config/devices/device/";
const ONLINE = ["on", "off"];
const ONE = 1;
const LOOK_AGAIN_MS = 300;
const LOOKS = 10; // Home Assistant reloads an automation just after saving it
const AUTOMATION_ICON = "mdi:robot";
const SCRIPT_ICON = "mdi:script-text";
const SCRIPT = "script";
const WARNING_ICON = "mdi:alert-outline";
const WATCHING_ICON = "mdi:eye-outline";
const OPEN_ICON = "mdi:chevron-up";
const CLOSED_ICON = "mdi:chevron-down";
const POWER_ICON = "mdi:meter-electric-outline";
const MEASURES_POWER = "Measures power";
// The protocols plug_protocol.py names. "matter" and "mqtt" are Home Assistant's own additions to ha-icon.
const PROTOCOL_ICONS = { "Z-Wave": "mdi:z-wave", Zigbee: "mdi:zigbee", "Wi-Fi": "mdi:wifi", Matter: "mdi:matter", MQTT: "mdi:mqtt" };

const FILTERS = {
  assignable: { label: "Assignable", keep: (plug) => plug.assignable },
  unassigned: { label: "Not assigned", keep: (plug) => plug.switches.length === 0 },
  direct: { label: "Switched directly", keep: (plug) => plug.used_by.length > 0 },
  hidden: { label: "Not assignable", keep: (plug) => !plug.assignable },
  all: { label: "All", keep: () => true },
};
const FIRST_FILTER = "assignable";

export class PlugList {
  constructor(hass) {
    this.hass = hass;
    this.plugs = null; // null until the list arrives
    this.nodeRed = false;
    this.justChanged = new Set(); // toggled since the filter was chosen: kept in view
    this.problem = null;
    this.saveProblem = "";
    this.filter = FIRST_FILTER;
    this.words = "";
    this.open = new Set();
    this.moving = null; // { key, preview } of the one open
    this.explaining = false;
    this.filters = make("div", { className: "filters", attributes: { role: "radiogroup", "aria-label": "Show" } });
    this.list = make("div", { className: "card plug-table" });
    this.moved = new MovedAutomations(hass, { onChange: (each) => this.loadUntil(() => this.plugs.some((plug) => plug.used_by.some((item) => item.name === each.name))) });
    this.element = make("div", {}, [
      make("div", { className: "plug-tools" }, [
        make("input", { className: "text search", attributes: { type: "search", placeholder: "Search name, brand or protocol", "aria-label": "Search plugs", autocomplete: "off" },
          on: { input: (event) => { this.words = event.target.value.trim().toLowerCase(); this.draw(); } } }),
        this.filters,
      ]),
      this.moved.element,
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
      ({ plugs: this.plugs, node_red: this.nodeRed } = await this.hass.callWS({ type: LIST_PLUGS }));
      this.plugs.sort((first, second) => byName(first.name, second.name));
      this.problem = null;
    } catch (error) {
      this.problem = whatFailed("Couldn't load your plugs", error);
    }
    this.draw();
  }

  // Load again until what was just saved shows, or for a few seconds at most.
  async loadUntil(shows) {
    for (let look = 0; look < LOOKS; look += 1) {
      await this.load();
      if (this.problem || shows()) return;
      await new Promise((resolve) => { setTimeout(resolve, LOOK_AGAIN_MS); });
    }
  }

  async wasMoved(plug, item) {
    this.moving = null;
    await this.moved.load();
    const switches = () => this.plugs.find((each) => each.entity_id === plug.entity_id)?.used_by.some((each) => each.entity_id === item.entity_id);
    await this.loadUntil(() => !switches());
  }

  // ── Drawing ────────────────────────────────────────────────────────────
  draw() {
    keepFocus(this.element, () => this.drawAll());
  }

  drawAll() {
    this.drawFilters();
    this.list.replaceChildren();
    if (this.problem) return this.list.append(make("p", { className: "message", text: this.problem }));
    if (this.plugs === null) return this.list.append(make("p", { className: "message", text: "Loading…" }));
    const anyDirect = this.plugs.some((plug) => plug.used_by.length + plug.watched_by.length > 0);
    this.list.classList.toggle("no-direct", !anyDirect);
    const shown = this.plugs.filter((plug) => FILTERS[this.filter].keep(plug) || this.justChanged.has(plug.entity_id))
      .filter((plug) => matches(plug, canDim(this.hass.states, plug.entity_id), this.words));
    if (this.saveProblem) this.list.append(problemBox(this.saveProblem));
    this.list.append(this.headings(anyDirect));
    if (this.explaining) this.list.append(make("div", { className: "explain column-help" }, [
      make("p", { text: "Assignable plugs are offered when choosing plugs for a virtual switch. Turning this off doesn't take the plug away from a switch it's already assigned to." }),
    ]));
    if (shown.length === 0) this.list.append(make("p", { className: "message", text: "No plugs match." }));
    this.list.append(make("div", { attributes: { role: "list" } }, shown.map((plug) => this.drawRow(plug, anyDirect))));
    if (this.nodeRed) this.list.append(make("p", { className: "table-note secondary", text: NODE_RED_NOTE }));
  }

  drawFilters() {
    const counts = this.plugs ? Object.fromEntries(Object.entries(FILTERS).map(([key, f]) => [key, this.plugs.filter(f.keep).length])) : {};
    const offered = Object.entries(FILTERS).filter(([key]) => key !== "direct" || counts.direct);
    this.filters.replaceChildren(...offered.map(([key, f]) => make("button", {
      className: `filter ${key === this.filter ? "chosen" : ""}`,
      text: key in counts ? `${f.label} (${counts[key]})` : f.label,
      attributes: { type: "button", role: "radio", "aria-checked": String(key === this.filter) },
      on: { click: () => { this.filter = key; this.justChanged.clear(); this.draw(); } },
    })));
  }

  headings(anyDirect) {
    // Screen readers skip the plain headings (each row says it all) but not the help button.
    const heading = (text) => make("span", { text, attributes: { "aria-hidden": "true" } });
    return make("div", { className: "plug-row headings" }, [
      heading("Plug"),
      heading("Assigned to"),
      anyDirect ? heading("Automations") : null,
      make("span", { className: "with-info" }, [
        document.createTextNode("Assignable"),
        infoButton("Assignable", this.explaining, () => { this.explaining = !this.explaining; this.draw(); }),
      ]),
    ]);
  }

  drawRow(plug, anyDirect) {
    const flagged = plug.used_by.length > 0;
    const expandable = flagged || plug.watched_by.length > 0;
    const uses = flagged ? `${countOf(plug.used_by)} switch ${plug.name} directly` : `${countOf(plug.watched_by)} only watch ${plug.name}`;
    const isOpen = expandable && this.open.has(plug.entity_id);
    const toggleOpen = () => {
      if (isOpen) this.open.delete(plug.entity_id); else this.open.add(plug.entity_id);
      this.draw();
    };
    const row = make("div", {
      className: "plug-row",
      attributes: { role: isOpen ? false : "listitem" },
    }, [
      this.plugCell(plug),
      this.assignedTo(plug),
      !anyDirect ? null : make("span", { className: `c-direct ${expandable ? "" : "empty-cell"}` }, [expandable ? make("button", {
        className: flagged ? "warn-pill" : "warn-pill quiet",
        attributes: { type: "button", "aria-expanded": String(isOpen), "aria-label": `${uses}. ${isOpen ? "Hide" : "Show"} them` },
        on: { click: toggleOpen },
      }, [makeIcon(flagged ? WARNING_ICON : WATCHING_ICON), make("span", { text: flagged ? countOf(plug.used_by) : `${plug.watched_by.length} watching` }), makeIcon(isOpen ? OPEN_ICON : CLOSED_ICON)]) : null]),
      make("span", { className: "c-toggle" }, [this.assignableToggle(plug)]),
    ]);
    if (!isOpen) return row;
    return make("div", { className: "plug-block", attributes: { role: "listitem" } }, [row, this.directUses(plug)]);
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
        make("span", { className: "primary" }, [
          this.plugName(plug),
          // Red when a virtual switch depends on it; otherwise just a fact.
          offline ? make("span", { className: `secondary ${plug.switches.length ? "needed" : ""}`, text: "Unavailable" }) : null,
        ]),
        make("span", { className: "secondary", text: [plug.manufacturer, plug.model].filter(Boolean).join(" ") || plug.entity_id }),
        this.features(plug),
      ]),
    ]);
  }

  // Protocol, whether it measures power, whether it can dim: each in its own place so they line up from row to row.
  features(plug) {
    const dims = canDim(this.hass.states, plug.entity_id);
    if (!plug.protocol && !plug.measures_power && !dims) return null;
    return make("span", { className: "secondary features" }, [
      plug.protocol ? feature(plug.protocol, PROTOCOL_ICONS[plug.protocol]) : make("span"),
      plug.measures_power ? feature(MEASURES_POWER, POWER_ICON) : make("span"),
      dims ? dimmableFeature() : null,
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
    return make("span", { className: "c-assigned stack" }, inServiceFirst(plug.switches, this.hass.states).map((owner) => {
      const outOfService = isOutOfService(owner, this.hass.states);
      const icon = make("ha-icon");
      icon.icon = iconOf(owner.icon, owner.show_as);
      return make("a", {
        className: `switch-link ${outOfService ? "out-of-service" : ""}`,
        attributes: { href: SWITCH_PAGE + owner.id },
        on: { click: (event) => { event.preventDefault(); goTo(SWITCH_PAGE + owner.id); } },
      }, [icon, make("span", {}, [make("b", { text: owner.name }), outOfService ? make("span", { className: "secondary", text: "Out of service" }) : null])]);
    }));
  }

  directUses(plug) {
    const goesAround = plug.switches.length
      ? `They go around ${plug.switches.map((owner) => owner.name).join(" and ")}, so In service doesn't stop them.`
      : null;
    return make("div", { className: "direct-uses" }, [
      ...(plug.used_by.length ? [useHeading("Switched directly by", goesAround), ...plug.used_by.flatMap((item) => this.directUse(plug, item))] : []),
      ...(plug.watched_by.length ? [
        useHeading(plug.used_by.length ? "Also watched by" : "Watched by", `If you replace ${plug.name}, change these by hand.`),
        ...plug.watched_by.map(useLink),
      ] : []),
    ]);
  }

  directUse(plug, item) {
    const open = this.moving && this.moving.key.startsWith(`${plug.entity_id} ${item.entity_id} `);
    return [
      make("div", { className: "direct-use" }, [useLink(item), ...(item.edit_path ? plug.switches.map((owner) => this.moveButton(plug, item, owner)) : [])]),
      open ? this.moving.preview.element : null,
    ];
  }

  moveButton(plug, item, owner) {
    const key = `${plug.entity_id} ${item.entity_id} ${owner.id}`;
    const isOpen = this.moving?.key === key;
    const close = () => { this.moving = null; this.draw(); };
    return make("button", {
      className: "plain", text: `Use ${owner.name} instead`,
      attributes: { type: "button", "aria-expanded": String(isOpen), "aria-label": `Use ${owner.name} instead of ${plug.name} in ${item.name}` },
      on: { click: () => {
        if (isOpen) return close();
        this.moving = { key, preview: new MoveAutomation(this.hass, { item, plug, owner, onClose: close, onSaved: () => this.wasMoved(plug, item) }) };
        this.draw();
      } },
    });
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
    this.justChanged.add(plug.entity_id);
    this.saveProblem = "";
    this.draw();
    try {
      await this.hass.callWS({ type: SET_ASSIGNABLE, entity_id: plug.entity_id, assignable });
    } catch (error) {
      plug.assignable = !assignable;
      this.saveProblem = whatFailed(`Couldn't change ${plug.name}`, error);
      this.draw();
    }
  }
}

function useHeading(title, note) {
  return make("div", { className: "direct-heading" }, [
    make("span", { className: "primary", text: title }),
    note ? make("span", { className: "secondary", text: note }) : null,
  ]);
}

// An automation or script, linked to its editor if it has one.
function useLink(item) {
  const icon = make("ha-icon");
  icon.icon = item.kind === SCRIPT ? SCRIPT_ICON : AUTOMATION_ICON;
  const parts = [icon, make("span", { text: item.name })];
  if (!item.edit_path) return make("span", { className: "use-link" }, parts);
  return make("a", { className: "use-link", attributes: { href: item.edit_path },
    on: { click: (event) => { event.preventDefault(); goTo(item.edit_path); } } }, parts);
}

// Every word typed has to be somewhere in what's known about the plug.
function matches(plug, dims, words) {
  const known = [plug.name, plug.entity_id, plug.manufacturer, plug.model, plug.model_id, plug.protocol, plug.measures_power ? MEASURES_POWER : "", dims ? DIMMABLE : ""]
    .join(" ").toLowerCase();
  return words.split(/\s+/).every((word) => known.includes(word));
}

// "1 automation", "2 automations", "1 automation, 1 script"
function countOf(items) {
  const scripts = items.filter((item) => item.kind === SCRIPT).length;
  const automations = items.length - scripts;
  const say = (count, word) => `${count} ${word}${count === ONE ? "" : "s"}`;
  return [automations ? say(automations, "automation") : null, scripts ? say(scripts, "script") : null].filter(Boolean).join(", ");
}
