/*
 * A stand-in for Home Assistant, so the page can be opened and clicked in a real browser.
 *
 * WHAT THIS DOES
 *     openPage: opens the page at one of its addresses, in a light or dark theme.
 *     It answers the page's messages with what RolePlug really said: replies.json, recorded and
 *     kept up to date by tests/test_page_replies.py. A message that isn't in messages.json is an
 *     error, so the page can't start sending something RolePlug was never asked.
 *     An automation's settings, as Home Assistant's editor gives them, are the ones in messages.json.
 *     failNext: the next message or action of one kind fails instead, as when the connection drops.
 *     worksAgain: what failed since the page opened no longer does.
 *     answerNext: the next message of one kind gets another message's recorded reply.
 *     changeAutomation: someone edits an automation while the page is open.
 *     changeState: an entity changes while the page is open.
 *     messagesSent: what the page has sent.
 * READS
 *     messages.json, replies.json, the page's own files and the texts in translations/en.json.
 */
import { readFileSync } from "node:fs";
import { basename } from "node:path";
import { THEMES } from "./theme.js";

const INTEGRATION = new URL("../../custom_components/roleplug/", import.meta.url);
const HOME_ASSISTANT = "http://home-assistant.test";
const PAGE_ADDRESS = "/roleplug";
const PAGE_FILES = "/panel/";
const NARROW_BELOW = 870; // where Home Assistant hides its sidebar
// What the page gets when the connection drops. A refusal by Home Assistant is just { code, message }.
const CONNECTION_LOST = { type: "result", success: false, error: { code: 3, message: "Connection lost" } };

const read = (file) => JSON.parse(readFileSync(new URL(file, import.meta.url)));
export const MESSAGES = read("messages.json");
const { states, replies } = read("replies.json");
export const REPLIES = replies;

// {step: {power: {title: "x"}}} -> {"step.power.title": "x"}, as Home Assistant sends them.
function flattened(texts, before = "") {
  return Object.entries(texts).flatMap(([key, value]) =>
    typeof value === "string" ? [[before + key, value]] : flattened(value, `${before}${key}.`));
}
const english = JSON.parse(readFileSync(new URL("translations/en.json", INTEGRATION)));
const texts = Object.fromEntries(flattened(english.config_subentries.virtual_switch));
const automations = Object.fromEntries(Object.values(MESSAGES).filter(({ config }) => config).map(({ config }) => [`config/automation/config/${config.id}`, config]));
const answers = Object.entries(MESSAGES).map(([title, message]) => ({ message, reply: title === "texts" ? { texts } : replies[title] }));

// Runs in the browser: the parts of Home Assistant's "hass" the page uses.
function startHomeAssistant({ answers, automations, states, failing, answering, userData, connectionLost, narrowBelow, pageAddress, darkMode }) {
  // The same message, whatever order its fields are in.
  const inOrder = (value) => (value && typeof value === "object" && !Array.isArray(value)
    ? Object.fromEntries(Object.keys(value).sort().map((key) => [key, inOrder(value[key])])) : value);
  const same = (one, other) => JSON.stringify(inOrder(one)) === JSON.stringify(inOrder(other));
  window.sent = [];
  window.failing = {};
  window.answering = {};
  const failIfAsked = (kind) => {
    const failure = kind === failing && !window.worksAgain ? connectionLost : window.failing[kind];
    delete window.failing[kind];
    if (failure) throw failure; // Home Assistant's own errors aren't Error objects either
  };
  let hass = {
    language: "en",
    config: { components: [] },
    themes: { darkMode },
    states,
    userData,
    callService: async (domain, service, data) => { window.sent.push({ domain, service, data }); failIfAsked(`${domain}.${service}`); },
    callApi: async (method, path, settings) => {
      window.sent.push({ method, path, ...(settings ? { settings } : {}) });
      failIfAsked(`${method} ${path}`);
      if (!automations[path]) throw { status_code: 404, body: { message: "Resource not found" } };
      if (method === "POST") automations[path] = structuredClone(settings);
      return structuredClone(automations[path]);
    },
    callWS: async (message) => {
      window.sent.push(message);
      failIfAsked(message.type);
      const instead = window.answering[message.type];
      delete window.answering[message.type];
      if (instead) return instead;
      if (answering[message.type]) return structuredClone(answering[message.type]);
      const answer = answers.find((each) => same(each.message, message));
      if (!answer) {
        reportError(new Error(`The page sent a message that isn't in messages.json: ${JSON.stringify(message)}`));
        throw { code: "unknown_command", message: "No answer recorded" };
      }
      return structuredClone(answer.reply);
    },
  };
  const page = document.createElement("roleplug-panel");
  const showAddress = () => { page.route = { prefix: pageAddress, path: location.pathname.slice(pageAddress.length) }; };
  window.addEventListener("location-changed", showAddress);
  page.narrow = innerWidth < narrowBelow;
  page.hass = hass;
  window.changeState = (entityId, state) => {
    // A new object each time, as Home Assistant does: the page compares it with the one before.
    hass = { ...hass, states: { ...hass.states, [entityId]: { ...hass.states[entityId], ...(typeof state === "string" ? { state } : state) } } };
    page.hass = hass;
  };
  window.changeAutomation = (path, changes) => { automations[path] = { ...automations[path], ...changes }; };
  showAddress();
  document.body.append(page);
}

/* address  after /roleplug: "", "/plugs", "/add" or "/switch/<id>"
 * failing  every message of this type fails, as when the connection drops
 * answering  the reply to every message of this type: {"roleplug/plugs": {...}}
 * userData  the user's own Home Assistant settings: {showEntityIdPicker: true}
 * changed  states other than the recorded ones: {"switch.plug_a": "unavailable"}, or with attributes:
 *          {"switch.plug_a": { state: "on", attributes: {...} }} */
export async function openPage(page, address, { theme = "light", failing = null, changed = {}, answering = {}, userData = {} } = {}) {
  page.wentWrong = [];
  page.on("pageerror", (error) => page.wentWrong.push(error.message));
  const colors = Object.entries(THEMES[theme]).map(([name, value]) => `${name}: ${value};`).join(" ");
  const document_ = `<!doctype html><html lang="en"><meta name="viewport" content="width=device-width">
    <style>html { ${colors} } body { margin: 0; }</style><body></body></html>`;
  await page.route("**/*", (route) => {
    const { pathname } = new URL(route.request().url());
    if (pathname.startsWith(PAGE_ADDRESS)) return route.fulfill({ contentType: "text/html", body: document_ });
    if (pathname.startsWith(PAGE_FILES)) {
      return route.fulfill({ contentType: "text/javascript", body: readFileSync(new URL(`panel/${basename(pathname)}`, INTEGRATION)) });
    }
    return route.fulfill({ status: 404 });
  });
  const now = Object.fromEntries(Object.entries(changed).map(([entityId, state]) => [entityId, { ...states[entityId], ...(typeof state === "string" ? { state } : state) }]));
  await page.goto(HOME_ASSISTANT + PAGE_ADDRESS + address);
  await page.addScriptTag({ type: "module", url: `${PAGE_FILES}roleplug-panel.js` });
  await page.evaluate(startHomeAssistant, { answers, automations, states: { ...states, ...now }, failing, answering, userData, connectionLost: CONNECTION_LOST, narrowBelow: NARROW_BELOW, pageAddress: PAGE_ADDRESS, darkMode: theme === "dark" });
}

/* What was failing since the page opened (failing, in openPage) works from now on. */
export const worksAgain = (page) => page.evaluate(() => { window.worksAgain = true; });

/* kind  a message's type, or an action such as "switch.turn_on" */
export const failNext = (page, kind, error = CONNECTION_LOST) =>
  page.evaluate(([failing, how]) => { window.failing[failing] = how; }, [kind, error]);

/* title  of the message in messages.json whose recorded reply to give */
export const answerNext = (page, type, title) =>
  page.evaluate(([kind, reply]) => { window.answering[kind] = reply; }, [type, replies[title]]);

/* The same, with parts of the reply different. */
export const answerNextWith = (page, type, title, different) =>
  page.evaluate(([kind, reply]) => { window.answering[kind] = reply; }, [type, { ...replies[title], ...different(replies[title]) }]);

export const changeState = (page, entityId, state) =>
  page.evaluate(([changed, to]) => window.changeState(changed, to), [entityId, state]);

/* How many pixels from top to bottom press this and nothing else. Measured near its start: a last line can be short.
   Magnified: a press lands on a whole pixel, which a link starting partway a pixel shares with what's next to it. The
   result is rounded to half a pixel, as the browser makes 30px 29.98 in some places. */
const NEAR_START = 20;
const MAGNIFIED = 8;
export const pressableHeight = (locator) => locator.evaluate((element, [nearStart, magnified]) => {
  element.scrollIntoView({ block: "center" });
  const root = element.getRootNode();
  const page = element.closest("main") || element.parentElement;
  const box = element.getBoundingClientRect();
  const around = page.getBoundingClientRect();
  const [x, y] = [box.left + Math.min(box.width / 2, nearStart), box.top + box.height / 2];
  const [across, middle] = [Math.round(window.innerWidth / 2), Math.round(window.innerHeight / 2)];
  const before = page.style.cssText;
  page.style.transformOrigin = `${x - around.left}px ${y - around.top}px`;
  page.style.transform = `translate(${across - x}px, ${middle - y}px) scale(${magnified})`;
  const presses = (down) => element.contains(root.elementFromPoint(across, down));
  let [top, bottom] = [middle, middle];
  while (presses(top - 1)) top -= 1;
  while (presses(bottom)) bottom += 1;
  page.style.cssText = before;
  return Math.round((bottom - top) / magnified * 2) / 2;
}, [NEAR_START, MAGNIFIED]);

/* Counts from now on what a screen reader would say by itself: each alert that's put on the page. saidSince() gives the count. */
export const listen = (page) => page.locator("main").evaluate((main) => {
  window.said = 0;
  new MutationObserver((changes) => {
    for (const added of changes.flatMap((change) => [...change.addedNodes])) {
      if (added.matches?.('[role="alert"]') || added.querySelector?.('[role="alert"]')) window.said += 1;
    }
  }).observe(main, { childList: true, subtree: true });
});
export const saidSince = (page) => page.evaluate(() => window.said);

/* How far apart the text and what's behind it are in brightness, from 1 to 21, by the usual formula
 * (WCAG). Paints the colors one over the other, so see-through ones count as they look. */
export const contrastOf = (locator) => locator.evaluate((element) => {
  const paint = document.createElement("canvas").getContext("2d", { willReadFrequently: true });
  const brightness = (color) => {
    paint.fillStyle = color;
    paint.fillRect(0, 0, 1, 1);
    const [red, green, blue] = [...paint.getImageData(0, 0, 1, 1).data].map((part) => {
      const share = part / 255;
      return share <= 0.04045 ? share / 12.92 : ((share + 0.055) / 1.055) ** 2.4;
    });
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue;
  };
  const around = [];
  for (let box = element; box; box = box.parentElement || box.getRootNode().host) around.unshift(getComputedStyle(box).backgroundColor);
  const behind = around.map(brightness).at(-1);
  const [darker, lighter] = [behind, brightness(getComputedStyle(element).color)].sort((one, other) => one - other);
  return (lighter + 0.05) / (darker + 0.05);
});

/* The color an element really has, with what's see-through painted over what's around it: [red, green, blue]. */
export const backgroundOf = (locator) => locator.evaluate((element) => {
  const paint = document.createElement("canvas").getContext("2d", { willReadFrequently: true });
  const around = [];
  for (let box = element; box; box = box.parentElement || box.getRootNode().host) around.unshift(getComputedStyle(box).backgroundColor);
  for (const color of around) {
    paint.fillStyle = color;
    paint.fillRect(0, 0, 1, 1);
  }
  return [...paint.getImageData(0, 0, 1, 1).data].slice(0, 3);
});

/* Someone edits an automation in Home Assistant while the page is open. path: "config/automation/config/<id>" */
export const changeAutomation = (page, path, changes) =>
  page.evaluate(([changed, to]) => window.changeAutomation(changed, to), [path, changes]);

export const messagesSent = (page) => page.evaluate(() => window.sent);
