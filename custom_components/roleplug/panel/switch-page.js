/*
 * One virtual switch's own page: /roleplug/switch/<id>.
 *
 * WHAT THIS DOES
 *     Controls      turn it on or off; In service; Automatic schedule (if it has one)
 *     Plugs         each plug right now, and which other switches share it
 *     Power         watts now, Running, energy total (whichever it tracks)
 *     Used by       Home Assistant automations and scripts that use the switch
 *     Schedule      which ones check the Automatic schedule, with a warning and the
 *                   how-to when none do (in Node-RED terms too, when Node-RED is set up)
 *     Setup         a summary, and the way to change it
 *     Putting it in service while another switch has a shared plug asks first, then
 *     swaps them in one step (the roleplug.put_in_service action).
 * READS
 *     "roleplug/switch" (panel_api.py) when the page opens; live states from Home Assistant.
 * WRITES
 *     Only through Home Assistant's own actions: turn on/off, and Put in service.
 */

import { goTo, make } from "./page-parts.js";

const SWITCH_DETAILS = "roleplug/switch";
const LIST_PAGE = "/roleplug";
const DEVICE_PAGE = "/config/devices/device/";
const SETUP_PAGE = "/config/integrations/integration/roleplug";
const STATE_ON = "on";
const STATE_OFF = "off";
const STATE_UNAVAILABLE = "unavailable";
const SHOWS_ON_WHEN_ALL = "all";
const ONE_PLUG = 1;
const SHOW_AS_LIGHT = "light";
const LIGHT_ICON = "mdi:lightbulb";
const SWITCH_ICON = "mdi:toggle-switch-variant";

export class SwitchPage {
  constructor(hass, switchId) {
    this.hass = hass;
    this.switchId = switchId;
    this.details = null;
    this.problem = "";
    this.confirmingSwap = false;
    this.watched = [];
    this.element = make("div", {}, [make("p", { className: "hint", text: "Loading…" })]);
    this.load();
  }

  async load() {
    try {
      this.details = await this.hass.callWS({ type: SWITCH_DETAILS, switch_id: this.switchId });
    } catch (error) {
      this.element.replaceChildren(
        this.backLink(),
        make("p", { className: "problem", text: error.message || String(error) })
      );
      return;
    }
    this.draw();
  }

  // Redraw only when something this page shows has changed.
  update(hass) {
    const before = this.watched.map((entityId) => this.hass.states[entityId]);
    this.hass = hass;
    if (this.details && this.watched.some((entityId, index) => hass.states[entityId] !== before[index])) this.draw();
  }

  state(entityId) {
    const found = entityId && this.hass.states[entityId];
    return found ? found.state : null;
  }

  name(entityId) {
    const found = this.hass.states[entityId];
    return (found && found.attributes.friendly_name) || entityId;
  }

  // ── Drawing ────────────────────────────────────────────────────────────
  draw() {
    const d = this.details;
    this.watched = [d.entity_id, d.in_service_entity_id, ...Object.values(d.entities), ...d.plugs.map((plug) => plug.entity_id),
      ...d.plugs.flatMap((plug) => plug.shared_with.map((other) => other.in_service_entity_id))].filter(Boolean);
    this.element.replaceChildren(...[
      this.backLink(),
      this.heading(),
      this.problem ? make("p", { className: "problem", text: this.problem, attributes: { role: "alert" } }) : null,
      this.controls(),
      this.plugsNow(),
      d.entities.power ? this.power() : null,
      this.usedBy(),
      d.entities.automatic_schedule ? this.scheduleChecks() : null,
      this.setup(),
    ].filter(Boolean));
  }

  backLink() {
    return make("button", { className: "plain back", text: "← All virtual switches", attributes: { type: "button" }, on: { click: () => goTo(LIST_PAGE) } });
  }

  heading() {
    const d = this.details;
    const icon = make("ha-icon");
    icon.icon = d.icon || (d.show_as === SHOW_AS_LIGHT ? LIGHT_ICON : SWITCH_ICON);
    return make("div", { className: "switch-heading" }, [
      icon,
      make("div", {}, [make("h2", { text: d.name }), make("span", { className: "entity", text: d.entity_id || "" })]),
    ]);
  }

  section(title, children, hint) {
    return make("section", { className: "card section" }, [
      make("h3", { text: title }),
      hint ? make("p", { className: "hint", text: hint }) : null,
      ...children,
    ]);
  }

  // A line with a label, an explanation and a control on the right.
  line(label, explanation, control) {
    return make("div", { className: "line" }, [
      make("div", { className: "what" }, [make("b", { text: label }), explanation ? make("small", { text: explanation }) : null]),
      control,
    ]);
  }

  toggleButton(isOn, label, onClick) {
    return make("button", {
      className: `toggle ${isOn ? "is-on" : ""}`,
      text: isOn ? "On" : "Off",
      attributes: { type: "button", role: "switch", "aria-checked": String(isOn), "aria-label": label },
      on: { click: onClick },
    });
  }

  // ── Controls ───────────────────────────────────────────────────────────
  controls() {
    const d = this.details;
    const inService = this.state(d.in_service_entity_id) !== STATE_OFF;
    const now = this.state(d.entity_id);
    const lines = [];

    if (!inService) {
      lines.push(this.line(d.name, "Out of service: it shows Unavailable and ignores commands. The plugs' own buttons still work.",
        make("span", { className: "chip packed", text: "Out of service" })));
    } else if (now === STATE_UNAVAILABLE) {
      lines.push(this.line(d.name, "Every plug is offline, so there's nothing to switch.", make("span", { className: "chip problem", text: "Unavailable" })));
    } else {
      lines.push(this.line(d.name, "Switches every plug together.",
        this.toggleButton(now === STATE_ON, `Turn ${d.name} ${now === STATE_ON ? "off" : "on"}`, () => this.turn(d.entity_id, now !== STATE_ON))));
    }

    lines.push(this.line("In service", "Off puts it away, such as Christmas lights in February. Nothing is deleted.",
      this.toggleButton(inService, "In service", () => (inService ? this.turn(d.in_service_entity_id, false) : this.askToPutInService()))));
    if (this.confirmingSwap) lines.push(this.swapQuestion());

    const schedule = d.entities.automatic_schedule;
    if (schedule) {
      const scheduleOn = this.state(schedule) === STATE_ON;
      lines.push(this.line("Automatic schedule",
        scheduleOn ? "On: automations that check it go ahead." : "Paused: automations that check it stop at that check.",
        this.toggleButton(scheduleOn, "Automatic schedule", () => this.turn(schedule, !scheduleOn))));
    }
    return this.section("Controls", lines);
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
    await this.run(() => this.hass.callService("roleplug", "put_in_service", { entity_id: this.details.in_service_entity_id }));
  }

  async turn(entityId, on) {
    const [domain] = entityId.split(".");
    await this.run(() => this.hass.callService(domain, on ? "turn_on" : "turn_off", { entity_id: entityId }));
  }

  async run(action) {
    this.problem = "";
    try {
      await action();
    } catch (error) {
      this.problem = error.message || String(error);
    }
    this.draw();
  }

  // ── Plugs right now ────────────────────────────────────────────────────
  plugsNow() {
    const lines = this.details.plugs.map((plug) => {
      const now = this.state(plug.entity_id);
      const chip = now === STATE_ON ? ["on", "On"] : now === STATE_OFF ? ["off", "Off"] : ["problem", "Offline"];
      const shared = plug.shared_with.map((other) =>
        `${other.name} (${this.state(other.in_service_entity_id) === STATE_ON ? "in service" : "out of service"})`);
      return this.line(this.name(plug.entity_id),
        [plug.entity_id, shared.length ? `Also used by ${shared.join(", ")}` : ""].filter(Boolean).join(" · "),
        make("span", { className: `chip ${chip[0]}`, text: chip[1] }));
    });
    return this.section("Plugs right now", lines);
  }

  // ── Power ──────────────────────────────────────────────────────────────
  power() {
    const { power, running, energy } = this.details.entities;
    const reading = (entityId) => {
      const found = this.hass.states[entityId];
      return found ? `${found.state} ${found.attributes.unit_of_measurement || ""}`.trim() : "no reading yet";
    };
    const tiles = [make("div", { className: "tile" }, [make("small", { text: "Power now" }), make("b", { text: reading(power) })])];
    if (running) tiles.push(make("div", { className: "tile" }, [make("small", { text: "Running" }), make("b", { text: this.state(running) === STATE_ON ? "Yes" : "No" })]));
    if (energy) tiles.push(make("div", { className: "tile" }, [make("small", { text: "Energy used" }), make("b", { text: reading(energy) })]));
    return this.section("Power", [make("div", { className: "tiles" }, tiles)]);
  }

  // ── Where it's used ────────────────────────────────────────────────────
  listOf(items) {
    return make("div", { className: "uses-list" }, items.map((item) => make("button", {
      className: "row-link",
      attributes: { type: "button", disabled: !item.edit_path },
      on: { click: () => item.edit_path && goTo(item.edit_path) },
    }, [
      make("span", { text: item.name }),
      make("small", { text: item.kind === "script" ? "Script" : "Automation" }),
    ])));
  }

  usedBy() {
    const d = this.details;
    const parts = d.used_by.length
      ? [this.listOf(d.used_by)]
      : [make("p", { className: "hint", text: `No Home Assistant automations or scripts use ${d.name} yet.` })];
    if (d.node_red) parts.push(make("p", { className: "hint small", text: "Node-RED is set up, but its flows aren't listed here: Home Assistant can't see inside them." }));
    return this.section("Used by", parts);
  }

  scheduleChecks() {
    const d = this.details;
    const toggle = d.entities.automatic_schedule;
    if (d.schedule_checked_by.length) {
      return this.section("Checks the Automatic schedule", [this.listOf(d.schedule_checked_by),
        make("p", { className: "hint small", text: "Pausing the schedule stops these. Anything else that uses the switch carries on." })]);
    }
    const nodeRed = make("li", {}, [document.createTextNode("Node-RED: before the action, add a current state node for "),
      make("code", { text: toggle }), document.createTextNode(" that only lets the message through when it's on.")]);
    return this.section("Checks the Automatic schedule", [
      make("div", { className: "explain warning" }, [
        make("p", {}, [make("b", { text: d.node_red
            ? "No Home Assistant automation checks it yet. Unless a Node-RED flow does, pausing does nothing."
            : "Nothing checks it yet, so pausing does nothing." }),
          document.createTextNode(" Each scheduled automation needs to check it first:")]),
        make("ul", {}, [
          make("li", {}, [document.createTextNode("Home Assistant automation: under And if, add a State condition: "),
            make("b", { text: this.name(toggle) }), document.createTextNode(" is On.")]),
          nodeRed,
        ]),
        d.node_red ? make("p", { text: "Node-RED flows that check it can't be listed here, so this note stays even when one does." }) : null,
      ]),
    ]);
  }

  // ── Setup ──────────────────────────────────────────────────────────────
  setup() {
    const d = this.details;
    const s = d.settings;
    const row = (label, value) => make("div", {}, [make("span", { className: "label", text: label }), make("span", { className: "value", text: value })]);
    const rows = [
      row("Shows as", d.show_as === SHOW_AS_LIGHT ? "A light" : "A switch"),
      row("Area", d.area || "No area"),
      row("Plugs", `${d.plugs.length}${d.plugs.length > ONE_PLUG ? (s.shows_on_when === SHOWS_ON_WHEN_ALL ? ", on when every plug is on" : ", on when any plug is on") : ""}`),
      row("Running", d.track_running ? `Shown: above ${s.running_above_watts} W for ${s.running_for_seconds} s` : "Not shown"),
      row("Energy use", d.track_energy ? "Tracked" : "Not tracked"),
    ];
    if (s.power_sensor) rows.push(row("Power readings", this.name(s.power_sensor)));
    rows.push(row("Automatic schedule", s.schedule_switch ? "Added" : "Not added"));
    return this.section("Setup", [
      make("div", { className: "summary" }, rows),
      make("div", { className: "buttons tight" }, [
        d.device_id ? make("button", { className: "plain", text: "Open device page", attributes: { type: "button" }, on: { click: () => goTo(DEVICE_PAGE + d.device_id) } }) : null,
        make("span", { className: "space" }),
        make("button", { className: "main", text: "Change setup", attributes: { type: "button" }, on: { click: () => goTo(SETUP_PAGE) } }),
      ]),
      make("p", { className: "hint small", text: `Opens RolePlug in Devices & services: use Reconfigure on ${d.name}.` }),
    ]);
  }
}
