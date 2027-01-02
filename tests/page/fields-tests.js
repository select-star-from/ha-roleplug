/*
 * Every box on the page that can be typed in, filled in with awkward things.
 *
 * Whatever is typed is sent as meant, or the page says what's wrong beside the box and sends nothing.
 * What RolePlug does with what it's sent is in tests/test_fuzz_fields.py.
 * A new box fails the first test until it's in TYPED_IN, with a test of its own.
 */
import { expect, test } from "@playwright/test";
import { readdirSync, readFileSync } from "node:fs";
import { answerNextWith, messagesSent, openPage } from "./stand-in.js";

const PANEL = new URL("../../custom_components/roleplug/panel/", import.meta.url);
const UPDATE = "roleplug/update_switch";
const CHANGE_IDS = "roleplug/change_entity_ids";
const PUMP_PAGE = "/switch/id_of_Pump";
const SAVED_PUMP = { above: 35, runningFor: 10, stoppedAfter: 180 }; // PUMP_SETTINGS in test_page_replies.py
const ANSWERING = { [UPDATE]: { saved: true } };

// Every box, by its id in the code.
const TYPED_IN = ["name", "icon", "entity-id", "watts", "seconds", "stopped"];
const NOT_TYPED = ["checkbox", "range", "search"]; // searching changes nothing, so there's nothing to check

const NUMBER_BOXES = [
  { label: "Counts as running above", field: "running_above_watts", highest: 5000, problem: "Type the watts: a number from 0 to 5000." },
  { label: "seconds", field: "running_for_seconds", highest: 3600, problem: "Type how many seconds: a number from 0 to 3600." },
  { label: "Counts as stopped after", field: "stopped_for_seconds", highest: 3600, problem: "Type how many seconds: a number from 0 to 3600." },
];

const press = (page, name) => page.getByRole("button", { name, exact: true }).click();
const question = (page) => page.getByRole("heading", { level: 2 });
const numberBox = (page, label) => page.getByRole("spinbutton", { name: label, exact: true });
const settingsSent = async (page, type) => (await messagesSent(page)).filter((message) => message.type === type).map(({ settings }) => settings);

// Made-up numbers, the same every time, so a failure can be tried again.
function madeUp(count, highest) {
  let seed = 7;
  const next = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
  return Array.from({ length: count }, () => String(Math.round((next() * 2 - 0.5) * highest * 10) / 10)); // a quarter below 0, a quarter too high
}

async function openRunning(page) {
  await openPage(page, PUMP_PAGE, { answering: ANSWERING });
  await press(page, "Change Running");
  await expect(numberBox(page, "Counts as running above")).toHaveValue(String(SAVED_PUMP.above));
}

async function askItsName(page) {
  await openPage(page, "/add", { answering: ANSWERING });
  await page.getByRole("radio", { name: /^An appliance/ }).click();
  await press(page, "Next");
}

test.afterEach(({ page }) => {
  expect(page.wentWrong, "errors in the page").toEqual([]);
});

test("every box that can be typed in is tried here", async ({ page }) => {
  await openPage(page, "");
  const code = readdirSync(PANEL).map((file) => readFileSync(new URL(file, PANEL), "utf8")).join("\n");
  const boxes = code.split(/make\("(?:input|textarea)"/).slice(1).map((after) => after.split("on: {")[0]);
  const typedIn = boxes.filter((box) => !NOT_TYPED.some((type) => box.includes(`type: "${type}"`)));
  const numbers = [...code.matchAll(/id: "([\w-]+)", highest: /g)].map(([, id]) => id);
  const ids = typedIn.flatMap((box) => (box.includes('type: "number"') ? numbers : [box.match(/id: "([\w-]+)"/)?.[1] ?? box]));
  expect(ids.sort(), "Add a test here for a new box, and its id to TYPED_IN").toEqual([...TYPED_IN].sort());
});

for (const { label, field, highest, problem } of NUMBER_BOXES) {
  test(`"${label}" refuses what isn't a number it can use, beside the box`, async ({ page }) => {
    await openRunning(page);
    const box = numberBox(page, label);
    for (const typed of ["", "-1", "-0.1", String(highest + 1), "1e9", "e", "-", "5-5"]) {
      await box.fill("");
      await box.pressSequentially(typed);
      await press(page, "Save");
      await expect(question(page), typed).toHaveText("Do you want to know when Pump is actually working?");
      await expect(page.getByRole("alert"), typed).toHaveText(problem);
      await expect(box).toHaveAttribute("aria-invalid", "true");
      await expect(box).toHaveAccessibleDescription(problem);
      await expect(box).toBeFocused();
    }
    expect(await settingsSent(page, UPDATE)).toEqual([]);

    await box.fill("12");
    await expect(page.getByRole("alert")).toHaveCount(0);
    await expect(box).not.toHaveAttribute("aria-invalid");
    await press(page, "Save");
    await expect(page.getByRole("heading", { name: "Setup" })).toBeVisible();
    expect((await settingsSent(page, UPDATE)).map((settings) => settings[field])).toEqual([12]);
  });

  test(`"${label}" saves exactly the number typed, or nothing`, async ({ page }) => {
    for (const typed of ["0", String(highest), ...madeUp(8, highest)]) {
      await openRunning(page);
      await numberBox(page, label).fill(typed);
      await press(page, "Save");
      const fits = Number(typed) >= 0 && Number(typed) <= highest;
      await expect(fits ? page.getByRole("heading", { name: "Setup" }) : page.getByRole("alert"), typed).toBeVisible();
      expect((await settingsSent(page, UPDATE)).map((settings) => settings[field]), typed).toEqual(fits ? [Number(typed)] : []);
    }
  });
}

test("each number that's wrong is said, and the first of them is ready to type in", async ({ page }) => {
  await openRunning(page);
  for (const { label } of NUMBER_BOXES) await numberBox(page, label).fill("");
  await press(page, "Save");
  await expect(page.getByRole("alert")).toHaveText(NUMBER_BOXES.map(({ problem }) => problem));
  await expect(numberBox(page, NUMBER_BOXES[0].label)).toBeFocused();
  await numberBox(page, NUMBER_BOXES[1].label).fill("3");
  await expect(page.getByRole("alert")).toHaveCount(2);
});

test("with No to running, an emptied box doesn't matter and the saved numbers stay", async ({ page }) => {
  await openRunning(page);
  await numberBox(page, "Counts as running above").fill("");
  await page.getByRole("radio", { name: /^No/ }).click();
  await press(page, "Save");
  await expect(page.getByRole("heading", { name: "Setup" })).toBeVisible();
  expect(await settingsSent(page, UPDATE)).toMatchObject([{
    track_running: false, running_above_watts: SAVED_PUMP.above, running_for_seconds: SAVED_PUMP.runningFor, stopped_for_seconds: SAVED_PUMP.stoppedAfter,
  }]);
});

test("the suggested numbers can fill in an emptied box", async ({ page }) => {
  await openPage(page, PUMP_PAGE, { answering: ANSWERING });
  const suggestion = { running_above_watts: SAVED_PUMP.above, running_for_seconds: SAVED_PUMP.runningFor, stopped_for_seconds: SAVED_PUMP.stoppedAfter, idle_watts: 1, working_watts: 300, runs: [[1, 2]] };
  await answerNextWith(page, "roleplug/suggest_running", "past power of plug A", () => ({ suggestion, why_not: null }));
  await press(page, "Change Running");
  await expect(page.getByText("These are the numbers filled in now.")).toBeVisible();
  await numberBox(page, "Counts as running above").fill("");
  await press(page, "Save");
  await expect(page.getByRole("alert")).toHaveCount(1);
  await press(page, "Use these numbers");
  await expect(numberBox(page, "Counts as running above")).toHaveValue(String(SAVED_PUMP.above));
  await expect(page.getByRole("alert")).toHaveCount(0);
});

test("a name is taken as typed, or refused beside the question", async ({ page }) => {
  await askItsName(page);
  const box = page.getByRole("textbox", { name: "Name" });
  for (const [typed, problem] of [["", "Give it a name."], ["   ", "Give it a name."], ["pump", "already has this name"], [" PUMP ", "already has this name"]]) {
    await box.fill(typed);
    await press(page, "Next");
    await expect(page.getByRole("alert"), typed).toContainText(problem);
  }
  for (const typed of ["<img src=x onerror=alert(1)>", "{name}", "🎄", "圣诞灯", "x".repeat(300)]) {
    await box.fill(typed);
    await press(page, "Next");
    await expect(question(page)).toHaveText(`Which plugs power ${typed}?`);
    await press(page, "Back");
  }
});

test("an icon that can't be one is refused where it's typed", async ({ page }) => {
  await askItsName(page);
  await page.getByRole("textbox", { name: "Name" }).fill("Fountain");
  const box = page.getByRole("textbox", { name: "Icon (optional)" });
  for (const typed of ["pump", "mdi:", ":pump", "mdi: pump", "a:b:c"]) {
    await box.fill(typed);
    await press(page, "Next");
    await expect(page.getByRole("alert"), typed).toHaveText("Choose an icon from the list, or type one like mdi:pump.");
  }
  await box.fill(" mdi:fountain ");
  await press(page, "Next");
  await expect(question(page)).toHaveText("Which plugs power Fountain?");
});

test("an entity ID is sent as typed, and a refusal says why", async ({ page }) => {
  await openPage(page, PUMP_PAGE);
  await press(page, "Change Entity ID");
  const box = page.getByRole("textbox", { name: "Entity ID" });
  for (const [problem, text] of [["not_valid", "can't be used"], ["taken", "is already used"], ["too_long", "is too long. Use fewer letters."]]) {
    await box.fill(`back_${problem}`);
    await page.evaluate((reply) => { window.answering["roleplug/change_entity_ids"] = reply; }, { problem, entity_id: `switch.back_${problem}` });
    await press(page, "Change entity IDs");
    await expect(page.getByRole("alert")).toContainText(`switch.back_${problem} ${text}`);
  }
  const sent = (await messagesSent(page)).filter(({ type }) => type === CHANGE_IDS);
  expect(sent.map(({ chosen }) => chosen)).toEqual(["back_not_valid", "back_taken", "back_too_long"]);
});
