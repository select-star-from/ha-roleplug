/*
 * A small moving picture that shows the difference between "switched on" and "running".
 *
 * WHAT THIS DOES
 *     Plays an example afternoon of a dehumidifier-style appliance, named after the
 *     switch being added:
 *         top row     its power draw, with the "counts as running" line
 *         middle row  Switched on: all afternoon
 *         bottom row  Running: on only while it's actually working
 *     A marker moves along, and the line underneath says what's happening at that
 *     moment, including the brief start-up spike that doesn't count.
 *     Runs by the same rule RolePlug uses (power_monitoring.py): above the line,
 *     for long enough. With reduced motion turned on, it holds still.
 * READS / WRITES
 *     Nothing. The example is made up; nothing here touches a real plug.
 */

const SVG = "http://www.w3.org/2000/svg";

// The example: one afternoon, in made-up units of time.
const EXAMPLE_RULE = { aboveWatts: 20, forUnits: 5 };
const EXAMPLE = [
  { length: 10, watts: 0, switchedOn: false },
  { length: 3, watts: 85, switchedOn: true }, // start-up spike: too short to count
  { length: 22, watts: 3, switchedOn: true },
  { length: 40, watts: 310, switchedOn: true },
  { length: 26, watts: 3, switchedOn: true },
  { length: 34, watts: 290, switchedOn: true },
  { length: 17, watts: 3, switchedOn: true },
  { length: 10, watts: 0, switchedOn: false },
];
const TOTAL_LENGTH = EXAMPLE.reduce((sum, part) => sum + part.length, 0);
const TOP_OF_GRAPH_WATTS = 450;
// Leaves room above the tallest reading for the key to the dashed line.

// Drawing sizes, in the picture's own units.
const WIDTH = 600;
const LABELS_WIDTH = 112;
const GRAPH_TOP = 6;
const GRAPH_HEIGHT = 84;
const ROW_HEIGHT = 16;
const SWITCH_ROW_TOP = GRAPH_TOP + GRAPH_HEIGHT + 16;
const RUNNING_ROW_TOP = SWITCH_ROW_TOP + ROW_HEIGHT + 12;
const HEIGHT = RUNNING_ROW_TOP + ROW_HEIGHT + 6;
const LABEL_BASELINE_OFFSET = 12;
const DIMMED = 0.45;
const KEY_TOP = GRAPH_TOP + 12;
const KEY_LINE_LENGTH = 24;
const KEY_GAP = 6;
const KEY_WIDTH = 230; // the key's dashes and words together, at its font size
const KEY_LEFT = WIDTH - KEY_WIDTH;

const SECONDS_FOR_ONE_PLAY = 14;
const MILLISECONDS_PER_SECOND = 1000;

export function makeRunningDemo(name) {
  const moments = workOutEachMoment();
  const svg = svgElement("svg", { viewBox: `0 0 ${WIDTH} ${HEIGHT}`, role: "img",
    "aria-label": `Example: ${name} is switched on all afternoon, but only running while its power is above ${EXAMPLE_RULE.aboveWatts} watts.` });

  drawGraph(svg, moments);
  drawRow(svg, SWITCH_ROW_TOP, "Switched on", moments, (moment) => moment.switchedOn, "var(--secondary-text-color)", DIMMED);
  drawRow(svg, RUNNING_ROW_TOP, "Running", moments, (moment) => moment.running, "var(--primary-color)", 1);

  const marker = svgElement("line", { y1: GRAPH_TOP, y2: HEIGHT, stroke: "var(--primary-text-color)", "stroke-width": 1.5 });
  svg.append(marker);

  const now = document.createElement("p");
  now.className = "now";
  now.setAttribute("aria-live", "off");

  const element = document.createElement("div");
  element.className = "demo";
  element.append(svg, now);

  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const show = (unit) => {
    const moment = moments[Math.min(Math.floor(unit), moments.length - 1)];
    const x = xOf(unit);
    marker.setAttribute("x1", x);
    marker.setAttribute("x2", x);
    describeMoment(now, moment);
  };
  if (reducedMotion) {
    show(EXAMPLE[0].length + EXAMPLE[1].length + EXAMPLE[2].length + EXAMPLE[3].length / 2);
    return element;
  }
  const started = performance.now();
  const play = (time) => {
    if (!element.isConnected && performance.now() - started > MILLISECONDS_PER_SECOND) return; // page moved on
    const fraction = ((time - started) / (SECONDS_FOR_ONE_PLAY * MILLISECONDS_PER_SECOND)) % 1;
    show(fraction * TOTAL_LENGTH);
    requestAnimationFrame(play);
  };
  requestAnimationFrame(play);
  return element;
}

// Each unit of the example, and whether it counts as running by the rule.
function workOutEachMoment() {
  const moments = [];
  for (const part of EXAMPLE) {
    const aboveTheLine = part.watts > EXAMPLE_RULE.aboveWatts;
    for (let unit = 0; unit < part.length; unit++) {
      const lastedLongEnough = unit >= EXAMPLE_RULE.forUnits;
      moments.push({
        watts: part.watts,
        switchedOn: part.switchedOn,
        aboveTheLine,
        running: aboveTheLine && lastedLongEnough,
        tooShortToCount: aboveTheLine && part.length < EXAMPLE_RULE.forUnits,
      });
    }
  }
  return moments;
}

function describeMoment(line, moment) {
  line.replaceChildren();
  const bold = (text) => { const b = document.createElement("b"); b.textContent = text; return b; };
  if (!moment.switchedOn) {
    line.append("Switched off · 0 W · Running: ", bold("off"));
  } else if (moment.tooShortToCount) {
    line.append(`Switched on · a brief spike to ${moment.watts} W · Running: `, bold("off"), " (too short to count)");
  } else if (moment.aboveTheLine && !moment.running) {
    line.append(`Switched on · ${moment.watts} W · Running: `, bold("off"), ` until it lasts ${EXAMPLE_RULE.forUnits} seconds`);
  } else if (moment.running) {
    line.append(`Switched on · ${moment.watts} W · Running: `, bold("on"));
  } else {
    line.append(`Switched on · ${moment.watts} W, idle · Running: `, bold("off"));
  }
}

// ── Drawing ────────────────────────────────────────────────────────────────
function xOf(unit) {
  return LABELS_WIDTH + (unit / TOTAL_LENGTH) * (WIDTH - LABELS_WIDTH);
}

function yOf(watts) {
  return GRAPH_TOP + GRAPH_HEIGHT - (Math.min(watts, TOP_OF_GRAPH_WATTS) / TOP_OF_GRAPH_WATTS) * GRAPH_HEIGHT;
}

function drawGraph(svg, moments) {
  svg.append(label("Power", GRAPH_TOP + GRAPH_HEIGHT / 2));
  const points = moments.flatMap((moment, unit) => [`${xOf(unit)},${yOf(moment.watts)}`, `${xOf(unit + 1)},${yOf(moment.watts)}`]);
  svg.append(svgElement("polyline", { points: points.join(" "), fill: "none", stroke: "var(--primary-color)", "stroke-width": 2 }));
  const lineY = yOf(EXAMPLE_RULE.aboveWatts);
  svg.append(svgElement("line", { x1: LABELS_WIDTH, x2: WIDTH, y1: lineY, y2: lineY, stroke: "var(--error-color)", "stroke-dasharray": "4 4" }));
  // The key, above the readings: "- - - counts as running above 20 W"
  svg.append(svgElement("line", { x1: KEY_LEFT, x2: KEY_LEFT + KEY_LINE_LENGTH, y1: KEY_TOP - 4, y2: KEY_TOP - 4, stroke: "var(--error-color)", "stroke-dasharray": "4 4" }));
  const keyText = svgElement("text", { x: KEY_LEFT + KEY_LINE_LENGTH + KEY_GAP, y: KEY_TOP, "font-size": 12, fill: "var(--error-color)" });
  keyText.textContent = `counts as running above ${EXAMPLE_RULE.aboveWatts} W`;
  svg.append(keyText);
}

function drawRow(svg, top, title, moments, isOn, colour, opacity) {
  svg.append(label(title, top + ROW_HEIGHT / 2));
  svg.append(svgElement("rect", { x: LABELS_WIDTH, y: top, width: WIDTH - LABELS_WIDTH, height: ROW_HEIGHT, rx: 3, fill: "var(--divider-color)" }));
  let start = null;
  moments.forEach((moment, unit) => {
    if (isOn(moment) && start === null) start = unit;
    const endsHere = start !== null && (!isOn(moment) || unit === moments.length - 1);
    if (endsHere) {
      const end = isOn(moment) ? unit + 1 : unit;
      svg.append(svgElement("rect", { x: xOf(start), y: top, width: xOf(end) - xOf(start), height: ROW_HEIGHT, rx: 3, fill: colour, opacity }));
      start = null;
    }
  });
}

function label(text, middleY) {
  const element = svgElement("text", { x: 0, y: middleY + LABEL_BASELINE_OFFSET / 2 - 1, "font-size": 13, fill: "var(--secondary-text-color)" });
  element.textContent = text;
  return element;
}

function svgElement(tag, attributes) {
  const element = document.createElementNS(SVG, tag);
  for (const [name, value] of Object.entries(attributes)) element.setAttribute(name, value);
  return element;
}
