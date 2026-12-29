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
 *     running-history.js draws an appliance's real power with the same parts.
 * READS / WRITES
 *     Nothing. The example is made up; nothing here touches a real plug.
 */

import { make } from "./page-parts.js";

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
const TOP_OF_GRAPH_WATTS = 340; // just above the tallest reading

// Drawing sizes. Across, one step is one unit of the example, stretched to the width there is.
// Down, it's pixels. The labels and the key are ordinary text beside the drawing, so they never shrink with it.
export const GRAPH_HEIGHT = 72;
export const ROW_HEIGHT = 16;
const GRAPH_LINE_WIDTH = 2;
const MARKER_WIDTH = 2;
export const DASHES = "4 4";
const DIMMED = 0.45;

const SECONDS_FOR_ONE_PLAY = 14;
const MILLISECONDS_PER_SECOND = 1000;

export function makeRunningDemo(name) {
  const moments = workOutEachMoment();
  const rows = [
    { label: "Power", svg: drawGraph(moments) },
    { label: "Switched on", svg: drawRow(moments, (moment) => moment.switchedOn, "var(--secondary-text-color)", DIMMED) },
    { label: "Running", svg: drawRow(moments, (moment) => moment.running, "var(--primary-color)", 1) },
  ];
  const markers = rows.map(({ svg }) => {
    const marker = line({ y1: 0, y2: "100%", stroke: "var(--primary-text-color)", "stroke-width": MARKER_WIDTH });
    svg.append(marker);
    return marker;
  });
  const picture = make("div", {
    className: "picture",
    attributes: {
      role: "img",
      "aria-label": `Example: ${name} is switched on all afternoon, but only running while its power is above ${EXAMPLE_RULE.aboveWatts} watts.`,
    },
  }, rows.flatMap(({ label, svg }) => [make("span", { className: "label", text: label }), svg]));
  const now = make("p", { className: "now", attributes: { "aria-live": "off" } });
  const element = make("div", { className: "demo" }, [
    picture,
    make("p", { className: "key" }, [make("i"), make("span", { text: `Counts as running above ${EXAMPLE_RULE.aboveWatts} W` })]),
    now,
  ]);

  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const show = (unit) => {
    const moment = moments[Math.min(Math.floor(unit), moments.length - 1)];
    for (const marker of markers) {
      marker.setAttribute("x1", unit);
      marker.setAttribute("x2", unit);
    }
    describeMoment(now, moment);
  };
  if (reducedMotion) {
    show(EXAMPLE[0].length + EXAMPLE[1].length + EXAMPLE[2].length + EXAMPLE[3].length / 2);
    return element;
  }
  const started = performance.now();
  const play = (time) => {
    if (!element.isConnected && performance.now() - started > MILLISECONDS_PER_SECOND) return; // page moved on
    // The first frame's time can be from just before we started.
    const fraction = (Math.max(0, time - started) / (SECONDS_FOR_ONE_PLAY * MILLISECONDS_PER_SECOND)) % 1;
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

function describeMoment(sentence, moment) {
  sentence.replaceChildren();
  const bold = (text) => { const b = document.createElement("b"); b.textContent = text; return b; };
  if (!moment.switchedOn) {
    sentence.append("Switched off · 0 W · Running: ", bold("off"));
  } else if (moment.tooShortToCount) {
    sentence.append(`Switched on · a brief spike to ${moment.watts} W · Running: `, bold("off"), " (too short to count)");
  } else if (moment.aboveTheLine && !moment.running) {
    sentence.append(`Switched on · ${moment.watts} W · Running: `, bold("off"), ` until it lasts ${EXAMPLE_RULE.forUnits} seconds`);
  } else if (moment.running) {
    sentence.append(`Switched on · ${moment.watts} W · Running: `, bold("on"));
  } else {
    sentence.append(`Switched on · ${moment.watts} W, idle · Running: `, bold("off"));
  }
}

// ── Drawing ────────────────────────────────────────────────────────────────
function yOf(watts) {
  return GRAPH_HEIGHT - (watts / TOP_OF_GRAPH_WATTS) * GRAPH_HEIGHT;
}

// An empty strip as wide as the card. Stretching it doesn't thicken its lines (see line and drawGraph).
export function strip(length, height) {
  return svgElement("svg", { viewBox: `0 0 ${length} ${height}`, height, preserveAspectRatio: "none" });
}

export function line(attributes) {
  return svgElement("line", { "vector-effect": "non-scaling-stroke", ...attributes });
}

function drawGraph(moments) {
  const svg = strip(TOTAL_LENGTH, GRAPH_HEIGHT);
  const points = moments.flatMap((moment, unit) => [`${unit},${yOf(moment.watts)}`, `${unit + 1},${yOf(moment.watts)}`]);
  const ruleY = yOf(EXAMPLE_RULE.aboveWatts);
  svg.append(
    svgElement("polyline", { points: points.join(" "), fill: "none", stroke: "var(--primary-color)", "stroke-width": GRAPH_LINE_WIDTH, "vector-effect": "non-scaling-stroke" }),
    line({ x1: 0, x2: TOTAL_LENGTH, y1: ruleY, y2: ruleY, stroke: "var(--error-color)", "stroke-dasharray": DASHES }),
  );
  return svg;
}

// A bar for each stretch of time when isOn is true.
function drawRow(moments, isOn, color, opacity) {
  const svg = strip(TOTAL_LENGTH, ROW_HEIGHT);
  svg.append(svgElement("rect", { width: TOTAL_LENGTH, height: ROW_HEIGHT, fill: "var(--divider-color)" }));
  let start = null;
  moments.forEach((moment, unit) => {
    if (isOn(moment) && start === null) start = unit;
    const endsHere = start !== null && (!isOn(moment) || unit === moments.length - 1);
    if (endsHere) {
      const end = isOn(moment) ? unit + 1 : unit;
      svg.append(svgElement("rect", { x: start, width: end - start, height: ROW_HEIGHT, fill: color, opacity }));
      start = null;
    }
  });
  return svg;
}

export function svgElement(tag, attributes) {
  const element = document.createElementNS(SVG, tag);
  for (const [name, value] of Object.entries(attributes)) element.setAttribute(name, value);
  return element;
}
