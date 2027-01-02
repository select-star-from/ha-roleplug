/*
 * Small building blocks every part of the RolePlug page uses.
 *
 * WHAT THIS DOES
 *     make(): builds one element. Text always goes in as text, never as HTML,
 *         so a switch called "<b>Pump</b>" shows exactly that.
 *     iconOnly(), iconLink(), infoButton(): the round icon buttons.
 *     keepFocus(), focusHeading(): redraw without losing a keyboard user's place.
 *     oneAtATime(): saves or deletes once, however often the button is pressed.
 *     nothingHere(): what an empty list says.
 *     loading(): says it's loading, if that takes a moment.
 *     problemBox(), couldntLoad(): what went wrong, with Try again where that can help.
 *     byName(): sorts names the way Home Assistant does, Plug 2 before Plug 10.
 *     isOutOfService(), inServiceFirst(): for lists of virtual switches; states are Home Assistant's.
 *     readingOf(): what a sensor says now, with its unit.
 *     listNames(): "Tree, Porch Lights, and Garden".
 *     goTo(): moves to another Home Assistant page without reloading.
 *     STYLE: the look, from Home Assistant's own sizes and theme colours. The rules are in DESIGN.md.
 * READS / WRITES
 *     Nothing.
 */

// A sentence with a name in bold: say`Couldn't read ${inBold(item.name)}`. Goes wherever make takes a text.
// Names are often whole phrases, which read as part of the sentence.
class Sentence {
  constructor(pieces) {
    this.pieces = pieces;
  }
}

export const inBold = (name) => new Sentence([make("b", { text: name })]);

export function say(texts, ...values) {
  return new Sentence(texts.flatMap((text, i) => {
    const value = values[i] ?? "";
    return [text, ...(value instanceof Sentence ? value.pieces : [String(value)])];
  }));
}

export function make(tag, { className, text, attributes, on } = {}, children = []) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (text instanceof Sentence) element.append(...text.pieces.map((piece) => (typeof piece === "string" ? piece : piece.cloneNode(true))));
  else if (text !== undefined && text !== null) element.textContent = text;
  for (const [name, value] of Object.entries(attributes || {})) {
    if (value === false || value === undefined || value === null) continue;
    element.setAttribute(name, value === true ? "" : value);
  }
  for (const [event, handler] of Object.entries(on || {})) element.addEventListener(event, handler);
  for (const child of children) if (child) element.append(child);
  return element;
}

// "Tree", "Tree and Porch Lights", "Tree, Porch Lights, and Garden". Names in bold stay bold.
export function listNames(names) {
  const and = names.length > TWO_NAMES ? ", and " : " and ";
  if (names.some((name) => name instanceof Sentence)) {
    return names.reduce((list, name, i) => (i === names.length - 1 ? say`${list}${and}${name}` : say`${list}, ${name}`));
  }
  return names.length > ONE_NAME ? `${names.slice(0, -1).join(", ")}${and}${names[names.length - 1]}` : names.join("");
}

const PLURALS = { plug: "plugs", "virtual switch": "virtual switches" };
const MOST_IN_A_SENTENCE = 3;

// "the plug Porch outlet" or "the plugs Tree and Porch outlet", names in bold. the: "The" to start a sentence.
export function named(kind, names, the = "the") {
  return say`${the} ${names.length === ONE_NAME ? kind : PLURALS[kind]} ${listNames(names.map(inBold))}`;
}

// A sentence about them: tell gets who it's about. With more than three it says how many, and they're listed below it.
export function aboutNames(kind, names, tell, the = "the") {
  if (names.length <= MOST_IN_A_SENTENCE) return [make("span", { text: tell(named(kind, names, the)) })];
  const these = `${the === "the" ? "these" : "These"} ${names.length} ${PLURALS[kind]}`;
  return [
    make("span", { text: tell(these) }),
    make("div", { className: "names-below" }, scrollingList(these, names.map((name) => make("div", { text: name })))),
  ];
}

export function goTo(path) {
  history.pushState(null, "", path);
  window.dispatchEvent(new CustomEvent("location-changed"));
}

const NAME_ORDER = new Intl.Collator(undefined, { numeric: true, sensitivity: "accent" });

export function byName(first, second) {
  return NAME_ORDER.compare(first, second);
}

export function isOutOfService(virtualSwitch, states) {
  return states[virtualSwitch.in_service_entity_id]?.state === "off";
}

// Home Assistant gives the page every state again whenever anything in the home changes, in a busy one several times a
// second. Only redraw when one of these did: redrawing can undo a tap or stop a scroll.
export function anyChanged(entityIds, before, now) {
  return entityIds.some((entityId) => before[entityId] !== now[entityId]);
}

// What a tab is for, a sentence on each line. The tab already shows its name, so the heading is only for screen readers.
export function aboutTab(name, sentences) {
  return make("div", { className: "about-tab" }, [make("h2", { text: name }), ...sentences.map((text) => make("p", { className: "hint", text }))]);
}

// Each part by name.
export function inServiceFirst(switches, states) {
  return [...switches].sort((first, second) =>
    isOutOfService(first, states) - isOutOfService(second, states) || byName(first.name, second.name));
}

// "2.4 W". "unavailable" and "unknown" are Home Assistant's words for a sensor that has nothing to say.
export const NO_READING = "no reading";

export function readingOf(states, entityId) {
  const sensor = states[entityId];
  if (!sensor || ["unavailable", "unknown"].includes(sensor.state)) return NO_READING;
  return `${sensor.state} ${sensor.attributes.unit_of_measurement || ""}`.trim();
}

// Whether a light says it can dim. Every way it can be lit but these two has a brightness. Home Assistant
// keeps this while the light is offline, and for a group it's whether anything in it can.
const CANNOT_DIM = ["onoff", "unknown"];

export function canDim(states, entityId) {
  return (states[entityId]?.attributes.supported_color_modes || []).some((mode) => !CANNOT_DIM.includes(mode));
}

const ONE_NAME = 1;
const TWO_NAMES = 2;
const INFO_ICON = "mdi:information-outline";
const PROBLEM_ICON = "mdi:alert-circle-outline";

// A Material Design icon, such as "mdi:close".
export function makeIcon(name) {
  const icon = make("ha-icon", { attributes: { "aria-hidden": "true" } });
  icon.icon = name;
  return icon;
}

// A round button showing only an icon. label: what screen readers say, and what shows when a mouse rests on the button.
export function iconOnly(iconName, label, onClick, { className = "", attributes = {} } = {}) {
  return make("button", {
    className: `icon-only ${className}`,
    attributes: { type: "button", "aria-label": label, title: label, ...attributes },
    on: { click: onClick },
  }, [makeIcon(iconName)]);
}

// The same, to go to another page. A real link, so it can be opened in a new tab.
export function iconLink(iconName, label, address) {
  return make("a", {
    className: "icon-only",
    attributes: { href: address, "aria-label": label, title: label },
    on: { click: (event) => {
      if (event.ctrlKey || event.metaKey || event.shiftKey) return;
      event.preventDefault();
      goTo(address);
    } },
  }, [makeIcon(iconName)]);
}

// "Couldn't save Pump: Connection lost." couldnt: what failed, without the period.
// Home Assistant's errors have a message, except when the connection drops: then it's one level down.
// What the Energy dashboard counts twice (energy_dashboard.py). A bonus: without an answer, the page works as usual.
export async function loadCountedTwice(hass) {
  try {
    return (await hass.callWS({ type: "roleplug/energy_counted_twice" })).counted_twice;
  } catch {
    return [];
  }
}

export function whatFailed(couldnt, error) {
  const reason = error.message || (error.error && error.error.message) || "Home Assistant didn't say why";
  const because = `: ${reason.replace(/\.$/, "")}.`;
  return couldnt instanceof Sentence ? say`${couldnt}${because}` : couldnt + because;
}

// For something that saves or deletes: a second press while the first is still busy does nothing, and the button looks
// busy. view: what has the button in its element.
export async function oneAtATime(view, action) {
  if (view.busy) return;
  view.busy = true;
  const buttons = [...view.element.querySelectorAll("button.main")];
  for (const button of buttons) button.setAttribute("aria-busy", "true");
  try {
    await action();
  } finally {
    view.busy = false;
    for (const button of buttons) button.removeAttribute("aria-busy");
  }
}

// What an empty list says instead. text: a sentence below the heading. button: what to do about it.
export function nothingHere(heading, { text = null, button = null } = {}) {
  return make("div", { className: "message" }, [make("h2", { text: heading }), text ? make("p", { text }) : null, button]);
}

// Says so only when it takes longer than half a second (STYLE), or it would flash.
export function loading(className = "hint") {
  return make("p", { className: `${className} loading`, text: "Loading…" });
}

// Says what went wrong. Screen readers say it right away, and again each time it's drawn.
// said: it's been on screen before, so only show it.
// tryAgain: for something that couldn't be loaded, what loads it again.
export function problemBox(text, { said = false, tryAgain = null } = {}) {
  return make("div", { className: "problem" }, [
    makeIcon(PROBLEM_ICON),
    make("span", { text, attributes: { role: said ? null : "alert" } }),
    tryAgain ? make("button", { className: "plain", text: "Try again", attributes: { type: "button" }, on: { click: tryAgain } }) : null,
  ]);
}

// When a whole view couldn't be loaded. Without the button if it's gone: trying again wouldn't help.
const GONE = "not_found";
export function couldntLoad(what, error, tryAgain) {
  return problemBox(whatFailed(`Couldn't load ${what}`, error), { tryAgain: error.code === GONE ? null : tryAgain });
}

// Before a redraw that puts back parts as they are: what's in them has been said.
export function alreadySaid(area) {
  for (const box of area.querySelectorAll('[role="alert"]')) box.removeAttribute("role");
}

// The round button beside a label that opens its explanation. Home Assistant's own help icon,
// so it looks the same in every font. open: whether the explanation is showing now.
export function infoButton(label, open, toggle) {
  return iconOnly(INFO_ICON, `About ${label}`, toggle, { className: "info", attributes: { "aria-expanded": String(open) } });
}

// Redrawing replaces every element, which would drop a keyboard user's focus back to the top of the
// page. This puts it back on the same control. If that's gone, it goes to the heading above it, where
// pressing Enter again does nothing: never to another control, which could switch or delete something.
// to: the name of the control to go to instead, such as the one that opened what's now closed.
const CONTROLS = "button, a[href], input, select, .scroll-list";
const HEADINGS = "h2:not(.about-tab > h2), h3"; // not a tab's own, which doesn't show

// data-control: for a control whose words change, or that shares them with another.
export const nameOfControl = (control) => control.dataset.control || control.getAttribute("aria-label") || control.id || control.textContent;

export function keepFocus(area, change, { to = null } = {}) {
  const redraw = () => keepPlace(change);
  const root = area.getRootNode();
  const focused = root.activeElement;
  if (!area.contains(focused)) return redraw();
  const name = to ?? nameOfControl(focused);
  const allNamed = () => [...area.querySelectorAll(CONTROLS)].filter((control) => nameOfControl(control) === name);
  const which = Math.max(0, allNamed().indexOf(focused));
  const heading = headingAbove(focused)?.textContent;
  redraw();
  if (root.activeElement === focused && to === null) return;
  const again = to === null && focused.isConnected ? focused : allNamed()[which];
  if (again) again.focus({ preventScroll: true });
  else focusHeading(area, heading);
}

// Safari, so every browser on an iPhone and the Home Assistant app there, goes back to the top of the page after a
// redraw, unless it's asked right away how far the page is scrolled.
function keepPlace(redraw) {
  const page = document.scrollingElement;
  const top = page.scrollTop;
  redraw();
  if (page.scrollTop !== top) page.scrollTop = top;
}

function headingAbove(element) {
  for (let box = element; box; box = box.parentElement) {
    const heading = box.matches(HEADINGS) ? box : box.querySelector(HEADINGS);
    if (heading) return heading;
  }
  return null;
}

// text: which heading, if it's still there. Otherwise the first in the area or around it, or the page if it has none.
export function focusHeading(area, text = null) {
  const heading = [...area.querySelectorAll(HEADINGS)].find((each) => each.textContent === text)
    || headingAbove(area) || area.closest("main");
  if (!heading) return;
  heading.tabIndex = -1; // it can get focus, but Tab skips it
  heading.focus({ preventScroll: true });
}

// Look until it shows, or for a few seconds at most: Home Assistant reloads an automation just after saving it.
const LOOK_AGAIN_MS = 300;
const LOOKS = 10;

export async function lookUntil(shows) {
  for (let look = 0; look < LOOKS; look += 1) {
    if (await shows()) return;
    await new Promise((resolve) => { setTimeout(resolve, LOOK_AGAIN_MS); });
  }
}

// A list in a card: up to ten rows show, and with more it scrolls inside the card. Half of the next row
// shows too, and the edges with more past them fade, so it's clear even where scrollbars are hidden. Rows differ in height (a
// name can wrap, a plug can be shared), so the height is measured, and again when the width changes.
// label: says which list it is to a screen reader, and finds it again after a redraw.
const MOST_ROWS = 10;
const HALF = 0.5;
const WHOLE_PIXEL = 1; // scrolled all the way can still be a fraction off
// Ten rows of two lines can fill a phone. Then fewer show, so there's room beside the list to scroll the page.
const PHONE_WIDTH = 600;
const MOST_OF_A_PHONE = 0.75;

// A list to choose from is lower than ten rows: the buttons below it stay near, and most have a search box.
const MOST_TO_CHOOSE_FROM = 340;

function fadeEdges(list) {
  list.classList.toggle("more-above", list.scrollTop >= WHOLE_PIXEL);
  list.classList.toggle("more-below", list.scrollHeight - list.clientHeight - list.scrollTop >= WHOLE_PIXEL);
}

// Ends the list halfway a row, as far down as most allows.
function fitHeight(list, rows, most) {
  const start = rows[0].getBoundingClientRect().top;
  const halfway = rows.slice(1).map((row) => row.getBoundingClientRect()).map((row) => row.top - start + row.height * HALF);
  list.style.maxHeight = `${halfway.findLast((height) => height <= most) || halfway[0]}px`;
}

export function scrollingList(label, rows) {
  if (rows.length <= MOST_ROWS) return rows;
  const list = make("div", { className: "scroll-list", attributes: { role: "group", "aria-label": label }, on: { scroll: () => fadeEdges(list) } }, rows);
  const button = make("button", { className: "plain show-all", attributes: { type: "button", "data-control": `show-all ${label}` }, on: { click: () => {
    showAll(list, !list.classList.contains("all"));
    // The button was at the end of a long list: without this, the page would now show something further down.
    if (!list.classList.contains("all")) (list.closest(".card") || list).scrollIntoView({ block: "nearest" });
  } } });
  showAll(list, false, button);
  new ResizeObserver(() => showAll(list, list.classList.contains("all"), button)).observe(list);
  return [list, button];
}

// All rows, or ten that scroll. On a phone, scrolling a list inside the page is awkward.
function showAll(list, all, button = list.nextElementSibling) {
  const rows = [...list.children];
  const words = all ? "Show fewer" : `Show all ${rows.length}`;
  list.classList.toggle("all", all);
  button.textContent = words;
  button.setAttribute("aria-label", `${words}: ${list.getAttribute("aria-label")}`);
  if (all) {
    list.removeAttribute("tabindex"); // nothing to scroll
    list.style.maxHeight = "";
  } else {
    list.tabIndex = 0;
    fitHeight(list, rows.slice(0, MOST_ROWS + 1), innerWidth < PHONE_WIDTH ? innerHeight * MOST_OF_A_PHONE : Infinity);
  }
  fadeEdges(list);
}

// A list to choose from, with a checkbox in each row. Its rows change while someone searches: give them to fill().
// The list itself stays, and so does how far it's scrolled.
export function choosingList(label) {
  const list = make("div", { className: "scroll-list", attributes: { role: "group", "aria-label": label }, on: { scroll: () => fadeEdges(list) } });
  const fit = () => {
    const rows = [...list.children];
    const height = rows.at(-1).getBoundingClientRect().bottom - rows[0].getBoundingClientRect().top;
    if (rows.length > 1 && height > MOST_TO_CHOOSE_FROM) fitHeight(list, rows, MOST_TO_CHOOSE_FROM);
    else list.style.maxHeight = "";
    fadeEdges(list);
  };
  new ResizeObserver(fit).observe(list);
  return {
    element: make("div", { className: "plug-list" }, [list]),
    fill: (rows) => {
      list.replaceChildren(...rows);
      fit();
    },
  };
}

// Redrawing makes new lists, scrolled to the top and with ten rows. This puts them back how they were.
export function keepScroll(area, redraw) {
  const before = new Map([...area.querySelectorAll(".scroll-list")].map((list) =>
    [list.getAttribute("aria-label"), { top: list.scrollTop, height: list.style.maxHeight, all: list.classList.contains("all") }]));
  redraw();
  for (const list of area.querySelectorAll(".scroll-list")) {
    const was = before.get(list.getAttribute("aria-label"));
    if (!was) continue;
    if (was.all) {
      showAll(list, true);
      continue;
    }
    list.style.maxHeight = was.height; // it can't scroll until it has its height
    list.scrollTop = was.top;
  }
}

// Said wherever automations and scripts are listed and Node-RED is set up: its flows live inside Node-RED.
export const NODE_RED_NOTE = "Node-RED flows can't be shown.";

const ONLY_FOR_SCREEN_READERS = "position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap;";

export const STYLE = `
  /* RolePlug's own sizes. Every other size is one of Home Assistant's (DESIGN.md). */
  :host { --roleplug-target: var(--ha-space-10);         /* smallest thing to press: 40px */
          --roleplug-listed-link: 30px;                  /* links listed under each other, which 40px would spread too far */
          --roleplug-row: var(--ha-space-14);            /* shortest row: 56px */
          --roleplug-item: var(--ha-space-12);           /* a plug, switch or automation in a card, one line: 48px */
          --roleplug-small-icon: var(--ha-space-5);      /* icon beside text: 20px */
          --roleplug-chip: 100px;                        /* narrowest status chip, so they line up */
          --roleplug-plugs-width: 1040px;                /* the Plugs tab: as Home Assistant's automation editor */
          --roleplug-pill: var(--ha-space-8);            /* filters and warnings: 32px, pressable to 40px */
          --roleplug-pill-reach: calc((var(--roleplug-pill) - var(--roleplug-target)) / 2);
          --roleplug-toggle-width: var(--ha-space-12); --roleplug-toggle-height: var(--ha-space-6);
          --roleplug-toggle-edge: 3px;                   /* between the knob and the toggle's edge */
          --roleplug-toggle-knob: calc(var(--roleplug-toggle-height) - 2 * var(--roleplug-toggle-edge));
          --roleplug-toggle-reach: calc((var(--roleplug-toggle-height) - var(--roleplug-target)) / 2);
          --roleplug-protocol: 84px;                     /* room for a protocol, so what follows lines up */
          --roleplug-measures: 116px;                    /* room for "Measures power", so what follows lines up */
          --roleplug-line: var(--ha-border-width-sm) solid var(--divider-color);
          --roleplug-primary-tint: rgba(var(--rgb-primary-color), 0.15);
          /* Blue text. On a gray, red or orange box a light theme's blue is too faint, so there it's mixed with the text color. */
          --roleplug-link: var(--primary-color);
          --roleplug-link-on-box: color-mix(in srgb, var(--primary-color) 85%, var(--primary-text-color));
          /* Hover, as Material's state layer: the button's own color, faint. */
          --roleplug-hover-primary: rgba(var(--rgb-primary-color), 0.08);
          --roleplug-hover-plain: rgba(var(--rgb-primary-text-color, 0, 0, 0), 0.06);
          --roleplug-hover-circle: var(--ha-space-8);        /* an icon button's hover circle: 32px inside its 40px target */
          --roleplug-warning-tint: rgba(var(--rgb-warning-color), 0.2);
          --roleplug-error-tint: rgba(var(--rgb-error-color), 0.15);
          /* --error-color is too faint for small text. These are the reds of Home Assistant's own buttons and messages. */
          --roleplug-error-text: var(--ha-color-on-danger-normal);
          --roleplug-error-filled: var(--ha-color-fill-danger-loud-resting); }

  /* What a phone's notch, home bar and rounded corners take. Home Assistant leaves this to the page (handle_safe_area in panel.py). */
  :host { --roleplug-inset-top: var(--safe-area-inset-top, 0px); --roleplug-inset-bottom: var(--safe-area-inset-bottom, 0px);
          --roleplug-inset-left: var(--safe-area-content-inset-left, var(--safe-area-inset-left, 0px));
          --roleplug-inset-right: var(--safe-area-content-inset-right, var(--safe-area-inset-right, 0px));
          --roleplug-bar: calc(var(--header-height, var(--ha-space-14)) + var(--roleplug-inset-top)); }
  :host { display: block; min-height: 100vh; box-sizing: border-box; padding-bottom: var(--roleplug-inset-bottom); color: var(--primary-text-color);
          font-family: var(--ha-font-family-body); font-size: var(--ha-font-size-m); line-height: var(--ha-line-height-normal); }
  .toolbar { display: flex; align-items: center; gap: var(--ha-space-2); height: var(--roleplug-bar);
             position: sticky; top: 0; z-index: 2; box-sizing: border-box;
             padding: var(--roleplug-inset-top) calc(var(--ha-space-3) + var(--roleplug-inset-right)) 0 calc(var(--ha-space-3) + var(--roleplug-inset-left)); background: var(--app-header-background-color);
             color: var(--app-header-text-color); }
  /* Below the tabs, and below the title bar once the tabs have scrolled away. */
  .toolbar-line { position: sticky; top: var(--roleplug-bar); z-index: 2; border-bottom: var(--app-header-border-bottom); }
  .toolbar h1 { font-size: var(--ha-font-size-xl); font-weight: var(--ha-font-weight-normal); margin: 0 0 0 var(--ha-space-2); }
  .toolbar { container-type: inline-size; }
  .toolbar-links { display: flex; gap: var(--ha-space-1); margin-left: auto; }
  .toolbar-links a { display: inline-flex; align-items: center; justify-content: center; gap: var(--ha-space-2);
                     min-width: var(--roleplug-target); min-height: var(--roleplug-target); box-sizing: border-box;
                     padding: 0 var(--ha-space-3); border-radius: var(--ha-border-radius-pill); color: inherit; text-decoration: none; }
  .toolbar-links a:hover { background: var(--roleplug-hover-plain); }
  .toolbar-links a[hidden] { display: none; }
  .toolbar-links ha-icon { --mdc-icon-size: var(--roleplug-small-icon); color: inherit; }
  @container (max-width: 600px) {
    .toolbar-links a { padding: 0; }
    .toolbar-links span { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
  }
  /* Narrow layouts go by the page's own width (@container), because Home Assistant's sidebar takes some of the window. */
  main { container-type: inline-size; max-width: var(--ha-content-width-wide); margin: 0 auto; box-sizing: border-box;
         padding: var(--ha-space-6) calc(var(--ha-space-4) + var(--roleplug-inset-right)) var(--ha-space-6) calc(var(--ha-space-4) + var(--roleplug-inset-left)); }
  /* What the page scrolls to stays clear of the title bar, also when Tab gets there. */
  main :is(button, a, input, select, h2, h3, .card) { scroll-margin-top: calc(var(--roleplug-bar) + var(--ha-space-4)); }
  :focus-visible { outline: var(--ha-border-width-md) solid var(--primary-color); outline-offset: var(--ha-border-width-md); }
  main:focus-visible { outline: none; } /* only a place to carry on from (focusHeading) */
  button { font: inherit; cursor: pointer; }
  button.main, button.plain { border: 0; border-radius: var(--ha-border-radius-pill); min-height: var(--roleplug-target);
                              padding: var(--ha-space-2) var(--ha-space-4); font-weight: var(--ha-font-weight-medium); }
  button.main { background: var(--primary-color); color: var(--text-primary-color); }
  /* Only when it takes a moment, or the button would flash. */
  button.main[aria-busy] { opacity: 0.6; cursor: progress; transition: opacity var(--ha-animation-duration-fast) 300ms; }
  button.plain { background: transparent; color: var(--roleplug-link); padding-inline: var(--ha-space-3); } /* Material's text button: 12px */
  button.plain:hover { background: var(--roleplug-hover-primary); }
  .icon-only { display: inline-flex; align-items: center; justify-content: center; flex: 0 0 auto; padding: 0;
                     width: var(--roleplug-target); height: var(--roleplug-target); border: 0; background: transparent;
                     border-radius: var(--ha-border-radius-circle); color: var(--secondary-text-color); position: relative; }
  .icon-only ha-icon { --mdc-icon-size: var(--roleplug-small-icon); color: inherit; position: relative; } /* above the hover circle */
  /* The hover circle is drawn smaller than the button, so it doesn't crowd the label beside it. */
  .icon-only::before { content: ""; position: absolute; width: var(--roleplug-hover-circle); height: var(--roleplug-hover-circle);
                             border-radius: var(--ha-border-radius-circle); }
  .icon-only:hover::before { background: var(--roleplug-hover-plain); }
  :host([dark]) { --roleplug-link-on-box: var(--primary-color); }
  .plug-block, .summary, .explain, .note, .problem { --roleplug-link: var(--roleplug-link-on-box); }
  .section .summary { --roleplug-link: var(--primary-color); } /* not on a box */
  .card { background: var(--card-background-color); border-radius: var(--ha-border-radius-lg);
          border: var(--roleplug-line); overflow: hidden; }
  .hint { color: var(--secondary-text-color); }
  .problem { display: flex; align-items: flex-start; gap: var(--ha-space-3); margin: var(--ha-space-4) 0; padding: var(--ha-space-3) var(--ha-space-4);
             background: var(--roleplug-error-tint); border-radius: var(--ha-border-radius-md); overflow-wrap: anywhere; }
  .problem ha-icon { flex: 0 0 auto; --mdc-icon-size: var(--roleplug-small-icon); color: var(--error-color); }
  .problem span { flex: 1; min-width: 0; }
  .problem:has(button) { align-items: center; }
  .problem button { flex: none; margin-right: calc(-1 * var(--ha-space-3)); } /* its text ends where a longer message does */
  .plug-table > .problem { margin: var(--ha-space-4); }

  /* The list of switches */
  .about-tab { margin-bottom: var(--ha-space-4); position: relative; }
  main.for-switches { max-width: var(--ha-content-width-narrow); }
  main.for-plugs { max-width: var(--roleplug-plugs-width); }
  .about-tab p { text-wrap: pretty; } /* no last line with a single word */
  .about-tab h2 { ${ONLY_FOR_SCREEN_READERS} }
  .about-tab p { margin: 0; }
  .list-top { display: flex; flex-wrap: wrap; align-items: center; gap: var(--ha-space-4); margin-bottom: var(--ha-space-6); }
  .list-top .about-tab { flex: 1 1 380px; margin: 0; }
  .switch-heading h2 { font-size: var(--ha-font-size-3xl); font-weight: var(--ha-font-weight-normal);
                                line-height: var(--ha-line-height-condensed); margin: 0; overflow-wrap: anywhere; }
  .row-item + .row-item { border-top: var(--roleplug-line); }
  /* The status has a column of its own, also where there's none, so the details line up in both lists. */
  button.row { width: 100%; display: grid; grid-template-columns: auto minmax(0, 1fr) minmax(0, 1fr) minmax(var(--roleplug-chip), auto); align-items: center; gap: var(--ha-space-2) var(--ha-space-4); text-align: left;
               background: transparent; color: inherit; border: 0; padding: var(--ha-space-2) var(--ha-space-4); min-height: var(--roleplug-row); }
  button.row:hover, button.row:hover .chip.off { background: var(--roleplug-hover-plain); }
  button.row:focus-visible { outline-offset: calc(-1 * var(--ha-border-width-md)); }
  ha-icon { color: var(--state-icon-color); flex: 0 0 auto; }
  /* Room for the picture, which shows a moment later: without it, the page gets shorter for that moment. 24px is Home Assistant's own size. */
  ha-icon, ha-state-icon { min-width: var(--mdc-icon-size, 24px); min-height: var(--mdc-icon-size, 24px); }
  .name { min-width: 0; }
  .name b { display: block; font-weight: var(--ha-font-weight-medium); }
  .entity { display: block; font-family: var(--ha-font-family-code); font-size: var(--ha-font-size-s); color: var(--secondary-text-color);
            overflow-wrap: anywhere; }
  .detail { color: var(--secondary-text-color); }
  .chip { padding: var(--ha-space-1) var(--ha-space-3); border-radius: var(--ha-border-radius-pill); font-size: var(--ha-font-size-s);
          font-weight: var(--ha-font-weight-medium); white-space: nowrap; min-width: var(--roleplug-chip); box-sizing: border-box; text-align: center;
          color: var(--primary-text-color); }
  .chip.on { background: var(--roleplug-primary-tint); }
  /* As Home Assistant's "Discovered" label, but with normal text: its blue is too faint to read here. */
  .line .what small.news-label { width: fit-content; margin: var(--ha-space-1) 0; padding: 0 var(--ha-space-2); border-radius: var(--ha-border-radius-md);
      background: var(--ha-color-fill-primary-normal-resting, var(--roleplug-primary-tint)); color: var(--primary-text-color); font-weight: var(--ha-font-weight-medium); }
  .chip.off { background: var(--secondary-background-color); color: var(--secondary-text-color); }
  .chip.trouble { background: var(--roleplug-error-tint); }
  .list-heading { font-size: var(--ha-font-size-l); font-weight: var(--ha-font-weight-medium); margin: var(--ha-space-6) 0 var(--ha-space-2); }
  .list-heading:first-child { margin-top: 0; }
  .out-of-service > .row ha-icon, .out-of-service > .row .name b { color: var(--secondary-text-color); }
  .out-of-service > .row .name b { font-weight: var(--ha-font-weight-normal); }
  @container (max-width: 600px) {
    /* Status stays at the end of the first line; the details go under the name. */
    button.row { grid-template-columns: auto minmax(0, 1fr) auto; }
    button.row .detail { grid-area: 2 / 2 / auto / -1; }
  }
  .message { padding: var(--ha-space-8) var(--ha-space-4); text-align: center; color: var(--secondary-text-color); }
  .loading { animation: appear 0s 500ms both; }
  @keyframes appear { from { visibility: hidden; } to { visibility: visible; } }
  .message > h2 { margin: 0; font-size: var(--ha-font-size-l); font-weight: var(--ha-font-weight-medium); color: var(--primary-text-color); }
  .message > p { margin: var(--ha-space-2) 0 0; }
  .message > button { margin-top: var(--ha-space-4); }

  /* The guided Add */
  .question { max-width: var(--ha-content-width-narrow); margin: 0 auto; padding: var(--ha-space-6); box-sizing: border-box; }
  .progress { display: flex; gap: var(--ha-space-1); margin-bottom: var(--ha-space-4); }
  .progress i { flex: 1; height: var(--ha-space-1); border-radius: var(--ha-border-radius-pill); background: var(--divider-color); }
  .progress i.done { background: var(--primary-color); }
  .step { font-size: var(--ha-font-size-s); color: var(--secondary-text-color); margin: 0 0 var(--ha-space-1); }
  .question h2 { font-size: var(--ha-font-size-xl); font-weight: var(--ha-font-weight-normal); line-height: var(--ha-line-height-condensed);
                 margin: 0 0 var(--ha-space-2); overflow-wrap: anywhere; }
  .question > .note { margin: var(--ha-space-4) 0 0; }
  .question > .hint { margin: 0 0 var(--ha-space-4); }
  /* The button lies over room kept at the end of the title, so it's never alone on a line. Raised from the middle of
     the small letters to that of the capitals, without making its line taller. Home Assistant draws an icon in a
     line of text: without height, that line doesn't push it down. */
  .title-with-help { margin: 0 0 var(--ha-space-4); font-size: var(--ha-font-size-xl); line-height: var(--ha-line-height-condensed); }
  .title-with-help h2 { display: inline; margin: 0; padding-right: var(--roleplug-target); }
  .title-with-help .info { vertical-align: middle; margin: calc(-1 * var(--ha-space-3)) 0 calc(-1 * var(--ha-space-3)) calc(-1 * var(--roleplug-target));
                           top: calc(-.09 * var(--ha-font-size-xl)); line-height: 0; }
  .title-with-help + .hint { margin-top: calc(-1 * var(--ha-space-2)); }
  .question .source b { white-space: nowrap; }
  .choices { display: flex; flex-direction: column; gap: var(--ha-space-2); }
  .choice { display: flex; gap: var(--ha-space-3); align-items: center; text-align: left; width: 100%; min-height: var(--roleplug-row);
            padding: var(--ha-space-3) var(--ha-space-4); border-radius: var(--ha-border-radius-md); border: var(--roleplug-line);
            background: transparent; color: inherit; }
  .choice:hover { background: var(--roleplug-hover-plain); }
  /* The thicker line is drawn inside, so choosing doesn't move anything. */
  .choice.chosen { border-color: var(--primary-color); box-shadow: inset 0 0 0 var(--ha-border-width-sm) var(--primary-color);
                   background: var(--roleplug-primary-tint); }
  .choice span { flex: 1; min-width: 0; overflow-wrap: anywhere; }
  .choice small { display: block; font-size: var(--ha-font-size-s); color: var(--secondary-text-color); }
  .choice .tag { font-size: var(--ha-font-size-s); color: var(--secondary-text-color); font-weight: var(--ha-font-weight-medium); }
  label.field { display: block; font-weight: var(--ha-font-weight-medium); margin: var(--ha-space-4) 0 var(--ha-space-2); }
  .day-fields { display: flex; gap: 0 var(--ha-space-6); flex-wrap: wrap; }
  .value.with-icon { display: flex; align-items: center; gap: var(--ha-space-2); }
  .value.with-icon ha-icon { --mdc-icon-size: var(--roleplug-small-icon); }
  .day-field label.field { display: flex; align-items: center; gap: var(--ha-space-2); min-height: var(--roleplug-target); margin: var(--ha-space-2) 0 0; }
  .day-field input[type="checkbox"] { flex: 0 0 auto; margin: 0; }
  .day-field select { width: auto; margin-right: var(--ha-space-2); }
  input.text, input.number, select { width: 100%; box-sizing: border-box; min-height: var(--ha-space-11); padding: var(--ha-space-2) var(--ha-space-3);
                       font: inherit; color: var(--primary-text-color); background: var(--card-background-color);
                       border: var(--roleplug-line); border-radius: var(--ha-border-radius-md); }
  input.number { width: 90px; }
  input[aria-invalid="true"] { border-color: var(--error-color); }
  .preview { color: var(--secondary-text-color); margin: var(--ha-space-2) 0 0; overflow-wrap: anywhere; }
  .preview code { color: var(--primary-text-color); font-family: var(--ha-font-family-code); }
  .plug-list { border: var(--roleplug-line); border-radius: var(--ha-border-radius-md); overflow: hidden; margin-top: var(--ha-space-2); }
  .plug-list label { display: grid; grid-template-columns: auto minmax(0, 1fr) auto; gap: 0 var(--ha-space-3); align-items: center;
                     padding: var(--ha-space-2) var(--ha-space-3); overflow-wrap: anywhere;
                     min-height: var(--ha-space-11); border-top: var(--roleplug-line); box-sizing: border-box; cursor: pointer; }
  .plug-list label:first-child { border-top: 0; }
  .plug-list label.blocked { cursor: default; color: var(--secondary-text-color); }
  .plug-list small.why { grid-column: 1 / -1; margin-left: 0; padding-left: var(--ha-space-8); font-family: inherit; }
  .line .what b a { display: inline-flex; align-items: center; min-height: var(--roleplug-target); }
  .line .what b a, .chain a { color: var(--roleplug-link); text-decoration: none; }
  .line .what b a.icon-only { justify-content: center; margin-left: calc(-1 * var(--ha-space-1)); color: var(--secondary-text-color); }
  .line .what b a.icon-only ha-icon { --mdc-icon-size: var(--ha-space-4); }
  .line .what b a:hover, .chain a:hover { text-decoration: underline; }
  /* A name that wraps keeps its lines together: the room is around it. */
  .chain { margin: 0; padding: calc((var(--roleplug-listed-link) - 1lh) / 2) 0; line-height: var(--ha-line-height-condensed); overflow-wrap: anywhere; }
  .chain:first-of-type { margin-top: var(--ha-space-1); }
  .chain:last-of-type { margin-bottom: calc(-1 * var(--ha-space-1)); }
  /* Padding makes a link easier to press without moving the lines. One by itself has room for more. */
  .chain a { padding: calc((var(--roleplug-listed-link) - 1lh) / 2 + 1px) 0; }
  .chain:only-of-type a:only-of-type { padding: var(--ha-space-3) 0; }
  .plug-list + .hint:not(:empty) { margin: var(--ha-space-2) 0 0; }
  .plug-list .features { grid-template-columns: repeat(3, var(--ha-space-8)); }
  .plug-list .feature { margin-right: 0; }
  .plug-list .feature ha-icon { --mdc-icon-size: var(--roleplug-small-icon); }
  .plug-list .feature ha-icon + span { ${ONLY_FOR_SCREEN_READERS} }
  .plug-list p.group { margin: 0; padding: var(--ha-space-2) var(--ha-space-3); font-size: var(--ha-font-size-s); font-weight: var(--ha-font-weight-medium);
                       color: var(--secondary-text-color); background: var(--secondary-background-color); }
  .plug-list p.group + label { border-top: 0; }
  .plug-list small { margin-left: auto; color: var(--secondary-text-color); font-family: var(--ha-font-family-code); font-size: var(--ha-font-size-s); }
  .threshold { display: flex; flex-wrap: wrap; align-items: center; gap: var(--ha-space-2); margin: var(--ha-space-4) 0 0; }
  .source { color: var(--secondary-text-color); margin: 0 0 var(--ha-space-4); }
  .uses { margin: var(--ha-space-1) 0 var(--ha-space-4); padding-left: var(--ha-space-6); }
  .buttons { display: flex; flex-wrap: wrap; align-items: center; gap: var(--ha-space-2); margin-top: var(--ha-space-6); }
  .buttons .space { flex: 1; }
  .summary { background: var(--secondary-background-color); border-radius: var(--ha-border-radius-md); padding: 0 var(--ha-space-4); }
  .summary div { display: flex; flex-wrap: wrap; align-items: center; gap: 0 var(--ha-space-3); padding: var(--ha-space-1) 0;
                 min-height: var(--roleplug-target); border-top: var(--roleplug-line); }
  .summary div:first-child { border-top: 0; }
  .summary .label { flex: 0 0 140px; color: var(--secondary-text-color); }
  .summary .value { flex: 1 1 160px; min-width: 0; overflow-wrap: break-word; }
  .summary .value small { display: block; color: var(--secondary-text-color); font-size: var(--ha-font-size-s); }
  .summary button { padding: 0 var(--ha-space-2); }
  .finished { text-align: center; padding: var(--ha-space-3) 0; }
  .explain { background: var(--secondary-background-color); border-radius: var(--ha-border-radius-md); padding: var(--ha-space-1) var(--ha-space-4);
             margin: var(--ha-space-4) 0; overflow-wrap: anywhere; }
  .id-box { display: flex; align-items: center; gap: var(--ha-space-1); }
  .id-box code { font-family: var(--ha-font-family-code); color: var(--secondary-text-color); }
  .new-ids { padding-left: var(--ha-space-6); overflow-wrap: anywhere; }
  .new-ids code { font-family: var(--ha-font-family-code); font-size: var(--ha-font-size-s); }
  .explain ul { padding-left: var(--ha-space-6); margin: var(--ha-space-1) 0; }
  .explain code { font-family: var(--ha-font-family-code); font-size: var(--ha-font-size-s); }
  .explain b { font-weight: var(--ha-font-weight-medium); }

  /* Tabs: Virtual switches | Plugs */
  nav.tabs { display: flex; gap: var(--ha-space-1); padding: 0 calc(var(--ha-space-4) + var(--roleplug-inset-right)) 0 calc(var(--ha-space-4) + var(--roleplug-inset-left));
             background: var(--app-header-background-color); }
  nav.tabs[hidden] { display: none; }
  nav.tabs a { padding: var(--ha-space-3) var(--ha-space-4); color: var(--secondary-text-color); text-decoration: none;
               font-weight: var(--ha-font-weight-medium); border-bottom: var(--ha-border-width-md) solid transparent; }
  nav.tabs a.current { color: var(--primary-color); border-bottom-color: var(--primary-color); }
  nav.tabs a:focus-visible { outline-offset: calc(-1 * var(--ha-border-width-md)); }

  /* The Plugs tab */
  .plug-tools { display: flex; flex-wrap: wrap; align-items: center; gap: var(--ha-space-3); margin: 0 0 var(--ha-space-4); }
  .plug-tools[hidden] { display: none; }
  .plug-tools .search { flex: 1 1 240px; max-width: 360px; }
  .filters { display: flex; flex-wrap: wrap; gap: var(--ha-space-2); }
  .ids-switch { display: flex; align-items: center; justify-content: flex-end; gap: var(--ha-space-2); min-height: var(--roleplug-target); margin-left: auto; color: var(--secondary-text-color); }
  .ids-switch span { cursor: pointer; }
  .secondary.entity-id { font-family: var(--ha-font-family-code); }
  button.filter, button.warn-pill { position: relative; min-height: var(--roleplug-pill); padding: 0 var(--ha-space-3);
                                    border-radius: var(--ha-border-radius-pill); color: var(--primary-text-color); }
  button.filter::after, button.warn-pill::after { content: ""; position: absolute; inset: var(--roleplug-pill-reach) 0; }
  button.filter { border: var(--ha-border-width-sm) solid var(--outline-color); background: transparent; }
  /* The reach is measured from inside the border. */
  button.filter::after { inset: calc(var(--roleplug-pill-reach) - var(--ha-border-width-sm)) calc(-1 * var(--ha-border-width-sm)); }
  button.filter.chosen { background: var(--roleplug-primary-tint); border-color: transparent; }
  .plug-row { display: grid; grid-template-columns: minmax(220px, 2fr) minmax(180px, 2fr) 220px 110px;
              gap: var(--ha-space-4); align-items: center; padding: var(--ha-space-2) var(--ha-space-4); min-height: var(--roleplug-row);
              box-sizing: border-box; border-top: var(--roleplug-line); }
  .plug-row.headings { border-top: 0; padding-top: 0; padding-bottom: 0; font-weight: var(--ha-font-weight-medium); color: var(--secondary-text-color); }
  .with-info { display: flex; align-items: center; }
  a.device-link { position: relative; color: inherit; text-decoration: none; }
  a.device-link::after { content: ""; position: absolute; inset: calc((1lh - var(--roleplug-target)) / 2) 0; }
  a.device-link:hover { text-decoration: underline; }
  .cell-with-icon { display: flex; align-items: center; gap: var(--ha-space-4); min-width: 0; }
  .cell-with-icon ha-state-icon { color: var(--state-icon-color); flex: 0 0 auto; }
  .two-lines { display: flex; flex-direction: column; min-width: 0; }
  .primary { display: flex; align-items: baseline; gap: var(--ha-space-2); color: var(--primary-text-color); }
  .secondary { color: var(--secondary-text-color); font-size: var(--ha-font-size-s); overflow-wrap: anywhere; }
  .secondary.needed { color: var(--roleplug-error-text); }
  .features { display: grid; grid-template-columns: minmax(var(--roleplug-protocol), auto) minmax(var(--roleplug-measures), auto) auto; justify-content: start; }
  .feature { display: inline-flex; align-items: center; gap: var(--ha-space-1); min-height: var(--ha-space-5); margin-right: var(--ha-space-3); }
  .feature ha-icon { --mdc-icon-size: var(--ha-space-4); color: inherit; }
  .stack { display: flex; flex-direction: column; }
  .switch-link { display: flex; align-items: center; gap: var(--ha-space-2); color: var(--primary-text-color); text-decoration: none;
                 min-height: var(--roleplug-target); }
  .switch-link ha-icon, .use-link ha-icon { --mdc-icon-size: var(--roleplug-small-icon); }
  .switch-link:hover b { text-decoration: underline; }
  .switch-link b { font-weight: inherit; }
  .switch-link > span { display: flex; flex-wrap: wrap; align-items: baseline; column-gap: var(--ha-space-2); }
  .switch-link.out-of-service b, .switch-link.out-of-service ha-icon { color: var(--secondary-text-color); }
  button.warn-pill { display: inline-flex; align-items: center; gap: var(--ha-space-2); border: 0; text-align: left;
                     background: var(--roleplug-warning-tint); }
  button.warn-pill.quiet { background: none; color: var(--secondary-text-color); }
  .direct-use + .direct-heading, .move-preview + .direct-heading { margin-top: var(--ha-space-3); }
  button.warn-pill ha-icon { --mdc-icon-size: var(--roleplug-small-icon); color: inherit; }
  .c-toggle { display: flex; align-items: center; gap: var(--ha-space-2); }
  .plug-block { background: var(--secondary-background-color); border-top: var(--roleplug-line); }
  .plug-block .plug-row { border-top: 0; }
  .direct-uses { padding: 0 var(--ha-space-4) var(--ha-space-3) var(--ha-space-14); }
  .direct-heading { display: flex; flex-direction: column; margin: 0 0 var(--ha-space-1); }
  .direct-heading .primary { font-weight: var(--ha-font-weight-medium); }
  .use-link { display: flex; align-items: center; gap: var(--ha-space-3); min-height: var(--roleplug-target); color: var(--roleplug-link); text-decoration: none; }
  .direct-use { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; column-gap: var(--ha-space-4); }
  .move-preview { margin: 0 0 var(--ha-space-3); padding: var(--ha-space-4); border: var(--roleplug-line); border-radius: var(--ha-border-radius-md); }
  .moved { padding: var(--ha-space-4); margin-bottom: var(--ha-space-4); }
  .moved h2 { margin: 0; font-size: var(--ha-font-size-l); font-weight: var(--ha-font-weight-medium); }
  .moved-one { display: flex; align-items: center; justify-content: space-between; gap: var(--ha-space-4); min-height: var(--roleplug-item); }
  .moved-one > :last-child { flex: none; }
  .move-preview h3 { margin: 0 0 var(--ha-space-2); font-size: var(--ha-font-size-m); font-weight: var(--ha-font-weight-medium); }
  .move-preview p, .move-preview ul { margin: 0 0 var(--ha-space-2); }
  .move-preview ul { padding-left: var(--ha-space-6); }
  .plug-table.no-direct .plug-row { grid-template-columns: minmax(220px, 2fr) minmax(180px, 2fr) 110px; }
  .column-help { margin: 0 var(--ha-space-4) var(--ha-space-2); }
  @container (max-width: 860px) {
    /* Plug and toggle side by side; what it's assigned to and the warning beneath, lined up with the name. */
    .plug-row, .plug-table.no-direct .plug-row { grid-template-columns: minmax(0, 1fr) auto;
        grid-template-areas: "plug toggle" "assigned assigned" "direct direct"; row-gap: var(--ha-space-1); }
    .plug-row .c-plug { grid-area: plug; }
    .plug-row .c-toggle { grid-area: toggle; }
    .plug-row .c-assigned { grid-area: assigned; padding-left: var(--ha-space-10); }
    .plug-row .c-direct { grid-area: direct; padding-left: var(--ha-space-10); }
    .plug-row .empty-cell { display: none; }
    /* Icons only; the names stay for screen readers. */
    .features { grid-template-columns: minmax(var(--ha-space-8), auto) minmax(var(--ha-space-8), auto) auto; }
    .feature ha-icon { --mdc-icon-size: var(--roleplug-small-icon); }
    .feature ha-icon + span { ${ONLY_FOR_SCREEN_READERS} }
    /* Only the help for Assignable stays of the headings. */
    .plug-row.headings > [aria-hidden] { display: none; }
    .plug-row.headings { grid-template-areas: "plug toggle"; }
    .plug-row.headings .with-info { grid-area: toggle; }
  }

  /* One switch's page */
  button.back { display: inline-flex; align-items: center; gap: var(--ha-space-2); margin: 0 0 var(--ha-space-2) calc(-1 * var(--ha-space-4)); }
  button.back ha-icon { --mdc-icon-size: var(--roleplug-small-icon); color: inherit; }
  .switch-heading { display: flex; align-items: center; gap: var(--ha-space-2) var(--ha-space-4); margin: 0 0 var(--ha-space-6); }
  .switch-heading > * { flex: none; }
  .switch-heading .title { flex: 0 1 auto; min-width: 0; overflow-wrap: anywhere; }
  .switch-heading .space { flex: 1; }
  /* Two rows, however long the name is: the icon and name, then the status and the button, its text ending where the cards do. */
  @container (max-width: 600px) {
    .switch-heading { display: grid; grid-template-columns: auto minmax(0, 1fr) auto; row-gap: var(--ha-space-3); }
    .switch-heading .title { grid-column: 2 / -1; }
    .switch-heading .chip { grid-column: 1 / 3; justify-self: start; }
    .switch-heading .space { display: none; }
    .switch-heading button { margin-right: calc(-1 * var(--ha-space-3)); }
  }
  .note { display: flex; align-items: center; gap: var(--ha-space-3); background: var(--roleplug-warning-tint);
          border-radius: var(--ha-border-radius-md); padding: var(--ha-space-2) var(--ha-space-2) var(--ha-space-2) var(--ha-space-4); margin: 0 0 var(--ha-space-4); }
  .note span { flex: 1; }
  .note.about { display: block; }
  .names-below { margin-top: var(--ha-space-1); }
  .note.counted-twice { flex-direction: column; align-items: flex-start; margin-top: var(--ha-space-3); }
  .counted-twice p { margin: 0 0 var(--ha-space-2); }
  .page-columns { display: flex; flex-wrap: wrap; gap: var(--ha-space-4); align-items: flex-start; margin-bottom: var(--ha-space-4); }
  .page-columns .column { flex: 1 1 340px; min-width: 0; display: flex; flex-direction: column; gap: var(--ha-space-4); }
  .section { padding: var(--ha-space-4); }
  .section > h3 { font-size: var(--ha-font-size-l); font-weight: var(--ha-font-weight-medium); margin: 0 0 var(--ha-space-1); }
  .section .small { margin: var(--ha-space-2) 0 0; }
  .line-block { border-top: var(--roleplug-line); }
  .line-block:first-of-type { border-top: 0; }
  .line-block > .explain, .line-block > .tiles { margin: 0 0 var(--ha-space-3); }
  .line { display: flex; align-items: center; gap: var(--ha-space-3); padding: var(--ha-space-2) 0; min-height: var(--roleplug-row); box-sizing: border-box; }
  .section > .line { border-top: var(--roleplug-line); }
  .section > h3 + .line { border-top: 0; }
  /* Reaches the card's edges, so its scrollbar is there and focus outlines aren't cut off. */
  .scroll-list { --above: 0px; --below: 0px; scroll-padding: var(--ha-space-8) 0;
                 mask-image: linear-gradient(transparent, #000 var(--above), #000 calc(100% - var(--below)), transparent);
                 overflow-y: auto; margin: 0 calc(-1 * var(--ha-space-4)); padding: 0 var(--ha-space-4);
                 border-top: var(--roleplug-line); border-bottom: var(--roleplug-line); }
  .plug-list > .scroll-list { margin: 0; padding: 0; border: 0; } /* the box around it has the border, so that doesn't fade */
  .show-all { display: block; margin: var(--ha-space-1) auto 0; }
  .scroll-list.more-above { --above: var(--ha-space-8); }
  .scroll-list.more-below { --below: var(--ha-space-8); }
  .scroll-list:focus-visible { outline-offset: calc(-1 * var(--ha-border-width-md)); mask-image: none; } /* the whole outline shows */
  .scroll-list > .line + .line { border-top: var(--roleplug-line); }
  .line.item.out-of-service b { color: var(--secondary-text-color); font-weight: var(--ha-font-weight-normal); }
  .line.item.undo { color: var(--secondary-text-color); justify-content: space-between; }
  .line.item { min-height: var(--roleplug-item); padding: var(--ha-space-1) 0; }
  .line .what .rest { margin-left: calc(-1 * var(--ha-space-3)); }
  .line .what { flex: 1; min-width: 0; overflow-wrap: anywhere; }
  .line .what b { display: flex; align-items: center; font-weight: var(--ha-font-weight-medium); }
  .line .what small { display: block; color: var(--secondary-text-color); font-size: var(--ha-font-size-s); }
  .line .what small b { display: inline; font-weight: bold; }
  .schedule-users .checked-by { list-style: none; margin: 0 0 calc(-1 * var(--ha-space-1)); padding: 0; }
  .checked-by a { display: block; line-height: var(--ha-space-4); padding: calc((var(--roleplug-listed-link) - var(--ha-space-4)) / 2) 0; }
  .schedule-users .direct-use span a { padding: calc((var(--roleplug-target) - 1em) / 2) 0; }
  .schedule-users > div > small { display: block; }
  .schedule-users .move-preview { margin: var(--ha-space-1) 0 var(--ha-space-2); }
  .schedule-users .direct-use { font-size: var(--ha-font-size-s); }
  .schedule-users .direct-use button { margin-left: auto; }
  .schedule-users > :empty { display: none; }
  .schedule-users { display: grid; gap: var(--ha-space-2); padding-bottom: var(--ha-space-3); overflow-wrap: anywhere; }
  .schedule-users small, .applies-to { color: var(--secondary-text-color); font-size: var(--ha-font-size-s); }
  .applies-to { display: block; padding-bottom: var(--ha-space-3); }
  .line .what small a, .schedule-users a, .use a, .explain a { color: var(--roleplug-link); text-decoration: none; }
  .line .what small a:hover, .schedule-users a:hover, .use a:hover, .explain a:hover { text-decoration: underline; }
  button.info:hover, button.info[aria-expanded="true"] { color: var(--primary-color); }
  button.info:hover::before { background: var(--roleplug-hover-primary); }
  button.remove { margin-right: calc(-1 * var(--ha-space-2)); }
  button.remove:hover { color: var(--roleplug-error-text); }
  button.slider { position: relative; flex: 0 0 auto; width: var(--roleplug-toggle-width); height: var(--roleplug-toggle-height);
                  border-radius: var(--ha-border-radius-pill); border: 0; padding: var(--roleplug-toggle-edge);
                  background: var(--disabled-color); display: flex; transition: background var(--ha-animation-duration-fast); }
  button.slider::after { content: ""; position: absolute; inset: var(--roleplug-toggle-reach) 0; }
  button.slider .knob { width: var(--roleplug-toggle-knob); height: var(--roleplug-toggle-knob); border-radius: var(--ha-border-radius-circle);
                        background: var(--text-primary-color); transition: margin var(--ha-animation-duration-fast); box-shadow: var(--ha-box-shadow-s); }
  button.slider.is-on { background: var(--primary-color); }
  button.slider.is-on .knob { margin-left: calc(var(--roleplug-toggle-width) - var(--roleplug-toggle-height)); }
  button.slider:disabled { opacity: 0.4; cursor: default; }
  .brightness { padding: var(--ha-space-2) 0; }
  .brightness label { display: flex; justify-content: space-between; gap: var(--ha-space-3); }
  .brightness b { font-weight: var(--ha-font-weight-medium); }
  .brightness output { color: var(--secondary-text-color); }
  .brightness input { --roleplug-brightness-track: linear-gradient(to right, var(--primary-color) var(--filled), var(--disabled-color) var(--filled));
                      display: block; width: 100%; height: var(--roleplug-target); margin: 0; cursor: pointer;
                      appearance: none; background: none; border-radius: var(--ha-border-radius-pill); }
  /* The browser's own track is nearly black in a light theme. Chromium and Safari, then Firefox: they refuse each other's names. */
  .brightness input::-webkit-slider-runnable-track { height: var(--ha-space-1); border-radius: var(--ha-border-radius-pill); background: var(--roleplug-brightness-track); }
  .brightness input::-moz-range-track { height: var(--ha-space-1); border-radius: var(--ha-border-radius-pill); background: var(--roleplug-brightness-track); }
  .brightness input::-webkit-slider-thumb { appearance: none; width: var(--ha-space-5); height: var(--ha-space-5); margin-top: calc((var(--ha-space-1) - var(--ha-space-5)) / 2);
                                            border-radius: var(--ha-border-radius-circle); background: var(--primary-color); }
  .brightness input::-moz-range-thumb { width: var(--ha-space-5); height: var(--ha-space-5); border: 0; border-radius: var(--ha-border-radius-circle); background: var(--primary-color); }
  .brightness input:disabled { opacity: 0.4; cursor: default; }
  .tiles { display: grid; grid-template-columns: repeat(auto-fit, minmax(120px, 1fr)); gap: var(--ha-space-2); margin-top: var(--ha-space-2); }
  .tile { background: var(--secondary-background-color); border-radius: var(--ha-border-radius-md); padding: var(--ha-space-3) var(--ha-space-4); }
  .tile small { display: block; color: var(--secondary-text-color); font-size: var(--ha-font-size-s); }
  .tile b { display: block; font-size: var(--ha-font-size-xl); font-weight: var(--ha-font-weight-normal); }
  .uses-list { display: flex; flex-direction: column; }
  .use { display: flex; align-items: center; gap: var(--ha-space-3); border-top: var(--roleplug-line); min-height: var(--ha-space-11); }
  .use:first-child { border-top: 0; }
  .use a { flex: 1; display: flex; align-items: center; min-height: var(--roleplug-target); }
  .use small { color: var(--secondary-text-color); font-size: var(--ha-font-size-s); }
  /* Two columns of rows where they fit, read down and then across. Every row has a line above it;
     the clip hides the one at the top of each column. */
  .section .summary { background: transparent; border-radius: 0; padding: 0; columns: 2 340px; column-gap: var(--ha-space-8);
                      clip-path: inset(var(--ha-border-width-md) calc(-1 * var(--ha-space-4)) calc(-1 * var(--ha-space-4))); }
  .section .summary div { break-inside: avoid; border-top: var(--roleplug-line); }
  button.plain.danger { color: var(--roleplug-error-text); }
  .section > .buttons > button.plain:first-child { margin-left: calc(-1 * var(--ha-space-3)); } /* its text lines up with the text above it */
  button.main.danger { background: var(--roleplug-error-filled); }
  .explain.danger { background: var(--roleplug-error-tint); }
  .buttons.tight { margin-top: var(--ha-space-2); }
  .season-energy:not(:empty) { margin-top: var(--ha-space-4); }
  .explain > .buttons.tight { margin-bottom: var(--ha-space-3); }

  /* The "running" demonstration */
  .demo { border: var(--roleplug-line); border-radius: var(--ha-border-radius-md); padding: var(--ha-space-3) var(--ha-space-4); margin: 0 0 var(--ha-space-4); }
  .demo .picture { display: grid; grid-template-columns: auto minmax(0, 1fr); align-items: center; gap: var(--ha-space-2) var(--ha-space-4); }
  .demo svg { width: 100%; display: block; border-radius: var(--ha-border-radius-sm); }
  .demo .label, .demo .key { font-size: var(--ha-font-size-s); color: var(--secondary-text-color); }
  .demo .key { display: flex; align-items: center; gap: var(--ha-space-2); margin: var(--ha-space-2) 0 0; }
  .demo .key i { width: var(--ha-space-6); border-top: var(--ha-border-width-sm) dashed var(--error-color); }
  .demo .now { margin: var(--ha-space-2) 0 0; }
  @container (max-width: 600px) {
    /* Labels above their rows, so they stay readable and the picture gets the full width. */
    .demo .picture { grid-template-columns: minmax(0, 1fr); gap: 0; }
    .demo .label:not(:first-child) { margin-top: var(--ha-space-2); }
    .demo .now { min-height: 2lh; } /* its longest sentence, so nothing below it moves */
  }
  .demo.history { margin-top: var(--ha-space-4); }
  .demo.history .rest { margin-left: calc(-1 * var(--ha-space-3)); } /* its text lines up with the text above it */
  .demo.history .top { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: var(--ha-space-2); margin-bottom: var(--ha-space-3); }
  .demo.history .top b { font-weight: var(--ha-font-weight-medium); }
  .demo.history select { width: auto; }
  .demo.history .ends { display: flex; justify-content: space-between; }
  .demo.history p { margin: var(--ha-space-2) 0 0; }
  .demo.history p b { font-weight: var(--ha-font-weight-medium); }
  .demo .now b { font-weight: var(--ha-font-weight-medium); }
`;
