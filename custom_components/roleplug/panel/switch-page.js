/*
 * One virtual switch's own page: /roleplug/switch/<id>.
 *
 * WHAT THIS DOES
 *     Heading     name, entity ID, state, and the way to its device page
 *     Note        only when there are no plugs (offline plugs show in Assigned plugs)
 *     Controls    the switch itself; In service, and its dates if it has any (first
 *                 day, last day); Automatic schedule (if it has one),
 *                 with which automations check it. The (i) button opens the full explanation,
 *                 the same words as everywhere else (texts.js).
 *     Plugs       each assigned plug now, who shares it; add or remove plugs here
 *     Every plug  only with virtual switches assigned: each real plug at any depth, once, and
 *                 what it's reached through
 *     Power       watts now, Running, energy total (whichever it tracks)
 *     Used by     Home Assistant automations and scripts that use the switch
 *     Setup       the same summary as the guided Add; Change opens that question.
 *                 Delete, after asking.
 *     Two columns: Controls and Used by on the left; plugs, Power and Setup on the right.
 *     Putting it in service while another switch has a shared plug in service asks
 *     first, then swaps them in one step (the roleplug.put_in_service action).
 * READS
 *     "roleplug/switch" (panel_api.py) when the page opens; live states from Home Assistant.
 * WRITES
 *     Home Assistant's own actions (turn on/off, Put in service), and
 *     "roleplug/update_switch" to remove a plug, "roleplug/delete_switch" to delete it.
 *     Other changes go through add-switch.js.
 */

import { ChangeEntityIds } from "./entity-ids.js";
import { GuidedAdd, answersFrom, problemInWords } from "./add-switch.js";
import {
  NODE_RED_NOTE, byName, goTo, iconLink, iconOnly, inServiceFirst, infoButton, isOutOfService, keepFocus, listNames, make, makeIcon,
  problemBox, whatFailed,
} from "./page-parts.js";
import { iconOf, showDay, summaryRows } from "./setup-summary.js";
import { loadTexts, showText } from "./texts.js";

function areOrIs(names) {
  return names.length > ONE_NAME ? "are" : "is";
}

// A labelled figure: Power now 312 W, Goes out of service Jan 7.
function tile(label, value) {
  return make("div", { className: "tile" }, [make("small", { text: label }), make("b", { text: value })]);
}

const SWITCH_DETAILS = "roleplug/switch";
const UPDATE_SWITCH = "roleplug/update_switch";
const PAUSE_QUESTION = "roleplug/pause_question";
const PAUSE = "roleplug/pause";
const DELETE_SWITCH = "roleplug/delete_switch";
const LIST_PAGE = "/roleplug";
const SWITCH_PAGE = "/roleplug/switch/";
const DEVICE_PAGE = "/config/devices/device/";
const STATE_ON = "on";
const STATE_OFF = "off";
const ONE_PLUG = 1;
const ONE_NAME = 1;
const BACK_ICON = "mdi:arrow-left";
const OPEN_ICON = "mdi:open-in-new";
const REMOVE_ICON = "mdi:close";
const IN_SERVICE_HELP = "inService";
const SCHEDULE_HELP = "schedule";
const TEXT = {
  [IN_SERVICE_HELP]: "step.shared_plugs.data_description.in_service",
  [SCHEDULE_HELP]: "step.schedule_switch.description",
};

export class SwitchPage {
  constructor(hass, switchId) {
    this.hass = hass;
    this.switchId = switchId;
    this.details = null;
    this.texts = {};
    this.problem = "";
    this.confirmingSwap = false;
    this.confirmingDelete = false;
    this.pausing = null; // the question before pausing a group, while it's open
    this.helpOpen = null;
    this.editor = null;
    this.watched = [];
    this.element = make("div", {}, [make("p", { className: "hint", text: "Loading…" })]);
    this.load();
  }

  async load() {
    try {
      [this.details, this.texts] = await Promise.all([
        this.hass.callWS({ type: SWITCH_DETAILS, switch_id: this.switchId }),
        loadTexts(this.hass).catch(() => ({})),
      ]);
    } catch (error) {
      this.element.replaceChildren(this.backLink(), problemBox(whatFailed("Couldn't load this page", error)));
      return;
    }
    this.rememberInServiceInside();
    this.draw();
  }

  // Redraw only when something this page shows has changed.
  update(hass) {
    const before = this.watched.map((entityId) => this.hass.states[entityId]);
    this.hass = hass;
    if (this.editor) return this.editor.update(hass);
    if (!this.details) return;
    if (this.watched.some((entityId, index) => hass.states[entityId] !== before[index])) this.draw();
    if (this.details.in_service_inside.some((entityId, index) => this.state(entityId) !== this.inServiceInside[index])) this.lookInsideAgain();
  }

  // A switch somewhere inside went in or out of service, so other plugs are switched now.
  async lookInsideAgain() {
    this.rememberInServiceInside();
    try {
      this.details = await this.hass.callWS({ type: SWITCH_DETAILS, switch_id: this.switchId });
    } catch {
      return; // what's shown stays; the next change tries again
    }
    this.rememberInServiceInside();
    if (!this.editor) this.draw();
  }

  rememberInServiceInside() {
    this.inServiceInside = this.details.in_service_inside.map((entityId) => this.state(entityId));
  }

  state(entityId) {
    const found = entityId && this.hass.states[entityId];
    return found ? found.state : null;
  }

  name(entityId) {
    const found = this.hass.states[entityId];
    return (found && found.attributes.friendly_name) || entityId;
  }

  inService() {
    return this.state(this.details.in_service_entity_id) !== STATE_OFF;
  }

  // ── Drawing ────────────────────────────────────────────────────────────
  draw() {
    const d = this.details;
    this.watched = [d.entity_id, d.in_service_entity_id, ...Object.values(d.entities), ...d.plugs.map((plug) => plug.entity_id),
      ...d.every_plug.map((plug) => plug.entity_id),
      ...d.virtual_switches.flatMap((inside) => [inside.entity_id, inside.in_service_entity_id]),
      ...d.plugs.flatMap((plug) => plug.shared_with.map((other) => other.in_service_entity_id))].filter(Boolean);
    keepFocus(this.element, () => this.element.replaceChildren(...[
      this.backLink(),
      this.heading(),
      this.note(),
      this.fightingNote(),
      this.problem ? problemBox(this.problem) : null,
      make("div", { className: "page-columns" }, [
        make("div", { className: "column" }, [this.controls(), this.partOf(), this.usedBy()].filter(Boolean)),
        make("div", { className: "column" }, [this.assignedPlugs(), this.assignedSwitches(), d.virtual_switches.length ? this.everyPlug() : null, d.entities.power ? this.power() : null, this.setup()]),
      ]),
    ].filter(Boolean)));
  }

  backLink() {
    return make("button", { className: "plain back", attributes: { type: "button" }, on: { click: () => goTo(LIST_PAGE) } },
      [makeIcon(BACK_ICON), make("span", { text: "All virtual switches" })]);
  }

  heading() {
    const d = this.details;
    const icon = make("ha-icon");
    icon.icon = iconOf(d.icon, d.show_as);
    const now = this.state(d.entity_id);
    const [chipClass, chipText] = !this.inService() ? ["off", "Out of service"]
      : now === STATE_ON ? ["on", "On"] : now === STATE_OFF ? ["off", "Off"] : ["trouble", "Unavailable"];
    return make("div", { className: "switch-heading" }, [
      icon,
      make("div", { className: "title" }, [make("h2", { text: d.name }), make("span", { className: "entity", text: d.entity_id || "" })]),
      make("span", { className: `chip ${chipClass}`, text: chipText }),
      make("span", { className: "space" }),
      d.device_id ? make("button", { className: "plain", text: "Open device page", attributes: { type: "button" }, on: { click: () => goTo(DEVICE_PAGE + d.device_id) } }) : null,
    ]);
  }

  // Only when there are no plugs: an offline plug already shows in Assigned plugs.
  note() {
    if (this.details.plugs.length || this.details.virtual_switches.length) return null;
    return make("div", { className: "note" }, [
      make("span", { text: "No plugs assigned yet." }),
      make("button", { className: "plain", text: "Add plug", attributes: { type: "button" }, on: { click: () => this.edit("plugs") } }),
    ]);
  }

  // Two switches in service on one plug: only possible when a group was edited after it was assigned.
  fightingNote() {
    const others = this.inService() ? this.switchesInTheWay() : [];
    if (!others.length) return null;
    const names = others.map((other) => other.name).join(" and ");
    return make("div", { className: "note", attributes: { role: "status" } }, [
      make("span", { text: `${names} ${others.length > 1 ? "are" : "is"} also in service on one of the same plugs, so turning one on or off affects the other. A group may have changed. Take one of them out of service.` }),
    ]);
  }

  // Why the switch can't be turned on or off right now, or null when it can.
  whyNotSwitchable() {
    const { plugs, virtual_switches: switches } = this.details;
    if (!this.inService()) return "Out of service";
    if (plugs.length + switches.length === 0) return "No plugs assigned";
    const online = [...plugs, ...switches].filter((plug) => [STATE_ON, STATE_OFF].includes(this.state(plug.entity_id)));
    if (online.length) return null;
    if (switches.length) return "Everything assigned is offline or out of service";
    return plugs.length === ONE_PLUG ? "Plug offline" : "All plugs offline";
  }

  section(title, children) {
    return make("section", { className: "card section" }, [make("h3", { text: title }), ...children]);
  }

  // One control: label (and its help button), a line saying what it does, and the toggle.
  line(label, explanation, control, { help = null, extra = null } = {}) {
    const open = help && this.helpOpen === help;
    return make("div", { className: "line-block" }, [
      make("div", { className: "line" }, [
        make("div", { className: "what" }, [
          make("b", {}, [document.createTextNode(label), help ? this.helpButton(label, help) : null]),
          explanation ? make("small", { text: explanation }) : null,
          extra,
        ]),
        control,
      ]),
      open ? make("div", { className: "explain" }, this.helpText(help)) : null,
    ]);
  }

  helpButton(label, help) {
    const open = this.helpOpen === help;
    return infoButton(label, open, () => { this.helpOpen = open ? null : help; this.draw(); });
  }

  helpText(help) {
    const values = { name: this.details.name, schedule_entity: this.details.entities.automatic_schedule };
    return this.texts[TEXT[help]] ? showText(this.texts[TEXT[help]], values) : [];
  }

  slider(isOn, label, onClick, { disabled = false } = {}) {
    return make("button", {
      className: `slider ${isOn ? "is-on" : ""}`,
      attributes: { type: "button", role: "switch", "aria-checked": String(isOn), "aria-label": label, disabled },
      on: { click: onClick },
    }, [make("span", { className: "knob" })]);
  }

  // "Partly on: 1 of 4 plugs", or null when all are the same.
  partlyOn() {
    const partlyOn = this.details.entities.partly_on;
    if (this.state(partlyOn) !== STATE_ON) return null;
    const { plugs_on: on, plugs_off: off } = this.hass.states[partlyOn].attributes;
    return `Partly on: ${on.length} of ${on.length + off.length} plugs`;
  }

  // The toggle can only go one way, so both ways are offered. Those already there stay as they are.
  theRest() {
    const { entity_id: entityId, name } = this.details;
    const button = (text, on) => make("button", { className: "plain", text, attributes: { type: "button" }, on: { click: () => this.turn(entityId, on, `the rest of ${name}`) } });
    return make("div", { className: "rest" }, [button("Turn the rest on", true), button("Turn the rest off", false)]);
  }

  // ── Controls ───────────────────────────────────────────────────────────
  controls() {
    const d = this.details;
    const inService = this.inService();
    const now = this.state(d.entity_id);
    const why = this.whyNotSwitchable();
    const lines = [
      this.line("On / off", why || this.partlyOn(), this.slider(now === STATE_ON, `${d.name} on or off`, () => this.turn(d.entity_id, now !== STATE_ON, d.name), { disabled: Boolean(why) }), { extra: this.partlyOn() ? this.theRest() : null }),
      this.line("In service", null,
        this.slider(inService, "In service", () => (inService ? this.takeOutOfService() : this.askToPutInService())),
        { help: IN_SERVICE_HELP }),
      this.confirmingSwap ? this.swapQuestion() : null,
      this.serviceDates(),
    ].filter(Boolean);
    const schedule = d.entities.automatic_schedule;
    if (schedule) {
      const scheduleOn = this.state(schedule) === STATE_ON;
      lines.push(this.line("Automatic schedule", null,
        this.slider(scheduleOn, "Automatic schedule", () => (scheduleOn ? this.askToPause() : this.turn(schedule, true, this.scheduleName()))),
        { help: SCHEDULE_HELP, extra: make("div", {}, [...this.whyScheduleIsSo(schedule, scheduleOn), this.checkedBy()]) }));
      if (this.pausing && scheduleOn) lines.push(this.pauseQuestion());
    }
    return this.section("Controls", lines);
  }

  // Paused by a group, running although its group is paused, or a group whose switches carry on.
  whyScheduleIsSo(schedule, isOn) {
    const found = this.hass.states[schedule];
    const { paused_by: pausedBy = [], running_although_paused: although = [], running_on_their_own: onTheirOwn = [],
      pauses_its_switches: pausesThem = true } = (found && found.attributes) || {};
    const lines = [];
    if (pausedBy.length) lines.push(`Paused by ${listNames(pausedBy)}. Turn it on to run ${this.details.name} on its own.`);
    if (although.length) lines.push(`On, although ${listNames(although)} ${areOrIs(although)} paused.`);
    if (onTheirOwn.length) lines.push(`${listNames(onTheirOwn)} ${areOrIs(onTheirOwn)} running on ${onTheirOwn.length > ONE_NAME ? "their" : "its"} own.`);
    if (!isOn && !pausesThem && this.details.virtual_switches.length) lines.push(`Only ${this.details.name} is paused, not its assigned switches.`);
    return lines.map((text) => make("small", { text }));
  }

  // Only a group with switches that would pause too needs a question.
  async askToPause() {
    const schedule = this.details.entities.automatic_schedule;
    this.problem = "";
    try {
      this.pausing = await this.hass.callWS({ type: PAUSE_QUESTION, switch_id: this.switchId });
    } catch (error) {
      this.problem = whatFailed(`Couldn't turn off ${this.scheduleName()}`, error);
      return this.draw();
    }
    if (this.pausing.would_pause.length + this.pausing.on_their_own.length === 0) {
      this.pausing = null;
      return this.turn(schedule, false, this.scheduleName());
    }
    this.draw();
  }

  scheduleName() {
    return `${this.details.name}'s Automatic schedule`;
  }

  pauseQuestion() {
    const q = this.pausing;
    const { name } = this.details;
    const tick = (label, key, disabled = false) => make("label", { className: "field" }, [
      make("input", { attributes: { type: "checkbox", checked: q[key], disabled },
        on: { change: (event) => { q[key] = event.target.checked; this.draw(); } } }),
      document.createTextNode(` ${label}`),
    ]);
    const own = q.on_their_own;
    return make("div", { className: "explain" }, [
      make("p", {}, [make("b", { text: `Pause ${name}?` })]),
      tick(q.would_pause.length ? `Pause ${listNames(q.would_pause)} too` : "Pause its assigned switches too", "pause_switches"),
      own.length ? tick(`Also ${listNames(own)}, which ${own.length > ONE_NAME ? "were running on their" : "was running on its"} own`, "pause_exceptions", !q.pause_switches) : null,
      q.cannot_pause.length ? make("p", { text: `${listNames(q.cannot_pause)} ${q.cannot_pause.length > ONE_NAME ? "have" : "has"} no Automatic schedule, so ${q.cannot_pause.length > ONE_NAME ? "they" : "it"} can't be paused.` }) : null,
      make("p", { text: `Your answer is saved. It's also used when an automation, a dashboard or your voice pauses ${name}.` }),
      make("div", { className: "buttons tight" }, [
        make("button", { className: "plain", text: "Cancel", attributes: { type: "button" }, on: { click: () => { this.pausing = null; this.draw(); } } }),
        make("span", { className: "space" }),
        make("button", { className: "main", text: `Pause ${name}`, attributes: { type: "button" }, on: { click: () => this.pause() } }),
      ]),
    ]);
  }

  async pause() {
    const q = this.pausing;
    this.pausing = null;
    // An answer that wasn't asked for isn't sent, so the one saved before stays.
    const exceptions = q.on_their_own.length && q.pause_switches ? { pause_exceptions: q.pause_exceptions } : {};
    await this.run(`Couldn't pause ${this.details.name}`, () => this.hass.callWS({ type: PAUSE, switch_id: this.switchId, pause_switches: q.pause_switches, ...exceptions }));
  }

  // In service by date, when set: the heading on one line, then First day and Last day side by
  // side on the next, each date beside its label (nothing under the toggles, so nothing to line up
  // with them). Only the dates that are set. Changed under Setup.
  serviceDates() {
    const { in_service_from: starts, in_service_until: ends } = this.details.settings;
    if (!starts && !ends) return null;
    const date = (label, saved) => make("span", {}, [make("span", { className: "label", text: label }), document.createTextNode(` ${showDay(saved)}`)]);
    return make("div", { className: "line-block dates" }, [
      make("b", { text: "In service by date" }),
      make("div", { className: "date-list" }, [starts ? date("First day", starts) : null, ends ? date("Last day", ends) : null].filter(Boolean)),
    ]);
  }

  // Which automations and scripts check the Automatic schedule: "Checked by:" then one per line.
  checkedBy() {
    const checks = this.details.schedule_checked_by;
    if (!checks.length) return make("small", { text: "Not currently checked by any automations or scripts." });
    return make("small", {}, [
      document.createTextNode("Checked by:"),
      make("ul", { className: "checked-by" }, checks.map((item) => make("li", {}, [this.link(item)]))),
    ]);
  }

  link(item) {
    if (!item.edit_path) return document.createTextNode(item.name);
    return make("a", { text: item.name, attributes: { href: item.edit_path }, on: { click: (event) => { event.preventDefault(); goTo(item.edit_path); } } });
  }

  // Other switches in service on a plug this one shares: putting this one in service takes them out.
  switchesInTheWay() {
    const seen = new Map();
    for (const plug of this.details.plugs) {
      for (const other of plug.shared_with) {
        if (this.state(other.in_service_entity_id) === STATE_ON) seen.set(other.id, other);
      }
    }
    return [...seen.values()];
  }

  askToPutInService() {
    if (this.switchesInTheWay().length === 0) return this.putInService();
    this.confirmingSwap = true;
    this.draw();
  }

  swapQuestion() {
    const names = this.switchesInTheWay().map((other) => other.name).join(" and ");
    return make("div", { className: "explain swap" }, [
      make("p", { text: `${names} is in service on a plug ${this.details.name} shares. Only one can be in service at a time.` }),
      make("div", { className: "buttons tight" }, [
        make("button", { className: "plain", text: "Cancel", attributes: { type: "button" }, on: { click: () => { this.confirmingSwap = false; this.draw(); } } }),
        make("span", { className: "space" }),
        make("button", { className: "main", text: `Take ${names} out and put ${this.details.name} in service`, attributes: { type: "button" }, on: { click: () => this.putInService() } }),
      ]),
    ]);
  }

  async putInService() {
    this.confirmingSwap = false;
    await this.run(`Couldn't put ${this.details.name} in service`, () => this.hass.callService("roleplug", "put_in_service", { entity_id: this.details.in_service_entity_id }));
  }

  async takeOutOfService() {
    await this.run(`Couldn't take ${this.details.name} out of service`,
      () => this.hass.callService("switch", "turn_off", { entity_id: this.details.in_service_entity_id }));
  }

  // name: what's turned on or off, to say if that fails.
  async turn(entityId, on, name) {
    const [domain] = entityId.split(".");
    await this.run(`Couldn't turn ${on ? "on" : "off"} ${name}`, () => this.hass.callService(domain, on ? "turn_on" : "turn_off", { entity_id: entityId }));
  }

  // couldnt: what to say if it fails, before the reason.
  async run(couldnt, action) {
    this.problem = "";
    try {
      await action();
    } catch (error) {
      this.problem = whatFailed(couldnt, error);
    }
    this.draw();
  }

  // ── Assigned plugs ─────────────────────────────────────────────────────
  assignedPlugs() {
    const d = this.details;
    const names = d.plugs.map((plug) => this.name(plug.entity_id));
    const rows = d.plugs.map((plug) => {
      const now = this.state(plug.entity_id);
      const [chipClass, chipText] = now === STATE_ON ? ["on", "On"] : now === STATE_OFF ? ["off", "Off"] : ["trouble", "Offline"];
      const shared = inServiceFirst(plug.shared_with, this.hass.states).map((other) =>
        `${other.name} (${isOutOfService(other, this.hass.states) ? "out of service" : "in service"})`);
      const plugName = this.name(plug.entity_id);
      const sameName = names.filter((name) => name === plugName).length > ONE_NAME;
      return make("div", { className: "line item" }, [
        make("div", { className: "what" }, [
          make("b", {}, [document.createTextNode(plugName), plug.device_id ? iconLink(OPEN_ICON, `Open ${plugName}'s device page`, DEVICE_PAGE + plug.device_id) : null]),
          sameName ? make("small", { text: plug.entity_id }) : null,
          shared.length ? make("small", { text: `${plug.is_group ? "Has a plug also used by" : "Also used by"} ${shared.join(", ")}` }) : null,
          plug.loops_back ? make("small", { text: `Contains ${d.name} itself. Each plug is still switched only once.` }) : null,
        ]),
        make("span", { className: `chip ${chipClass}`, text: chipText }),
        iconOnly(REMOVE_ICON, `Remove ${plugName} from ${d.name}`, () => this.removePlug(plug.entity_id), { className: "remove" }),
      ]);
    });
    return this.section("Assigned plugs", [
      ...(rows.length ? rows : [make("p", { className: "hint", text: "None yet." })]),
      make("div", { className: "buttons tight" }, [
        make("button", { className: "plain", text: "Add plug", attributes: { type: "button" }, on: { click: () => this.edit("plugs") } }),
      ]),
    ]);
  }

  // ── Assigned virtual switches, and the ones it's assigned to ───────────
  assignedSwitches() {
    const d = this.details;
    const rows = inServiceFirst(d.virtual_switches, this.hass.states).map((inside) => {
      const now = this.state(inside.entity_id);
      const [chipClass, chipText] = isOutOfService(inside, this.hass.states) ? ["off", "Out of service"]
        : now === STATE_ON ? ["on", "On"] : now === STATE_OFF ? ["off", "Off"] : ["trouble", "Unavailable"];
      return make("div", { className: "line item" }, [
        make("div", { className: "what" }, [make("b", {}, [document.createTextNode(inside.name), iconLink(OPEN_ICON, `Open ${inside.name}`, SWITCH_PAGE + inside.id)])]),
        make("span", { className: `chip ${chipClass}`, text: chipText }),
        iconOnly(REMOVE_ICON, `Remove ${inside.name} from ${d.name}`, () => this.removeSwitch(inside.id), { className: "remove" }),
      ]);
    });
    const hint = rows.length
      ? `Turned on and off with ${d.name}. Taking ${d.name} out of service leaves them in service.`
      : `None. Choose any that should turn on and off with ${d.name}.`;
    return this.section("Assigned virtual switches", [
      make("p", { className: "hint", text: hint }),
      ...rows,
      make("div", { className: "buttons tight" }, [
        make("button", { className: "plain", text: "Choose virtual switches", attributes: { type: "button" }, on: { click: () => this.edit("switches") } }),
      ]),
    ]);
  }

  // Those out of service last, each part by name.
  everyPlug() {
    const d = this.details;
    const plugs = d.every_plug.map((plug) => ({ ...plug, name: this.name(plug.entity_id) }))
      .sort((first, second) => second.in_service - first.in_service || byName(first.name, second.name));
    const rows = plugs.map((plug) => {
      const now = this.state(plug.entity_id);
      const [chipClass, chipText] = !plug.in_service ? ["off", "Out of service"]
        : now === STATE_ON ? ["on", "On"] : now === STATE_OFF ? ["off", "Off"] : ["trouble", "Offline"];
      const sameName = plugs.filter((other) => other.name === plug.name).length > ONE_NAME;
      return make("div", { className: `line item ${plug.in_service ? "" : "out-of-service"}` }, [
        make("div", { className: "what" }, [
          make("b", {}, [document.createTextNode(plug.name), plug.device_id ? iconLink(OPEN_ICON, `Open ${plug.name}'s device page`, DEVICE_PAGE + plug.device_id) : null]),
          sameName ? make("small", { text: plug.entity_id }) : null,
          make("small", { text: plug.through.length ? `Through ${plug.through.join(" > ")}` : "Assigned directly" }),
        ]),
        make("span", { className: `chip ${chipClass}`, text: chipText }),
      ]);
    });
    return this.section("Every plug", rows.length
      ? [make("p", { className: "hint", text: `All the plugs behind ${d.name}, each listed once.` }), ...rows]
      : [make("p", { className: "hint", text: "None of the assigned virtual switches has a plug yet." })]);
  }

  // Every way down to this switch from the top: "Christmas > Outdoor lights > Porch Lights".
  partOf() {
    const d = this.details;
    if (!d.groups_above.length) return null;
    return this.section("Part of", d.groups_above.map((chain) => make("p", { className: "chain" }, [
      ...chain.flatMap((group) => [this.switchLink(group), document.createTextNode(" > ")]),
      document.createTextNode(d.name),
    ])));
  }

  switchLink({ id, name }) {
    return this.link({ name, edit_path: SWITCH_PAGE + id });
  }

  async removeSwitch(switchId) {
    await this.removeAndReload(this.nameOfSwitchInside(switchId), { virtual_switches: this.details.virtual_switches.map((inside) => inside.id).filter((id) => id !== switchId) });
  }

  async removePlug(entityId) {
    const plugs = this.details.plugs.map((plug) => plug.entity_id).filter((plug) => plug !== entityId);
    await this.removeAndReload(this.name(entityId), { plugs });
  }

  nameOfSwitchInside(switchId) {
    return this.details.virtual_switches.find((inside) => inside.id === switchId).name;
  }

  // removed: the name of the plug or virtual switch. settings: what's left.
  async removeAndReload(removed, settings) {
    const couldnt = `Couldn't remove ${removed} from ${this.details.name}`;
    this.problem = "";
    try {
      const reply = await this.hass.callWS({ type: UPDATE_SWITCH, switch_id: this.switchId, settings });
      if (reply.problems) {
        const [first] = Object.values(reply.problems);
        const names = listNames((reply.in_the_way || []).map((other) => other.name));
        this.problem = `${couldnt}: ${problemInWords(this.texts, first, { ...reply.words, names })}`;
      }
    } catch (error) {
      this.problem = whatFailed(couldnt, error);
    }
    await this.load();
  }

  // ── Power ──────────────────────────────────────────────────────────────
  power() {
    const { power, running, energy } = this.details.entities;
    const reading = (entityId) => {
      const found = this.hass.states[entityId];
      return found ? `${found.state} ${found.attributes.unit_of_measurement || ""}`.trim() : "no reading yet";
    };
    const tiles = [tile("Power now", reading(power))];
    if (running) tiles.push(tile("Running", this.runningNow(running)));
    if (energy) tiles.push(tile("Energy used", reading(energy)));
    return this.section("Power", [make("div", { className: "tiles" }, tiles)]);
  }

  // Never a plain "No" when the switch is put away, or when there is no power reading to go by.
  runningNow(running) {
    if (!this.inService()) return "Out of service";
    return { [STATE_ON]: "Yes", [STATE_OFF]: "No" }[this.state(running)] || "no reading yet";
  }

  // ── Where it's used ────────────────────────────────────────────────────
  usedBy() {
    const d = this.details;
    const parts = d.used_by.length
      ? [make("div", { className: "uses-list" }, d.used_by.map((item) => make("div", { className: "use" }, [
          this.link(item), make("small", { text: item.kind === "script" ? "Script" : "Automation" }),
        ])))]
      : [make("p", { className: "hint", text: `No Home Assistant automations or scripts use ${d.name} yet.` })];
    if (d.node_red) parts.push(make("p", { className: "hint small", text: NODE_RED_NOTE }));
    return this.section("Used by", parts);
  }

  // ── Setup ──────────────────────────────────────────────────────────────
  setup() {
    const d = this.details;
    const look = { showAs: d.show_as, entityId: d.entity_id, scheduleEntityId: d.entities.automatic_schedule, areaName: d.area, friendlyName: (id) => this.name(id),
      isGroup: (id) => d.plugs.some((plug) => plug.entity_id === id && plug.is_group) };
    return this.section("Setup", [
      summaryRows(answersFrom(d), look, (step, extra) => this.edit(step, extra), { created: true, withoutPlugs: true }),
      this.confirmingDelete ? this.deleteQuestion() : make("div", { className: "buttons tight" }, [
        make("button", { className: "plain danger", text: `Delete ${d.name}`, attributes: { type: "button" },
          on: { click: () => { this.confirmingDelete = true; this.draw(); } } }),
      ]),
    ]);
  }

  // Says exactly what goes (its entities and their history), what breaks (by name), and what stays (the plugs).
  deleteQuestion() {
    const d = this.details;
    const entities = [d.entity_id, d.in_service_entity_id, ...Object.values(d.entities)].filter(Boolean);
    const users = [...new Map([...d.used_by, ...d.schedule_checked_by].map((item) => [item.name, item])).values()];
    const groups = [...new Set(d.groups_above.map((chain) => chain[chain.length - 1].name))];
    return make("div", { className: "explain danger" }, [
      make("p", {}, [make("b", { text: `Delete ${d.name}?` })]),
      make("p", { text: "These entities will be removed:" }),
      make("ul", {}, entities.map((entityId) => make("li", {}, [make("code", { text: entityId })]))),
      ...(users.length
        ? [make("p", { text: "These automations and scripts use them and will stop working:" }),
          make("ul", {}, users.map((item) => make("li", {}, [this.link(item)])))]
        : [make("p", { text: "No Home Assistant automations or scripts use them." })]),
      d.node_red ? make("p", { text: "Node-RED flows can't be checked from here: check them in Node-RED." }) : null,
      make("p", { text: `${d.entities.energy ? "Their history and energy total are" : "Their history is"} lost, even if you add the switch again.` }),
      groups.length ? make("p", { text: `It's also taken out of ${groups.join(" and ")}.` }) : null,
      make("p", { text: d.virtual_switches.length ? "The assigned plugs and virtual switches stay as they are." : "The plugs stay as they are." }),
      make("div", { className: "buttons tight" }, [
        make("button", { className: "plain", text: "Cancel", attributes: { type: "button" }, on: { click: () => { this.confirmingDelete = false; this.draw(); } } }),
        make("span", { className: "space" }),
        make("button", { className: "main danger", text: `Delete ${d.name}`, attributes: { type: "button" }, on: { click: () => this.deleteSwitch() } }),
      ]),
    ]);
  }

  async deleteSwitch() {
    try {
      await this.hass.callWS({ type: DELETE_SWITCH, switch_id: this.switchId });
    } catch (error) {
      this.problem = whatFailed(`Couldn't delete ${this.details.name}`, error);
      this.confirmingDelete = false;
      return this.draw();
    }
    goTo(LIST_PAGE);
  }

  // One question from the guided Add, then back here.
  edit(step, extra = {}) {
    if (step === "entityIds") return this.changeEntityIds(this.details.name);
    this.editor = new GuidedAdd(this.hass, {
      editing: { details: this.details, step, extra },
      onDone: ({ newName = null } = {}) => {
        if (newName) return this.changeEntityIds(newName, { renamed: true });
        this.closeEditor();
      },
    });
    this.element.replaceChildren(this.editor.element);
  }

  changeEntityIds(name, { renamed = false } = {}) {
    this.editor = new ChangeEntityIds(this.hass, { switchId: this.switchId, name, renamed, onDone: () => this.closeEditor() });
    this.element.replaceChildren(this.editor.element);
  }

  closeEditor() {
    this.editor = null;
    this.load();
  }
}
