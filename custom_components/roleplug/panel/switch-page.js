/*
 * One virtual switch's own page: /roleplug/switch/<id>.
 *
 * WHAT THIS DOES
 *     Heading     name, entity ID, state, and the way to its device page
 *     Note        only when there are no plugs (offline plugs show in Assigned plugs)
 *     Controls    the switch itself; its brightness, if a plug behind it can dim; In service, and its dates if it has
 *                 any; Automatic schedule (if it has one),
 *                 with which automations check it, and which switch this one without checking: those can be made to
 *                 check it here (add-schedule-check.js), with Undo. The (i) button opens the full explanation,
 *                 the same words as everywhere else (texts.js).
 *     Plugs       each assigned plug now, who shares it; add or remove plugs here
 *     Every plug  only with virtual switches assigned: each real plug at any depth, once, and
 *                 what it's reached through
 *     Power       watts now, Running, energy total and this season's (whichever it tracks)
 *     Used by     Home Assistant automations and scripts that use the switch
 *     Setup       the same summary as the guided Add; Change opens that question.
 *                 Delete, after asking.
 *     Two columns: on the left what it does (Controls, Power, Used by); on the right what it's
 *     connected to (plugs, virtual switches, Every plug, Part of). Setup is as long as a column by
 *     itself, so it goes below them at full width, or one side would be far longer than the other.
 *     Putting it in service while another switch has a shared plug in service asks
 *     first, then swaps them in one step (the roleplug.put_in_service action).
 *     In service and Automatic schedule take the virtual switches in this one along: it says so
 *     below the toggle, and shows when only some of them are.
 *     More than ten plugs or switches in a card scroll inside it.
 * READS
 *     "roleplug/switch" (panel_api.py) when the page opens; live states from Home Assistant.
 * WRITES
 *     Home Assistant's own actions (turn on/off, Put in service), and
 *     "roleplug/update_switch" to remove a plug, "roleplug/delete_switch" to delete it.
 *     Other changes go through add-switch.js.
 */

import { AddScheduleCheck } from "./add-schedule-check.js";
import { ChangeEntityIds } from "./entity-ids.js";
import { GuidedAdd, answersFrom, problemInWords, whoIs } from "./add-switch.js";
import {
  NODE_RED_NOTE, aboutNames, byName, canDim, couldntLoad, goTo, iconLink, iconOnly, inServiceFirst, infoButton, isOutOfService, keepFocus, keepScroll, listNames, loadCountedTwice, loading, lookUntil, make, makeIcon, nameOfControl,
  NO_READING, named, oneAtATime, problemBox, readingOf, say, scrollingList, whatFailed,
} from "./page-parts.js";
import { IN_A_CARD, MovedAutomations } from "./move-automation.js";
import { iconOf, showDatesEveryYear, showDay, summaryRows } from "./setup-summary.js";
import { loadTexts, showText } from "./texts.js";

function areOrIs(names) {
  return names.length > ONE_NAME ? "are" : "is";
}

function namesOf(switches) {
  return switches.map((each) => each.name);
}

function ofSwitches(count) {
  return `of ${count} virtual ${count === ONE_NAME ? "switch" : "switches"}`;
}

// A tile starts with a capital: "No reading".
const asTile = (reading) => (reading === NO_READING ? "No reading" : reading);

// A labelled figure: Power now 312 W, Goes out of service Jan 7.
function tile(label, value, note) {
  return make("div", { className: "tile" }, [make("small", { text: label }), make("b", { text: value }), note ? make("small", { text: note }) : null].filter(Boolean));
}

const SWITCH_DETAILS = "roleplug/switch";
const UPDATE_SWITCH = "roleplug/update_switch";
const DELETE_SWITCH = "roleplug/delete_switch";
const LIST_PAGE = "/roleplug";
const SWITCH_PAGE = "/roleplug/switch/";

// What each virtual switch's plugs were called when its page was last open, by entity ID. Gone when Home Assistant is
// reloaded: it's only for finding a plug again that was just added here, or renamed on its device page.
const lastSeen = new Map();

const ENERGY_SETTINGS = "/config/energy";
// By what to do about it (counted_twice.py). The first is the smaller of the two.
const COUNTED_TWICE = {
  set_upstream: (first, second) => `The Energy dashboard counts ${first} twice: on its own and as part of ${second}. In the Energy settings, set ${first}'s Upstream device to ${second}.`,
  remove_one: (first, second) => `${first} and ${second} count some of the same energy in the Energy dashboard. Remove one of them there.`,
  plugs_own: (first, second) => `The Energy dashboard counts both ${first} and ${second}, the plug's own sensor for the same energy. Remove one of them there.`,
};
const DEVICE_PAGE = "/config/devices/device/";
const STATE_ON = "on";
const STATE_OFF = "off";
const FULL_BRIGHTNESS = 255; // as Home Assistant counts it
const PERCENT = 100;
const ONE_PLUG = 1;
const ONE_NAME = 1;
const KINDS_OF_USERS = ["automation", "script"];
const BACK_ICON = "mdi:arrow-left";
const OPEN_ICON = "mdi:open-in-new";
const REMOVE_ICON = "mdi:close";
const IN_SERVICE = "In service"; // the toggles' names
const AUTOMATIC_SCHEDULE = "Automatic schedule";
const IN_SERVICE_HELP = "inService";
const SCHEDULE_HELP = "schedule";
const TEXT = {
  [IN_SERVICE_HELP]: "step.shared_plugs.data_description.in_service",
  [SCHEDULE_HELP]: "step.schedule_switch.description",
};

// "This automation", "These scripts" or "These automations and scripts".
function theseUsers(users) {
  if (users.length === ONE_NAME) return `This ${users[0].kind}`;
  return `These ${listNames(KINDS_OF_USERS.filter((kind) => users.some((user) => user.kind === kind)).map((kind) => `${kind}s`))}`;
}

export class SwitchPage {
  constructor(hass, switchId) {
    this.hass = hass;
    this.switchId = switchId;
    this.details = null;
    this.texts = {};
    this.problem = "";
    this.said = false; // whether the problem has been on screen
    this.asking = null; // { on }: the open question about In service, when a shared plug takes others out
    this.opener = null; // the name of the control that opened what's open now: focus goes back there
    this.confirmingDelete = false;
    this.helpOpen = null;
    this.removed = null; // what was just removed, for Undo: { kind, id, name, index }
    this.news = new Map(); // plugs that are new or renamed, and which of the two
    this.editor = null;
    this.watched = [];
    this.holdingBrightness = false; // the slider is being dragged: redrawing would let go of it
    this.brightnessAsked = null; // in percent, until Home Assistant has carried it out
    this.addingCheck = null; // { item, preview }: the automation being made to check the schedule
    this.madeToCheck = null; // MovedAutomations, once it has an Automatic schedule
    this.countedTwice = []; // in the Energy dashboard, this switch and another
    this.element = make("div", {}, [loading()]);
    this.load();
  }

  async load() {
    loadCountedTwice(this.hass).then((found) => {
      this.countedTwice = found.filter((each) => each.switch_ids.includes(this.switchId));
      if (this.countedTwice.length && this.details && !this.editor) this.draw();
    });
    try {
      [this.details, this.texts] = await Promise.all([
        this.hass.callWS({ type: SWITCH_DETAILS, switch_id: this.switchId }),
        loadTexts(this.hass).catch(() => ({})),
      ]);
    } catch (error) {
      this.element.replaceChildren(this.backLink(), couldntLoad("this page", error, () => {
        keepFocus(this.element, () => this.element.replaceChildren(this.backLink(), loading()));
        this.load();
      }));
      return;
    }
    this.rememberInServiceInside();
    this.lookForNews();
    const { opener } = this;
    this.opener = null;
    this.draw(opener);
    // To the title just above it: going to the row itself would also scroll the list.
    this.element.querySelector(".news")?.closest(".card").firstElementChild.scrollIntoView({ block: "center" });
  }

  // Redraw only when something this page shows has changed.
  update(hass) {
    const before = this.watched.map((entityId) => this.hass.states[entityId]);
    this.hass = hass;
    if (this.editor) return this.editor.update(hass);
    if (!this.details) return;
    if (this.watched.some((entityId, index) => hass.states[entityId] !== before[index])) this.draw();
    if (this.details.switches_inside.some((inside, index) => this.state(inside.in_service_entity_id) !== this.inServiceInside[index])) this.lookInsideAgain();
  }

  // A switch somewhere inside went in or out of service, so other plugs are switched now. Or an automation was changed.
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
    this.inServiceInside = this.details.switches_inside.map((inside) => this.state(inside.in_service_entity_id));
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
  // focusOn: the control to go back to, when what it opened is closed.
  draw(focusOn = null) {
    if (this.holdingBrightness) return; // letting go draws
    const d = this.details;
    this.watched = [d.entity_id, d.in_service_entity_id, ...Object.values(d.entities), ...d.plugs.map((plug) => plug.entity_id),
      ...d.every_plug.map((plug) => plug.entity_id),
      ...d.virtual_switches.flatMap((inside) => [inside.entity_id, inside.in_service_entity_id]),
      ...d.switches_inside.flatMap((inside) => [inside.in_service_entity_id, inside.schedule_entity_id]),
      ...[...d.plugs, ...d.switches_inside].flatMap((each) => each.shared_with.flatMap((other) =>
        [other, ...other.inside].map((one) => one.in_service_entity_id)))].filter(Boolean);
    keepFocus(this.element, () => keepScroll(this.element, () => this.element.replaceChildren(...[
      this.backLink(),
      this.heading(),
      this.note(),
      this.fightingNote(),
      this.problem ? problemBox(this.problem, { said: this.said }) : null,
      make("div", { className: "page-columns" }, [
        make("div", { className: "column" }, [this.controls(), d.entities.power ? this.power() : null, this.usedBy()].filter(Boolean)),
        make("div", { className: "column" }, [this.assignedPlugs(), this.assignedSwitches(), d.virtual_switches.length ? this.everyPlug() : null, this.partOf()].filter(Boolean)),
      ]),
      this.setup(),
    ].filter(Boolean))), { to: focusOn });
    this.said = true;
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
    return make("div", { className: "note", attributes: { role: "status" } }, [
      make("span", { text: say`${named("virtual switch", namesOf(others), "The")} ${areOrIs(others)} also in service on one of the same plugs, so turning one on or off affects the other. A group may have changed. Take one of them out of service.` }),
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
  // below: at full width under the control, for what isn't about its current state.
  line(label, explanation, control, { help = null, extra = null, below = null } = {}) {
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
      below,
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

  // ── Brightness ─────────────────────────────────────────────────────────
  // It shows as a switch, which only turns on and off in Home Assistant, so a dimmer in it is of no use.
  dimmerInASwitch() {
    const { entity_id: entityId, every_plug: plugs, name } = this.details;
    if (!entityId || entityId.startsWith("light.")) return null;
    const dimmers = plugs.map((plug) => plug.entity_id).filter((plug) => canDim(this.hass.states, plug)).map((plug) => this.name(plug));
    return dimmers.length ? make("small", {}, aboutNames("plug", dimmers, (who) => say`${who} can dim, but ${name} shows as a switch and only turns on and off.`, "The")) : null;
  }

  // In percent. Null: none of the plugs that can dim is on.
  brightnessNow() {
    if (this.brightnessAsked !== null) return this.brightnessAsked;
    const brightness = this.hass.states[this.details.entity_id].attributes.brightness;
    return brightness ? Math.max(1, Math.round(brightness / FULL_BRIGHTNESS * PERCENT)) : null;
  }

  brightness(disabled) {
    const { entity_id: entityId, name } = this.details;
    if (!canDim(this.hass.states, entityId)) return null;
    const now = this.brightnessNow();
    const isOn = this.state(entityId) === STATE_ON;
    const shown = make("output", { text: now !== null ? `${now}%` : isOn ? "No dimmer is on" : "" });
    const letGo = () => {
      if (!this.holdingBrightness) return;
      this.holdingBrightness = false;
      setTimeout(() => { if (!this.editor) this.draw(); }); // after "change", which comes just after letting go
    };
    const hold = () => {
      this.holdingBrightness = true;
      for (const end of ["pointerup", "pointercancel"]) window.addEventListener(end, letGo, { once: true });
    };
    return make("div", { className: "line-block brightness" }, [
      make("label", { attributes: { for: "brightness" } }, [make("b", { text: "Brightness" }), shown]),
      make("input", {
        attributes: { type: "range", id: "brightness", min: 1, max: PERCENT, value: now ?? 1, disabled, "aria-label": `Brightness of ${name}`, style: `--filled: ${now ?? 0}%` },
        on: {
          pointerdown: hold,
          input: ({ target }) => { shown.textContent = `${target.value}%`; target.style.setProperty("--filled", shown.textContent); },
          change: (event) => this.setBrightness(Number(event.target.value)),
        },
      }),
    ]);
  }

  async setBrightness(percent) {
    this.brightnessAsked = percent;
    const { entity_id: entityId, name } = this.details;
    await this.run(`Couldn't set the brightness of ${name}`, async () => {
      try {
        await this.hass.callService("light", "turn_on", { entity_id: entityId, brightness_pct: percent });
      } finally {
        if (this.brightnessAsked === percent) this.brightnessAsked = null; // unless it's been moved again since
      }
    });
  }

  // ── Controls ───────────────────────────────────────────────────────────
  controls() {
    const d = this.details;
    const inService = this.inService();
    const now = this.state(d.entity_id);
    const why = this.whyNotSwitchable();
    const lines = [
      this.line("On / off", why || this.partlyOn(), this.slider(now === STATE_ON, `${d.name} on or off`, () => this.turn(d.entity_id, now !== STATE_ON, d.name), { disabled: Boolean(why) }), { extra: this.partlyOn() ? this.theRest() : this.dimmerInASwitch() }),
      this.brightness(Boolean(why)),
      this.line("In service", this.serviceDates(),
        this.slider(inService, IN_SERVICE, () => this.askAboutService(!inService)),
        { help: IN_SERVICE_HELP, extra: this.partlyInService(), below: this.serviceAppliesTo() }),
      this.isAsking(inService) ? this.serviceQuestion() : null,
    ].filter(Boolean);
    const schedule = d.entities.automatic_schedule;
    if (schedule) {
      const scheduleOn = this.state(schedule) === STATE_ON;
      lines.push(this.line("Automatic schedule", null,
        this.slider(scheduleOn, AUTOMATIC_SCHEDULE, () => this.turnSchedule(!scheduleOn)),
        { help: SCHEDULE_HELP, extra: this.partlyScheduled(), below: make("div", { className: "schedule-users" }, [...this.scheduleAppliesTo(), this.checkedBy(), this.changedToCheck(), this.ignoredBy(), this.details.node_red ? make("small", { text: NODE_RED_NOTE }) : null]) }));
    }
    return this.section("Controls", lines);
  }

  // ── Switches that go along ─────────────────────────────────────────────
  // A question is open until it's answered, or what it asks has happened some other way.
  isAsking(isOnNow) {
    return Boolean(this.asking) && this.asking.on !== isOnNow && this.switchesInTheWay().length > 0;
  }

  // One question, in place: Cancel, or do what the button says. Either way, back to the toggle that asked it.
  question(what, action, onYes) {
    const close = () => {
      this.asking = null;
      this.draw(IN_SERVICE);
    };
    return make("div", { className: "explain" }, [
      ...what,
      make("div", { className: "buttons tight" }, [
        make("button", { className: "plain", text: "Cancel", attributes: { type: "button" }, on: { click: close } }),
        make("span", { className: "space" }),
        make("button", { className: "main", text: action, attributes: { type: "button" }, on: { click: () => { close(); onYes(); } } }),
      ]),
    ]);
  }

  // How many of the switches in it aren't the way it is itself, and a button for just those.
  partly(text, action, onClick) {
    return make("div", {}, [
      make("small", { text }),
      action ? make("div", { className: "rest" }, [
        make("button", { className: "plain", text: action, attributes: { type: "button" }, on: { click: onClick } }),
      ]) : null,
    ].filter(Boolean));
  }

  // The switches in it that go along when it goes in service, and those that can't: another switch
  // has one of their plugs in service.
  whoGoesIn() {
    const out = this.details.switches_inside.filter((inside) => isOutOfService(inside, this.hass.states));
    const inTheWayOf = (inside) => inside.shared_with.filter((other) => this.state(other.in_service_entity_id) === STATE_ON);
    return {
      going: out.filter((inside) => !inTheWayOf(inside).length),
      staying: out.filter((inside) => inTheWayOf(inside).length).map((inside) => ({ name: inside.name, because: namesOf(inTheWayOf(inside)) })),
    };
  }

  staysOut({ name, because }) {
    return say`${named("virtual switch", [name], "The")} stays out of service, because ${named("virtual switch", because)} ${areOrIs(because)} in service on a shared plug.`;
  }

  partlyInService() {
    const { name, switches_inside: inside, in_service_entity_id: entityId } = this.details;
    const inService = inside.filter((each) => !isOutOfService(each, this.hass.states));
    if (inService.length === (this.inService() ? inside.length : 0)) return null;
    const text = `Partly in service: ${inService.length} ${ofSwitches(inside.length)}`;
    if (!this.inService()) return this.partly(text, "Take the rest out of service", () => this.takeOutOfService(`the rest of ${name}`));
    const { going, staying } = this.whoGoesIn();
    return make("div", {}, [
      this.partly(text, going.length ? "Put the rest in service" : null,
        () => this.run(`Couldn't put the rest of ${name} in service`, () => this.hass.callService("switch", "turn_on", { entity_id: entityId }))),
      ...staying.map((each) => make("small", { text: this.staysOut(each) })),
    ]);
  }

  serviceAppliesTo() {
    const { length } = this.details.switches_inside;
    return length ? make("small", { className: "applies-to", text: `Also applies to the assigned virtual ${length === ONE_NAME ? "switch" : "switches"}.` }) : null;
  }

  // Only when it takes others out of service: the ones in it go along without asking.
  askAboutService(on) {
    if (!on) return this.takeOutOfService();
    if (!this.switchesInTheWay().length) return this.putInService();
    this.asking = { on };
    this.draw();
  }

  serviceQuestion() {
    const { id, name } = this.details;
    const sharing = this.switchesInTheWay();
    const known = new Set([id, ...sharing.map((other) => other.id)]);
    const withThem = new Map(sharing.flatMap((other) => other.inside)
      .filter((each) => !known.has(each.id) && !isOutOfService(each, this.hass.states)).map((each) => [each.id, each]));
    return this.question([
      ...this.goingOut(sharing, `This virtual switch shares a plug with ${name} and goes out of service:`,
        `These virtual switches share a plug with ${name} and go out of service:`),
      ...this.goingOut([...withThem.values()], "This virtual switch goes out of service too:", "These virtual switches go out of service too:"),
    ], `Put ${name} in service`, () => this.putInService());
  }

  goingOut(switches, headingForOne, heading) {
    if (!switches.length) return [];
    const label = switches.length === ONE_NAME ? headingForOne : heading;
    return [make("p", { text: label }), this.linksTo(switches, label)];
  }

  // The switches in it with an Automatic schedule that isn't what's asked for yet.
  schedulesToTurn(on) {
    return this.details.switches_inside.filter((inside) => inside.schedule_entity_id && (this.state(inside.schedule_entity_id) === STATE_ON) !== on);
  }

  partlyScheduled() {
    const { name, entities: { automatic_schedule: schedule }, switches_inside: inside } = this.details;
    const isOn = this.state(schedule) === STATE_ON;
    if (!this.schedulesToTurn(isOn).length) return null;
    const all = inside.filter((each) => each.schedule_entity_id).length;
    return this.partly(`Partly on: ${all - this.schedulesToTurn(true).length} ${ofSwitches(all)}`,
      isOn ? "Turn the rest on" : "Turn the rest off", () => this.turn(schedule, isOn, `the rest of ${name}'s Automatic schedule switches`));
  }

  // The switches in it that go along with its Automatic schedule, and the ones without one, which can't.
  scheduleAppliesTo() {
    const { switches_inside: inside } = this.details;
    return [
      this.virtualSwitchesUnder(inside.filter((each) => each.schedule_entity_id),
        "Also applies to this virtual switch:", "Also applies to these virtual switches:"),
      this.virtualSwitchesUnder(inside.filter((each) => !each.schedule_entity_id),
        "Doesn't apply to this virtual switch, which has no Automatic schedule switch:",
        "Doesn't apply to these virtual switches, which have no Automatic schedule switch:"),
    ].filter(Boolean);
  }

  virtualSwitchesUnder(switches, headingForOne, heading) {
    if (!switches.length) return null;
    const label = switches.length === ONE_NAME ? headingForOne : heading;
    return make("small", {}, [document.createTextNode(label), this.linksTo(switches, label)]);
  }

  linksTo(switches, label) {
    const rows = switches.map(({ id, name }) => make("div", {}, [this.link({ name, edit_path: SWITCH_PAGE + id })]));
    return make("div", { className: "checked-by" }, scrollingList(label, rows));
  }

  turnSchedule(on) {
    return this.turn(this.details.entities.automatic_schedule, on, `${this.details.name}'s Automatic schedule switch`);
  }

  // "Dec 1 to Jan 6, every year", under In service. Changed under Setup.
  serviceDates() {
    const { in_service_from: starts, in_service_until: ends } = this.details.settings;
    return showDatesEveryYear(starts, ends);
  }

  // Which automations and scripts check the Automatic schedule, one per line.
  checkedBy() {
    const checks = this.details.schedule_checked_by;
    if (!checks.length) return make("small", { text: "No automations or scripts check whether the Automatic schedule switch is on." });
    return this.usersUnder(`${theseUsers(checks)} ${checks.length === ONE_NAME ? "checks" : "check"} whether the Automatic schedule switch is on:`, checks);
  }

  // Which switch it without checking. Not a warning: "everything off when we leave" is right to ignore it.
  ignoredBy() {
    const { name, schedule_ignored_by: ignoring } = this.details;
    if (!ignoring.length) return null;
    return make("div", {}, [
      make("small", { text: `${theseUsers(ignoring)} ${ignoring.length === ONE_NAME ? "switches" : "switch"} ${name} even while the Automatic schedule switch is off:` }),
      ...ignoring.flatMap((item) => [
        make("div", { className: "direct-use" }, [make("span", {}, [this.link(item)]), item.edit_path ? this.addCheckButton(item) : null]),
        this.addingCheck?.item.entity_id === item.entity_id ? this.addingCheck.preview.element : null,
      ]),
    ]);
  }

  addCheckButton(item) {
    const isOpen = this.addingCheck?.item.entity_id === item.entity_id;
    const label = `Add schedule check to ${item.name}`;
    const close = () => { this.addingCheck = null; this.draw(label); };
    return make("button", {
      className: "plain", text: "Add schedule check",
      attributes: { type: "button", "aria-expanded": String(isOpen), "aria-label": label },
      on: { click: () => {
        if (isOpen) return close();
        const owner = { id: this.switchId, name: this.details.name };
        this.addingCheck = { item, preview: new AddScheduleCheck(this.hass, { item, owner, onClose: close, onSaved: () => this.checkWasAdded(item) }) };
        this.draw();
      } },
    });
  }

  // What RolePlug made check this schedule, with Undo.
  changedToCheck() {
    this.madeToCheck ||= new MovedAutomations(this.hass, {
      className: IN_A_CARD,
      only: (each) => each.schedules.includes(this.details.name),
      onChange: (each) => this.lookAgainUntil(() => this.details.schedule_ignored_by.some((item) => item.name === each.name)),
    });
    return this.madeToCheck.element;
  }

  async checkWasAdded(item) {
    this.addingCheck = null;
    await this.madeToCheck.load();
    await this.lookAgainUntil(() => !this.details.schedule_ignored_by.some((each) => each.entity_id === item.entity_id));
  }

  lookAgainUntil(shows) {
    return lookUntil(async () => {
      await this.lookInsideAgain();
      return shows();
    });
  }

  usersUnder(heading, users) {
    return make("small", {}, [
      document.createTextNode(heading),
      make("ul", { className: "checked-by" }, users.map((item) => make("li", {}, [this.link(item)]))),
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

  async putInService() {
    await this.run(`Couldn't put ${this.details.name} in service`, () => this.hass.callService("roleplug", "put_in_service", { entity_id: this.details.in_service_entity_id }));
  }

  async takeOutOfService(name = this.details.name) {
    await this.run(`Couldn't take ${name} out of service`,
      () => this.hass.callService("switch", "turn_off", { entity_id: this.details.in_service_entity_id }));
  }

  // name: what's turned on or off, to say if that fails.
  async turn(entityId, on, name) {
    const [domain] = entityId.split(".");
    await this.run(`Couldn't turn ${on ? "on" : "off"} ${name}`, () => this.hass.callService(domain, on ? "turn_on" : "turn_off", { entity_id: entityId }));
  }

  // Shown at the next draw.
  failed(problem) {
    this.problem = problem;
    this.said = false;
  }

  // couldnt: what to say if it fails, before the reason.
  async run(couldnt, action) {
    this.problem = "";
    try {
      await action();
    } catch (error) {
      this.failed(whatFailed(couldnt, error));
    }
    this.draw();
  }

  // ── Assigned plugs ─────────────────────────────────────────────────────
  // Which plugs were added or renamed since the page last loaded. One without a name now isn't renamed: it's gone, or
  // Home Assistant is still starting.
  lookForNews() {
    const before = lastSeen.get(this.switchId);
    const now = new Map(this.details.plugs.map(({ entity_id: id }) => [id, this.hass.states[id]?.attributes.friendly_name || before?.get(id)]));
    lastSeen.set(this.switchId, now);
    this.news = new Map();
    if (!before) return;
    for (const [id, name] of now) {
      if (!before.has(id)) this.news.set(id, "Just added");
      else if (before.get(id) && before.get(id) !== name) this.news.set(id, "Renamed");
    }
  }

  assignedPlugs() {
    const d = this.details;
    const names = d.plugs.map((plug) => this.name(plug.entity_id));
    // New and renamed ones first, so they're easy to find. The next time the page opens, they're in their place.
    const plugs = [...d.plugs].sort((first, second) => this.news.has(second.entity_id) - this.news.has(first.entity_id)
      || byName(this.name(first.entity_id), this.name(second.entity_id)));
    const rows = plugs.map((plug) => {
      const news = this.news.get(plug.entity_id);
      const now = this.state(plug.entity_id);
      const [chipClass, chipText] = now === STATE_ON ? ["on", "On"] : now === STATE_OFF ? ["off", "Off"] : ["trouble", "Offline"];
      const shared = inServiceFirst(plug.shared_with, this.hass.states).map((other) =>
        `${other.name} (${isOutOfService(other, this.hass.states) ? "out of service" : "in service"})`);
      const plugName = this.name(plug.entity_id);
      const sameName = names.filter((name) => name === plugName).length > ONE_NAME;
      return make("div", { className: news ? "line item news" : "line item" }, [
        make("div", { className: "what" }, [
          make("b", {}, [document.createTextNode(plugName), plug.device_id ? iconLink(OPEN_ICON, `Open ${plugName}'s device page`, DEVICE_PAGE + plug.device_id) : null]),
          news ? make("small", { className: "news-label", text: news }) : null,
          sameName ? make("small", { text: plug.entity_id }) : null,
          shared.length ? make("small", { text: `${plug.is_group ? "Has a plug also used by" : "Also used by"} ${shared.join(", ")}` }) : null,
          plug.loops_back ? make("small", { text: `Contains ${d.name} itself. Each plug is still switched only once.` }) : null,
        ]),
        make("span", { className: `chip ${chipClass}`, text: chipText }),
        iconOnly(REMOVE_ICON, `Remove ${plugName} from ${d.name}`, () => this.removePlug(plug.entity_id), { className: "remove", attributes: { "data-control": `remove ${plug.entity_id}` } }),
      ]);
    });
    return this.section("Assigned plugs", [
      this.undoLine("plug"),
      ...(rows.length ? scrollingList("Assigned plugs", rows) : [make("p", { className: "hint", text: "None yet." })]),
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
      ? `These follow ${d.name}. Each can still be changed on its own.`
      : "None yet.";
    return this.section("Assigned virtual switches", [
      make("p", { className: "hint", text: hint }),
      this.undoLine("virtual switch"),
      ...scrollingList("Assigned virtual switches", rows),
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
      ? [make("p", { className: "hint", text: `All the plugs behind ${d.name}, each listed once.` }), ...scrollingList("Every plug", rows)]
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

  // What's assigned now, as the setting that holds it.
  assigned(kind) {
    return kind === "plug" ? this.details.plugs.map((plug) => plug.entity_id) : this.details.virtual_switches.map((inside) => inside.id);
  }

  removeSwitch(switchId) {
    return this.remove("virtual switch", switchId, this.details.virtual_switches.find((inside) => inside.id === switchId).name);
  }

  removePlug(entityId) {
    return this.remove("plug", entityId, this.name(entityId));
  }

  remove(kind, id, name) {
    const before = this.assigned(kind);
    return this.saveAssigned(kind, before.filter((each) => each !== id), {
      couldnt: say`Couldn't remove ${named(kind, [name])} from ${this.details.name}`,
      removed: { kind, id, name, index: before.indexOf(id) },
    });
  }

  // Back in the place it had. Home Assistant may refuse: another virtual switch may use the plug by now.
  undoRemove() {
    const { kind, id, name, index } = this.removed;
    const now = this.assigned(kind).filter((each) => each !== id);
    lastSeen.delete(this.switchId); // it isn't new
    return this.saveAssigned(kind, [...now.slice(0, index), id, ...now.slice(index)], { couldnt: say`Couldn't put ${named(kind, [name])} back`, removed: null });
  }

  // Where the one removed was listed, until something else is removed or the page is opened again.
  undoLine(kind) {
    if (this.removed?.kind !== kind) return null;
    return make("div", { className: "line item undo" }, [
      make("span", { text: say`${named(kind, [this.removed.name], "The")} was removed.`, attributes: { role: "status" } }),
      make("button", { className: "plain", text: "Undo", attributes: { type: "button", "aria-label": `Undo removing ${this.removed.name}` }, on: { click: () => this.undoRemove() } }),
    ]);
  }

  // removed: what to offer Undo for, once it's saved.
  saveAssigned(kind, ids, { couldnt, removed }) {
    return oneAtATime(this, () => this.saveAssignedNow({ [kind === "plug" ? "plugs" : "virtual_switches"]: ids }, couldnt, removed));
  }

  async saveAssignedNow(settings, couldnt, removed) {
    this.problem = "";
    try {
      const reply = await this.hass.callWS({ type: UPDATE_SWITCH, switch_id: this.switchId, settings });
      if (reply.problems) {
        const [first] = Object.values(reply.problems);
        this.failed(say`${couldnt}: ${problemInWords(this.texts, first, { ...reply.words, who_is: whoIs(reply.in_the_way) })}`);
      } else this.removed = removed;
    } catch (error) {
      this.failed(whatFailed(couldnt, error));
    }
    await this.load();
  }

  // ── Power ──────────────────────────────────────────────────────────────
  power() {
    const { power, running, energy, energy_this_season: season } = this.details.entities;
    const reading = (entityId) => asTile(readingOf(this.hass.states, entityId));
    const tiles = [tile("Power now", reading(power))];
    if (running) tiles.push(tile("Running", this.runningNow(running)));
    if (energy) tiles.push(tile("Energy used", reading(energy)));
    const countedFrom = season && this.hass.states[season]?.attributes.counted_from;
    if (countedFrom) {
      const [year, ...day] = countedFrom.split("-");
      tiles.push(tile("Energy this season", reading(season), `From ${showDay(day.join("-"))}, ${year}`));
    }
    return this.section("Power", [make("div", { className: "tiles" }, tiles), this.addedUpTwiceNote(), this.countedTwiceNote()].filter(Boolean));
  }

  // Among the sensors chosen for this switch. Changing them is up to the user.
  addedUpTwiceNote() {
    const sensors = this.details.power_added_up_twice;
    if (!sensors?.length) return null; // not there yet if RolePlug was updated and Home Assistant hasn't restarted
    return make("div", { className: "note counted-twice", attributes: { role: "status" } }, [
      make("p", { text: `${listNames(sensors.map((sensor) => this.name(sensor)))} have some of the same power in them, so ${this.details.name} shows too much. If a plug has a power sensor of its own, keep only that one.` }),
      make("button", { className: "plain", text: "Review power sensors", attributes: { type: "button" }, on: { click: () => this.edit("pickSensor") } }),
    ]);
  }

  countedTwiceNote() {
    if (!this.countedTwice.length) return null;
    return make("div", { className: "note counted-twice" }, [
      make("div", {}, this.countedTwice.map(({ way_out: wayOut, first, second }) => make("p", { text: COUNTED_TWICE[wayOut](first, second) }))),
      make("button", { className: "plain", text: "Open Energy settings", attributes: { type: "button" }, on: { click: () => goTo(ENERGY_SETTINGS) } }),
    ]);
  }

  // Never a plain "No" when the switch is put away, or when there is no power reading to go by.
  runningNow(running) {
    if (!this.inService()) return "Out of service";
    return { [STATE_ON]: "Yes", [STATE_OFF]: "No" }[this.state(running)] || asTile(NO_READING);
  }

  // ── Where it's used ────────────────────────────────────────────────────
  usedBy() {
    const d = this.details;
    const parts = d.used_by.length
      ? [make("div", { className: "uses-list" }, scrollingList("Used by", d.used_by.map((item) => make("div", { className: "use" }, [
          this.link(item), make("small", { text: item.kind === "script" ? "Script" : "Automation" }),
        ]))))]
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
          on: { click: () => this.askToDelete() } }),
      ]),
    ]);
  }

  // Starts on Cancel, so pressing Enter twice doesn't delete it.
  askToDelete() {
    this.confirmingDelete = true;
    this.draw();
    this.element.querySelector(".explain.danger button.plain").focus({ preventScroll: true });
  }

  // Says exactly what goes (its entities and their history), what breaks (by name), and what stays (the plugs).
  deleteQuestion() {
    const d = this.details;
    const entities = [d.entity_id, d.in_service_entity_id, ...Object.values(d.entities)].filter(Boolean);
    const users = [...new Map([...d.used_by, ...d.schedule_used_by].map((item) => [item.name, item])).values()];
    const groups = [...new Set(d.groups_above.map((chain) => chain[chain.length - 1].name))];
    return make("div", { className: "explain danger" }, [
      make("p", {}, [make("b", { text: `Delete ${d.name}?` })]),
      make("p", { text: "These entities will be deleted:" }),
      make("ul", {}, entities.map((entityId) => make("li", {}, [make("code", { text: entityId })]))),
      ...(users.length
        ? [make("p", { text: "These automations and scripts use them and will stop working:" }),
          make("ul", {}, users.map((item) => make("li", {}, [this.link(item)])))]
        : [make("p", { text: "No Home Assistant automations or scripts use them." })]),
      d.node_red ? make("p", { text: "Node-RED flows can't be checked from here: check them in Node-RED." }) : null,
      make("p", { text: `${d.entities.energy ? "The history and energy total are" : "The history is"} lost, even if you create the virtual switch again.` }),
      groups.length ? make("p", { text: say`${d.name} is also removed from ${named("virtual switch", groups)}.` }) : null,
      make("p", { text: d.virtual_switches.length ? "The assigned plugs and virtual switches stay as they are." : "The plugs stay as they are." }),
      make("div", { className: "buttons tight" }, [
        make("button", { className: "plain", text: "Cancel", attributes: { type: "button" }, on: { click: () => { this.confirmingDelete = false; this.draw(`Delete ${d.name}`); } } }),
        make("span", { className: "space" }),
        make("button", { className: "main danger", text: `Delete ${d.name}`, attributes: { type: "button" }, on: { click: () => this.deleteSwitch() } }),
      ]),
    ]);
  }

  deleteSwitch() {
    return oneAtATime(this, () => this.deleteNow());
  }

  async deleteNow() {
    try {
      await this.hass.callWS({ type: DELETE_SWITCH, switch_id: this.switchId });
    } catch (error) {
      this.failed(whatFailed(`Couldn't delete ${this.details.name}`, error));
      this.confirmingDelete = false;
      return this.draw();
    }
    goTo(LIST_PAGE);
  }

  // One question from the guided Add, then back here.
  edit(step, extra = {}) {
    this.removed = null;
    const focused = this.element.getRootNode().activeElement;
    this.opener = focused && nameOfControl(focused);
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
