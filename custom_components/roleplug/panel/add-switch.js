/*
 * The guided "Add virtual switch": one question at a time, in plain words.
 *
 * WHAT THIS DOES
 *     Asks what it controls, what to call it, which plugs power it, and then only
 *     the questions that apply:
 *         two or more plugs   -> when should it count as on?
 *         a plug that reports power -> show when it's running? track energy use?
 *     Ends on a summary where any answer can be changed, then creates the switch.
 *     Back and Cancel work on every question. Nothing is saved until Create.
 * READS
 *     "roleplug/add_choices"        the plugs, areas and names already taken
 *     "roleplug/plug_power_sensors" the chosen plugs' own power sensors
 *     Live power readings straight from Home Assistant.
 * WRITES
 *     "roleplug/add_switch": the new switch, checked again by Home Assistant
 *     with the same rules as the Add form (setup_checks.py).
 */

import { make } from "./page-parts.js";
import { makeRunningDemo } from "./running-demo.js";

const ADD_CHOICES = "roleplug/add_choices";
const PLUG_POWER_SENSORS = "roleplug/plug_power_sensors";
const ADD_SWITCH = "roleplug/add_switch";

// The same defaults as settings_keys.py.
const DEFAULT_RUNNING_ABOVE_WATTS = 20;
const DEFAULT_RUNNING_FOR_SECONDS = 5;
const SHOWS_ON_WHEN_ANY = "any";
const SHOWS_ON_WHEN_ALL = "all";
const ONE_PLUG = 1;
const LIGHTS = "lights";
const APPLIANCE = "appliance";
const POWER_DEVICE_CLASS = "power";
const TYPING_QUESTIONS = ["name", "plugs", "pickSensor"];

const KINDS = {
  [LIGHTS]: { title: "Lights or decorations", detail: "Shows as a light: lamps, string lights, a Christmas tree", showAs: "light", example: "Christmas Tree Lights" },
  [APPLIANCE]: { title: "An appliance", detail: "A dehumidifier, pump, heater, fan or washing machine", showAs: "switch", example: "Dehumidifier" },
  other: { title: "Something else", detail: "Shows as a plain on/off switch", showAs: "switch", example: "Garden Fountain" },
};

// What Home Assistant's checks call each problem (setup_checks.py), and where to fix it.
const PROBLEMS = {
  name_is_empty: { message: "Give it a name.", step: "name" },
  name_is_taken: { message: "Another virtual switch already has this name. Try another.", step: "name" },
  no_plugs_chosen: { message: "Choose at least one plug.", step: "plugs" },
  no_power_sensor_chosen: { message: "Choose the power sensor, or answer No to running and energy use.", step: "pickSensor" },
};

export class GuidedAdd {
  constructor(hass, { onDone }) {
    this.hass = hass;
    this.onDone = onDone;
    this.choices = null;
    this.foundSensors = [];
    this.answers = {
      kind: null, name: "", area: "", plugs: [], showsOnWhen: SHOWS_ON_WHEN_ANY,
      powerSensor: null, sensorChosenByHand: false, wantsAnotherSensor: false,
      trackRunning: null, trackEnergy: null,
      aboveWatts: DEFAULT_RUNNING_ABOVE_WATTS, forSeconds: DEFAULT_RUNNING_FOR_SECONDS,
      schedule: null,
    };
    this.at = "kind";
    this.seen = new Set();
    this.backToSummary = false;
    this.problem = "";
    this.created = null;
    this.element = make("div", { className: "card question" }, [make("p", { className: "hint", text: "Loading…" })]);
    this.load();
  }

  async load() {
    try {
      this.choices = await this.hass.callWS({ type: ADD_CHOICES });
    } catch (error) {
      this.element.replaceChildren(make("p", { className: "problem", text: `Couldn't load your plugs: ${error.message || error}` }));
      return;
    }
    this.draw();
  }

  // Home Assistant's state changed: only the live power reading moves; inputs are left alone.
  update(hass) {
    this.hass = hass;
    if (this.liveWatts) this.liveWatts.textContent = this.wattsNow();
  }

  // ── Which questions, in which order ────────────────────────────────────
  steps() {
    const a = this.answers;
    const steps = ["kind", "name", "plugs"];
    if (a.plugs.length > ONE_PLUG) steps.push("onWhen");
    if (a.wantsAnotherSensor) steps.push("pickSensor");
    if (a.powerSensor) {
      if (a.kind !== LIGHTS) steps.push("running");
      steps.push("energy");
    }
    steps.push("schedule", "summary");
    return steps;
  }

  problemWith(step) {
    const a = this.answers;
    if (step === "kind" && !a.kind) return "Pick one to carry on.";
    if (step === "name") {
      const name = a.name.trim();
      if (!name) return PROBLEMS.name_is_empty.message;
      if (this.choices.names_taken.some((taken) => taken.trim().toLowerCase() === name.toLowerCase())) return PROBLEMS.name_is_taken.message;
    }
    if (step === "plugs" && a.plugs.length === 0) return PROBLEMS.no_plugs_chosen.message;
    if (step === "pickSensor" && !a.powerSensor) return "Choose a sensor, or go back.";
    if (step === "running" && a.trackRunning === null) return "Pick Yes or No.";
    if (step === "energy" && a.trackEnergy === null) return "Pick Yes or No.";
    if (step === "schedule" && a.schedule === null) return "Pick Yes or No.";
    return "";
  }

  async next() {
    this.problem = this.problemWith(this.at);
    if (this.problem) return this.draw();
    if (this.at === "plugs") await this.findPowerSensors();
    this.seen.add(this.at);
    const steps = this.steps();
    const later = steps.slice(steps.indexOf(this.at) + 1);
    // After "Change" on the summary, skip what's already answered and come straight back.
    this.at = this.backToSummary ? later.find((step) => !this.seen.has(step)) || "summary" : later[0];
    if (this.at === "summary") this.backToSummary = false;
    this.draw();
  }

  back() {
    const steps = this.steps();
    this.at = steps[Math.max(steps.indexOf(this.at) - 1, 0)];
    this.backToSummary = false;
    this.problem = "";
    this.draw();
  }

  change(step) {
    this.at = step;
    this.backToSummary = true;
    this.problem = "";
    this.draw();
  }

  async findPowerSensors() {
    const a = this.answers;
    try {
      const reply = await this.hass.callWS({ type: PLUG_POWER_SENSORS, plugs: a.plugs });
      this.foundSensors = reply.sensors;
    } catch (error) {
      this.foundSensors = [];
    }
    if (!a.sensorChosenByHand) a.powerSensor = this.foundSensors[0] || null;
  }

  // ── Drawing ────────────────────────────────────────────────────────────
  draw() {
    this.liveWatts = null;
    if (this.created) return this.drawFinished();
    const steps = this.steps();
    const number = steps.indexOf(this.at);
    const question = this[`ask_${this.at}`]();
    const isSummary = this.at === "summary";
    const parts = [
      make("div", { className: "progress", attributes: { "aria-hidden": "true" } },
        steps.map((_, index) => make("i", { className: index <= number ? "done" : "" }))),
      make("p", { className: "step", text: isSummary ? "Add a virtual switch · check and create" : `Add a virtual switch · question ${number + 1}` }),
      make("h2", { text: question.title }),
      question.hint ? make("p", { className: "hint", text: question.hint }) : null,
      ...question.parts,
      this.problem ? make("p", { className: "problem", text: this.problem, attributes: { role: "alert" } }) : null,
      make("div", { className: "buttons" }, [
        make("button", { className: "plain", text: "Cancel", attributes: { type: "button" }, on: { click: () => this.onDone() } }),
        make("span", { className: "space" }),
        number > 0 ? make("button", { className: "plain", text: "Back", attributes: { type: "button" }, on: { click: () => this.back() } }) : null,
        make("button", {
          className: "main",
          text: isSummary ? `Create ${this.answers.name.trim()}` : "Next",
          attributes: { type: "button" },
          on: { click: () => (isSummary ? this.create() : this.next()) },
        }),
      ]),
    ];
    this.element.replaceChildren(...parts.filter(Boolean));
    if (TYPING_QUESTIONS.includes(this.at)) this.element.querySelector("input.text, select").focus();
  }

  // A list of big answer buttons. Picking one marks it; Next moves on.
  choiceButtons(options, chosen, pick) {
    return make("div", { className: "choices", attributes: { role: "radiogroup" } },
      options.map((option) => make("button", {
        className: `choice ${option.value === chosen ? "chosen" : ""}`,
        attributes: { type: "button", role: "radio", "aria-checked": String(option.value === chosen) },
        on: { click: () => { pick(option.value); this.problem = ""; this.draw(); } },
      }, [
        make("span", {}, [
          document.createTextNode(option.title),
          option.tag ? make("span", { className: "tag", text: ` · ${option.tag}` }) : null,
          option.detail ? make("small", { text: option.detail }) : null,
        ]),
      ])));
  }

  yesOrNo(chosen, pick, yes, no) {
    return this.choiceButtons([{ value: true, ...yes }, { value: false, ...no }], chosen, pick);
  }

  get name() {
    return this.answers.name.trim() || "it";
  }

  // ── The questions ──────────────────────────────────────────────────────
  ask_kind() {
    return {
      title: "What will it control?",
      hint: "Your answer decides the questions that follow.",
      parts: [this.choiceButtons(
        Object.entries(KINDS).map(([value, kind]) => ({ value, title: kind.title, detail: kind.detail })),
        this.answers.kind, (kind) => { this.answers.kind = kind; })],
    };
  }

  ask_name() {
    const a = this.answers;
    const preview = make("code", { text: this.entityId() });
    const nameField = make("input", {
      className: "text",
      attributes: { id: "name", value: a.name, placeholder: KINDS[a.kind].example, autocomplete: "off" },
      on: { input: (event) => { a.name = event.target.value; preview.textContent = this.entityId(); this.clearProblem(); },
            keydown: (event) => { if (event.key === "Enter") this.next(); } },
    });
    const areaField = make("select", { attributes: { id: "area" }, on: { change: (event) => { a.area = event.target.value; } } }, [
      make("option", { text: "No area", attributes: { value: "" } }),
      ...this.choices.areas.map((area) => make("option", { text: area.name, attributes: { value: area.area_id, selected: area.area_id === a.area } })),
    ]);
    return {
      title: "What should we call it?",
      hint: "Name the job, not the plug: what you'd say to a voice assistant.",
      parts: [
        make("label", { className: "field", text: "Name", attributes: { for: "name" } }),
        nameField,
        make("p", { className: "preview" }, [document.createTextNode("Entity ID: "), preview,
          document.createTextNode(". It's set now and stays the same if you rename the switch later.")]),
        make("label", { className: "field", text: "Area (optional)", attributes: { for: "area" } }),
        areaField,
      ],
    };
  }

  ask_plugs() {
    const a = this.answers;
    const list = make("div", { className: "plug-list" });
    const drawPlugs = (filter) => {
      const words = filter.trim().toLowerCase();
      const matching = this.choices.plugs.filter((plug) =>
        a.plugs.includes(plug.entity_id) || !words || `${plug.name} ${plug.entity_id}`.toLowerCase().includes(words));
      matching.sort((first, second) => Number(a.plugs.includes(second.entity_id)) - Number(a.plugs.includes(first.entity_id)));
      list.replaceChildren(...(matching.length ? matching.map((plug) => make("label", {}, [
        make("input", {
          attributes: { type: "checkbox", checked: a.plugs.includes(plug.entity_id) },
          on: { change: (event) => {
            a.plugs = event.target.checked ? [...a.plugs, plug.entity_id] : a.plugs.filter((chosen) => chosen !== plug.entity_id);
            this.clearProblem();
          } },
        }),
        document.createTextNode(plug.name),
        make("small", { text: plug.entity_id }),
      ])) : [make("p", { className: "message", text: "Nothing matches." })]));
    };
    drawPlugs("");
    return {
      title: `Which plugs power ${this.name}?`,
      hint: `Turning ${this.name} on or off will switch every plug you tick. You can swap them later without breaking anything.`,
      parts: [
        make("label", { className: "field", text: "Find a plug", attributes: { for: "find" } }),
        make("input", { className: "text", attributes: { id: "find", type: "search", placeholder: "Plug 04", autocomplete: "off" },
          on: { input: (event) => drawPlugs(event.target.value) } }),
        list,
      ],
    };
  }

  ask_onWhen() {
    const count = this.answers.plugs.length;
    return {
      title: `When should ${this.name} count as on?`,
      hint: `${this.name} has ${count} plugs. If someone presses the button on just one of them, should ${this.name} show as on?`,
      parts: [this.choiceButtons([
        { value: SHOWS_ON_WHEN_ANY, title: "When any plug is on", detail: "Best for decorations: one lit string means the lights are on" },
        { value: SHOWS_ON_WHEN_ALL, title: "Only when every plug is on", detail: "Best when the job only works with all of them" },
      ], this.answers.showsOnWhen, (value) => { this.answers.showsOnWhen = value; })],
    };
  }

  ask_pickSensor() {
    const a = this.answers;
    const sensors = Object.keys(this.hass.states)
      .filter((entityId) => this.hass.states[entityId].attributes.device_class === POWER_DEVICE_CLASS)
      .sort((first, second) => this.friendlyName(first).localeCompare(this.friendlyName(second)));
    return {
      title: `Which sensor measures the power for ${this.name}?`,
      hint: "RolePlug didn't find one on the plugs themselves. If the power is measured somewhere else, pick that sensor.",
      parts: [
        make("label", { className: "field", text: "Power sensor", attributes: { for: "sensor" } }),
        make("select", { attributes: { id: "sensor" }, on: { change: (event) => {
          a.powerSensor = event.target.value || null;
          a.sensorChosenByHand = Boolean(a.powerSensor);
          this.clearProblem();
        } } }, [
          make("option", { text: "Choose a sensor", attributes: { value: "" } }),
          ...sensors.map((entityId) => make("option", {
            text: `${this.friendlyName(entityId)} (${this.readingOf(entityId)})`,
            attributes: { value: entityId, selected: entityId === a.powerSensor },
          })),
        ]),
      ],
    };
  }

  ask_running() {
    const a = this.answers;
    const parts = [
      makeRunningDemo(this.name),
      make("p", { className: "hint", text: "Handy for:" }),
      make("ul", { className: "uses hint" }, [
        make("li", { text: "Telling you when the washing machine has finished" }),
        make("li", { text: "Showing how long the dehumidifier ran today" }),
        make("li", { text: "Warning you if the sump pump hasn't run for two days" }),
      ]),
      this.powerSource(),
      this.yesOrNo(a.trackRunning, (value) => { a.trackRunning = value; },
        { title: "Yes, show when it's running", detail: "Adds a Running sensor that's on only while it's working", tag: a.kind === APPLIANCE ? "suggested for appliances" : "" },
        { title: "No, switched on is enough", detail: "Right for things that simply work whenever they have power" }),
    ];
    if (a.trackRunning) {
      parts.push(
        make("div", { className: "threshold" }, [
          make("label", { text: "Counts as running above", attributes: { for: "watts" } }),
          this.numberField("watts", a.aboveWatts, (value) => { a.aboveWatts = value; }),
          make("span", { text: "W for at least" }),
          this.numberField("seconds", a.forSeconds, (value) => { a.forSeconds = value; }),
          make("label", { text: "seconds", attributes: { for: "seconds" } }),
        ]),
        make("p", { className: "hint", text: "Pick a number between what it draws when idle and when working. The wait stops a brief start-up spike counting." })
      );
    }
    return {
      title: `Do you want to know when ${this.name} is actually working?`,
      hint: "Switched on only means the plug is giving it power. Many appliances then decide for themselves when to work: " +
        "a dehumidifier runs until the air is dry, then sits idle, still switched on. RolePlug can tell the difference from the power it draws.",
      parts,
    };
  }

  ask_energy() {
    const a = this.answers;
    return {
      title: `Keep a running total of the energy ${this.name} uses?`,
      hint: "Adds Energy: the kilowatt-hours used so far. Add it to Home Assistant's Energy dashboard to see what it costs to run.",
      parts: [
        make("p", { className: "hint", text: `Your plug may count energy too, but that count belongs to the plug: swap the plug and it starts again from zero. RolePlug's total belongs to ${this.name} and carries on.` }),
        this.powerSource(),
        this.yesOrNo(a.trackEnergy, (value) => { a.trackEnergy = value; },
          { title: "Yes, track energy use", detail: "Adds Energy, in kWh" },
          { title: "No, not needed", detail: "You can turn it on later in Setup" }),
      ],
    };
  }

  ask_schedule() {
    const a = this.answers;
    const toggle = this.scheduleEntityId();
    const code = (text) => make("code", { text });
    return {
      title: `Will automations turn ${this.name} on and off on a schedule?`,
      hint: "If so, RolePlug can add an Automatic schedule switch: a way to pause that schedule, while you're away for example, " +
        "without editing or turning off any automations.",
      parts: [
        make("div", { className: "explain" }, [
          make("p", { text: "It does nothing on its own. Each scheduled automation checks it first, and only goes ahead while it's on:" }),
          make("ul", {}, [
            make("li", {}, [document.createTextNode("Home Assistant automation: under And if, add a State condition: "),
              make("b", { text: `${this.name} Automatic schedule` }), document.createTextNode(" is On.")]),
            make("li", {}, [document.createTextNode("Node-RED: before the action, add a current state node for "),
              code(toggle), document.createTextNode(" that only lets the message through when it's on.")]),
          ]),
          make("p", { text: `While it's paused, ${this.name} still works by hand, from dashboards and by voice.` }),
        ]),
        this.yesOrNo(a.schedule, (value) => { a.schedule = value; },
          { title: "Yes, add an Automatic schedule switch", detail: `Adds ${toggle}` },
          { title: "No, not needed", detail: "You can add it later in Setup" }),
      ],
    };
  }

  ask_summary() {
    const a = this.answers;
    const row = (label, value, step) => make("div", {}, [
      make("span", { className: "label", text: label }),
      make("span", { className: "value", text: value }),
      step ? make("button", { className: "plain", text: "Change", attributes: { type: "button", "aria-label": `Change ${label}` }, on: { click: () => this.change(step) } }) : null,
    ]);
    const plugNames = a.plugs.map((plug) => this.friendlyName(plug)).join(", ");
    const rows = [
      row("Name", a.name.trim(), "name"),
      row("Shows as", `${KINDS[a.kind].showAs === "light" ? "A light" : "A switch"}: ${this.entityId()}`, "kind"),
      row("Area", this.areaName() || "No area", "name"),
      row("Plugs", plugNames, "plugs"),
    ];
    if (a.plugs.length > ONE_PLUG) rows.push(row("Counts as on", a.showsOnWhen === SHOWS_ON_WHEN_ALL ? "When every plug is on" : "When any plug is on", "onWhen"));
    if (a.powerSensor) {
      if (a.kind !== LIGHTS) rows.push(row("Running", a.trackRunning ? `Shown: above ${a.aboveWatts} W for ${a.forSeconds} s` : "Not shown", "running"));
      rows.push(row("Energy use", a.trackEnergy ? "Tracked" : "Not tracked", "energy"));
      rows.push(row("Power readings", this.friendlyName(a.powerSensor), null));
    } else {
      rows.push(make("div", {}, [
        make("span", { className: "label", text: "Running and energy" }),
        make("span", { className: "value", text: "Not available: these plugs don't report power" }),
        make("button", { className: "plain", text: "Use another sensor", attributes: { type: "button" },
          on: { click: () => { a.wantsAnotherSensor = true; this.change("pickSensor"); } } }),
      ]));
    }
    rows.push(row("Automatic schedule", a.schedule ? "Added" : "Not added", "schedule"));
    return {
      title: "Ready to create it?",
      hint: "Check your answers. Change any of them and you'll come straight back here.",
      parts: [
        make("div", { className: "summary" }, rows),
        make("div", { className: "explain" }, [
          make("p", {}, [make("b", { text: "It also gets an In service switch." }),
            document.createTextNode(` Turn it off to put ${this.name} away when it's not needed, such as Christmas lights in February. ` +
              `${this.name} then shows Unavailable and ignores commands, so automations and voice commands that use it do nothing. ` +
              "Nothing is deleted, and the plugs' own buttons still work. Turn it back on and everything is as it was.")]),
        ]),
      ],
    };
  }

  // ── Creating ───────────────────────────────────────────────────────────
  async create() {
    const a = this.answers;
    const usesPower = Boolean(a.powerSensor && (a.trackRunning || a.trackEnergy));
    const settings = {
      name: a.name.trim(),
      show_as: KINDS[a.kind].showAs,
      plugs: a.plugs,
      shows_on_when: a.showsOnWhen,
      track_running: Boolean(usesPower && a.trackRunning && a.kind !== LIGHTS),
      track_energy: Boolean(usesPower && a.trackEnergy),
      running_above_watts: a.aboveWatts,
      running_for_seconds: a.forSeconds,
      schedule_switch: Boolean(a.schedule),
    };
    if (a.area) settings.area = a.area;
    if (usesPower) settings.power_sensor = a.powerSensor;
    try {
      const reply = await this.hass.callWS({ type: ADD_SWITCH, settings });
      if (reply.problems) {
        const [first] = Object.values(reply.problems);
        const known = PROBLEMS[first];
        this.problem = known ? known.message : first;
        return this.draw();
      }
      this.created = { name: settings.name, entityId: this.entityId() };
      this.draw();
    } catch (error) {
      this.problem = `Couldn't create it: ${error.message || error}`;
      this.draw();
    }
  }

  drawFinished() {
    this.element.replaceChildren(make("div", { className: "finished" }, [
      make("h2", { text: `${this.created.name} is ready` }),
      make("p", { className: "hint", text: `Use ${this.created.entityId} in your automations and dashboards. It's in the RolePlug list now.` }),
      make("div", { className: "buttons" }, [
        make("span", { className: "space" }),
        make("button", { className: "main", text: "Back to the list", attributes: { type: "button" }, on: { click: () => this.onDone() } }),
        make("span", { className: "space" }),
      ]),
    ]));
  }

  // ── Small helpers ──────────────────────────────────────────────────────
  clearProblem() {
    if (!this.problem) return;
    this.problem = "";
    const shown = this.element.querySelector(".problem");
    if (shown) shown.remove();
  }

  // What Home Assistant will most likely name it: "Porch Lights" -> light.porch_lights.
  entityId() {
    const kind = KINDS[this.answers.kind];
    const slug = this.answers.name.trim().toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "");
    return `${kind ? kind.showAs : "switch"}.${slug || "…"}`;
  }

  // The Automatic schedule switch's entity id: "Porch Lights" -> switch.porch_lights_automatic_schedule.
  scheduleEntityId() {
    const [, objectId] = this.entityId().split(".");
    return `switch.${objectId}_automatic_schedule`;
  }

  friendlyName(entityId) {
    const state = this.hass.states[entityId];
    return (state && state.attributes.friendly_name) || entityId;
  }

  areaName() {
    const area = this.choices.areas.find((choice) => choice.area_id === this.answers.area);
    return area ? area.name : "";
  }

  wattsNow() {
    return this.readingOf(this.answers.powerSensor);
  }

  // "2.4 W"
  readingOf(entityId) {
    const state = this.hass.states[entityId];
    if (!state) return "no reading yet";
    return `${state.state} ${state.attributes.unit_of_measurement || ""}`.trim();
  }

  // "Power readings from Plug 04 power, now 2.4 W."
  powerSource() {
    this.liveWatts = make("b", { text: this.wattsNow() });
    return make("p", { className: "source" }, [
      document.createTextNode(`Power readings from ${this.friendlyName(this.answers.powerSensor)}, now `),
      this.liveWatts,
      document.createTextNode("."),
    ]);
  }

  numberField(id, value, save) {
    return make("input", {
      className: "number",
      attributes: { id, type: "number", min: "0", step: "1", value: String(value), inputmode: "numeric" },
      on: { input: (event) => { const number = Number(event.target.value); if (Number.isFinite(number)) save(number); } },
    });
  }
}
