/*
 * The guided questions: creating a virtual switch, or changing one's setup.
 *
 * WHAT THIS DOES
 *     Adding: asks what it controls, what to call it, which plugs power it (none
 *     yet is fine), and then only the questions that apply:
 *         other virtual switches exist  -> should it control any of them too?
 *         two or more plugs, or a group -> when should it show as on?
 *         a plug that reports power -> show when it's running? track energy use?
 *     Power readings come from every plug's own power sensor, added together;
 *     Change on the summary picks other sensors.
 *     Ends on a summary where any answer can be changed, then creates the switch.
 *     Back and Cancel work on every question. Nothing is saved until Create.
 *     In service dates and offline plugs are asked only from Change on the summary:
 *     most switches don't need them.
 *     Changing (Change on a switch's page): asks just that one question, plus any
 *     new question the answer brings up, then saves.
 *     The explanations are the forms' own (texts.js), word for word.
 * READS
 *     "roleplug/add_choices"        the assignable plugs, areas and names already taken
 *     "roleplug/assign_choices"     which plugs and virtual switches fit, and why not
 *     "roleplug/plug_power_sensors" the power sensors of the chosen plugs and virtual switches
 *     Live power readings straight from Home Assistant, and past ones (running-history.js).
 * WRITES
 *     "roleplug/add_switch" or "roleplug/update_switch", checked again by Home
 *     Assistant with the same rules as the forms (setup_checks.py).
 */

import { NO_READING, aboutNames, byName, canDim, choosingList, couldntLoad, focusHeading, inBold, infoButton, keepFocus, listNames, make, named, oneAtATime, problemBox, readingOf, say, whatFailed } from "./page-parts.js";
import { featuresOf, makerOf, matches } from "./plug-features.js";
import { moveByArrow, oneTabStop } from "./radio-buttons.js";
import { makeRunningDemo } from "./running-demo.js";
import { RunningHistory } from "./running-history.js";
import {
  DAYS_IN_MONTH, LIGHTS, MONTHS, SHOW_AS_LIGHT, SHOWS_ON_WHEN_ALL, SHOWS_ON_WHEN_ANY, asksRunning, chosenDates, chosenSensors,
  everySensor, hasPower, severalPlugs, showDates, summaryRows, tracksEnergy, tracksRunning, WARN_OFFLINE,
} from "./setup-summary.js";
import { entityIdOf, entityIdsSwitch } from "./show-entity-ids.js";
import { loadTexts, showText } from "./texts.js";

const ADD_CHOICES = "roleplug/add_choices";
const ASSIGN_CHOICES = "roleplug/assign_choices";
const DATES_CHANGE = "roleplug/dates_change";
const PLUG_POWER_SENSORS = "roleplug/plug_power_sensors";
const ADD_SWITCH = "roleplug/add_switch";
const UPDATE_SWITCH = "roleplug/update_switch";

// The same defaults as settings_keys.py.
const DEFAULT_RUNNING_ABOVE_WATTS = 20;
const DEFAULT_RUNNING_FOR_SECONDS = 5;
const DEFAULT_STOPPED_FOR_SECONDS = 0;
const DEFAULT_WARN_OFFLINE_AFTER = "24";
// The running question's boxes, with the same limits as settings_keys.py.
const NUMBERS = {
  aboveWatts: { id: "watts", highest: 5000, problem: "Type the watts: a number from 0 to 5000." },
  forSeconds: { id: "seconds", highest: 3600, problem: "Type how many seconds: a number from 0 to 3600." },
  stoppedForSeconds: { id: "stopped", highest: 3600, problem: "Type how many seconds: a number from 0 to 3600." },
};
const ICON_FORMAT = /^[^\s:]+:[^\s:]+$/; // as in setup_checks.py
const ONE_SENSOR = 1;
const APPLIANCE = "appliance";
const OTHER = "other";
const ICON_PICKER = "ha-icon-picker";
const POWER_DEVICE_CLASS = "power";
const DECEMBER_FIRST = "12-01";
const JANUARY_SIXTH = "01-06";
const FIRST_DAY = 1;
const TENTHS = 10;
const TYPING_QUESTIONS = ["name", "plugs", "pickSensor"];
const ASSIGN_QUESTIONS = ["plugs", "switches"]; // these gray out what doesn't fit
const SWITCHES_FIELD = "virtual_switches";
// The power of the virtual switches in this one (group_power.py), when there are none.
// By what the dates do to it (season_energy.py). used: "14.2 kWh"
const SEASON_ENERGY = {
  carries_on: (used) => `Energy this season carries on from ${used}.`,
  stops: (used) => `Energy this season stays at ${used} until the next first day, then starts from zero.`,
  starts_again: (used) => `Energy this season starts from zero again. It's at ${used} now.`,
  is_removed: (used) => `This also removes Energy this season, now at ${used}. The energy total stays.`,
};
const NOTHING_FROM_SWITCHES = { sensors: [], in_service_sensors: [], energy_inside: [], energy_above: [] };

const KINDS = {
  [LIGHTS]: { title: "Lights or decorations", detail: "Shows as a light: lamps, string lights, a Christmas tree", showAs: "light", example: "Christmas Tree Lights" },
  [APPLIANCE]: { title: "An appliance", detail: "A dehumidifier, pump, heater, fan, or washing machine", showAs: "switch", example: "Dehumidifier" },
  [OTHER]: { title: "Something else", detail: "Shows as a plain on/off switch", showAs: "switch", example: "Garden Fountain" },
};

// What Home Assistant's checks call each problem (setup_checks.py), and where to fix it.
const PROBLEMS = {
  name_is_empty: { message: "Give it a name.", step: "name" },
  name_is_taken: { message: "Another virtual switch already has this name. Try another.", step: "name" },
  icon_not_valid: { text: "error.icon_not_valid", step: "name" },
  no_power_sensor_chosen: { message: "Choose at least one power sensor, or answer No to running and energy use.", step: "pickSensor" },
  season_needs_a_date: { text: "error.season_needs_a_date", step: "season" },
  season_date_not_a_day: { text: "error.season_date_not_a_day", step: "season" },
  switch_would_loop: { text: "error.switch_would_loop", step: "switches" },
  plug_already_in_group: { text: "error.plug_already_in_group", step: "plugs" },
  plug_is_in_service_elsewhere: { message: "{who_is} in service on one of these plugs, and only one virtual switch can be in service on a plug.", step: "plugs" },
};

// Two names that look the same are the same, as in setup_checks.py.
const asCompared = (name) => name.trim().normalize("NFC").toLowerCase();

// words fill in the problem's {placeholders}.
export function problemInWords(texts, key, words = {}) {
  const known = PROBLEMS[key];
  if (!known) return key;
  const text = known.text ? texts[known.text] || key : known.message;
  const [between, values] = [0, 1].map((odd) => text.split(/\{(\w+)\}/).filter((_, i) => i % 2 === odd)); // a text, a word, a text...
  return say(between, ...values.map((word) => words[word] ?? `{${word}}`));
}

// "the virtual switch Pond is", for the {who_is} of a plug that's in service elsewhere.
export function whoIs(inTheWay = [], the = "the") {
  return inTheWay.length ? say`${named("virtual switch", inTheWay.map((other) => other.name), the)} ${inTheWay.length > 1 ? "are" : "is"}` : "";
}

// Shared texts (strings.json), by what they explain.
const TEXT = {
  name: "step.basics.data_description.name",
  icon: "step.basics.data_description.icon",
  plugs: "step.plugs.data_description.plugs",
  switches: "step.virtual_switches.data_description.virtual_switches",
  running: "step.power.data_description.track_running",
  runningAbove: "step.power.data_description.running_above_watts",
  runningFor: "step.power.data_description.running_for_seconds",
  stoppedFor: "step.power.data_description.stopped_for_seconds",
  energy: "step.power.data_description.track_energy",
  powerSensors: "step.power.data_description.power_sensors",
  schedule: "step.schedule_switch.description",
  inService: "step.shared_plugs.data_description.in_service",
  season: "step.season.description",
  offline: "step.offline.description",
};

// A Power sensor with this switch in its total: RolePlug doesn't read it (group_power.py), so it's not an answer.
// Missing if RolePlug was updated and Home Assistant hasn't restarted.
const countsThisOne = (fromSwitches, sensor) => (fromSwitches.counts_this_one || []).includes(sensor);

// A saved switch ("roleplug/switch", panel_api.py) as answers to the questions.
export function answersFrom(details) {
  const s = details.settings;
  const powerSensors = (s.power_sensors || []).filter((sensor) => !countsThisOne(details.power_from_switches, sensor));
  return {
    kind: details.show_as === SHOW_AS_LIGHT ? LIGHTS : details.track_running ? APPLIANCE : OTHER,
    name: details.name, area: s.area || "", icon: details.icon || "", plugs: details.plugs.map((plug) => plug.entity_id),
    virtualSwitches: details.virtual_switches.map((inside) => inside.id),
    showsOnWhen: s.shows_on_when || SHOWS_ON_WHEN_ANY,
    powerSensors, sensorChosenByHand: powerSensors.length > 0, wantsAnotherSensor: false,
    trackRunning: details.track_running, trackEnergy: details.track_energy,
    wasRunning: details.track_running, fromSwitches: details.power_from_switches,
    // It has no sensors of its own but tracks power: its total stays, even while it has no switches in it.
    keepsTracking: (details.track_running || details.track_energy) && !(s.power_sensors || []).length,
    aboveWatts: s.running_above_watts ?? DEFAULT_RUNNING_ABOVE_WATTS, forSeconds: s.running_for_seconds ?? DEFAULT_RUNNING_FOR_SECONDS,
    stoppedForSeconds: s.stopped_for_seconds ?? DEFAULT_STOPPED_FOR_SECONDS,
    schedule: Boolean(s.schedule_switch), warnOfflineAfter: s.warn_offline_after ?? DEFAULT_WARN_OFFLINE_AFTER, wantsOffline: false,
    ...seasonAnswers(s.in_service_from, s.in_service_until),
  };
}

// The dates as answers. A switch without dates is offered both, December 1 to January 6, to start from.
function seasonAnswers(starts, ends) {
  const none = !starts && !ends;
  return {
    seasonOn: !none, seasonUsesFrom: Boolean(starts) || none, seasonUsesUntil: Boolean(ends) || none,
    seasonFrom: starts || DECEMBER_FIRST, seasonUntil: ends || JANUARY_SIXTH, wantsSeason: false,
  };
}

export class GuidedAdd {
  /*
   * onDone    called after Cancel, Create or Save; after Save with { newName }, null if it kept its name
   * editing   to change a saved switch instead: { details, step, extra }
   *           details from "roleplug/switch"; step is the question to open
   */
  constructor(hass, { onDone, editing = null }) {
    this.hass = hass;
    this.onDone = onDone;
    this.editing = editing;
    this.choices = null;
    this.texts = {};
    this.foundSensors = [];
    this.fit = { virtual_switches: [], plugs_already_in: {} };
    this.answers = editing ? answersFrom(editing.details) : {
      kind: null, name: "", area: "", icon: "", plugs: [], virtualSwitches: [], showsOnWhen: SHOWS_ON_WHEN_ANY,
      powerSensors: [], sensorChosenByHand: false, wantsAnotherSensor: false,
      trackRunning: null, trackEnergy: null, wasRunning: false, fromSwitches: NOTHING_FROM_SWITCHES, keepsTracking: false,
      aboveWatts: DEFAULT_RUNNING_ABOVE_WATTS, forSeconds: DEFAULT_RUNNING_FOR_SECONDS, stoppedForSeconds: DEFAULT_STOPPED_FOR_SECONDS,
      schedule: null, warnOfflineAfter: DEFAULT_WARN_OFFLINE_AFTER, wantsOffline: false,
      ...seasonAnswers(null, null),
    };
    this.at = "kind";
    this.seen = new Set();
    this.shown = false; // a question has been drawn
    this.helpOpen = null; // the question whose explanation is open
    this.backToSummary = false;
    this.problem = "";
    this.mistyped = {}; // what's in a number box that can't be used. The answers keep the last number that could
    this.askNumbersAgain = false; // Next was pressed with one of those
    this.inTheWay = [];
    this.created = null;
    if (editing) {
      Object.assign(this.answers, editing.extra || {});
      if (editing.step === "pickSensor") this.answers.wantsAnotherSensor = true;
      if (editing.step === "season") this.answers.wantsSeason = true;
      if (editing.step === "offline") this.answers.wantsOffline = true;
      this.seen = new Set([...this.steps(), "switches"]);
      this.at = editing.step;
      this.backToSummary = true;
    }
    this.element = make("div", { className: "card question" }, [make("p", { className: "hint", text: "Loading…" })]);
    this.load();
  }

  async load() {
    try {
      [this.choices, this.texts] = await Promise.all([
        // When changing a switch, its own plugs stay on offer even if they're no longer assignable.
        this.hass.callWS(this.editing ? { type: ADD_CHOICES, switch_id: this.editing.details.id } : { type: ADD_CHOICES }),
        loadTexts(this.hass).catch(() => ({})), // without the explanations, the questions still work
      ]);
    } catch (error) {
      this.element.replaceChildren(couldntLoad("your plugs", error, () => {
        keepFocus(this.element, () => this.element.replaceChildren(make("p", { className: "hint", text: "Loading…" })));
        this.load();
      }));
      return;
    }
    this.choices.plugs.sort((first, second) => byName(first.name, second.name));
    if (this.editing) {
      // Its own name isn't taken.
      const own = asCompared(this.editing.details.name);
      this.choices.names_taken = this.choices.names_taken.filter((taken) => asCompared(taken) !== own);
      await this.lookUpPowerSensors().catch(() => {}); // so the sensor question lists the plugs' own first
    }
    await this.lookUpWhatFits();
    if (this.editing) this.steps().forEach((step) => this.seen.add(step)); // now that the power is known
    this.draw();
  }

  // What can be assigned, given the answers so far. Without it nothing is grayed out; saving checks again.
  async lookUpWhatFits() {
    const a = this.answers;
    const about = this.editing ? { switch_id: this.editing.details.id } : {};
    try {
      this.fit = await this.hass.callWS({ type: ASSIGN_CHOICES, ...about, plugs: a.plugs, virtual_switches: a.virtualSwitches });
    } catch {
      this.fit.plugs_already_in = {};
    }
  }

  async open(step) {
    this.at = step;
    this.askNumbersAgain = false;
    if (ASSIGN_QUESTIONS.includes(step)) await this.lookUpWhatFits();
    this.draw();
  }

  explain(key, values) {
    return this.texts[TEXT[key]] ? showText(this.texts[TEXT[key]], values) : [];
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
    if (this.fit.virtual_switches.length || this.at === "switches") steps.push("switches");
    if (severalPlugs(a, (id) => this.isGroup(id))) steps.push("onWhen");
    if (a.wantsAnotherSensor) steps.push("pickSensor");
    if (asksRunning(a)) steps.push("running");
    if (hasPower(a)) steps.push("energy");
    steps.push("schedule");
    if (a.wantsSeason) steps.push("season");
    if (a.wantsOffline) steps.push("offline");
    steps.push("summary");
    return steps;
  }

  problemWith(step) {
    const a = this.answers;
    if (step === "kind" && !a.kind) return "Choose an answer to continue.";
    if (step === "name") {
      const name = a.name.trim();
      if (!name) return PROBLEMS.name_is_empty.message;
      if (this.choices.names_taken.some((taken) => asCompared(taken) === asCompared(name))) return PROBLEMS.name_is_taken.message;
      if (a.icon && !ICON_FORMAT.test(a.icon)) return this.problemText("icon_not_valid");
    }
    if (step === "pickSensor" && !hasPower(a)) return "Choose at least one sensor, or go back.";
    if (step === "running" && a.trackRunning === null) return "Choose Yes or No.";
    if (step === "energy" && a.trackEnergy === null) return "Choose Yes or No.";
    if (step === "schedule" && a.schedule === null) return "Choose Yes or No.";
    if (step === "season" && a.seasonOn && !a.seasonUsesFrom && !a.seasonUsesUntil) return this.problemText("season_needs_a_date");
    return "";
  }

  async next() {
    this.problem = this.problemWith(this.at);
    if (this.problem) return this.draw();
    this.askNumbersAgain = this.at === "running" && this.answers.trackRunning && Object.keys(this.mistyped).length > 0;
    if (this.askNumbersAgain) {
      this.draw();
      return this.element.querySelector('input[aria-invalid="true"]').focus();
    }
    if (ASSIGN_QUESTIONS.includes(this.at)) await this.findPowerSensors();
    if (this.problem) return this.draw();
    this.seen.add(this.at);
    const steps = this.steps();
    const later = steps.slice(steps.indexOf(this.at) + 1);
    // After "Change" on the summary, skip what's already answered and come straight back.
    const coming = this.backToSummary ? later.find((step) => !this.seen.has(step)) || "summary" : later[0];
    if (coming === "summary" && this.editing) return this.save();
    if (coming === "summary") this.backToSummary = false;
    await this.open(coming);
  }

  // What Next leads to: decides whether the button says Next, Save or Skip for now.
  comingAfter() {
    const steps = this.steps();
    const later = steps.slice(steps.indexOf(this.at) + 1);
    return this.backToSummary ? later.find((step) => !this.seen.has(step)) || "summary" : later[0];
  }

  back() {
    const steps = this.steps();
    this.backToSummary = false;
    this.problem = "";
    this.open(steps[Math.max(steps.indexOf(this.at) - 1, 0)]);
  }

  change(step, extra = {}) {
    Object.assign(this.answers, extra);
    if (step === "pickSensor") this.answers.wantsAnotherSensor = true;
    if (step === "season") this.answers.wantsSeason = true;
    if (step === "offline") this.answers.wantsOffline = true;
    this.backToSummary = true;
    this.problem = "";
    this.open(step);
  }

  // After the plugs and the switches: the power readings come from every plug's own sensor, unless picked
  // by hand, and from the switches. Without an answer it stays at the question: carrying on would leave out the running and energy questions.
  async findPowerSensors() {
    const a = this.answers;
    try {
      await this.lookUpPowerSensors();
      if (!a.sensorChosenByHand) a.powerSensors = [...this.foundSensors];
    } catch (error) {
      if (!a.sensorChosenByHand || a.virtualSwitches.length) this.problem = `${whatFailed("Couldn't look up the plugs' power sensors", error)} Try again.`;
    }
  }

  async lookUpPowerSensors() {
    const a = this.answers;
    const about = this.editing ? { switch_id: this.editing.details.id } : {};
    this.foundSensors = [];
    const reply = await this.hass.callWS({ type: PLUG_POWER_SENSORS, ...about, plugs: a.plugs, virtual_switches: a.virtualSwitches });
    this.foundSensors = reply.sensors;
    a.fromSwitches = reply.from_switches;
  }

  // ── Drawing ────────────────────────────────────────────────────────────
  draw() {
    this.liveWatts = null;
    if (this.created) return this.drawFinished();
    const steps = this.steps();
    const number = steps.indexOf(this.at);
    const question = this[`ask_${this.at}`]();
    const isSummary = this.at === "summary";
    const label = isSummary ? `Create ${this.answers.name.trim()}` : this.mainButtonLabel();
    const where = this.editing
      ? `${this.editing.details.name} · change setup`
      : isSummary ? "Create a virtual switch · check and create" : `Create a virtual switch · question ${number + 1}`;
    const parts = [
      this.editing ? null : make("div", { className: "progress", attributes: { "aria-hidden": "true" } },
        steps.map((_, index) => make("i", { className: index <= number ? "done" : "" }))),
      make("p", { className: "step", text: where }),
      ...this.titleWithHelp(question),
      ...question.parts,
      this.problem ? problemBox(this.problem) : null,
      this.inTheWay.length ? make("button", { className: "plain", text: `Take ${this.inTheWayNames()} out of service and save`,
        attributes: { type: "button" }, on: { click: () => this.takeOutOfServiceAndSave() } }) : null,
      make("div", { className: "buttons" }, [
        make("button", { className: "plain", text: "Cancel", attributes: { type: "button" }, on: { click: () => this.onDone() } }),
        make("span", { className: "space" }),
        number > 0 && !this.editing ? make("button", { className: "plain", text: "Back", attributes: { type: "button" }, on: { click: () => this.back() } }) : null,
        make("button", {
          className: "main",
          text: label,
          // Next, Skip and Save are one button. Create isn't: pressing Enter twice on Next mustn't create it.
          attributes: { type: "button", "data-control": isSummary ? null : "next" },
          on: { click: () => (isSummary ? this.create() : this.next()) },
        }),
      ]),
    ];
    keepFocus(this.element, () => this.element.replaceChildren(...parts.filter(Boolean)));
    if (TYPING_QUESTIONS.includes(this.at)) this.element.querySelector("input.text, select").focus();
    else if (!this.shown) focusHeading(this.element);
    this.shown = true;
  }

  // help: the longer explanation, behind an info button after the title's last word. It opens in
  // place: drawing the question again would clear a search and scroll its list back up.
  titleWithHelp({ title, hint, help = [] }) {
    const heading = make("h2", { text: title });
    const shortText = hint ? make("p", { className: "hint", text: hint }) : null;
    if (!help.length) return [heading, shortText];
    const isOpen = () => this.helpOpen === this.at;
    const explanation = make("div", { className: "explain" }, help);
    explanation.hidden = !isOpen();
    const button = infoButton("this question", isOpen(), () => {
      this.helpOpen = isOpen() ? null : this.at;
      explanation.hidden = !isOpen();
      button.setAttribute("aria-expanded", String(isOpen()));
    });
    return [make("div", { className: "title-with-help" }, [heading, button]), shortText, explanation];
  }

  // A list of big answer buttons. Picking one marks it; Next moves on.
  choiceButtons(options, chosen, pick) {
    return oneTabStop(make("div", { className: "choices", attributes: { role: "radiogroup" }, on: { keydown: moveByArrow } },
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
      ]))));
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
      attributes: { id: "name", value: a.name, placeholder: KINDS[a.kind].example, autocomplete: "off", "aria-required": "true" },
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
        make("label", { className: "field", text: "Name", attributes: { for: "name" } }, [make("span", { text: " *", attributes: { "aria-hidden": "true" } })]),
        nameField,
        make("p", { className: "preview" }, [document.createTextNode("Entity ID: "), preview]),
        make("div", { className: "hint" }, this.explain("name")),
        make("label", { className: "field", text: "Area", attributes: { for: "area" } }),
        areaField,
        make("label", { className: "field", text: "Icon", attributes: { for: "icon" } }),
        this.iconField(),
        make("div", { className: "hint" }, this.explain("icon")),
      ],
    };
  }

  ask_plugs() {
    const a = this.answers;
    const list = choosingList("Plugs");
    // A ticked one can always be unticked.
    const whyNot = (plug) => (this.fit.plugs_already_in[plug] && !a.plugs.includes(plug) ? `Already in ${this.fit.plugs_already_in[plug]}` : "");
    const dimming = make("div", { className: "hint", attributes: { role: "status" } });
    const sayDimming = () => { dimming.replaceChildren(...this.aboutDimming()); };
    sayDimming();
    const drawPlugs = (filter) => {
      const matching = this.choices.plugs.filter((plug) => a.plugs.includes(plug.entity_id) || matches(plug, this.hass.states, filter));
      matching.sort((first, second) => Number(a.plugs.includes(second.entity_id)) - Number(a.plugs.includes(first.entity_id)));
      list.fill(matching.length ? matching.map((plug) => make("label", { className: whyNot(plug.entity_id) ? "blocked" : "" }, [
        make("input", {
          attributes: { type: "checkbox", checked: a.plugs.includes(plug.entity_id), disabled: Boolean(whyNot(plug.entity_id)) },
          on: { change: (event) => {
            a.plugs = event.target.checked ? [...a.plugs, plug.entity_id] : a.plugs.filter((chosen) => chosen !== plug.entity_id);
            this.clearProblem();
            this.relabelMainButton();
            sayDimming();
          } },
        }),
        make("span", { className: "two-lines" }, [
          make("span", { text: plug.name }),
          makerOf(plug) ? make("span", { className: "secondary", text: makerOf(plug) }) : null,
          entityIdOf(plug, this.choices.plugs, this.hass),
        ]),
        featuresOf(plug, this.hass.states, { onlyIcons: true }),
        whyNot(plug.entity_id) ? make("small", { className: "why", text: whyNot(plug.entity_id) }) : null,
      ])) : [make("p", { className: "message", text: this.choices.plugs.length ? "Nothing matches." : "There are no plugs to choose from yet." })]);
    };
    drawPlugs("");
    const find = make("input", { className: "text", attributes: { id: "find", type: "search", placeholder: "Search name, brand, or protocol", autocomplete: "off" },
      on: { input: () => drawPlugs(find.value) } });
    return {
      title: `Which plugs power ${this.name}?`,
      hint: `The plugs that ${this.name} turns on and off.${this.editing ? "" : " You can also add them later."}`,
      help: this.explain("plugs"),
      parts: [
        make("label", { className: "field", text: "Find a plug", attributes: { for: "find" } }),
        find,
        entityIdsSwitch(this.hass, () => drawPlugs(find.value)),
        list.element,
        dimming,
      ],
    };
  }

  // What the chosen plugs mean for dimming, when it may not be what's expected. A light with a dimmer
  // passes a brightness on, and a plug that can't dim comes on at full: no error says so.
  aboutDimming() {
    const { kind, plugs } = this.answers;
    const { states } = this.hass;
    const nameOf = (plug) => this.choices.plugs.find((each) => each.entity_id === plug)?.name || plug;
    const dimmers = plugs.filter((plug) => canDim(states, plug));
    if (KINDS[kind].showAs !== SHOW_AS_LIGHT) {
      if (!dimmers.length) return [];
      const wayOut = this.editing ? "" : " To dim, go back and choose Lights or decorations.";
      return aboutNames("plug", dimmers.map(nameOf), (who) => say`${who} can dim, but ${this.name} shows as a switch and only turns on and off.${wayOut}`, "The");
    }
    const details = this.editing?.details;
    const had = details ? details.plugs.map((plug) => plug.entity_id) : [];
    const cannot = plugs.filter((plug) => !had.includes(plug) && !canDim(states, plug)).map(nameOf);
    if (!cannot.length || !(dimmers.length || (details && canDim(states, details.entity_id)))) return [];
    return aboutNames("plug", cannot, (who) => say`${who} can't dim, and ${cannot.length > 1 ? "come" : "comes"} on at full when something sets the brightness of ${this.name}.`, "The");
  }

  // Other virtual switches it turns on and off too. Ones that can't be chosen say why.
  ask_switches() {
    const a = this.answers;
    const whyNot = (other) => {
      if (a.virtualSwitches.includes(other.id)) return "";
      if (other.would_loop) return `Contains ${this.name}`;
      const repeat = other.repeats_plug;
      return repeat ? `${repeat.plug} is already in ${repeat.already_in || this.name}` : "";
    };
    const others = [...this.fit.virtual_switches].sort((first, second) => byName(first.name, second.name));
    const rows = () => others.map((other) => make("label", { className: whyNot(other) ? "blocked" : "" }, [
      make("input", {
        attributes: { type: "checkbox", checked: a.virtualSwitches.includes(other.id), disabled: Boolean(whyNot(other)) },
        on: { change: (event) => {
          a.virtualSwitches = event.target.checked ? [...a.virtualSwitches, other.id] : a.virtualSwitches.filter((chosen) => chosen !== other.id);
          this.clearProblem();
          this.relabelMainButton();
        } },
      }),
      make("span", { className: "two-lines" }, [
        make("span", { text: other.name }),
        other.entity_id ? entityIdOf(other, others, this.hass) : null,
      ]),
      whyNot(other) ? make("small", { className: "why", text: whyNot(other) }) : null,
    ]));
    const list = choosingList("Virtual switches");
    const drawSwitches = () => list.fill(others.length ? rows() : [make("p", { className: "message", text: "There are no other virtual switches yet." })]);
    drawSwitches();
    return {
      title: `Should ${this.name} control other virtual switches too?`,
      help: this.explain("switches"),
      parts: [
        ...(others.length ? [entityIdsSwitch(this.hass, drawSwitches)] : []),
        list.element,
      ],
    };
  }

  ask_onWhen() {
    const { plugs, virtualSwitches } = this.answers;
    const has = virtualSwitches.length ? "other virtual switches assigned" : plugs.some((id) => this.isGroup(id)) ? "a group of plugs" : `${plugs.length} plugs`;
    return {
      title: `When should ${this.name} show as on?`,
      hint: `${this.name} has ${has}. Sometimes only some of ${virtualSwitches.length ? "their plugs" : "them"} are on.`,
      parts: [this.choiceButtons([
        { value: SHOWS_ON_WHEN_ANY, title: "When any plug is on", detail: "Best for decorations: one lit string means the lights are on" },
        { value: SHOWS_ON_WHEN_ALL, title: "Only when every plug is on", detail: "Best when the job only works with all of them" },
      ], this.answers.showsOnWhen, (value) => { this.answers.showsOnWhen = value; })],
    };
  }

  // Every power sensor in Home Assistant: the ticked ones first, then the plugs' own, then the rest by name.
  ask_pickSensor() {
    const a = this.answers;
    // Two groups, so it's plain which sensors belong to this switch's plugs and which measure something else.
    const byFriendlyName = (first, second) => byName(this.friendlyName(first), this.friendlyName(second));
    const plugsOwn = [...this.foundSensors].sort(byFriendlyName);
    const elsewhere = Object.keys(this.hass.states)
      .filter((entityId) => (this.hass.states[entityId].attributes.device_class === POWER_DEVICE_CLASS || a.powerSensors.includes(entityId))
        && !this.foundSensors.includes(entityId) && !countsThisOne(a.fromSwitches, entityId))
      .sort(byFriendlyName);
    const list = choosingList("Power sensors");
    const drawSensors = (filter) => {
      const words = filter.trim().toLowerCase();
      const shown = (entityId) => a.powerSensors.includes(entityId) || !words || `${this.friendlyName(entityId)} ${entityId}`.toLowerCase().includes(words);
      const group = (heading, sensors) => {
        const matching = sensors.filter(shown);
        return matching.length ? [make("p", { className: "group", text: heading }), ...matching.map(sensorRow)] : [];
      };
      const rows = [
        ...group(`From ${this.name}'s plugs`, plugsOwn),
        ...group("Other power sensors", elsewhere),
      ];
      list.fill(rows.length ? rows : [make("p", { className: "message", text: "Nothing matches." })]);
    };
    const sensorRow = (entityId) => make("label", {}, [
        make("input", {
          attributes: { type: "checkbox", checked: a.powerSensors.includes(entityId) },
          on: { change: (event) => {
            a.powerSensors = event.target.checked ? [...a.powerSensors, entityId] : a.powerSensors.filter((chosen) => chosen !== entityId);
            a.sensorChosenByHand = a.powerSensors.length > 0;
            this.clearProblem();
          } },
        }),
        make("span", { text: this.friendlyName(entityId) }),
        make("small", { text: readingOf(this.hass.states, entityId) }),
      ]);
    drawSensors("");
    return {
      title: `Which sensors measure the power for ${this.name}?`,
      help: this.explain("powerSensors"),
      parts: [
        make("input", { className: "text", attributes: { id: "find", type: "search", placeholder: "Search power sensors", "aria-label": "Search power sensors", autocomplete: "off" },
          on: { input: (event) => drawSensors(event.target.value) } }),
        list.element,
      ],
    };
  }

  ask_running() {
    const a = this.answers;
    const parts = [
      makeRunningDemo(this.name),
      this.powerSource(),
      this.yesOrNo(a.trackRunning, (value) => { a.trackRunning = value; },
        { title: "Yes, show when it's running", detail: "Adds a Running sensor that's on only while it's working", tag: a.kind === APPLIANCE ? "suggested for appliances" : "" },
        { title: "No, switched on is enough", detail: "Right for things that simply work whenever they have power" }),
    ];
    if (a.trackRunning) {
      const history = this.powerSoFar();
      const typed = () => history.numbersChanged();
      parts.push(
        history.element,
        make("div", { className: "threshold" }, [
          make("label", { text: "Counts as running above", attributes: { for: "watts" } }),
          this.numberField("aboveWatts", typed),
          make("span", { text: "W for at least" }),
          this.numberField("forSeconds", typed),
          make("label", { text: "seconds", attributes: { for: "seconds" } }),
        ]),
        this.numberProblem("aboveWatts"),
        this.numberProblem("forSeconds"),
        make("div", { className: "hint" }, [...this.explain("runningAbove"), ...this.explain("runningFor")]),
        make("div", { className: "threshold" }, [
          make("label", { text: "Counts as stopped after", attributes: { for: "stopped" } }),
          this.numberField("stoppedForSeconds", typed),
          make("span", { text: "seconds below that" }),
        ]),
        this.numberProblem("stoppedForSeconds"),
        make("div", { className: "hint" }, this.explain("stoppedFor"))
      );
    }
    return {
      title: `Do you want to know when ${this.name} is actually working?`,
      help: this.explain("running"),
      parts,
    };
  }

  // Looked up once for the same sensors, however often the question is drawn.
  powerSoFar() {
    const a = this.answers;
    const sensors = everySensor(a);
    if (this.history?.sensors.join() !== sensors.join()) {
      this.history = new RunningHistory(this.hass, sensors, {
        numbers: () => ({ ...a, ...this.mistyped }),
        use: (numbers) => { Object.assign(a, numbers); this.mistyped = {}; this.draw(); },
      });
    }
    this.history.numbersChanged();
    return this.history;
  }

  ask_energy() {
    const a = this.answers;
    return {
      title: `Keep a running total of the energy ${this.name} uses?`,
      help: this.explain("energy"),
      parts: [
        this.powerSource(),
        this.yesOrNo(a.trackEnergy, (value) => { a.trackEnergy = value; },
          { title: "Yes, track energy use", detail: "Adds Energy, in kWh, and Power, in watts" },
          { title: "No, not needed", detail: "You can turn it on later in Setup" }),
        ...(a.trackEnergy ? this.alsoCounted() : []),
      ],
    };
  }

  // The same electricity in two totals: the Energy dashboard counts it once if it knows which is upstream, and it takes only one.
  alsoCounted() {
    const { energy_inside: inside, energy_above: above } = this.answers.fromSwitches;
    const notes = [];
    if (inside.length) {
      notes.push(aboutNames("virtual switch", inside, (who) => say`This total includes ${who}. ${inside.length === 1
        ? say`If you add both to the Energy dashboard, set the Upstream device of ${inBold(inside[0])}`
        : "If you add them to the Energy dashboard too, set the Upstream device of each"} to ${this.name} there.`));
    }
    if (above.length) {
      notes.push(aboutNames("virtual switch", above, (who) => say`${who} ${above.length === 1 ? "includes" : "include"} this total. If you add ${above.length === 1
        ? "both" : "them"} to the Energy dashboard${above.length === 1 ? "" : " too"}, set the Upstream device of ${this.name} to ${above.length === 1 ? inBold(above[0]) : "one of them"} there.`, "The"));
    }
    return notes.map((parts) => make("div", { className: "note about" }, parts));
  }

  ask_schedule() {
    const a = this.answers;
    const toggle = this.scheduleEntityId();
    return {
      title: `Will automations turn ${this.name} on and off on a schedule?`,
      hint: "You can add a switch to pause those automations. The switch doesn't run a schedule by itself.",
      help: this.explain("schedule", { name: this.name, schedule_entity: toggle }),
      parts: [
        this.yesOrNo(a.schedule, (value) => { a.schedule = value; },
          { title: "Yes, add an Automatic schedule switch", detail: `Adds ${toggle}` },
          { title: "No, not needed", detail: "You can add it later in Setup" }),
      ],
    };
  }

  ask_offline() {
    const a = this.answers;
    return {
      title: `When should you hear that one of ${this.name}'s plugs is offline?`,
      hint: "You'll see a warning in Home Assistant, but not on your phone.",
      help: this.explain("offline", { name: this.name }),
      parts: [
        this.choiceButtons(Object.entries(WARN_OFFLINE).map(([value, title]) => ({ value, title, tag: value === DEFAULT_WARN_OFFLINE_AFTER ? "standard" : "" })),
          a.warnOfflineAfter, (value) => { a.warnOfflineAfter = value; }),
      ],
    };
  }

  ask_season() {
    const a = this.answers;
    // One date as a month and a day, US style (no year: it's every year), and whether it's used.
    // The month comes first because it decides which days are offered.
    // key: seasonFrom or seasonUntil; uses: seasonUsesFrom or seasonUsesUntil.
    const dayField = (id, label, key, uses) => {
      const [month, day] = a[key].split("-").map(Number);
      const keep = (newMonth, newDay) => {
        a[key] = `${String(newMonth).padStart(2, "0")}-${String(Math.min(newDay, DAYS_IN_MONTH[newMonth - 1])).padStart(2, "0")}`;
      };
      const now = () => a[key].split("-").map(Number);
      const off = !a[uses];
      return make("div", { className: "day-field" }, [
        make("label", { className: "field" }, [
          make("input", { attributes: { type: "checkbox", id: `${id}-uses`, checked: a[uses] },
            on: { change: (event) => { a[uses] = event.target.checked; this.problem = ""; this.draw(); } } }),
          make("span", { text: label }),
        ]),
        make("select", { attributes: { id: `${id}-month`, "aria-label": `${label}: month`, disabled: off },
          on: { change: (event) => { keep(Number(event.target.value), now()[1]); this.draw(); } } }, // the month decides the days offered
          MONTHS.map((name, index) => make("option", { text: name, attributes: { value: index + 1, selected: index + 1 === month } }))),
        make("select", { attributes: { id: `${id}-day`, "aria-label": `${label}: day`, disabled: off },
          on: { change: (event) => { keep(now()[0], Number(event.target.value)); this.redrawSeasonChoice(); } } },
          Array.from({ length: DAYS_IN_MONTH[month - 1] }, (_, index) => index + FIRST_DAY).map((value) =>
            make("option", { text: String(value), attributes: { value, selected: value === day } }))),
      ]);
    };
    return {
      title: `Put ${this.name} in service on dates every year?`,
      help: this.explain("season", { name: this.name }),
      parts: [
        this.yesOrNo(a.seasonOn, (value) => { a.seasonOn = value; },
          { title: "Yes, on these dates", detail: this.seasonInWords() },
          { title: "No, only by hand", detail: "In service is changed with its toggle or by automations" }),
        a.seasonOn ? make("div", { className: "day-fields" }, [
          dayField("from", "First day: goes in service", "seasonFrom", "seasonUsesFrom"),
          dayField("until", "Last day: out of service the day after", "seasonUntil", "seasonUsesUntil"),
        ]) : null,
        this.seasonEnergyNote(),
      ],
    };
  }

  // The Yes button shows the dates: keep it current while they're picked.
  redrawSeasonChoice() {
    const detail = this.element.querySelector("button.choice.chosen small");
    if (detail && this.answers.seasonOn) detail.textContent = this.seasonInWords();
    this.element.querySelector(".season-energy")?.replaceWith(this.seasonEnergyNote());
  }

  // What the dates picked would do to Energy this season, said before saving. Nothing while they're
  // the saved ones, or if there's no such count. Without an answer nothing is said: saving still works.
  seasonEnergyNote() {
    const note = make("div", { className: "season-energy", attributes: { role: "status" } });
    const [starts, ends] = chosenDates(this.answers);
    const { id, settings, entities } = this.editing?.details || {};
    const state = this.hass.states[entities?.energy_this_season];
    if (!state || ((settings.in_service_from || null) === starts && (settings.in_service_until || null) === ends)) return note;
    const used = `${state.state} ${state.attributes.unit_of_measurement}`;
    this.hass.callWS({ type: DATES_CHANGE, switch_id: id, in_service_from: starts, in_service_until: ends }).then((reply) => {
      const text = SEASON_ENERGY[reply.energy_this_season]?.(used);
      const harmless = reply.energy_this_season === "carries_on";
      if (text) note.replaceChildren(make("p", { className: harmless ? "hint" : "note" }, [make("span", { text })]));
    }, () => {});
    return note;
  }

  seasonInWords() {
    const [starts, ends] = chosenDates({ ...this.answers, seasonOn: true });
    return starts || ends ? showDates(starts, ends) : "Choose a date below";
  }

  // A problem's words: the forms' own (strings.json) where the page has no words of its own.
  // words fill in its {placeholders}.
  problemText(key, words = {}) {
    return problemInWords(this.texts, key, words);
  }

  ask_summary() {
    const look = { showAs: KINDS[this.answers.kind].showAs, entityId: this.entityId(), scheduleEntityId: this.scheduleEntityId(), areaName: this.areaName(), friendlyName: (id) => this.friendlyName(id), isGroup: (id) => this.isGroup(id),
      switchName: (id) => this.switchName(id), offerSwitches: this.fit.virtual_switches.length > 0 };
    return {
      title: "Ready to create it?",
      hint: "Check your answers. Change any of them and you'll come straight back here.",
      parts: [
        summaryRows(this.answers, look, (step, extra) => this.change(step, extra)),
        make("div", { className: "explain" }, [
          make("p", {}, [make("b", { text: "In service:" }), document.createTextNode(" every virtual switch also gets an In service switch.")]),
          ...this.explain("inService"),
        ]),
      ],
    };
  }

  // ── Creating ───────────────────────────────────────────────────────────
  create() {
    return oneAtATime(this, () => this.createNow());
  }

  async createNow() {
    const a = this.answers;
    const settings = {
      name: a.name.trim(),
      show_as: KINDS[a.kind].showAs,
      plugs: a.plugs,
      virtual_switches: a.virtualSwitches,
      shows_on_when: a.showsOnWhen,
      track_running: tracksRunning(a),
      track_energy: tracksEnergy(a),
      running_above_watts: a.aboveWatts,
      running_for_seconds: a.forSeconds,
      stopped_for_seconds: a.stoppedForSeconds,
      schedule_switch: Boolean(a.schedule),
      warn_offline_after: a.warnOfflineAfter,
    };
    if (a.area) settings.area = a.area;
    if (a.icon) settings.icon = a.icon;
    if (chosenSensors(a)) settings.power_sensors = chosenSensors(a);
    const [starts, ends] = chosenDates(a);
    if (starts) settings.in_service_from = starts;
    if (ends) settings.in_service_until = ends;
    try {
      const reply = await this.hass.callWS({ type: ADD_SWITCH, settings });
      if (reply.problems) {
        const [first] = Object.values(reply.problems);
        this.problem = this.problemText(first, reply.words);
        return this.draw();
      }
      this.created = { name: settings.name, entityId: this.entityId() };
      this.draw();
    } catch (error) {
      this.problem = whatFailed(`Couldn't create ${settings.name}`, error);
      this.draw();
    }
  }

  save() {
    return oneAtATime(this, () => this.saveNow());
  }

  // Changing a saved switch: send every answer the questions cover. Show as never changes.
  async saveNow() {
    const a = this.answers;
    const settings = {
      name: a.name.trim(),
      area: a.area || null,
      icon: a.icon || null,
      plugs: a.plugs,
      virtual_switches: a.virtualSwitches,
      shows_on_when: a.showsOnWhen,
      power_sensors: chosenSensors(a),
      track_running: tracksRunning(a),
      track_energy: tracksEnergy(a),
      running_above_watts: a.aboveWatts,
      running_for_seconds: a.forSeconds,
      stopped_for_seconds: a.stoppedForSeconds,
      schedule_switch: Boolean(a.schedule),
      warn_offline_after: a.warnOfflineAfter,
      in_service_from: chosenDates(a)[0],
      in_service_until: chosenDates(a)[1],
    };
    this.inTheWay = [];
    try {
      const reply = await this.hass.callWS({ type: UPDATE_SWITCH, switch_id: this.editing.details.id, settings });
      if (reply.problems) {
        const [first] = Object.values(reply.problems);
        const known = PROBLEMS[first];
        this.inTheWay = reply.in_the_way || [];
        this.problem = this.problemText(first, { ...reply.words, who_is: whoIs(this.inTheWay, "The") });
        return this.open(SWITCHES_FIELD in reply.problems ? "switches" : known ? known.step : this.at);
      }
      this.onDone({ newName: settings.name === this.editing.details.name ? null : settings.name });
    } catch (error) {
      this.problem = whatFailed(`Couldn't save ${this.editing.details.name}`, error);
      this.draw();
    }
  }

  inTheWayNames() {
    return listNames(this.inTheWay.map((other) => other.name));
  }

  takeOutOfServiceAndSave() {
    return oneAtATime(this, () => this.takeOutOfServiceAndSaveNow());
  }

  async takeOutOfServiceAndSaveNow() {
    try {
      for (const other of this.inTheWay) await this.hass.callService("switch", "turn_off", { entity_id: other.in_service_entity_id });
    } catch (error) {
      this.problem = whatFailed(say`Couldn't take ${named("virtual switch", this.inTheWay.map((other) => other.name))} out of service`, error);
      return this.draw();
    }
    this.problem = "";
    await this.saveNow();
  }

  // Save when this is the last question of a change; Skip for now when no plug is ticked yet.
  mainButtonLabel() {
    if (this.editing && this.comingAfter() === "summary") return "Save";
    if (this.at === "plugs" && this.answers.plugs.length === 0) return "Skip for now";
    if (this.at === "switches" && this.answers.virtualSwitches.length === 0) return "Skip";
    return "Next";
  }

  relabelMainButton() {
    const button = this.element.querySelector("button.main");
    if (button) button.textContent = this.mainButtonLabel();
  }

  drawFinished() {
    keepFocus(this.element, () => this.element.replaceChildren(make("div", { className: "finished" }, [
      make("h2", { text: `${this.created.name} is ready` }),
      make("p", { className: "hint", text: `Use ${this.created.entityId} in your automations and dashboards. It's in the RolePlug list now.` }),
      make("div", { className: "buttons" }, [
        make("span", { className: "space" }),
        make("button", { className: "main", text: "Back to the list", attributes: { type: "button" }, on: { click: () => this.onDone() } }),
        make("span", { className: "space" }),
      ]),
    ])));
  }

  // ── Small helpers ──────────────────────────────────────────────────────
  clearProblem() {
    if (!this.problem) return;
    this.problem = "";
    const shown = this.element.querySelector(".problem");
    if (shown) shown.remove();
  }

  // What Home Assistant will most likely name it: "Porch Lights" -> light.porch_lights.
  // A saved switch keeps the entity ID it was given, whatever its name now.
  entityId() {
    if (this.editing && this.editing.details.entity_id) return this.editing.details.entity_id;
    const kind = KINDS[this.answers.kind];
    const slug = this.answers.name.trim().toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "");
    return `${kind ? kind.showAs : "switch"}.${slug || "…"}`;
  }

  // The Automatic schedule switch's entity id: "Porch Lights" -> switch.porch_lights_automatic_schedule.
  scheduleEntityId() {
    if (this.editing && this.editing.details.entities.automatic_schedule) return this.editing.details.entities.automatic_schedule;
    const [, objectId] = this.entityId().split(".");
    return `switch.${objectId}_automatic_schedule`;
  }

  friendlyName(entityId) {
    const state = this.hass.states[entityId];
    return (state && state.attributes.friendly_name) || entityId;
  }

  switchName(switchId) {
    const found = this.fit.virtual_switches.find((other) => other.id === switchId);
    return found ? found.name : switchId;
  }

  // From the plugs on offer; before those have loaded, from the switch being changed.
  isGroup(entityId) {
    const plugs = this.choices ? this.choices.plugs : this.editing ? this.editing.details.plugs : [];
    return plugs.some((plug) => plug.entity_id === entityId && plug.is_group);
  }

  areaName() {
    const area = this.choices.areas.find((choice) => choice.area_id === this.answers.area);
    return area ? area.name : "";
  }

  // Its own sensors and those of the switches in it. Only what's in service is being counted now.
  // One sensor: its own reading. Several: the total of those with a reading, as RolePlug's Power will show it.
  wattsNow() {
    const a = this.answers;
    const sensors = [...new Set([...a.powerSensors, ...a.fromSwitches.in_service_sensors])];
    if (sensors.length === ONE_SENSOR) return readingOf(this.hass.states, sensors[0]);
    const readings = sensors.map((entityId) => Number(this.hass.states[entityId]?.state)).filter(Number.isFinite);
    if (!readings.length) return NO_READING;
    const total = readings.reduce((sum, watts) => sum + watts, 0);
    return `${Math.round(total * TENTHS) / TENTHS} W`;
  }

  // "Power readings from Plug 04 power, Plug 05 power, now 2.4 W."
  powerSource() {
    const sensors = everySensor(this.answers);
    if (!sensors.length) return null;
    this.liveWatts = make("b", { text: this.wattsNow() });
    return make("p", { className: "source" }, [
      document.createTextNode(`Power readings from ${sensors.map((entityId) => this.friendlyName(entityId)).join(", ")}, now `),
      this.liveWatts,
      document.createTextNode("."),
    ]);
  }

  // Home Assistant's own icon picker, with search; a plain text box where it isn't loaded.
  iconField() {
    const a = this.answers;
    if (customElements.get(ICON_PICKER)) {
      const picker = make(ICON_PICKER, { attributes: { id: "icon" } });
      Object.assign(picker, { hass: this.hass, value: a.icon });
      picker.addEventListener("value-changed", (event) => { a.icon = event.detail.value || ""; });
      return picker;
    }
    return make("input", { className: "text", attributes: { id: "icon", value: a.icon, placeholder: "mdi:string-lights", autocomplete: "off" },
      on: { input: (event) => { a.icon = event.target.value.trim(); } } });
  }

  // An empty box, or a number that's too low or too high, is never an answer: Next says so, below the box.
  numberField(key, changed) {
    const { id, highest } = NUMBERS[key];
    const wrong = this.askNumbersAgain && key in this.mistyped;
    return make("input", {
      className: "number",
      attributes: {
        id, type: "number", min: "0", max: String(highest), step: "1", value: String(this.mistyped[key] ?? this.answers[key]), inputmode: "numeric",
        "aria-invalid": wrong ? "true" : null, "aria-describedby": wrong ? `${id}-problem` : null,
      },
      on: { input: ({ target }) => {
        const number = Number(target.value);
        if (target.value === "" || number < 0 || number > highest) this.mistyped[key] = target.value; // "" also for letters
        else {
          delete this.mistyped[key];
          this.answers[key] = number;
          target.removeAttribute("aria-invalid");
          target.removeAttribute("aria-describedby");
          this.element.querySelector(`#${id}-problem`)?.remove();
        }
        changed();
      } },
    });
  }

  numberProblem(key) {
    if (!this.askNumbersAgain || !(key in this.mistyped)) return null;
    const { id, problem } = NUMBERS[key];
    const box = problemBox(problem);
    box.id = `${id}-problem`;
    return box;
  }
}
