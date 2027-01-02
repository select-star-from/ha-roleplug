/*
 * The page, clicked through in a real browser the way a person would.
 *
 * Home Assistant is a stand-in (stand-in.js) that answers with what RolePlug really says. The house:
 * Pump is on plug A, Pond on plug B, plug C is free, and Garden holds Pump and Pond. The automation
 * "Water the garden" uses Pump. When a bug turns up in the page, add a test
 * here that shows it, then fix it.
 */
import { expect, test } from "@playwright/test";
import { answerNext, answerNextWith, backgroundOf, changeAutomation, changeState, contrastOf, failNext, listen, MESSAGES, messagesSent, openPage, pressableHeight, REPLIES, saidSince, worksAgain } from "./stand-in.js";

const MIDDLE_MAY_DIFFER = 1; // px
const PHONE = { width: 375, height: 740 };
const DESKTOP = { width: 1440, height: 1000 };
const TARGET = 40; // DESIGN.md
const LISTED_LINK = 30; // DESIGN.md
const LOPSIDED = 1.6; // times as long as the other column
const PUMP_PAGE = "/switch/id_of_Pump";
const GARDEN_PAGE = "/switch/id_of_Garden";
const LOOKUP = "roleplug/plug_power_sensors";
const THEMES = ["light", "dark"];
const READABLE = 4.5; // DESIGN.md
const BLUE_ON_WHITE = 3.2; // Home Assistant's own, in its light theme: 3.26
const STANDS_OUT = 8; // of 255, between two shades of gray
const EVERY_VIEW = {
  "the list": (page) => openPage(page, ""),
  "the Plugs tab": (page) => openPage(page, "/plugs"),
  "a switch's page": (page) => openPage(page, PUMP_PAGE),
  "a group's page": (page) => openPage(page, GARDEN_PAGE),
  "adding a switch": (page) => openPage(page, "/add"),
  "choosing its plugs": (page) => answerUpToThePlugs(page, "Fountain"),
};

const press = (page, name) => page.getByRole("button", { name, exact: true }).click();
const question = (page) => page.getByRole("heading", { level: 2 });

async function answerUpToThePlugs(page, name, options) {
  await openPage(page, "/add", options);
  await page.getByRole("radio", { name: /^An appliance/ }).click();
  await press(page, "Next");
  await page.getByRole("textbox", { name: "Name" }).fill(name);
  await press(page, "Next");
  await page.getByRole("checkbox", { name: /^Plug C/ }).check();
}

test.afterEach(({ page }) => {
  expect(page.wentWrong, "errors in the page").toEqual([]);
});

test("adding a switch asks every question and saves the answers", async ({ page }) => {
  await answerUpToThePlugs(page, "Fountain");
  await press(page, "Next");
  await expect(question(page)).toHaveText("Should Fountain control other virtual switches too?");
  await press(page, "Skip");
  await expect(question(page)).toHaveText("Do you want to know when Fountain is actually working?");
  await page.getByRole("radio", { name: /^Yes/ }).click();
  await page.getByRole("spinbutton", { name: "Counts as stopped after" }).fill("180");
  await press(page, "Next");
  await expect(question(page)).toHaveText("Keep a running total of the energy Fountain uses?");
  await page.getByRole("radio", { name: /^Yes/ }).click();
  await press(page, "Next");
  await expect(question(page)).toHaveText("Will automations turn Fountain on and off on a schedule?");
  await page.getByRole("radio", { name: /^No/ }).click();
  await press(page, "Next");
  await press(page, "Create Fountain");
  await expect(question(page)).toContainText("Fountain");
  expect((await messagesSent(page)).at(-1)).toEqual(MESSAGES["saved: Fountain added"]);
});

const NIGHT = "moving: Pump off at night uses plug A";
const NIGHT_SETTINGS = "config/automation/config/night";
const useItInstead = async (page) => {
  await openPage(page, "/plugs");
  await page.getByRole("button", { name: /switch Plug A directly/ }).click();
  await press(page, "Use Pump instead of Plug A in Pump off at night");
};

test("the Plugs tab shows what changes if an automation uses the virtual switch", async ({ page }) => {
  await useItInstead(page);
  const preview = page.getByRole("region", { name: "Use Pump in Pump off at night" });
  await expect(preview.getByText("Turn off Plug A becomes Turn off Pump")).toBeVisible();
  await expect(preview.getByRole("heading")).toHaveCSS("font-size", "14px"); // smaller than a card's title
  await expect(preview.getByText("Plug A is also used in a trigger.")).toBeVisible();
  expect((await messagesSent(page)).at(-1)).toEqual(MESSAGES[NIGHT]);
  await changeState(page, "switch.plug_b", "off"); // redrawn, and still open
  await expect(preview).toBeVisible();
  await press(page, "Close");
  await expect(preview).toHaveCount(0);
});

test("it says which other plugs would switch along", async ({ page }) => {
  await openPage(page, "/plugs");
  await answerNextWith(page, "roleplug/move_automation", NIGHT, ({ moves }) => ({ moves: [{ ...moves[0], also: ["Plug C"] }], still_used_in: [] }));
  await page.getByRole("button", { name: /switch Plug A directly/ }).click();
  await press(page, "Use Pump instead of Plug A in Pump off at night");
  await expect(page.getByText("Pump also switches the plug Plug C, so this automation would too.")).toBeVisible();
});

test("it shows the brightness and fade that go along", async ({ page }) => {
  await openPage(page, "/plugs");
  const settings = [{ brightness_pct: 40, transition: 3 }, { brightness: 128 }, { brightness_pct: "{{ level }}" }];
  await answerNextWith(page, "roleplug/move_automation", NIGHT, ({ moves }) => ({ moves: settings.map((each) => ({ ...moves[0], verb: "turn_on", settings: each })) }));
  await page.getByRole("button", { name: /switch Plug A directly/ }).click();
  await press(page, "Use Pump instead of Plug A in Pump off at night");
  await expect(page.getByText("Turn on Plug A at 40%, fading over 3 seconds becomes Turn on Pump at 40%, fading over 3 seconds")).toBeVisible();
  await expect(page.getByText("Turn on Plug A at 50% becomes Turn on Pump at 50%")).toBeVisible();
  await expect(page.getByText("Turn on Pump at the brightness it works out")).toBeVisible();
});

test("an automation written by hand, or one that can't be read, says so", async ({ page }) => {
  await openPage(page, "/plugs");
  await failNext(page, `GET ${NIGHT_SETTINGS}`, { status_code: 404 });
  await page.getByRole("button", { name: /switch Plug A directly/ }).click();
  await press(page, "Use Pump instead of Plug A in Pump off at night");
  await expect(page.getByText(/written by hand in YAML/)).toBeVisible();
  await press(page, "Close");
  await failNext(page, `GET ${NIGHT_SETTINGS}`);
  await press(page, "Use Pump instead of Plug A in Pump off at night");
  await expect(page.getByRole("alert")).toContainText("Couldn't read Pump off at night");
  await expect(page.getByRole("alert").locator("b")).toHaveText("Pump off at night");
});

const CHANGED = "changed by RolePlug: Pump off at night";
const { before: NIGHT_BEFORE, after: NIGHT_AFTER } = MESSAGES["changed: Pump off at night"];
const saved = async (page) => (await messagesSent(page)).filter(({ method }) => method === "POST").map(({ settings }) => settings);
const changeIt = async (page) => {
  await useItInstead(page);
  await answerNext(page, "roleplug/moved_automations", CHANGED);
  await press(page, "Change this automation");
  await expect(page.getByText("Now uses the virtual switch Pump")).toBeVisible();
};

test("changing an automation stores how it was first, and Undo puts it back", async ({ page }) => {
  await changeIt(page);
  await expect(page.getByRole("region", { name: "Use Pump in Pump off at night" })).toHaveCount(0);
  const sent = await messagesSent(page);
  const remembered = sent.findIndex(({ type }) => type === "roleplug/remember_move");
  expect(sent[remembered]).toEqual(MESSAGES["changed: Pump off at night"]);
  expect(sent[remembered + 1]).toEqual({ method: "POST", path: NIGHT_SETTINGS, settings: NIGHT_AFTER });
  await press(page, "Undo Pump off at night");
  await expect(page.getByRole("region", { name: "Changed by RolePlug" })).toHaveCount(0);
  expect(await saved(page)).toEqual([NIGHT_AFTER, NIGHT_BEFORE]);
});

test("a changed automation is no longer flagged, as soon as Home Assistant has reloaded it", async ({ page }) => {
  await useItInstead(page);
  await answerNext(page, "roleplug/moved_automations", CHANGED);
  await press(page, "Change this automation");
  await expect(page.getByText("Now uses the virtual switch Pump")).toBeVisible();
  // Until now the recorded answer still had it, as just before the reload. This is the next one.
  await answerNextWith(page, "roleplug/plugs", "plugs tab", ({ plugs }) => ({ plugs: plugs.map((plug) => ({ ...plug, used_by: [] })) }));
  await expect(page.getByRole("button", { name: /switch Plug A directly/ })).toHaveCount(0);
});

const TELL_ME = { entity_id: "automation.tell_me", name: "Tell me", kind: "automation", edit_path: "/config/automation/edit/tell_me" };
const alsoWatched = ({ plugs }) => ({ plugs: plugs.map((plug) => (plug.name === "Plug C" || plug.name === "Plug A" ? { ...plug, watched_by: [TELL_ME] } : plug)) });

test("automations that only watch a plug are listed without a warning", async ({ page }) => {
  const plugs = alsoWatched(REPLIES["plugs tab"]);
  await openPage(page, "/plugs", { answering: { "roleplug/plugs": { ...REPLIES["plugs tab"], ...plugs } } });
  await expect(page.getByRole("radio", { name: "Switched directly (1)" })).toBeVisible();
  await page.getByRole("button", { name: /only watch Plug C/ }).click();
  await expect(page.getByText("Watched by", { exact: true })).toBeVisible();
  await expect(page.getByText("If you replace Plug C, change these by hand.")).toBeVisible();
  await expect(page.getByRole("link", { name: "Tell me" })).toHaveAttribute("href", TELL_ME.edit_path);
  await expect(page.getByRole("button", { name: /instead/ })).toHaveCount(0);
  await page.getByRole("button", { name: /switch Plug A directly/ }).click();
  await expect(page.getByText("Also watched by", { exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: /instead/ })).toHaveCount(1); // only for the one that switches it
});

test("Keep takes the change off the list and leaves the automation alone", async ({ page }) => {
  await changeIt(page);
  await press(page, "Keep Pump off at night");
  await expect(page.getByRole("region", { name: "Changed by RolePlug" })).toHaveCount(0);
  expect(await saved(page)).toEqual([NIGHT_AFTER]);
});

test("Undo asks first if it would lose a later change", async ({ page }) => {
  await changeIt(page);
  await changeAutomation(page, NIGHT_SETTINGS, { alias: "Edited" });
  await press(page, "Undo Pump off at night");
  await expect(page.getByRole("alert")).toContainText("the later changes are lost");
  expect(await saved(page)).toEqual([NIGHT_AFTER]);
  await press(page, "Cancel");
  await press(page, "Undo Pump off at night");
  await press(page, "Undo and lose later changes");
  await expect(page.getByRole("region", { name: "Changed by RolePlug" })).toHaveCount(0);
  expect(await saved(page)).toEqual([NIGHT_AFTER, NIGHT_BEFORE]);
});

test("nothing to undo once the automation is deleted", async ({ page }) => {
  await changeIt(page);
  await failNext(page, `GET ${NIGHT_SETTINGS}`, { status_code: 404 });
  await press(page, "Undo Pump off at night");
  await expect(page.getByRole("alert")).toContainText("no longer exists");
});

test("an automation edited since the preview is shown again before it's changed", async ({ page }) => {
  await useItInstead(page);
  await expect(page.getByRole("button", { name: "Change this automation" })).toBeVisible();
  await changeAutomation(page, NIGHT_SETTINGS, { description: "Edited" });
  // What RolePlug says about the edited one isn't recorded; the page only passes it on.
  await answerNext(page, "roleplug/move_automation", NIGHT);
  await press(page, "Change this automation");
  await expect(page.getByRole("alert")).toContainText("was changed meanwhile");
  expect(await saved(page)).toEqual([]);
});

test("a refused change says why and leaves nothing to undo; without an answer the undo stays", async ({ page }) => {
  const forgotten = async () => (await messagesSent(page)).filter(({ type }) => type === "roleplug/forget_move");
  await useItInstead(page);
  await failNext(page, `POST ${NIGHT_SETTINGS}`);
  await press(page, "Change this automation");
  await expect(page.getByRole("alert")).toContainText("Couldn't change Pump off at night: Connection lost.");
  expect(await forgotten()).toEqual([]);
  await failNext(page, `POST ${NIGHT_SETTINGS}`, { status_code: 400, body: { message: "Message malformed" } });
  await press(page, "Change this automation");
  await expect(page.getByRole("alert")).toContainText("Message malformed");
  expect(await forgotten()).toEqual([MESSAGES["refused: Pump off at night"]]);
});

test("how long a plug may be offline can be changed", async ({ page }) => {
  await openPage(page, PUMP_PAGE);
  await expect(page.getByText("Warning after 24 hours")).toBeVisible();
  await press(page, "Change Offline plugs");
  await expect(question(page)).toHaveText("When should you hear that one of Pump's plugs is offline?");
  await page.getByRole("radio", { name: "After 1 hour", exact: true }).click();
  await press(page, "Save");
  await expect(page.getByRole("heading", { name: "Setup" })).toBeVisible();
  expect(await messagesSent(page)).toContainEqual(MESSAGES["saved: Pump warns after an hour"]);
});

test("the arrow keys choose an answer, and Tab goes on to the buttons", async ({ page }) => {
  await openPage(page, "/add");
  const answers = page.getByRole("radio");
  const last = await answers.count() - 1;
  await expect(question(page)).toBeFocused();
  await page.keyboard.press("Tab"); // nothing chosen yet: the first
  await expect(answers.first()).toBeFocused();
  await expect(answers.first()).not.toBeChecked();
  await page.keyboard.press("ArrowDown");
  await expect(answers.nth(1)).toBeFocused();
  await expect(answers.nth(1)).toBeChecked();
  await page.keyboard.press("ArrowLeft");
  await page.keyboard.press("ArrowUp"); // from the first to the last
  await expect(answers.nth(last)).toBeFocused();
  await expect(answers.nth(last)).toBeChecked();
  await page.keyboard.press("ArrowRight");
  await expect(answers.first()).toBeChecked();
  await expect(page.getByRole("radio", { checked: true })).toHaveCount(1);
  await page.keyboard.press("Tab");
  await expect(page.getByRole("button", { name: /^(Cancel|Next)$/ }).and(page.locator(":focus"))).toHaveCount(1);
  await page.keyboard.press("Shift+Tab"); // back to the chosen one
  await expect(answers.first()).toBeFocused();
  await expect(question(page)).toBeVisible(); // still the same question
});

test("the arrow keys choose a filter on the Plugs tab", async ({ page }) => {
  await openPage(page, "/plugs");
  const filters = page.getByRole("radiogroup", { name: "Show" }).getByRole("radio");
  await filters.first().focus();
  await page.keyboard.press("ArrowRight");
  await expect(filters.nth(1)).toBeFocused();
  await expect(filters.nth(1)).toBeChecked();
  await changeState(page, "switch.plug_b", "off"); // redrawn
  await expect(filters.nth(1)).toBeFocused();
  await page.keyboard.press("Alt+ArrowRight"); // the browser's own
  await expect(filters.nth(1)).toBeChecked();
  await page.keyboard.press("ArrowLeft");
  await expect(filters.first()).toBeChecked();
});

test("only a switch with plugs of its own has a warning to set", async ({ page }) => {
  await openPage(page, GARDEN_PAGE);
  await expect(page.getByRole("button", { name: "Change In service dates" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Change Offline plugs" })).toHaveCount(0);
});

// Ten days in which it worked twice, for an hour and for two.
const WORKED_TWICE = ({ start }) => ({
  suggestion: {
    running_above_watts: 40, running_for_seconds: 5, stopped_for_seconds: 210, idle_watts: 1.2, working_watts: 345.6,
    runs: [[start + 90000, start + 93600], [start + 400000, start + 407200]],
  },
  why_not: null,
  watts: Array.from({ length: 240 }, (_, step) => (step === 25 || step === 111 || step === 112 ? 2000 : 1.2)),
});
const SUGGEST = "roleplug/suggest_running";

test("Running suggests its numbers from the past power, and fills them in", async ({ page }) => {
  await openPage(page, PUMP_PAGE);
  await answerNextWith(page, SUGGEST, "past power of plug A", WORKED_TWICE);
  await press(page, "Change Running");
  await expect(page.getByText("Suggested: running above 40 W for 5 seconds, stopped after 210 seconds below that.")).toBeVisible();
  await expect(page.getByText("Idle, it draws about 1.2 W, working about 346 W. With these numbers it would have run 2 times, usually for about 2 h.")).toBeVisible();
  await expect(page.getByRole("spinbutton", { name: "Counts as running above" })).toHaveValue("35"); // not until asked to
  await press(page, "Use these numbers");
  await expect(page.getByRole("spinbutton", { name: "Counts as running above" })).toHaveValue("40");
  await expect(page.getByRole("spinbutton", { name: "Counts as stopped after" })).toHaveValue("210");
  await expect(page.getByText("These are the numbers filled in now.")).toBeVisible();
  await page.getByRole("spinbutton", { name: "Counts as running above" }).fill("50");
  await expect(page.getByRole("button", { name: "Use these numbers" })).toBeVisible();
  expect((await messagesSent(page)).filter(({ type }) => type === SUGGEST)).toHaveLength(1);
});

test("without a suggestion for Running it says why, and another period can be tried", async ({ page }) => {
  await openPage(page, PUMP_PAGE);
  await press(page, "Change Running");
  await expect(page.getByText(/^Home Assistant doesn't have enough of its past power yet/)).toBeVisible();
  await failNext(page, SUGGEST);
  await page.getByRole("combobox", { name: "Period to look at" }).selectOption("Last day");
  await expect(page.getByRole("alert")).toContainText("Couldn't look up its past power: Connection lost.");
  await expect(page.getByRole("spinbutton", { name: "Counts as running above" })).toHaveValue("35");
});

test("a failed power sensor lookup is said, and Next tries again", async ({ page }) => {
  await answerUpToThePlugs(page, "Fountain");
  await failNext(page, LOOKUP);
  await press(page, "Next");
  await expect(page.getByRole("alert")).toContainText("Couldn't look up the plugs' power sensors: Connection lost.");
  await expect(question(page)).toHaveText("Which plugs power Fountain?");
  await expect(page.getByRole("checkbox", { name: /^Plug C/ })).toBeChecked();

  await press(page, "Next");
  await expect(page.getByRole("alert")).toHaveCount(0);
  await press(page, "Skip");
  await expect(question(page)).toHaveText("Do you want to know when Fountain is actually working?");
});

test("a switch with only virtual switches in it can track their energy, and says it's counted twice", async ({ page }) => {
  await openPage(page, "/add");
  await page.getByRole("radio", { name: /^Something else/ }).click();
  await press(page, "Next");
  await page.getByRole("textbox", { name: "Name" }).fill("Terrace");
  await press(page, "Next");
  await press(page, "Skip for now");
  await page.getByRole("checkbox", { name: /^Pump/ }).check();
  await press(page, "Next");
  await page.getByRole("radio", { name: /^When any plug is on/ }).click();
  await press(page, "Next");
  await expect(question(page)).toHaveText("Keep a running total of the energy Terrace uses?"); // Running isn't asked
  await expect(page.getByText(/^Power readings from .*, now 40/)).toBeVisible();
  await expect(page.getByText(/^This total includes/)).toHaveCount(0);
  await page.getByRole("radio", { name: /^Yes/ }).click();
  await expect(page.getByText("This total includes the virtual switch Pump. If you add both to the Energy dashboard, set the Upstream device of Pump to Terrace there.")).toBeVisible();
  await press(page, "Next");
  await page.getByRole("radio", { name: /^No/ }).click();
  await press(page, "Next");
  await press(page, "Create Terrace");
  expect((await messagesSent(page)).at(-1)).toEqual(MESSAGES["saved: Terrace added"]);
});

test("a switch in a group that tracks energy says so too", async ({ page }) => {
  await openPage(page, PUMP_PAGE);
  await press(page, "Change Energy use");
  await expect(page.getByText("The virtual switch Garden includes this total. If you add both to the Energy dashboard, set the Upstream device of Pump to Garden there.")).toBeVisible();
});

test("energy this season says which day it counts from, and isn't there before the first season", async ({ page }) => {
  await openPage(page, PUMP_PAGE);
  await expect(page.getByText("Energy this season")).toBeVisible();
  await expect(page.getByText("From Jun 15, 2026")).toBeVisible();
  await openPage(page, PUMP_PAGE, { changed: { "sensor.pump_energy_this_season": { state: "unknown", attributes: { counted_from: null } } } });
  await expect(page.getByText("Energy used")).toBeVisible();
  await expect(page.getByText("Energy this season")).toHaveCount(0);
});

test("changing the dates says what happens to energy this season, before saving", async ({ page }) => {
  await openPage(page, PUMP_PAGE);
  await press(page, "Change In service dates");
  await expect(question(page)).toHaveText("Put Pump in service on dates every year?");
  await expect(page.getByRole("status")).toHaveText("");
  await page.getByRole("checkbox", { name: /^Last day/ }).uncheck();
  await expect(page.getByRole("status")).toHaveText("Energy this season carries on from 0.0 kWh.");
  await page.getByRole("radio", { name: /^No, only by hand/ }).click();
  await expect(page.getByRole("status")).toHaveText("This also removes Energy this season, now at 0.0 kWh. The energy total stays.");
});

for (const nothing of ["unavailable", "unknown"]) {
  test(`a sensor that has nothing to say has no reading: ${nothing}`, async ({ page }) => {
    const sensors = ["binary_sensor.pump_running", "sensor.pump_power", "sensor.pump_energy", "sensor.pump_energy_this_season", "sensor.plug_a_power"];
    await openPage(page, PUMP_PAGE, { changed: Object.fromEntries(sensors.map((sensor) => [sensor, nothing])) });
    const power = page.locator("section", { has: page.getByRole("heading", { name: "Power", exact: true }) });
    await expect(power.locator(".tile b")).toHaveText(["No reading", "No reading", "No reading", "No reading"]);
    await press(page, "Change Energy use");
    await expect(page.getByText(/^Power readings from .*, now no reading\.$/)).toBeVisible();
    await press(page, "Cancel");
    await press(page, "Change Power readings");
    await expect(page.locator("label", { has: page.getByRole("checkbox", { name: /^sensor.plug_a_power/ }) })).toContainText("no reading");
    await expect(page.locator("main")).not.toContainText(nothing);
  });
}

test("a sensor that reads 0 shows its 0", async ({ page }) => {
  await openPage(page, PUMP_PAGE, { changed: { "sensor.pump_power": "0" } });
  await expect(page.locator(".tile", { hasText: "Power now" }).locator("b")).toHaveText("0 W");
});

test("power sensors that count the same power are named, and can be reviewed", async ({ page }) => {
  const pump = REPLIES["Pump's page"];
  const chosen = ["sensor.plug_a_power", "sensor.plug_b_power"];
  const twice = { ...pump, power_added_up_twice: chosen, settings: { ...pump.settings, power_sensors: chosen } };
  await openPage(page, PUMP_PAGE);
  await expect(page.getByRole("button", { name: "Review power sensors" })).toHaveCount(0);
  await openPage(page, PUMP_PAGE, { answering: { "roleplug/switch": twice } });
  await expect(page.getByText(/^.+ and .+ have some of the same power in them, so Pump shows too much\./)).toBeVisible();
  await press(page, "Review power sensors");
  await expect(question(page)).toHaveText("Which sensors measure the power for Pump?");
  await expect(page.getByRole("checkbox", { checked: true })).toHaveCount(chosen.length);
});

test("a power sensor that counts the switch itself can't be chosen", async ({ page }) => {
  const pump = REPLIES["Pump's page"];
  const chosen = { ...pump, settings: { ...pump.settings, power_sensors: ["sensor.plug_a_power", "sensor.pump_power"] } };
  const sensor = { state: "40", attributes: { device_class: "power", unit_of_measurement: "W" } };
  const changed = { "sensor.pump_power": sensor, "sensor.garden_power": sensor, "sensor.pond_power": sensor };
  await openPage(page, PUMP_PAGE, { answering: { "roleplug/switch": chosen }, changed });
  await press(page, "Change Power readings");
  await expect(page.getByRole("checkbox", { name: /^sensor.pond_power/ })).toBeVisible();
  await expect(page.getByRole("checkbox", { name: /^sensor.(pump|garden)_power/ })).toHaveCount(0);
  await expect(page.getByRole("checkbox", { checked: true })).toHaveCount(1);
});

test("power sensors can be chosen if RolePlug was updated and Home Assistant hasn't restarted", async ({ page }) => {
  const before = structuredClone(REPLIES["Pump's page"]);
  delete before.power_from_switches.counts_this_one;
  await openPage(page, PUMP_PAGE, { answering: { "roleplug/switch": before } });
  await press(page, "Change Power readings");
  await expect(question(page)).toHaveText("Which sensors measure the power for Pump?");
});

test("a switch's page still opens if RolePlug was updated and Home Assistant hasn't restarted", async ({ page }) => {
  const before = { ...REPLIES["Pump's page"] };
  delete before.power_added_up_twice;
  await openPage(page, PUMP_PAGE, { answering: { "roleplug/switch": before } });
  await expect(page.getByRole("heading", { name: "Power", exact: true })).toBeVisible();
});

test("without any plugs, the Plugs tab and the question about plugs say so", async ({ page }) => {
  const none = { "roleplug/plugs": { ...REPLIES["plugs tab"], plugs: [] }, "roleplug/add_choices": { ...REPLIES["adding: choices"], plugs: [] } };
  await openPage(page, "/plugs", { answering: none });
  await expect(page.getByText("No smart plugs found in Home Assistant", { exact: true })).toBeVisible();
  await expect(page.getByText("Once you add a smart plug to Home Assistant, RolePlug lists the plug on this tab.", { exact: true })).toBeVisible(); // on a line of its own
  await expect(page.getByRole("searchbox")).toBeHidden();
  await openPage(page, PUMP_PAGE, { answering: none });
  await press(page, "Add plug");
  await expect(page.getByText("There are no plugs to choose from yet.")).toBeVisible();
});

const COUNTED_TWICE = { "roleplug/energy_counted_twice": { counted_twice: [
  { way_out: "set_upstream", first: "Pump", second: "Garden", switch_ids: ["id_of_Pump", "id_of_Garden"] },
  { way_out: "plugs_own", first: "Pump", second: "Plug A energy", switch_ids: ["id_of_Pump"] },
] } };

test("energy counted twice: the list says so, and the switch's page how to fix it", async ({ page }) => {
  await openPage(page, "", { answering: COUNTED_TWICE });
  await expect(page.getByText(/energy counted twice/)).toHaveCount(2);
  await openPage(page, GARDEN_PAGE, { answering: COUNTED_TWICE });
  await expect(page.getByText("The Energy dashboard counts Pump twice: on its own and as part of Garden. In the Energy settings, set Pump's Upstream device to Garden.")).toBeVisible();
  await expect(page.getByText(/the plug's own sensor/)).toHaveCount(0); // that one is about Pump
  await openPage(page, PUMP_PAGE, { answering: COUNTED_TWICE });
  await expect(page.getByText("The Energy dashboard counts both Pump and Plug A energy, the plug's own sensor for the same energy. Remove one of them there.")).toBeVisible();
  await press(page, "Open Energy settings");
  await expect(page).toHaveURL(/\/config\/energy$/);
});

test("the pages work without an answer about the Energy dashboard", async ({ page }) => {
  await openPage(page, "", { failing: "roleplug/energy_counted_twice" });
  await expect(page.locator(".row-item")).toHaveCount(3);
  await expect(page.getByRole("alert")).toHaveCount(0);
});

test("changing a group's setup saves at once and keeps its energy total", async ({ page }) => {
  await openPage(page, GARDEN_PAGE);
  await press(page, "Change Shows as on");
  await page.getByRole("radio", { name: /^Only when every plug is on/ }).click();
  await press(page, "Save");
  await expect(page.getByRole("heading", { name: "Setup" })).toBeVisible();
  expect(await messagesSent(page)).toContainEqual(MESSAGES["saved: Garden shows as on when all are"]);
});

test("taking every switch out of a group keeps its energy total", async ({ page }) => {
  await openPage(page, GARDEN_PAGE);
  await press(page, "Choose virtual switches");
  await page.getByRole("checkbox", { name: /^Pump/ }).uncheck();
  await page.getByRole("checkbox", { name: /^Pond/ }).uncheck();
  await press(page, "Save");
  await expect(page.getByRole("heading", { name: "Setup" })).toBeVisible();
  expect(await messagesSent(page)).toContainEqual(MESSAGES["saved: Garden emptied"]);
});

test("a group lists every plug behind it, and looks again when a switch inside is put away", async ({ page }) => {
  await openPage(page, GARDEN_PAGE);
  const card = page.locator("section", { has: page.getByRole("heading", { name: "Every plug", exact: true }) });
  await expect(card.locator(".item")).toHaveCount(2);
  await expect(card).toContainText("Through Pump");
  await expect(card).toContainText("Through Pond");
  await expect(card.getByText("Out of service")).toHaveCount(0);

  await answerNextWith(page, "roleplug/switch", "Garden's page", (garden) => ({
    every_plug: garden.every_plug.map((plug) => ({ ...plug, in_service: plug.through[0] !== "Pond" })),
  }));
  await changeState(page, "switch.pond_in_service", "off");
  await expect(card.locator(".item").last()).toContainText("Through PondOut of service");

  await openPage(page, PUMP_PAGE);
  await expect(page.getByRole("heading", { name: "Assigned plugs" })).toBeVisible();
  await expect(card).toHaveCount(0);
});

test("partly on: the rest can be turned on without turning any off", async ({ page }) => {
  await openPage(page, GARDEN_PAGE);
  await expect(page.getByRole("button", { name: "Turn the rest on" })).toHaveCount(0);

  const attributes = { plugs_on: ["switch.plug_a"], plugs_off: ["switch.plug_b"] };
  await openPage(page, GARDEN_PAGE, { changed: { "binary_sensor.garden_partly_on": { state: "on", attributes } } });
  await expect(page.getByText("Partly on: 1 of 2 plugs")).toBeVisible();
  await press(page, "Turn the rest on");
  await press(page, "Turn the rest off");
  const actions = (await messagesSent(page)).filter((sent) => sent.service);
  expect(actions).toEqual(["turn_on", "turn_off"].map((service) => ({ domain: "switch", service, data: { entity_id: "switch.garden" } })));
});

test("plugs and switches in a card open by the icon beside their name", async ({ page }) => {
  await openPage(page, PUMP_PAGE);
  await expect(page.getByRole("link", { name: "Open Plug A's device page" })).toHaveAttribute("href", "/config/devices/device/device_of_plug_a");
  await openPage(page, GARDEN_PAGE);
  await page.getByRole("link", { name: "Open Pump", exact: true }).click();
  await expect(page.getByRole("button", { name: "Change Name" })).toBeVisible();
  await expect(page).toHaveURL(/id_of_Pump$/);
});

test("changing the name keeps every other setting", async ({ page }) => {
  await openPage(page, PUMP_PAGE);
  await press(page, "Change Name");
  await page.getByRole("textbox", { name: "Name" }).fill("Garden Pump");
  await press(page, "Save");
  await press(page, "Keep entity IDs");
  await expect(page.getByRole("heading", { name: "Setup" })).toBeVisible();
  const sent = await messagesSent(page);
  expect(sent).toContainEqual(MESSAGES["saved: Pump renamed"]);
  expect(sent.map((message) => message.type)).not.toContain("roleplug/change_entity_ids");
});

async function renamePump(page, options) {
  await openPage(page, PUMP_PAGE, options);
  await press(page, "Change Name");
  await page.getByRole("textbox", { name: "Name" }).fill("Garden Pump");
  await press(page, "Save");
}

test("after a new name, it offers entity IDs that match and says what uses the old ones", async ({ page }) => {
  await renamePump(page);
  await expect(question(page)).toHaveText("Change the entity IDs to match the name?");
  await expect(page.getByText("switch.pump becomes switch.garden_pump", { exact: true })).toBeVisible();
  await expect(page.getByText("Water the garden")).toBeVisible();
  await failNext(page, "roleplug/change_entity_ids");
  await press(page, "Change entity IDs");
  await expect(page.getByRole("alert")).toHaveText("Couldn't change the entity IDs: Connection lost.");
  await press(page, "Change entity IDs");
  await expect(page.getByRole("heading", { name: "Setup" })).toBeVisible();
  expect(await messagesSent(page)).toContainEqual(MESSAGES["Garden Pump: entity IDs changed to match"]);
});

test("an entity ID can be typed, and one that can't be used is refused in words", async ({ page }) => {
  await openPage(page, PUMP_PAGE);
  await press(page, "Change Entity ID");
  const box = page.getByRole("textbox", { name: "Entity ID" });
  await expect(box).toHaveValue("pump");
  await box.fill("back pump");
  await press(page, "Change entity IDs");
  await expect(page.getByRole("alert")).toContainText("switch.back pump can't be used");
  await box.fill("pond");
  await expect(page.getByRole("alert")).toHaveCount(0);
  await press(page, "Change entity IDs");
  await expect(page.getByRole("alert")).toContainText("switch.pond is already used");
  await box.fill("switch.Back_Pump"); // the whole ID, as someone might paste it
  await expect(page.getByText("switch.pump_in_service becomes switch.back_pump_in_service", { exact: true })).toBeVisible();
  await press(page, "Change entity IDs");
  await expect(page.getByRole("heading", { name: "Setup" })).toBeVisible();
  expect(await messagesSent(page)).toContainEqual(MESSAGES["Garden Pump: entity IDs changed to typed ones"]);
});

test("when the entity IDs can't be looked up, the new name is still saved", async ({ page }) => {
  await renamePump(page, { failing: "roleplug/entity_id_changes" });
  await expect(page.getByRole("heading", { name: "Setup" })).toBeVisible();
});

test("a refused save goes back to the question it's about, and says why", async ({ page }) => {
  await openPage(page, PUMP_PAGE);
  await press(page, "Add plug");
  await page.getByRole("checkbox", { name: /^Plug B/ }).check();
  await press(page, "Next");
  await expect(question(page)).toHaveText("When should Pump show as on?"); // new, now that there are two plugs
  await expect(page.getByText("Pump has 2 plugs. Sometimes only some of them are on.")).toBeVisible();
  await page.getByRole("radio", { name: /^Only when every plug is on/ }).click();
  await press(page, "Save");

  await expect(question(page)).toHaveText("Which plugs power Pump?");
  await expect(page.getByRole("alert")).toContainText("The virtual switch Pond is in service on one of these plugs");
  await expect(page.getByRole("button", { name: "Take Pond out of service and save" })).toBeVisible();
  expect(await messagesSent(page)).toContainEqual(MESSAGES["refused: Pump with plug B, where Pond is in service"]);
});

// What fails, what to press, and what it then says. The reason comes after it.
const FAILURES = [
  ["switch.turn_off", "Pump on or off", "Couldn't turn off Pump"],
  ["switch.turn_off", "In service", "Couldn't take Pump out of service"],
  ["switch.turn_off", "Automatic schedule", "Couldn't turn off Pump's Automatic schedule switch"],
  ["roleplug/update_switch", "Remove Plug A from Pump", "Couldn't remove the plug Plug A from Pump"],
  ["roleplug/delete_switch", "Delete Pump", "Couldn't delete Pump"],
];
for (const [kind, control, said] of FAILURES) {
  test(`when the connection drops, it says what failed: ${said}`, async ({ page }) => {
    await openPage(page, PUMP_PAGE);
    await failNext(page, kind);
    await page.getByRole(/^(Remove|Delete)/.test(control) ? "button" : "switch", { name: control, exact: true }).click();
    if (control.startsWith("Delete")) await press(page, control); // asks to confirm first
    await expect(page.getByRole("alert")).toHaveText(`${said}: Connection lost.`);
  });
}

// Anything that changes in Home Assistant can redraw the page.
async function thingsChange(page) {
  for (const state of ["off", "on", "off", "on"]) {
    await changeState(page, "switch.plug_a", state);
    await changeState(page, "switch.plug_c", state);
  }
}

const LOADING = [
  ["", "roleplug/switches", "Couldn't load your virtual switches", "Pump"],
  ["/plugs", "roleplug/plugs", "Couldn't load your plugs", "Plug A"],
  [PUMP_PAGE, "roleplug/switch", "Couldn't load this page", "Assigned plugs"],
  ["/add", "roleplug/add_choices", "Couldn't load your plugs", "What will it control?"],
];
for (const [address, failing, said, shows] of LOADING) {
  test(`when a view can't load, it says so: ${address || "the list"}`, async ({ page }) => {
    await openPage(page, address, { failing });
    await expect(page.getByRole("alert")).toHaveText(`${said}: Connection lost.`);
    await listen(page);
    await thingsChange(page);
    expect(await saidSince(page)).toBe(0);
    await expect(page.getByText(`${said}: Connection lost.`)).toBeVisible();

    await press(page, "Try again");
    await expect.poll(() => saidSince(page)).toBe(1); // it failed again, so it's said again
    await worksAgain(page);
    await press(page, "Try again");
    await expect(page.getByText(shows).first()).toBeVisible();
    await expect(page.getByRole("alert")).toHaveCount(0);
    await expect(page.locator("main, h2").and(page.locator(":focus"))).toHaveCount(1); // where a keyboard carries on from
  });
}

test("a virtual switch that's gone has no Try again", async ({ page }) => {
  await openPage(page, "/plugs");
  await failNext(page, "roleplug/switch", { code: "not_found", message: "That virtual switch no longer exists." });
  await page.getByRole("link", { name: "Pump" }).first().click();
  await expect(page.getByRole("alert")).toHaveText("Couldn't load this page: That virtual switch no longer exists.");
  await expect(button(page, "All virtual switches")).toBeVisible();
  await expect(button(page, "Try again")).toHaveCount(0);
});

test("the changed automations can be loaded again, but that isn't offered for a failed Undo", async ({ page }) => {
  await openPage(page, "/plugs", { failing: "roleplug/moved_automations" });
  const problem = page.getByText("Couldn't load what RolePlug changed: Connection lost.");
  await expect(problem).toBeVisible();
  await worksAgain(page);
  await answerNext(page, "roleplug/moved_automations", "changed by RolePlug: Pump off at night");
  await press(page, "Try again");
  await expect(problem).toHaveCount(0);
  await failNext(page, `GET ${NIGHT_SETTINGS}`);
  await press(page, "Undo Pump off at night");
  await expect(page.getByRole("alert")).toContainText("Couldn't undo the change to Pump off at night");
  await expect(button(page, "Try again")).toHaveCount(0);
});

for (const [address, kind, control, said] of [
  [PUMP_PAGE, "switch.turn_off", "Pump on or off", "Couldn't turn off Pump"],
  ["/plugs", "roleplug/set_assignable", "Plug A assignable", "Couldn't change Plug A"],
]) {
  test(`a problem is said once, and again if it happens again: ${said}`, async ({ page }) => {
    await openPage(page, address);
    await listen(page);
    for (const times of [1, 2]) {
      await failNext(page, kind);
      await theSwitch(page, control).click();
      await expect.poll(() => saidSince(page)).toBe(times);
      await thingsChange(page);
      expect(await saidSince(page)).toBe(times);
      await expect(page.getByText(`${said}: Connection lost.`)).toBeVisible();
    }
  });
}

test("a refused change to an automation is said once", async ({ page }) => {
  await useItInstead(page);
  await failNext(page, `POST ${NIGHT_SETTINGS}`);
  await listen(page);
  await press(page, "Change this automation");
  await expect(page.getByText(/^Couldn't change Pump off at night/)).toBeVisible();
  await thingsChange(page);
  expect(await saidSince(page)).toBe(1);
});

test("a refusal by Home Assistant is passed on in its own words", async ({ page }) => {
  await openPage(page, PUMP_PAGE, { changed: { "switch.pump_in_service": "off" } });
  await failNext(page, "roleplug.put_in_service", { code: "service_validation_error", message: "Take Pond out of service first." });
  await page.getByRole("switch", { name: "In service", exact: true }).click();
  await expect(page.getByRole("alert")).toHaveText("Couldn't put Pump in service: Take Pond out of service first.");
});

test("a plug that can't be removed says why in words, not in code", async ({ page }) => {
  await openPage(page, PUMP_PAGE);
  await answerNext(page, "roleplug/update_switch", "refused: Pump with plug B, where Pond is in service");
  await press(page, "Remove Plug A from Pump");
  await expect(page.getByRole("alert")).toContainText("Couldn't remove the plug Plug A from Pump: the virtual switch Pond is in service on one of these plugs");
});

// ── Switches that go along ────────────────────────────────────────────────
const OUT = "off";
const theSwitch = (page, name) => page.getByRole("switch", { name, exact: true });
const lastAction = async (page) => (await messagesSent(page)).at(-1);

test("the In service toggle of a group works right away, and says that the switches in it go along", async ({ page }) => {
  await openPage(page, GARDEN_PAGE);
  await expect(page.getByText("Also applies to the assigned virtual switches.")).toBeVisible();
  await theSwitch(page, "In service").click();
  expect(await lastAction(page)).toEqual({ domain: "switch", service: "turn_off", data: { entity_id: "switch.garden_in_service" } });

  await openPage(page, GARDEN_PAGE, { changed: { "switch.garden_in_service": OUT, "switch.pond_in_service": OUT, "switch.pump_in_service": OUT } });
  await expect(page.getByText(/^Partly in service/)).toHaveCount(0);
  await theSwitch(page, "In service").click();
  expect(await lastAction(page)).toEqual({ domain: "roleplug", service: "put_in_service", data: { entity_id: "switch.garden_in_service" } });
});

// Pump, out of service, with a plug that Garden has in service.
const openPumpSharing = (page) => {
  const pump = REPLIES["Pump's page"];
  const pond = { id: "id_of_Pond", name: "Pond", in_service_entity_id: "switch.pond_in_service" };
  const garden = { id: "id_of_Garden", name: "Garden", in_service_entity_id: "switch.garden_in_service", inside: [pond, { id: "id_of_Pump", name: "Pump", in_service_entity_id: "switch.pump_in_service" }] };
  return openPage(page, PUMP_PAGE, { changed: { "switch.pump_in_service": OUT }, answering: { "roleplug/switch": { ...pump, plugs: [{ ...pump.plugs[0], shared_with: [garden] }] } } });
};

test("putting a switch in service asks first when a shared plug takes others out", async ({ page }) => {
  await openPumpSharing(page);
  await expect(page.getByText(/^Also applies to/)).toHaveCount(0);
  await theSwitch(page, "In service").click();
  const box = page.locator(".explain").filter({ has: button(page, "Put Pump in service") });
  await expect(box.getByText("This virtual switch shares a plug with Pump and goes out of service:")).toBeVisible();
  await expect(box.getByText("This virtual switch goes out of service too:")).toBeVisible();
  await expect(box.getByRole("link")).toHaveText(["Garden", "Pond"]);
  await press(page, "Cancel");
  await expect(box).toHaveCount(0);
  expect((await messagesSent(page)).filter(({ service }) => service === "put_in_service")).toEqual([]);

  await theSwitch(page, "In service").click();
  await press(page, "Put Pump in service");
  expect(await lastAction(page)).toEqual({ domain: "roleplug", service: "put_in_service", data: { entity_id: "switch.pump_in_service" } });
});

test("the question goes away once the other switch is out of service", async ({ page }) => {
  await openPumpSharing(page);
  await theSwitch(page, "In service").click();
  await expect(button(page, "Put Pump in service")).toBeVisible();
  await changeState(page, "switch.garden_in_service", OUT);
  await expect(button(page, "Put Pump in service")).toHaveCount(0);
});

test("a switch with none in it goes out of service without a question", async ({ page }) => {
  await openPage(page, PUMP_PAGE);
  await theSwitch(page, "In service").click();
  expect(await lastAction(page)).toEqual({ domain: "switch", service: "turn_off", data: { entity_id: "switch.pump_in_service" } });
});

test("partly in service: the page says so, and can finish it either way", async ({ page }) => {
  await openPage(page, "", { changed: { "switch.pond_in_service": OUT } });
  await expect(page.getByText("1 of 2 virtual switches in service")).toBeVisible();

  await openPage(page, GARDEN_PAGE, { changed: { "switch.pond_in_service": OUT } });
  await expect(page.getByText("Partly in service: 1 of 2 virtual switches")).toBeVisible();
  await press(page, "Put the rest in service");
  expect(await lastAction(page)).toEqual({ domain: "switch", service: "turn_on", data: { entity_id: "switch.garden_in_service" } });

  await openPage(page, GARDEN_PAGE, { changed: { "switch.garden_in_service": OUT, "switch.pond_in_service": OUT } });
  await expect(page.getByText("Partly in service: 1 of 2 virtual switches")).toBeVisible();
  await press(page, "Take the rest out of service");
  expect(await lastAction(page)).toEqual({ domain: "switch", service: "turn_off", data: { entity_id: "switch.garden_in_service" } });
});

test("the Automatic schedule of a group says which virtual switches go along, and changes right away", async ({ page }) => {
  await openPage(page, GARDEN_PAGE);
  await expect(page.getByText("Also applies to this virtual switch:").getByRole("link", { name: "Pump" })).toBeVisible();
  await expect(page.getByText("Doesn't apply to this virtual switch, which has no Automatic schedule switch:").getByRole("link", { name: "Pond" })).toBeVisible();
  await theSwitch(page, "Automatic schedule").click();
  expect(await lastAction(page)).toEqual({ domain: "switch", service: "turn_off", data: { entity_id: "switch.garden_automatic_schedule" } });

  await openPage(page, GARDEN_PAGE, { changed: { "switch.pump_automatic_schedule": OUT } });
  await expect(page.getByText("Partly on: 0 of 1 virtual switch")).toBeVisible();
  await press(page, "Turn the rest on");
  expect(await lastAction(page)).toEqual({ domain: "switch", service: "turn_on", data: { entity_id: "switch.garden_automatic_schedule" } });
});

test("what checks the Automatic schedule switch, and what doesn't, is called what it is", async ({ page }) => {
  const automation = { entity_id: "automation.water", name: "Water", kind: "automation", edit_path: null };
  const script = { entity_id: "script.rinse", name: "Rinse", kind: "script", edit_path: null };
  const open = (checks, ignores) => openPage(page, PUMP_PAGE, { answering: { "roleplug/switch": { ...REPLIES["Pump's page"], schedule_checked_by: checks, schedule_ignored_by: ignores } } });
  await open([script], [automation, script]);
  await expect(page.getByText("This script checks whether the Automatic schedule switch is on:")).toBeVisible();
  await expect(page.getByText("These automations and scripts switch Pump even while the Automatic schedule switch is off:")).toBeVisible();
  await open([automation, automation], [script, script]);
  await expect(page.getByText("These automations check whether the Automatic schedule switch is on:")).toBeVisible();
  await expect(page.getByText("These scripts switch Pump even while the Automatic schedule switch is off:")).toBeVisible();
});

const WATERING_SETTINGS = "config/automation/config/watering";
const { before: WATERING_BEFORE, after: WATERING_AFTER } = MESSAGES["check added: Water the garden"];
const openCheck = async (page, answering = {}) => {
  await openPage(page, "/switch/id_of_Pump", { answering });
  await press(page, "Add schedule check to Water the garden");
  await expect(page.locator(".move-preview h3")).toHaveCSS("font-size", "14px"); // the same as on the Plugs tab
};
const addCheck = async (page) => {
  await openCheck(page);
  await answerNext(page, "roleplug/moved_automations", "changed by RolePlug: Water the garden");
  await press(page, "Change this automation");
  await expect(page.getByText("Now checks the Automatic schedule switch of the virtual switch Pump")).toBeVisible();
};

test("an automation that ignores the Automatic schedule can be made to check it, with Undo", async ({ page }) => {
  await openCheck(page);
  const preview = page.getByRole("region", { name: "Add Automatic schedule check to Water the garden" });
  await expect(preview.getByText("While the Automatic schedule switch is off, Water the garden would do nothing.")).toBeVisible();
  await changeState(page, "switch.plug_a", "off"); // redrawn, and still open
  await expect(preview).toBeVisible();
  expect(await saved(page)).toEqual([]);
  await answerNext(page, "roleplug/moved_automations", "changed by RolePlug: Water the garden");
  await press(page, "Change this automation");
  await expect(preview).toHaveCount(0);
  await expect(page.getByText("Now checks the Automatic schedule switch of the virtual switch Pump")).toBeVisible();
  const sent = await messagesSent(page);
  const remembered = sent.findIndex(({ type }) => type === "roleplug/remember_move");
  expect(sent[remembered]).toEqual(MESSAGES["check added: Water the garden"]);
  expect(sent[remembered + 1]).toEqual({ method: "POST", path: WATERING_SETTINGS, settings: WATERING_AFTER });
  await press(page, "Undo Water the garden");
  await expect(page.getByRole("region", { name: "Changed by RolePlug" })).toHaveCount(0);
  expect(await saved(page)).toEqual([WATERING_AFTER, WATERING_BEFORE]);
});

test("an automation leaves the ignoring list once Home Assistant has reloaded it", async ({ page }) => {
  await addCheck(page);
  await answerNextWith(page, "roleplug/switch", "Pump's page", ({ schedule_ignored_by: ignoring }) => ({ schedule_checked_by: ignoring, schedule_ignored_by: [] }));
  await expect(page.getByText("This automation checks whether the Automatic schedule switch is on:")).toBeVisible();
  await expect(page.getByRole("button", { name: /^Add schedule check/ })).toHaveCount(0);
});

for (const [title, reply, text] of [
  ["one action among others", { waits: "only_the_action", also: [{ name: "Evening lights off", is_phrase: true }, { name: "Fan", is_phrase: false }] }, "would no longer switch Pump. The rest of it carries on as now."],
  ["other steps first", { waits: "from_there" }, "would stop just before it switches Pump. What comes before that carries on as now."],
  ["a blueprint", { waits: null, why_not: "blueprint" }, "is made from a blueprint"],
  ["checked meanwhile", { waits: null, why_not: "already_checks" }, "already checks the Automatic schedule switch."],
  ["changed meanwhile", { waits: null, why_not: "not_found" }, "no longer switches Pump."],
]) {
  test(`the schedule check says what would be skipped: ${title}`, async ({ page }) => {
    await openCheck(page, { "roleplug/add_schedule_check": { ...REPLIES["adding the check: Water the garden"], also: [], ...reply } });
    await expect(page.getByText(text)).toBeVisible();
    await expect(page.getByText("It would also skip: Evening lights off and Fan.")).toHaveCount(reply.also ? 1 : 0);
    await expect(page.getByRole("button", { name: "Change this automation" })).toHaveCount(reply.waits ? 1 : 0);
    // In bold, or they read as part of the sentence.
    const inBold = await page.getByRole("region", { name: /^Add Automatic schedule/ }).locator("b").allTextContents();
    expect(inBold).toEqual(["Water the garden", "Water the garden", ...(reply.also ? ["Evening lights off"] : [])]);
  });
}

test("the schedule check for one written by hand says what to add", async ({ page }) => {
  await openPage(page, "/switch/id_of_Pump");
  await failNext(page, `GET ${WATERING_SETTINGS}`, { status_code: 404 });
  await press(page, "Add schedule check to Water the garden");
  await expect(page.getByText("change it there: add a condition that Pump's Automatic schedule switch is on.")).toBeVisible();
});

test("automations that ignore the Automatic schedule are listed, apart from those that check it", async ({ page }) => {
  await openPage(page, PUMP_PAGE);
  await expect(page.getByText("No automations or scripts check whether the Automatic schedule switch is on.")).toBeVisible();
  const ignored = page.getByText("This automation switches Pump even while the Automatic schedule switch is off:").locator(".."); // with the list
  await expect(ignored.getByRole("link", { name: "Water the garden" })).toBeVisible();

  await openPage(page, GARDEN_PAGE); // nothing switches Garden
  await expect(page.getByText("No automations or scripts check whether the Automatic schedule switch is on.")).toBeVisible();
  await expect(page.getByText("even while the Automatic schedule")).toHaveCount(0);
});

test("the dates are under In service, and only when there are any", async ({ page }) => {
  const controls = page.locator("section", { has: page.getByRole("heading", { name: "Controls", exact: true }) });
  await openPage(page, PUMP_PAGE);
  await expect(controls.getByText("Jan 1 to Dec 31, every year")).toBeVisible();
  await openPage(page, GARDEN_PAGE);
  await expect(theSwitch(page, "In service")).toBeVisible();
  await expect(controls.getByText("every year")).toHaveCount(0);
});

test("virtual switches are in name order, with those out of service last", async ({ page }) => {
  const names = page.locator(".row-item .name b");
  await openPage(page, "");
  await expect(names).toHaveText(["Garden", "Pond", "Pump"]);
  await openPage(page, "", { changed: { "switch.pond_in_service": "off" } });
  await expect(names).toHaveText(["Garden", "Pump", "Pond"]);
});

const withPlugs = (count) => {
  const [plug] = REPLIES["Pump's page"].plugs;
  return { ...REPLIES["Pump's page"], plugs: Array.from({ length: count }, (_, number) => ({ ...plug, entity_id: `switch.strip_${number + 1}` })) };
};
const openWithPlugs = (page, count) => openPage(page, PUMP_PAGE, {
  answering: { "roleplug/switch": withPlugs(count) }, changed: Object.fromEntries(withPlugs(count).plugs.map((plug) => [plug.entity_id, { state: "on", attributes: {} }])),
});

const assignedNames = (page) => page.locator(".card", { has: heading(page, "Assigned plugs") }).locator(".line.item .what > b");
const PLUG_NAMES = { "switch.porch": "Porch", "switch.attic": "Attic", "switch.plug_10": "Plug 10", "switch.plug_9": "Plug 9" };
const pumpWith = (...ids) => ({ ...REPLIES["Pump's page"], plugs: ids.map((id) => ({ ...REPLIES["Pump's page"].plugs[0], entity_id: id })) });
const openPumpWith = (page, ...ids) => openPage(page, PUMP_PAGE, {
  answering: { "roleplug/switch": pumpWith(...ids) },
  changed: Object.fromEntries(Object.entries(PLUG_NAMES).map(([id, name]) => [id, { state: "on", attributes: { friendly_name: name } }])),
});
// Back to the list, and to Pump's page again.
const leaveAndComeBack = async (page) => {
  await press(page, "All virtual switches");
  await page.getByText("Pump", { exact: true }).first().click();
};

test("assigned plugs are in name order", async ({ page }) => {
  await openPumpWith(page, "switch.porch", "switch.plug_10", "switch.attic", "switch.plug_9");
  await expect(assignedNames(page)).toHaveText(["Attic", "Plug 9", "Plug 10", "Porch"]);
  await expect(page.getByText(/^(Just added|Renamed)$/)).toHaveCount(0);
});

test("a plug that was just added is first and in view, and in its place the next time", async ({ page }) => {
  await page.setViewportSize(PHONE);
  await openPumpWith(page, "switch.porch", "switch.attic");
  const comeBackWithPlug9 = async () => {
    await page.evaluate((reply) => { window.answering["roleplug/switch"] = reply; }, pumpWith("switch.porch", "switch.attic", "switch.plug_9"));
    await leaveAndComeBack(page);
  };
  await comeBackWithPlug9();
  await expect(assignedNames(page)).toHaveText(["Plug 9", "Attic", "Porch"]);
  await expect(page.getByText("Just added", { exact: true })).toBeInViewport();
  await changeState(page, "switch.porch", "off"); // a redraw keeps it there
  await expect(assignedNames(page)).toHaveText(["Plug 9", "Attic", "Porch"]);

  await comeBackWithPlug9();
  await expect(assignedNames(page)).toHaveText(["Attic", "Plug 9", "Porch"]);
  await expect(page.getByText("Just added", { exact: true })).toHaveCount(0);
});

test("in a list that scrolls, a plug that was just added shows at the top", async ({ page }) => {
  await page.setViewportSize(PHONE);
  const before = withPlugs(20);
  const ids = [...before.plugs.map((plug) => plug.entity_id), "switch.plug_9"];
  await openPage(page, PUMP_PAGE, { answering: { "roleplug/switch": before }, changed: Object.fromEntries(ids.map((id) => [id, { state: "on", attributes: {} }])) });
  await page.evaluate((reply) => { window.answering["roleplug/switch"] = reply; }, pumpWith(...ids));
  await leaveAndComeBack(page);
  await expect(page.getByText("Just added", { exact: true })).toBeInViewport();
  expect(await page.getByRole("group", { name: "Assigned plugs" }).evaluate((list) => list.scrollTop)).toBe(0);
});

test("a plug that was renamed meanwhile is first, but not one that's only gone for a moment", async ({ page }) => {
  await openPumpWith(page, "switch.porch", "switch.attic", "switch.plug_9");
  await changeState(page, "switch.porch", { state: "on", attributes: { friendly_name: "Terrace" } });
  await changeState(page, "switch.attic", { state: "unavailable", attributes: {} });
  await leaveAndComeBack(page);
  await expect(assignedNames(page).first()).toHaveText("Terrace");
  await expect(page.getByText("Renamed", { exact: true })).toHaveCount(1);
});

test("ten plugs all show, and more than that scroll inside the card", async ({ page }) => {
  await page.setViewportSize(DESKTOP);
  await openWithPlugs(page, 10);
  await expect(page.getByText("switch.strip_10", { exact: true })).toBeVisible();
  await expect(page.getByRole("group", { name: "Assigned plugs" })).toHaveCount(0);

  await openWithPlugs(page, 20);
  const list = page.getByRole("group", { name: "Assigned plugs" });
  const shows = (number) => list.evaluate((box, index) => box.children[index].getBoundingClientRect().bottom <= box.getBoundingClientRect().bottom, number - 1);
  await expect.poll(() => shows(11)).toBe(false);
  expect(await shows(10)).toBe(true);
  await expect(list).toHaveClass("scroll-list more-below");
  await list.focus();
  await page.keyboard.press("End");
  await expect.poll(() => shows(20)).toBe(true);
  await expect(list).toHaveClass("scroll-list more-above");
});

test("a scrolled list stays where it was when a plug changes", async ({ page }) => {
  await openWithPlugs(page, 20);
  const list = page.getByRole("group", { name: "Assigned plugs" });
  await expect.poll(() => list.evaluate((box) => { box.scrollTop = 100; return box.scrollTop; })).toBe(100);
  await list.focus();
  await changeState(page, "switch.strip_1", "off");
  await expect(list.getByText("Off", { exact: true })).toHaveCount(1);
  expect(await list.evaluate((box) => box.scrollTop)).toBe(100);
  await expect(list).toBeFocused();
});

test("more than ten automations under Used by scroll inside the card", async ({ page }) => {
  const openUsedBy = (count) => openPage(page, PUMP_PAGE, { answering: { "roleplug/switch": { ...REPLIES["Pump's page"],
    used_by: Array.from({ length: count }, (_, number) => ({ entity_id: `automation.a_${number}`, name: `Automation ${number}`, kind: "automation", edit_path: "/config" })) } } });
  const list = page.getByRole("group", { name: "Used by" });
  await openUsedBy(10);
  await expect(page.getByRole("link", { name: "Automation 9" })).toBeVisible();
  await expect(list).toHaveCount(0);
  await openUsedBy(15);
  await expect(list).toHaveClass("scroll-list more-below");
  await page.getByRole("link", { name: "Automation 14" }).focus();
  await expect(list).toHaveClass("scroll-list more-above");
});

test("Show all opens the whole list, and it stays open when a plug changes", async ({ page }) => {
  await page.setViewportSize(PHONE);
  await openWithPlugs(page, 10);
  await expect(page.getByRole("button", { name: /^Show all/ })).toHaveCount(0);

  await openWithPlugs(page, 20);
  const list = page.getByRole("group", { name: "Assigned plugs" });
  const whole = () => list.evaluate((box) => box.scrollHeight === box.clientHeight);
  await expect.poll(whole).toBe(false);
  await page.keyboard.press("Tab"); // by keyboard from here
  const more = page.getByRole("button", { name: "Show all 20: Assigned plugs" });
  await more.focus();
  await page.keyboard.press("Enter");
  const fewer = page.getByRole("button", { name: "Show fewer: Assigned plugs" });
  await expect(fewer).toBeFocused();
  await expect(list).toHaveClass("scroll-list all");
  expect(await whole()).toBe(true);

  await changeState(page, "switch.strip_1", "off");
  await expect(list.getByText("Off", { exact: true })).toHaveCount(1);
  expect(await whole()).toBe(true);
  await expect(fewer).toBeFocused();

  await page.keyboard.press("Enter");
  await expect(more).toBeFocused();
  await expect.poll(whole).toBe(false);
});

test("after Show fewer, the card is still in view", async ({ page }) => {
  await page.setViewportSize(PHONE);
  await openWithPlugs(page, 30);
  await page.addStyleTag({ content: "html { overflow-anchor: none; }" }); // not every browser makes up for the change by itself
  await page.getByRole("button", { name: "Show all 30: Assigned plugs" }).click();
  await page.getByRole("button", { name: "Show fewer: Assigned plugs" }).click();
  await expect(page.getByRole("heading", { name: "Assigned plugs" })).toBeInViewport();
  await expect(page.getByRole("button", { name: "Show all 30: Assigned plugs" })).toBeInViewport();
});

const MOST_TO_CHOOSE_FROM = 340; // DESIGN.md
const heightOf = (list) => list.evaluate((box) => box.clientHeight);

test("a list to choose from stays low, fades, and follows a search", async ({ page }) => {
  const choices = REPLIES["adding: choices"];
  const plugs = Array.from({ length: 20 }, (_, number) => ({ ...choices.plugs[0], entity_id: `switch.strip_${number + 1}`, name: `Strip ${number + 1}` }));
  await openPage(page, "/add", { answering: { "roleplug/add_choices": { ...choices, plugs } } });
  await page.getByRole("radio", { name: /^An appliance/ }).click();
  await press(page, "Next");
  await page.getByRole("textbox", { name: "Name" }).fill("Fountain");
  await press(page, "Next");
  const list = page.getByRole("group", { name: "Plugs" });
  await expect(list).toHaveClass("scroll-list more-below");
  const low = await heightOf(list);
  expect(low).toBeLessThanOrEqual(MOST_TO_CHOOSE_FROM);

  await page.getByRole("checkbox", { name: /^Strip 12/ }).check();
  await expect(list).toHaveClass(/more-above/);
  await expect(list).toHaveClass(/more-below/);
  const scrolled = await list.evaluate((box) => box.scrollTop);
  await page.getByRole("checkbox", { name: /^Strip 11/ }).check();
  expect(await list.evaluate((box) => box.scrollTop)).toBe(scrolled); // it doesn't jump back to the top

  const search = page.getByRole("searchbox");
  await search.fill("Strip 20");
  await expect(list.getByRole("checkbox")).toHaveCount(3); // and the two that are checked
  await expect(list).toHaveClass("scroll-list");
  expect(await heightOf(list)).toBeLessThan(low);
  await search.fill("");
  await expect(list).toHaveClass(/more-below/);
  expect(await heightOf(list)).toBe(low);
});

// Setup used to sit in the right column, which made that one more than twice as long as the left.
for (const [whose, address] of [["a switch's", PUMP_PAGE], ["a group's", GARDEN_PAGE]]) {
  test(`${whose} page: neither column is far longer than the other, and Setup is below both`, async ({ page }) => {
    await page.setViewportSize(DESKTOP);
    await openPage(page, address);
    const columns = page.locator(".page-columns .column");
    await expect(columns).toHaveCount(2);
    const [left, right] = [await columns.first().boundingBox(), await columns.last().boundingBox()];
    expect(right.y).toBe(left.y); // side by side
    expect(Math.max(left.height, right.height) / Math.min(left.height, right.height)).toBeLessThan(LOPSIDED);
    const setup = await page.locator("section", { has: page.getByRole("heading", { name: "Setup", exact: true }) }).boundingBox();
    expect(setup.y).toBeGreaterThan(Math.max(left.y + left.height, right.y + right.height));
    expect(setup.width).toBeGreaterThan(left.width + right.width);
  });
}

for (const [view, open] of Object.entries(EVERY_VIEW)) {
  test(`nothing is cut off or scrolls sideways on a phone: ${view}`, async ({ page }) => {
    await page.setViewportSize(PHONE);
    await open(page);
    await expect(page.locator("main")).not.toContainText("Loading");
    const tooWide = await page.locator("html, main, .card").evaluateAll((boxes) =>
      boxes.filter((box) => box.scrollWidth > box.clientWidth).map((box) => `${box.localName}.${box.className}`));
    expect(tooWide).toEqual([]);
  });
}

const LONG_NAME = "Valentine's Day window decoration in the living room";
const LONG_ID = "light.valentine_s_day_window_decoration_in_the_living_room";

// The name starts to the right of its checkbox, on a line that's level with some of it, and the list doesn't scroll sideways.
async function besideItsCheckbox(page, name) {
  const row = await page.getByText(name, { exact: true }).evaluate((text) => {
    const [words, box] = [text, text.closest("label").querySelector("input")].map((each) => each.getBoundingClientRect());
    const list = text.closest(".scroll-list");
    return { toTheRight: words.left >= box.right, level: words.top < box.bottom && words.bottom > box.top, fits: list.scrollWidth <= list.clientWidth };
  });
  expect(row).toEqual({ toTheRight: true, level: true, fits: true });
}

test("choosing virtual switches: entity IDs show if asked for, or where two names are the same", async ({ page }) => {
  const fits = REPLIES["changing Garden: what fits with its switches"];
  const [pond, pump] = fits.virtual_switches;
  const same = [1, 2].map((number) => ({ ...pump, id: `id_of_lamp_${number}`, name: "Lamp", entity_id: `light.lamp_${number}` }));
  await openPage(page, GARDEN_PAGE, { answering: { "roleplug/assign_choices": { ...fits, virtual_switches: [pond, ...same] } } });
  await press(page, "Choose virtual switches");
  await expect(page.getByText("light.lamp_1")).toBeVisible();
  await expect(page.getByText("light.lamp_2")).toBeVisible();
  await expect(page.getByText(pond.entity_id, { exact: true })).toHaveCount(0);

  const box = page.getByRole("checkbox", { name: /^Pond/ });
  const checked = await box.isChecked();
  await box.click();
  await page.getByRole("switch", { name: "Show entity IDs" }).click();
  await expect(page.getByText(pond.entity_id, { exact: true })).toBeVisible();
  expect(await box.isChecked()).toBe(!checked); // the answer so far stays
});

test("a long name stays beside its checkbox on a phone: virtual switches", async ({ page }) => {
  await page.setViewportSize(PHONE);
  const fits = REPLIES["changing Garden: what fits with its switches"];
  const [pond, pump] = fits.virtual_switches;
  const refused = { ...pump, name: `${LONG_NAME} 2`, id: "id_of_another", repeats_plug: { plug: "Plug B", already_in: "Pond" } };
  await openPage(page, GARDEN_PAGE, { answering: { "roleplug/assign_choices": { ...fits, virtual_switches: [{ ...pond, name: LONG_NAME, entity_id: LONG_ID }, refused] } } });
  await press(page, "Choose virtual switches");
  await besideItsCheckbox(page, LONG_NAME);
  await besideItsCheckbox(page, refused.name);
  await expect(page.getByText("Plug B is already in Pond")).toBeVisible();
});

test("a long name stays beside its checkbox on a phone: power sensors", async ({ page }) => {
  await page.setViewportSize(PHONE);
  const sensor = { state: "1234.5", attributes: { device_class: "power", unit_of_measurement: "W", friendly_name: `${LONG_NAME} Power` } };
  await openPage(page, PUMP_PAGE, { changed: { "sensor.long_name_power": sensor } });
  await press(page, "Change Power readings");
  await besideItsCheckbox(page, `${LONG_NAME} Power`);
});

// The middle of a title's capitals, measured with a letter's own font, and of the icon after it.
const middles = (page) => page.locator(".title-with-help").evaluate((title) => {
  const heading = title.querySelector("h2");
  const icon = title.querySelector(".info ha-icon").shadowRoot.firstChild.getBoundingClientRect();
  const atBaseline = document.createElement("span");
  atBaseline.style.cssText = "display: inline-block; width: 0; height: 0";
  heading.append(atBaseline);
  const baseline = atBaseline.getBoundingClientRect().bottom;
  atBaseline.remove();
  const pen = document.createElement("canvas").getContext("2d");
  const { fontSize, fontFamily, fontWeight } = getComputedStyle(heading);
  pen.font = `${fontWeight} ${fontSize} ${fontFamily}`;
  return { letters: baseline - pen.measureText("H").actualBoundingBoxAscent / 2, icon: icon.top + icon.height / 2 };
});

// With these lengths the title ends at different spots on its line, also where only the icon wouldn't fit.
test("the info button stays in the middle of a title's last line, however long the name is", async ({ page }) => {
  await page.addInitScript(() => customElements.define("ha-icon", class extends HTMLElement { // as Home Assistant's own: drawn in a line of text
    connectedCallback() {
      if (this.shadowRoot) return;
      this.attachShadow({ mode: "open" }).innerHTML = '<span style="display: inline-flex; vertical-align: middle; width: 20px; height: 20px"></span>';
      this.style.display = "block";
    }
  }));
  await page.setViewportSize(PHONE);
  const pump = REPLIES["Pump's page"];
  for (const length of [1, 4, 8, 12, 16, 20, 24]) {
    await openPage(page, PUMP_PAGE, { answering: { "roleplug/switch": { ...pump, name: "n".repeat(length) } } });
    await press(page, "Change Energy use");
    const { letters, icon } = await middles(page);
    expect(Math.abs(letters - icon), `a name of ${length} letters`).toBeLessThan(MIDDLE_MAY_DIFFER);
  }
});

test("a question's explanation opens beside its title, and keeps a search", async ({ page }) => {
  await openPage(page, PUMP_PAGE);
  await press(page, "Add plug");
  const info = page.getByRole("button", { name: "About this question" });
  const explanation = page.getByText("All the plugs you choose turn on and off together.");
  await expect(page.getByText("The plugs that Pump turns on and off.", { exact: true })).toBeVisible();
  await expect(explanation).toBeHidden();
  await page.getByRole("searchbox").fill("plug b");
  const found = await page.getByRole("checkbox").count();
  await info.focus();
  await page.keyboard.press("Enter");
  await expect(info).toHaveAttribute("aria-expanded", "true");
  await expect(info).toBeFocused();
  await expect(explanation).toBeVisible();
  await expect(page.getByRole("searchbox")).toHaveValue("plug b");
  await expect(page.getByRole("checkbox")).toHaveCount(found);
  await page.keyboard.press("Enter");
  await expect(explanation).toBeHidden();
});

test("a question's explanation stays open when an answer is chosen, and is closed in the next question", async ({ page }) => {
  await openPage(page, PUMP_PAGE);
  await press(page, "Change Energy use");
  await press(page, "About this question");
  await page.getByRole("radio").last().click();
  await expect(page.getByText(/^Adds an Energy entity/)).toBeVisible();
  await press(page, "Cancel");
  await press(page, "Change Offline plugs");
  await expect(page.getByText("You'll see a warning in Home Assistant, but not on your phone.")).toBeVisible();
  await expect(page.getByRole("button", { name: "About this question" })).toHaveAttribute("aria-expanded", "false");
});

test("a long entity ID stays inside its answer on a phone", async ({ page }) => {
  await page.setViewportSize(PHONE);
  const pump = REPLIES["Pump's page"];
  await openPage(page, PUMP_PAGE, { answering: { "roleplug/switch": { ...pump, entities: { ...pump.entities, automatic_schedule: LONG_ID } } } });
  await press(page, "Change Automatic schedule switch");
  const room = await page.getByText(`Adds ${LONG_ID}`).evaluate((text) => {
    const words = document.createRange();
    words.selectNodeContents(text);
    const answer = text.closest("button");
    return answer.getBoundingClientRect().right - parseFloat(getComputedStyle(answer).paddingRight) - words.getBoundingClientRect().right;
  });
  expect(room).toBeGreaterThanOrEqual(0);
});

for (const theme of THEMES) {
  test(`Off can still be seen and read with the mouse on its row: ${theme}`, async ({ page }) => {
    await openPage(page, "", { theme, changed: { "switch.pond": "off" } });
    const row = page.getByRole("button", { name: /^Pond/ });
    const label = row.getByText("Off", { exact: true });
    const before = await backgroundOf(row);
    await row.hover();
    expect(await backgroundOf(row)).not.toEqual(before);
    const [[around], [behind]] = [await backgroundOf(row), await backgroundOf(label)];
    expect(Math.abs(around - behind)).toBeGreaterThanOrEqual(STANDS_OUT);
    expect(await contrastOf(label)).toBeGreaterThanOrEqual(READABLE);
  });
}

for (const [size, window] of Object.entries({ phone: PHONE, desktop: DESKTOP })) {
  test(`the Plugs tab's filters and the checkboxes for dates are easy to press: ${size}`, async ({ page }) => {
    await page.setViewportSize(window);
    await openPage(page, "/plugs");
    const filters = await page.locator("button.filter").all();
    expect(filters.length).toBeGreaterThan(1);
    for (const filter of filters) expect.soft(await pressableHeight(filter), await filter.textContent()).toBeGreaterThanOrEqual(TARGET);
    await openPage(page, PUMP_PAGE);
    await press(page, "Change In service dates");
    await page.getByRole("radio", { name: /^Yes/ }).click();
    for (const label of ["First day: goes in service", "Last day: out of service the day after"]) {
      expect.soft(await pressableHeight(page.locator("label", { hasText: label })), label).toBeGreaterThanOrEqual(TARGET);
    }
  });
}

test("the links under Part of are easy to press", async ({ page }) => {
  await page.setViewportSize(PHONE);
  const garden = { id: "id_of_Garden", name: "Garden" };
  const long = { id: "id_of_another", name: LONG_NAME };
  const links = page.locator(".chain a");
  const partOf = (...chains) => openPage(page, PUMP_PAGE, { answering: { "roleplug/switch": { ...REPLIES["Pump's page"], groups_above: chains } } });

  await partOf([garden]);
  expect(await pressableHeight(links)).toBeGreaterThanOrEqual(TARGET);
  await partOf([garden], [{ ...garden, name: "Terrace" }], [long], [garden]);
  for (const link of await links.all()) expect.soft(await pressableHeight(link), await link.textContent()).toBeGreaterThanOrEqual(LISTED_LINK);
  await partOf([long, garden]); // over more than one line
  for (const [link, id] of [[links.first(), long.id], [links.last(), garden.id]]) {
    await link.click();
    expect(new URL(page.url()).pathname).toContain(id);
  }
});

for (const [length, name] of [["short", "Fan"], ["long", LONG_NAME]]) {
  test(`on a phone, the top of a switch's page has the same two rows with a ${length} name`, async ({ page }) => {
    await page.setViewportSize(PHONE);
    await openPage(page, PUMP_PAGE, { answering: { "roleplug/switch": { ...REPLIES["Pump's page"], name } } });
    const top = page.locator(".switch-heading");
    const [icon, title, status, device, card] = await Promise.all([top.locator("ha-icon"), top.locator(".title"), top.locator(".chip"),
      button(page, "Open device page"), page.locator(".card").first()].map((each) => each.boundingBox()));
    expect(title.x).toBeGreaterThan(icon.x);
    expect(title.y).toBeLessThanOrEqual(icon.y + icon.height); // beside it
    expect(status.y).toBeGreaterThanOrEqual(title.y + title.height);
    expect(status.x).toBe(card.x);
    expect(device.y + device.height / 2).toBeCloseTo(status.y + status.height / 2, 0);
    expect(device.x + device.width - 12).toBeCloseTo(card.x + card.width, 0); // 12px: beside the button's text
  });
}

// Where each line of text starts, per link.
const linesOf = (links) => links.evaluateAll((all) => all.map((link) => {
  const words = document.createRange();
  words.selectNodeContents(link);
  return [...new Set([...words.getClientRects()].map((line) => Math.round(line.top)))];
}));

for (const list of ["Automatic schedule", "Part of"]) {
  test(`a name that wraps stays together, apart from the next one: ${list}`, async ({ page }) => {
    await page.setViewportSize(PHONE);
    const names = ["Evening", `${LONG_NAME} and the hall`, "Night"];
    await openPage(page, PUMP_PAGE, { answering: { "roleplug/switch": { ...REPLIES["Pump's page"],
      groups_above: names.map((name) => [{ id: name, name }]),
      schedule_checked_by: names.map((name) => ({ entity_id: `automation.${name.length}`, name, kind: "automation", edit_path: "/config" })) } } });
    const links = page.locator(list === "Part of" ? ".chain a" : ".checked-by a");
    const [, [first, second], [next]] = await linesOf(links);
    expect(next - second).toBeGreaterThan(1.5 * (second - first));
    for (const link of await links.all()) expect.soft(await pressableHeight(link), await link.textContent()).toBeGreaterThanOrEqual(LISTED_LINK);
  });
}

test("an automation that ignores the schedule is easy to press, beside its button", async ({ page }) => {
  await page.setViewportSize(PHONE);
  const ignoring = ["Evening", "Night"].map((name) => ({ entity_id: `automation.${name}`, name, kind: "automation", edit_path: "/config" }));
  await openPage(page, PUMP_PAGE, { answering: { "roleplug/switch": { ...REPLIES["Pump's page"], schedule_ignored_by: ignoring } } });
  for (const { name } of ignoring) {
    expect.soft(await pressableHeight(page.getByRole("link", { name, exact: true })), name).toBeGreaterThanOrEqual(TARGET);
    expect.soft(await pressableHeight(page.getByRole("button", { name: `Add schedule check to ${name}` })), `${name}'s button`).toBeGreaterThanOrEqual(TARGET);
  }
});

for (const theme of THEMES) {
  test(`whatever is red can be read: ${theme}`, async ({ page }) => {
    await answerUpToThePlugs(page, "Fountain", { theme });
    await failNext(page, LOOKUP);
    await press(page, "Next");
    expect.soft(await contrastOf(page.getByText(/^Couldn't look up/)), "error message").toBeGreaterThanOrEqual(READABLE);

    await openPage(page, PUMP_PAGE, { theme });
    await press(page, "Delete Pump");
    const reallyDelete = page.getByRole("button", { name: "Delete Pump" });
    expect.soft(await contrastOf(reallyDelete), "Delete, when asked to confirm").toBeGreaterThanOrEqual(READABLE);
    await press(page, "Cancel");
    expect.soft(await contrastOf(page.getByRole("button", { name: "Delete Pump" })), "Delete").toBeGreaterThanOrEqual(READABLE);

    await openPage(page, "/plugs", { theme, changed: { "switch.plug_a": "unavailable" } });
    expect.soft(await contrastOf(page.getByText("Offline", { exact: true })), "Offline").toBeGreaterThanOrEqual(READABLE);
  });
}

// Each box with blue links or buttons on it. Blue is fainter there than on white.
const BOXES = {
  "a plug's automations": async (page, options) => {
    await openPage(page, "/plugs", options);
    await page.getByRole("button", { name: /switch Plug A directly/ }).click();
    return page.locator(".plug-block");
  },
  "deleting a switch": async (page, options) => {
    await openPage(page, PUMP_PAGE, options);
    await press(page, "Delete Pump");
    return page.locator(".explain.danger");
  },
  "a new switch's summary": async (page, options) => {
    await answerUpToThePlugs(page, "Fountain", options);
    await press(page, "Next");
    await press(page, "Skip");
    for (const about of [/actually working/, /running total/, /on a schedule/]) {
      await expect(question(page)).toHaveText(about);
      await page.getByRole("radio", { name: /^No/ }).click();
      await press(page, "Next");
    }
    return page.locator(".summary");
  },
  "energy counted twice": async (page, options) => {
    await openPage(page, PUMP_PAGE, { ...options, answering: COUNTED_TWICE });
    return page.locator(".note");
  },
};

for (const theme of THEMES) {
  for (const [name, show] of Object.entries(BOXES)) {
    test(`blue is as easy to read on a box as on white: ${name}, ${theme}`, async ({ page }) => {
      const box = await show(page, { theme });
      const blue = box.locator("a, button.plain:not(.danger)");
      await expect(blue.first()).toBeVisible();
      await page.mouse.move(0, 0); // not hovering
      for (const link of await blue.all()) {
        await expect.poll(() => contrastOf(link), await link.textContent()).toBeGreaterThanOrEqual(BLUE_ON_WHITE);
      }
    });
  }
}

test("toggles and blue on white keep Home Assistant's own blue", async ({ page }) => {
  await openPage(page, "/plugs", { changed: { "switch.plug_a": "on" } });
  await page.getByRole("button", { name: /switch Plug A directly/ }).click();
  const own = await page.evaluate(() => {
    const swatch = document.body.appendChild(document.createElement("i"));
    swatch.style.color = "var(--primary-color)";
    return getComputedStyle(swatch).color;
  });
  await expect(page.locator(".plug-block button.slider.is-on").first()).toHaveCSS("background-color", own);
  await openPage(page, PUMP_PAGE);
  await expect(button(page, "Change Energy use")).toHaveCSS("color", own);
});

// ── By keyboard ───────────────────────────────────────────────────────────
// Focus used to land on whatever took the place of the button pressed: Cancel, and a second Enter switched the plug.
const byKeyboard = async (page, control) => {
  await control.focus();
  await page.keyboard.press("Enter");
};
const button = (page, name) => page.getByRole("button", { name, exact: true });
const heading = (page, name) => page.getByRole("heading", { name, exact: true });
const actions = async (page) => (await messagesSent(page)).filter(({ service }) => service);

test("a question starts at its heading, and Cancel goes back to its Change button", async ({ page }) => {
  await openPage(page, PUMP_PAGE);
  await byKeyboard(page, button(page, "Change Energy use"));
  await expect(question(page)).toBeFocused();
  await byKeyboard(page, button(page, "Cancel"));
  await expect(button(page, "Change Energy use")).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(question(page)).toBeFocused();
  expect(await actions(page)).toEqual([]);
});

test("Delete starts on Cancel, so pressing Enter twice deletes nothing", async ({ page }) => {
  await openPage(page, PUMP_PAGE);
  await byKeyboard(page, button(page, "Delete Pump"));
  await expect(button(page, "Cancel")).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(button(page, "Delete Pump")).toBeFocused();
  expect((await messagesSent(page)).filter(({ type }) => type === "roleplug/delete_switch")).toEqual([]);
});

for (const answer of ["Cancel", "Put Pump in service"]) {
  test(`a question about others goes back to its toggle: ${answer}`, async ({ page }) => {
    await openPumpSharing(page);
    const toggle = page.getByRole("switch", { name: "In service", exact: true });
    await byKeyboard(page, toggle);
    await byKeyboard(page, button(page, answer));
    await expect(button(page, answer)).toHaveCount(0);
    await expect(toggle).toBeFocused();
  });
}

test("removing a plug by keyboard doesn't end up on another plug's Remove", async ({ page }) => {
  await openWithPlugs(page, 3);
  await answerNextWith(page, "roleplug/switch", "Pump's page", () => ({ plugs: withPlugs(3).plugs.slice(1) }));
  await page.evaluate(() => { window.answering["roleplug/update_switch"] = { switch_id: "id_of_Pump" }; });
  await byKeyboard(page, button(page, "Remove switch.strip_1 from Pump"));
  await expect(button(page, "Remove switch.strip_1 from Pump")).toHaveCount(0);
  await expect(heading(page, "Assigned plugs")).toBeFocused();
  await changeState(page, "switch.strip_2", "off"); // it stays there when the page is redrawn
  await expect(heading(page, "Assigned plugs")).toBeFocused();
});

test("after changing an automation, and when Undo asks, focus is at the heading", async ({ page }) => {
  await openPage(page, "/plugs");
  await byKeyboard(page, page.getByRole("button", { name: /switch Plug A directly/ }));
  const use = page.getByRole("button", { name: /^Use Pump instead/ });
  await byKeyboard(page, use);
  await byKeyboard(page, button(page, "Close"));
  await expect(use).toBeFocused();
  await page.keyboard.press("Enter");
  await failNext(page, "POST config/automation/config/night");
  await byKeyboard(page, button(page, "Change this automation"));
  await expect(page.getByRole("alert")).toBeVisible();
  await expect(heading(page, "Use Pump instead of Plug A")).toBeFocused();
  await answerNext(page, "roleplug/moved_automations", "changed by RolePlug: Pump off at night");
  await byKeyboard(page, button(page, "Change this automation"));
  await expect(heading(page, "Changed by RolePlug")).toBeFocused();
  await changeAutomation(page, "config/automation/config/night", { mode: "single" });
  await byKeyboard(page, button(page, "Undo Pump off at night"));
  await expect(button(page, "Undo and lose later changes")).toBeVisible();
  await expect(heading(page, "Changed by RolePlug")).toBeFocused();
  await byKeyboard(page, button(page, "Cancel"));
  await expect(button(page, "Undo Pump off at night")).toBeFocused();
});

test("the entity ID question starts in its box, but at its heading after a new name", async ({ page }) => {
  await openPage(page, PUMP_PAGE);
  await byKeyboard(page, button(page, "Change Entity ID"));
  await expect(page.getByRole("textbox", { name: "Entity ID" })).toBeFocused();
  await byKeyboard(page, button(page, "Keep entity IDs"));
  await expect(button(page, "Change Entity ID")).toBeFocused();
  await press(page, "Change Name");
  await page.getByRole("textbox", { name: "Name" }).fill("Garden Pump");
  await page.keyboard.press("Enter");
  await expect(heading(page, "Change the entity IDs to match the name?")).toBeFocused();
});

test("Next stays Next when it changes to Skip, and doesn't turn into Create", async ({ page }) => {
  await answerUpToThePlugs(page, "Fountain");
  await byKeyboard(page, button(page, "Next"));
  await expect(button(page, "Skip")).toBeFocused();
  await page.keyboard.press("Enter");
  for (let each = 0; each < 3; each += 1) { // running, energy, schedule
    await page.getByRole("radio", { name: /^No/ }).click();
    await byKeyboard(page, button(page, "Next"));
  }
  await expect(heading(page, "Ready to create it?")).toBeFocused();
});

// ── Dimming ───────────────────────────────────────────────────────────────
const LIGHT_ID = "light.pump";
const DIMS = { supported_color_modes: ["brightness"] };
const dimmer = (name, more = {}) => ({ state: "on", attributes: { friendly_name: name, ...DIMS, ...more } });
const PUMP_PAGE_DETAILS = MESSAGES["Pump's page"].type;
const SLIDER = "Brightness of Pump";

// Pump, but shown as a light with a dimmer behind it, at 40%.
async function openPumpAsALight(page, brightness = 102) {
  await openPage(page, "", { changed: { "switch.plug_a": dimmer("Plug A"), [LIGHT_ID]: dimmer("Pump", { brightness }) } });
  await answerNextWith(page, PUMP_PAGE_DETAILS, "Pump's page", () => ({ entity_id: LIGHT_ID, show_as: "light" }));
  await page.evaluate((path) => { history.pushState(null, "", path); window.dispatchEvent(new CustomEvent("location-changed")); }, `/roleplug${PUMP_PAGE}`);
}
const dimmingSent = async (page) => (await messagesSent(page)).filter(({ service }) => service === "turn_on");

test("a light that can dim has a brightness slider, by keyboard too", async ({ page }) => {
  await openPumpAsALight(page);
  const slider = page.getByRole("slider", { name: SLIDER });
  await expect(slider).toHaveValue("40");
  await expect(page.getByText("40%", { exact: true })).toBeVisible();
  await slider.press("ArrowRight");
  expect(await dimmingSent(page)).toEqual([{ domain: "light", service: "turn_on", data: { entity_id: LIGHT_ID, brightness_pct: 41 } }]);
  await expect(slider).toBeFocused();
});

test("dragging the brightness isn't interrupted when something changes, and is sent once", async ({ page }) => {
  await openPumpAsALight(page);
  const slider = page.getByRole("slider", { name: SLIDER });
  const { x, y, width, height } = await slider.boundingBox();
  await page.mouse.move(x + width * 0.4, y + height / 2);
  await page.mouse.down();
  await page.mouse.move(x + width * 0.6, y + height / 2, { steps: 3 });
  await changeState(page, "switch.plug_a", "off");
  await page.mouse.move(x + width * 0.995, y + height / 2, { steps: 3 });
  await expect(page.getByText("100%", { exact: true })).toBeVisible();
  expect(await dimmingSent(page)).toHaveLength(0);
  await page.mouse.up();
  await expect.poll(() => dimmingSent(page)).toEqual([{ domain: "light", service: "turn_on", data: { entity_id: LIGHT_ID, brightness_pct: 100 } }]);
  await expect(page.getByText("Off", { exact: true }).first()).toBeVisible(); // what changed meanwhile shows now
});

test("a brightness that can't be set says so, and the slider goes back", async ({ page }) => {
  await openPumpAsALight(page);
  await expect(page.getByRole("slider", { name: SLIDER })).toBeVisible();
  await failNext(page, "light.turn_on");
  await page.getByRole("slider", { name: SLIDER }).press("ArrowRight");
  await expect(page.getByRole("alert")).toContainText("Couldn't set the brightness of Pump: Connection lost.");
  await expect(page.getByRole("slider", { name: SLIDER })).toHaveValue("40");
});

test("a dimmer in a virtual switch that shows as a switch: no slider, and it says why", async ({ page }) => {
  await openPage(page, PUMP_PAGE, { changed: { "switch.plug_a": dimmer("Plug A") } });
  await expect(page.getByText("The plug Plug A can dim, but Pump shows as a switch and only turns on and off.")).toBeVisible();
  await expect(page.getByRole("slider")).toHaveCount(0);
});

test("up to three names are in the sentence itself, and more are listed below it", async ({ page }) => {
  const openWithDimmers = (count) => {
    const ids = Array.from({ length: count }, (_, number) => `light.dimmer_${number + 1}`);
    const [plug] = REPLIES["Pump's page"].every_plug;
    return openPage(page, PUMP_PAGE, {
      answering: { "roleplug/switch": { ...REPLIES["Pump's page"], every_plug: ids.map((id) => ({ ...plug, entity_id: id })) } },
      changed: Object.fromEntries(ids.map((id, number) => [id, dimmer(`Lamp ${number + 1}`)])),
    });
  };
  await openWithDimmers(3);
  await expect(page.getByText("The plugs Lamp 1, Lamp 2, and Lamp 3 can dim, but Pump shows as a switch and only turns on and off.")).toBeVisible();
  await expect(page.locator("small b").first()).toHaveCSS("display", "inline"); // not each name on a line of its own
  await openWithDimmers(4);
  await expect(page.getByText("These 4 plugs can dim, but Pump shows as a switch and only turns on and off.")).toBeVisible();
  await expect(page.locator(".names-below > div")).toHaveText(["Lamp 1", "Lamp 2", "Lamp 3", "Lamp 4"]);
});

test("the Plugs tab says which plugs can dim, and finds them", async ({ page }) => {
  await openPage(page, "/plugs", { changed: { "switch.plug_b": dimmer("Plug B") } });
  await expect(page.getByText("Dimmable", { exact: true })).toHaveCount(1);
  await page.getByRole("searchbox", { name: "Search plugs" }).fill("dim");
  await expect(page.getByText("Plug B", { exact: true })).toBeVisible();
  await expect(page.getByText("Plug C", { exact: true })).toHaveCount(0);
});

test("choosing plugs shows what kind each is, and finds them by it", async ({ page }) => {
  await answerUpToThePlugs(page, "Fountain", { answering: { "roleplug/add_choices": { ...REPLIES["adding: choices"], plugs: REPLIES["adding: choices"].plugs.map((plug) =>
    (plug.name === "Plug B" ? { ...plug, manufacturer: "Zooz", model: "ZEN15", protocol: "Z-Wave" } : { ...plug, measures_power: false })) } } });
  await expect(page.getByRole("checkbox", { name: "Plug B Zooz ZEN15 Z-Wave Measures power" })).toBeVisible();
  await page.getByRole("searchbox", { name: "Find a plug" }).fill("power z-wave");
  await expect(page.getByRole("checkbox", { name: /^Plug B/ })).toBeVisible();
  await expect(page.getByRole("checkbox", { name: /^Plug A/ })).toHaveCount(0);
  await expect(page.getByRole("checkbox", { name: /^Plug C/ })).toBeChecked(); // a chosen plug always shows
});

const entityIds = (page) => page.locator(".entity-id");
const protocolOfPlugC = (protocol) => ({ "roleplug/add_choices": { ...REPLIES["adding: choices"], plugs: REPLIES["adding: choices"].plugs.map((plug) => (plug.name === "Plug C" ? { ...plug, protocol } : plug)) } });

test("one switch shows the entity IDs in both lists of plugs, and is remembered", async ({ page }) => {
  await openPage(page, "/plugs");
  await expect(page.getByText("Plug A", { exact: true })).toBeVisible();
  await expect(entityIds(page)).toHaveCount(0);
  await page.getByRole("switch", { name: "Show entity IDs" }).click();
  await expect(entityIds(page)).toHaveText(["switch.plug_a", "switch.plug_b", "switch.plug_c"]);
  await answerUpToThePlugs(page, "Fountain");
  await expect(entityIds(page)).toHaveCount(3);
  await page.getByRole("switch", { name: "Show entity IDs" }).click();
  await expect(entityIds(page)).toHaveCount(0);
  await expect(page.getByRole("checkbox", { name: /^Plug C/ })).toBeChecked();
});

test("entity IDs start out as the user's own Home Assistant setting says", async ({ page }) => {
  await openPage(page, "/plugs", { userData: { showEntityIdPicker: true } });
  await expect(entityIds(page)).toHaveCount(3);
  await expect(page.getByRole("switch", { name: "Show entity IDs" })).toBeChecked();
});

test("two plugs with the same name always show their entity IDs", async ({ page }) => {
  await openPage(page, "/plugs", { answering: { "roleplug/plugs": { ...REPLIES["plugs tab"], plugs: REPLIES["plugs tab"].plugs.map((plug) => (plug.name === "Plug B" ? { ...plug, name: "Plug A" } : plug)) } } });
  await expect(entityIds(page)).toHaveText(["switch.plug_a", "switch.plug_b"]);
});

test("choosing plugs leaves out a protocol without an icon", async ({ page }) => {
  await answerUpToThePlugs(page, "Fountain", { answering: protocolOfPlugC("Lutron Caséta") });
  await expect(page.getByText("Lutron Caséta")).toHaveCount(0);
  await page.getByRole("searchbox", { name: "Find a plug" }).fill("lutron");
  await expect(page.getByRole("checkbox")).toHaveCount(1);
});

test("choosing a dimmer for something that shows as a switch says it won't dim", async ({ page }) => {
  await answerUpToThePlugs(page, "Fountain", { changed: { "switch.plug_c": dimmer("Plug C") } });
  await expect(page.getByRole("checkbox", { name: /^Plug C .*Dimmable/ })).toBeChecked();
  const warning = page.getByText("The plug Plug C can dim, but Fountain shows as a switch and only turns on and off. To dim, go back and choose Lights or decorations.");
  await expect(warning).toBeVisible();
  await page.getByRole("checkbox", { name: /^Plug C/ }).uncheck();
  await expect(warning).toHaveCount(0);
});

test("swapping a dimmer for a plug that can't dim says so before saving", async ({ page }) => {
  await openPumpAsALight(page);
  await press(page, "Add plug");
  await expect(page.getByText(/can't dim/)).toHaveCount(0);
  await page.getByRole("checkbox", { name: /^Plug A/ }).uncheck();
  await page.getByRole("checkbox", { name: /^Plug C/ }).check();
  await expect(page.getByText("The plug Plug C can't dim, and comes on at full when something sets the brightness of Pump.")).toBeVisible();
});

test("nothing is cut off on a phone with dimmers", async ({ page }) => {
  await page.setViewportSize(PHONE);
  await openPumpAsALight(page);
  await expect(page.getByRole("slider", { name: SLIDER })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
});

test("the buttons below a card's text start where the text does", async ({ page }) => {
  await openPage(page, PUMP_PAGE);
  const textStart = (locator) => locator.evaluate((element) => {
    const text = document.createRange();
    text.selectNodeContents(element);
    return text.getBoundingClientRect().x;
  });
  for (const [title, name] of [["Assigned plugs", "Add plug"], ["Assigned virtual switches", "Choose virtual switches"]]) {
    expect.soft(await textStart(button(page, name)), name).toBeCloseTo(await textStart(heading(page, title)), 0);
  }
});

for (const [address, mark, unrelated, shown] of [
  ["", "#switch-id_of_Pump", "switch.plug_a", "switch.pump"],
  ["/plugs", ".plug-row:nth-child(1)", "switch.pump", "switch.plug_b"],
]) {
  test(`a change elsewhere doesn't redraw the page, and one that shows keeps its place: ${address || "the list"}`, async ({ page }) => {
    await page.setViewportSize({ width: PHONE.width, height: 300 });
    await openPage(page, address);
    const first = await page.locator(mark).first().elementHandle();
    const isStillThere = () => first.evaluate((element) => element.isConnected);
    await changeState(page, unrelated, "off");
    expect(await isStillThere()).toBe(true);

    // Chromium keeps its place by itself. Safari doesn't, so here the page goes to the top as the new rows come in.
    const before = await page.evaluate(() => {
      scrollTo(0, 120);
      const replace = Element.prototype.replaceChildren;
      Element.prototype.replaceChildren = function replaceAndJump(...children) { replace.apply(this, children); scrollTo(0, 0); };
      return scrollY;
    });
    expect(before).toBeGreaterThan(0);
    await changeState(page, shown, "unavailable");
    expect(await isStillThere()).toBe(false);
    expect(await page.evaluate(() => scrollY)).toBe(before);
  });
}

test("Create virtual switch is at the top, or in the middle while there are none", async ({ page }) => {
  await openPage(page);
  const add = button(page, "Create virtual switch");
  await expect(add).toHaveCount(1);
  await expect(page.locator(".list-top").getByRole("button")).toBeVisible();
  await page.getByRole("link", { name: "Plugs", exact: true }).click();
  await expect(add).toHaveCount(0);

  await answerNextWith(page, "roleplug/switches", "list", () => ({ switches: [] }));
  await page.getByRole("link", { name: "Virtual switches", exact: true }).click();
  await expect(page.getByRole("heading", { name: "You don't have any virtual switches yet" })).toBeVisible();
  await expect(add).toHaveCount(1); // only the one in the middle
  const look = () => page.locator(".message").evaluate((box) => {
    const { color, padding, textAlign } = getComputedStyle(box.querySelector("h2").parentElement);
    return [color, padding, textAlign, getComputedStyle(box.querySelector("h2")).color];
  });
  const withoutSwitches = await look();
  await answerNextWith(page, "roleplug/plugs", "plugs tab", () => ({ plugs: [] }));
  await page.getByRole("link", { name: "Plugs", exact: true }).click();
  await expect(page.getByRole("heading", { name: "No smart plugs found in Home Assistant" })).toBeVisible();
  expect(await look()).toEqual(withoutSwitches); // both empty tabs look the same
  await page.getByRole("link", { name: "Virtual switches", exact: true }).click();
  await add.click();
  await expect(question(page)).toBeVisible();
});

test("each tab says what it's for, without showing its name twice", async ({ page }) => {
  await openPage(page);
  await expect(page.getByText("You can create virtual switches to represent roles in your home.")).toBeVisible();
  await expect(page.getByText("RolePlug lets you change which plugs fill each role without changing your automations.")).toBeVisible();
  expect((await page.getByRole("heading", { name: "Virtual switches", exact: true }).boundingBox()).width).toBe(1); // for screen readers
  await page.getByRole("link", { name: "Plugs", exact: true }).click();
  await expect(page.getByText("See which virtual switch each smart plug is assigned to, find automations that still switch a plug directly, and choose which plugs RolePlug can use.")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Plugs", exact: true })).toHaveCount(1);
});

test("the title bar stays, and never covers what Tab reaches", async ({ page }) => {
  await page.setViewportSize({ width: PHONE.width, height: 400 });
  await openPage(page, PUMP_PAGE);
  const bar = page.locator(".toolbar");
  await page.evaluate(() => scrollTo(0, document.documentElement.scrollHeight));
  expect(await page.evaluate(() => scrollY)).toBeGreaterThan(400);
  expect((await bar.boundingBox()).y).toBe(0);
  const { height } = await bar.boundingBox();
  await page.locator("main button").last().focus();
  for (let press = 0; press < 12; press += 1) {
    await page.keyboard.press("Shift+Tab");
    const top = await page.locator("main :focus").evaluate((element) => element.getBoundingClientRect().top);
    expect(top).toBeGreaterThanOrEqual(height);
  }
});

test("a phone's notch and home bar cover nothing, and a short page doesn't scroll", async ({ page }) => {
  await page.setViewportSize({ width: PHONE.width, height: 740 });
  await openPage(page, "", { answering: { "roleplug/switches": { switches: [] } } });
  await expect(page.getByRole("heading", { name: "You don't have any virtual switches yet" })).toBeVisible();
  await page.evaluate(() => {
    for (const [side, size] of [["top", 47], ["bottom", 34], ["left", 20], ["right", 10]]) document.documentElement.style.setProperty(`--safe-area-inset-${side}`, `${size}px`);
  });
  expect(await page.evaluate(() => document.documentElement.scrollHeight)).toBe(740);
  const title = await page.getByRole("heading", { name: "RolePlug" }).boundingBox();
  expect(title.y).toBeGreaterThanOrEqual(47);
  const bar = await page.locator(".toolbar").boundingBox();
  expect([bar.x, bar.y, bar.width]).toEqual([0, 0, PHONE.width]); // its color fills the strip beside the notch
  const card = await page.locator("main .card").boundingBox();
  expect([card.x, PHONE.width - card.x - card.width]).toEqual([16 + 20, 16 + 10]);
});

test("the page doesn't paint over a theme's own background", async ({ page }) => {
  await openPage(page, "");
  await expect(page.locator("roleplug-panel")).toHaveCSS("background-color", "rgba(0, 0, 0, 0)");
});

test("pressing twice saves, creates or deletes once", async ({ page }) => {
  const count = async (type) => (await messagesSent(page)).filter((message) => message.type === type).length;
  await openPage(page, PUMP_PAGE);
  await press(page, "Delete Pump");
  await page.getByRole("button", { name: "Delete Pump" }).evaluate((element) => { element.click(); element.click(); });
  expect(await count("roleplug/delete_switch")).toBe(1);

  await answerUpToThePlugs(page, "Fountain");
  for (const next of ["Next", "Skip"]) await press(page, next);
  await page.getByRole("radio", { name: /^Yes/ }).click();
  await page.getByRole("spinbutton", { name: "Counts as stopped after" }).fill("180");
  await press(page, "Next");
  await page.getByRole("radio", { name: /^Yes/ }).click();
  await press(page, "Next");
  await page.getByRole("radio", { name: /^No/ }).click();
  await press(page, "Next");
  await page.getByRole("button", { name: "Create Fountain" }).evaluate((element) => { element.click(); element.click(); });
  await expect(question(page)).toHaveText("Fountain is ready");
  expect(await count("roleplug/add_switch")).toBe(1);
});

test("only the field that must be filled in is marked", async ({ page }) => {
  await openPage(page, "/add");
  await page.getByRole("radio", { name: /^An appliance/ }).click();
  await press(page, "Next");
  await expect(page.locator("label.field")).toHaveText(["Name *", "Area", "Icon"]);
  await expect(page.getByRole("textbox", { name: "Name", exact: true })).toHaveAttribute("aria-required", "true");
});

test("before deleting, it says what goes and which virtual switch loses it", async ({ page }) => {
  await openPage(page, PUMP_PAGE);
  await press(page, "Delete Pump");
  const asked = page.locator(".explain.danger");
  await expect(asked).toContainText("These entities will be deleted:");
  await expect(asked).toContainText("lost, even if you create the virtual switch again.");
  await expect(asked).toContainText("Pump is also removed from the virtual switch Garden.");
  await expect(asked.locator("p b").last()).toHaveText("Garden");
});

test("whatever shows only an icon says what it is on hover", async ({ page }) => {
  await openPage(page, PUMP_PAGE);
  for (const icon of await page.locator("button.icon-only, a.icon-only").all()) {
    await expect(icon).toHaveAttribute("title", await icon.getAttribute("aria-label"));
  }
  await expect(page.locator(".toolbar-links a").first()).toHaveAttribute("title", "Marketplace");
});

test("a toggle is as big as Home Assistant's, with a larger target", async ({ page }) => {
  await openPage(page, PUMP_PAGE);
  const toggle = page.getByRole("switch", { name: "In service", exact: true });
  const size = await toggle.boundingBox();
  expect([size.width, size.height]).toEqual([48, 24]);
  expect(await pressableHeight(toggle)).toBeGreaterThanOrEqual(TARGET);
});

test("Loading shows only when it takes a moment", async ({ page }) => {
  await openPage(page);
  await page.evaluate(() => { window.answering["roleplug/plugs"] = new Promise(() => {}); });
  await page.getByRole("link", { name: "Plugs", exact: true }).click();
  const word = page.locator(".loading");
  expect(await word.evaluate((element) => element.getAnimations()[0].effect.getTiming().delay)).toBe(500);
  await expect(word).toHaveText("Loading…");
  await expect(word).toBeVisible();
});

test("removing a plug can be undone, and a refusal keeps Undo", async ({ page }) => {
  await openWithPlugs(page, 3);
  const removed = { switch_id: "id_of_Pump" };
  const answer = (type, reply) => page.evaluate(([kind, what]) => { window.answering[kind] = what; }, [type, reply]);
  await answerNextWith(page, "roleplug/switch", "Pump's page", () => ({ plugs: withPlugs(3).plugs.filter((_, index) => index !== 1) }));
  await answer("roleplug/update_switch", removed);
  await press(page, "Remove switch.strip_2 from Pump");
  await expect(page.getByRole("status")).toHaveText("The plug switch.strip_2 was removed.");
  expect((await page.getByRole("status").boundingBox()).height).toBeLessThan(30); // on one line
  await expect(page.getByRole("heading", { name: "Assigned plugs" })).toBeVisible();

  const undo = page.getByRole("button", { name: "Undo removing switch.strip_2" });
  await answerNext(page, "roleplug/update_switch", "refused: Pump with plug B, where Pond is in service");
  await answerNextWith(page, "roleplug/switch", "Pump's page", () => ({ plugs: withPlugs(3).plugs.filter((_, index) => index !== 1) }));
  await undo.click();
  await expect(page.getByRole("alert")).toContainText("Couldn't put the plug switch.strip_2 back: the virtual switch Pond is in service");

  await answer("roleplug/update_switch", removed);
  await answerNextWith(page, "roleplug/switch", "Pump's page", () => withPlugs(3));
  await undo.click();
  await expect(undo).toHaveCount(0);
  await expect(page.getByText("Just added")).toHaveCount(0);
  await expect(button(page, "Remove switch.strip_2 from Pump")).toBeVisible();
  const sent = (await messagesSent(page)).filter((message) => message.type === "roleplug/update_switch").map((message) => message.settings.plugs);
  expect(sent[0]).toEqual(["switch.strip_1", "switch.strip_3"]);
  expect(sent.at(-1)).toEqual(["switch.strip_1", "switch.strip_2", "switch.strip_3"]);
});

test("each page is as wide as it needs, and the status stays at the end of the line", async ({ page }) => {
  const outOfService = { "switch.pond_in_service": "off" };
  const widths = [];
  await page.setViewportSize({ width: 1500, height: 900 });
  for (const address of ["", "/plugs", PUMP_PAGE]) {
    await openPage(page, address, { changed: outOfService });
    await expect(page.locator("main .card").first()).toBeVisible();
    widths.push((await page.locator("main").boundingBox()).width);
  }
  expect(widths).toEqual([720, 1040, 1280]);

  await page.setViewportSize({ width: 720, height: 900 });
  await openPage(page, "", { changed: outOfService });
  await expect(page.locator(".out-of-service .row")).toBeVisible();
  const starts = await page.locator("button.row .detail").evaluateAll((all) => all.map((detail) => detail.getBoundingClientRect().left));
  expect(new Set(starts).size).toBe(1); // also in the list of those out of service
  const row = page.locator("button.row", { has: page.locator(".chip") }).first();
  const [line, name, status] = await Promise.all([row, row.locator(".name"), row.locator(".chip")].map((part) => part.boundingBox()));
  expect(status.x + status.width).toBeGreaterThan(line.x + line.width - 30);
  expect(Math.abs(status.y + status.height / 2 - (name.y + name.height / 2))).toBeLessThan(2);
});
