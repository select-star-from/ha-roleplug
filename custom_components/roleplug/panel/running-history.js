/*
 * What an appliance really drew these last days, and what to count as running.
 *
 * WHAT THIS DOES
 *     Shows the past power as a graph, with the suggested line in it and, underneath, when
 *     Running would have been on. In words: what it draws idle and working, and how often it
 *     would have run. "Use these numbers" fills them in; nothing is saved until Next and Save.
 *     Without a suggestion it says why, and still shows the graph if there is any power to show.
 *     The period can be shorter, for a plug that was moved from another appliance.
 *     Pointing at the graph says what it shows there.
 * READS
 *     "roleplug/suggest_running" (panel_api.py): Home Assistant's history of the power sensors.
 * WRITES
 *     Nothing. "Use these numbers" calls back.
 */

import { make, problemBox, whatFailed } from "./page-parts.js";
import { DASHES, GRAPH_HEIGHT, line, ROW_HEIGHT, strip, svgElement } from "./running-demo.js";

const SUGGEST_RUNNING = "roleplug/suggest_running";
const PERIODS = [10, 3, 1]; // days. Home Assistant keeps about 10
const ONE = 1;
const TOP_MARGIN = 1.05; // the highest reading stays clear of the edge
const NARROWEST_RUN = 1; // steps: a run of minutes still shows in ten days
const SECONDS_PER_MINUTE = 60;
const MINUTES_PER_HOUR = 60;
const SMALL_WATTS = 10; // below this, the decimal matters
const TENTHS = 10;
const MILLISECONDS_PER_SECOND = 1000;
const WHY_NOT = {
  not_enough_history: "Home Assistant doesn't have enough of its past power yet for a suggestion. Use it as usual for a few days, then look again with Change next to Running.",
  no_clear_gap: "No suggestion: there's no clear difference in its past power between idle and working.",
};

export class RunningHistory {
  /*
   * sensors  the power sensors to look at
   * numbers  () => the numbers filled in now: { aboveWatts, forSeconds, stoppedForSeconds }
   * use      (numbers) => fill in these
   */
  constructor(hass, sensors, { numbers, use }) {
    this.hass = hass;
    this.sensors = sensors;
    this.numbers = numbers;
    this.use = use;
    this.days = PERIODS[0];
    this.found = null;
    this.problem = "";
    this.useButton = null;
    this.element = make("div", { className: "demo history" });
    this.look();
  }

  async look() {
    const { days } = this;
    this.found = null;
    this.problem = "";
    this.draw();
    let found = null;
    let problem = "";
    try {
      found = await this.hass.callWS({ type: SUGGEST_RUNNING, power_sensors: this.sensors, days });
    } catch (error) {
      problem = whatFailed("Couldn't look up its past power", error);
    }
    if (days !== this.days) return; // another period was chosen meanwhile
    this.found = found;
    this.problem = problem;
    this.draw();
  }

  draw() {
    const period = make("select", {
      attributes: { "aria-label": "Period to look at" },
      on: { change: (event) => { this.days = Number(event.target.value); this.look(); } },
    }, PERIODS.map((days) => make("option", { text: `Last ${daysInWords(days)}`, attributes: { value: days, selected: days === this.days } })));
    this.useButton = null;
    const { found } = this;
    const suggestion = found && found.suggestion;
    // The select itself stays, so choosing a period doesn't lose a keyboard user's place.
    if (!this.top) {
      this.top = make("div", { className: "top" }, [make("b", { text: "Its power so far" }), period]);
      this.below = make("div");
      this.element.append(this.top, this.below);
    }
    this.below.replaceChildren(...[
      this.problem ? problemBox(this.problem) : null,
      !found && !this.problem ? make("p", { className: "hint", text: "Looking at its power so far…" }) : null,
      found && found.watts.some((watts) => watts !== null) ? this.graph(found) : null,
      suggestion ? this.inWords(suggestion) : null,
      found && !suggestion ? make("p", { text: WHY_NOT[found.why_not] || found.why_not }) : null,
      make("p", { className: "hint", text: "Was this plug moved from something else? Choose a period since then." }),
    ].filter(Boolean));
  }

  // The numbers were changed by hand or filled in.
  numbersChanged() {
    if (this.useButton) this.useButton.replaceWith(this.useButton = this.makeUseButton(this.found.suggestion));
  }

  inWords(suggestion) {
    const { running_above_watts: above, running_for_seconds: runningFor, stopped_for_seconds: stoppedFor, runs } = suggestion;
    const times = runs.length === ONE ? "once" : `${runs.length} times`;
    const usually = runs.length === ONE ? "for" : "usually for";
    this.useButton = this.makeUseButton(suggestion);
    return make("div", {}, [
      make("p", {}, [
        make("b", { text: `Suggested: running above ${above} W for ${runningFor} seconds, stopped after ${stoppedFor} seconds below that.` }),
      ]),
      make("p", { text: `Idle, it draws about ${roundWatts(suggestion.idle_watts)} W, working about ${roundWatts(suggestion.working_watts)} W. With these numbers it would have run ${times}, ${usually} about ${inTime(middleLength(runs))}.` }),
      this.useButton,
    ]);
  }

  makeUseButton(suggestion) {
    const suggested = { aboveWatts: suggestion.running_above_watts, forSeconds: suggestion.running_for_seconds, stoppedForSeconds: suggestion.stopped_for_seconds };
    const now = this.numbers();
    if (Object.entries(suggested).every(([key, value]) => now[key] === value)) return make("p", { className: "hint", text: "These are the numbers filled in now." });
    return make("div", { className: "rest" }, [
      make("button", { className: "plain", text: "Use these numbers", attributes: { type: "button" }, on: { click: () => this.use(suggested) } }),
    ]);
  }

  // ── The graph ──────────────────────────────────────────────────────────
  graph(found) {
    const { start, end, watts, suggestion } = found;
    const known = watts.filter((each) => each !== null);
    const highest = Math.max(...known);
    const top = Math.max(highest, suggestion ? suggestion.running_above_watts : 0, ONE) * TOP_MARGIN;
    // By square root: 3 and 40 watts would look the same beside 2000.
    const y = (value) => GRAPH_HEIGHT * (1 - Math.sqrt(Math.max(0, value) / top));
    const stepOf = (time) => ((time - start) / (end - start)) * watts.length;
    const power = strip(watts.length, GRAPH_HEIGHT);
    power.append(svgElement("path", { d: outline(watts, y), fill: "var(--primary-color)" }));
    const rows = [{ label: "Power", svg: power }];
    if (suggestion) {
      const lineY = y(suggestion.running_above_watts);
      power.append(line({ x1: 0, x2: watts.length, y1: lineY, y2: lineY, stroke: "var(--error-color)", "stroke-dasharray": DASHES }));
      const running = strip(watts.length, ROW_HEIGHT);
      running.append(svgElement("rect", { width: watts.length, height: ROW_HEIGHT, fill: "var(--divider-color)" }));
      for (const [from, until] of suggestion.runs) {
        running.append(svgElement("rect", { x: stepOf(from), width: Math.max(NARROWEST_RUN, stepOf(until) - stepOf(from)), height: ROW_HEIGHT, fill: "var(--primary-color)" }));
      }
      rows.push({ label: "Running", svg: running });
    }
    const summary = `Its power over the last ${daysInWords(this.days)}, at most ${roundWatts(highest)} watts.`;
    const now = make("p", { className: "now", text: `At most ${roundWatts(highest)} W. Low power is drawn taller than it is, so it shows.` });
    const usual = now.textContent;
    const picture = make("div", {
      className: "picture",
      attributes: { role: "img", "aria-label": summary },
      on: {
        pointermove: (event) => { now.textContent = this.whatIsAt(event, power, found) || usual; },
        pointerleave: () => { now.textContent = usual; },
      },
    }, [
      ...rows.flatMap(({ label, svg }) => [make("span", { className: "label", text: label }), svg]),
      make("span", { className: "label", attributes: { "aria-hidden": "true" } }),
      make("span", { className: "label ends" }, [make("span", { text: `${daysInWords(this.days)} ago` }), make("span", { text: "Now" })]),
    ]);
    return make("div", {}, [
      picture,
      suggestion ? make("p", { className: "key" }, [make("i"), make("span", { text: `Suggested line: ${suggestion.running_above_watts} W` })]) : null,
      now,
    ]);
  }

  // "Dec 20, 2:00 PM: up to 230 W, running"
  whatIsAt(event, svg, { start, end, watts, suggestion }) {
    const box = svg.getBoundingClientRect();
    const step = Math.floor(((event.clientX - box.left) / box.width) * watts.length);
    if (step < 0 || step >= watts.length) return "";
    const length = (end - start) / watts.length;
    const from = start + step * length;
    const when = new Date(from * MILLISECONDS_PER_SECOND).toLocaleString(this.hass.locale?.language, { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
    if (watts[step] === null) return `${when}: no reading`;
    const running = suggestion && suggestion.runs.some(([began, ended]) => began < from + length && ended > from);
    return `${when}: up to ${roundWatts(watts[step])} W${running ? ", running" : ""}`;
  }
}

// ── In words ───────────────────────────────────────────────────────────────
function daysInWords(days) {
  return days === ONE ? "day" : `${days} days`;
}

function roundWatts(watts) {
  return watts < SMALL_WATTS ? Math.round(watts * TENTHS) / TENTHS : Math.round(watts);
}

function middleLength(runs) {
  const lengths = runs.map(([from, until]) => until - from).sort((one, other) => one - other);
  return lengths[Math.floor(lengths.length / 2)];
}

// "40 seconds", "12 min", "1 h 47 min"
function inTime(seconds) {
  if (seconds < SECONDS_PER_MINUTE) return `${Math.round(seconds)} seconds`;
  const minutes = Math.round(seconds / SECONDS_PER_MINUTE);
  if (minutes < MINUTES_PER_HOUR) return `${minutes} min`;
  const rest = minutes % MINUTES_PER_HOUR;
  return `${Math.floor(minutes / MINUTES_PER_HOUR)} h${rest ? ` ${rest} min` : ""}`;
}

// The highest power in each step, filled down to 0. A step without a reading stays empty.
function outline(watts, y) {
  return watts.map((each, step) => (each === null ? "" : `M${step},${GRAPH_HEIGHT}V${y(each)}h1V${GRAPH_HEIGHT}Z`)).join("");
}
