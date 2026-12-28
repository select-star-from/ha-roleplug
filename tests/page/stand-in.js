/*
 * A stand-in for Home Assistant, so the page can be opened and clicked in a real browser.
 *
 * WHAT THIS DOES
 *     openPage: opens the page at one of its addresses, in a light or dark theme.
 *     It answers the page's messages with what RolePlug really said: replies.json, recorded and
 *     kept up to date by tests/test_page_replies.py. A message that isn't in messages.json is an
 *     error, so the page can't start sending something RolePlug was never asked.
 *     failNext: the next message of one kind fails instead, as when the connection drops.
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

const read = (file) => JSON.parse(readFileSync(new URL(file, import.meta.url)));
export const MESSAGES = read("messages.json");
const { states, replies } = read("replies.json");

// {step: {power: {title: "x"}}} -> {"step.power.title": "x"}, as Home Assistant sends them.
function flattened(texts, before = "") {
  return Object.entries(texts).flatMap(([key, value]) =>
    typeof value === "string" ? [[before + key, value]] : flattened(value, `${before}${key}.`));
}
const english = JSON.parse(readFileSync(new URL("translations/en.json", INTEGRATION)));
const texts = Object.fromEntries(flattened(english.config_subentries.virtual_switch));
const answers = Object.entries(MESSAGES).map(([title, message]) => ({ message, reply: title === "texts" ? { texts } : replies[title] }));

// Runs in the browser: the parts of Home Assistant's "hass" the page uses.
function startHomeAssistant({ answers, states, narrowBelow, pageAddress }) {
  // The same message, whatever order its fields are in.
  const inOrder = (value) => (value && typeof value === "object" && !Array.isArray(value)
    ? Object.fromEntries(Object.keys(value).sort().map((key) => [key, inOrder(value[key])])) : value);
  const same = (one, other) => JSON.stringify(inOrder(one)) === JSON.stringify(inOrder(other));
  window.sent = [];
  window.failing = {};
  const hass = {
    language: "en",
    config: { components: [] },
    states,
    callService: async (domain, service, data) => { window.sent.push({ domain, service, data }); },
    callWS: async (message) => {
      window.sent.push(message);
      const failure = window.failing[message.type];
      if (failure) {
        delete window.failing[message.type];
        throw { code: "unknown_error", message: failure }; // Home Assistant's own errors aren't Error objects either
      }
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
  showAddress();
  document.body.append(page);
}

/* address  after /roleplug: "", "/plugs", "/add" or "/switch/<id>" */
export async function openPage(page, address, { theme = "light" } = {}) {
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
  await page.goto(HOME_ASSISTANT + PAGE_ADDRESS + address);
  await page.addScriptTag({ type: "module", url: `${PAGE_FILES}roleplug-panel.js` });
  await page.evaluate(startHomeAssistant, { answers, states, narrowBelow: NARROW_BELOW, pageAddress: PAGE_ADDRESS });
}

export const failNext = (page, type, message) => page.evaluate(([kind, words]) => { window.failing[kind] = words; }, [type, message]);

export const messagesSent = (page) => page.evaluate(() => window.sent);
