/*
 * RolePlug in a real, running Home Assistant, used through a real browser.
 *
 * Only whole journeys, and few of them: these are slow, and the details have quicker tests in
 * tests/ and tests/page/. Never replace one of those with one of these: this folder has to be
 * possible to switch off without leaving a gap.
 *
 * On a failure, the screenshot and Home Assistant's log are in test-results/.
 */
import { writeFileSync } from "node:fs";
import { expect, test } from "@playwright/test";
import { HomeAssistant } from "./home-assistant.js";

const PLUG = "switch.plug_1";
const PORCH = "switch.porch_lights";
const DUSK = "automation.on_at_dusk";
const FLAG = /switch Plug 1 directly/;

const FORTY_PERCENT = 102; // of 255

let home;

test.beforeEach(async ({ page }) => {
  home = await HomeAssistant.start();
  await home.signIn(page);
});

test.afterEach(async ({ page }, info) => {
  if (!home) return;
  await page.goto("about:blank"); // or it keeps trying to reconnect
  const log = home.log();
  await home.stop();
  home = null;
  const errors = log.split("\n").filter((line) => / (ERROR|CRITICAL) /.test(line) && line.includes("roleplug"));
  if (info.status !== info.expectedStatus || errors.length) writeFileSync(info.outputPath("home-assistant.log"), log);
  expect(errors, "RolePlug's errors in Home Assistant's log").toEqual([]);
});

const press = (page, name) => page.getByRole("button", { name, exact: true }).click();
const openPlugs = async (page) => {
  await page.goto(`${home.address}/roleplug/plugs`);
  await expect(page.getByText("switch.plug_1", { exact: true })).toBeVisible();
};

test("move an automation from a plug to its virtual switch, restart, and undo it", async ({ page }) => {
  const before = home.savedAutomations();

  await test.step("install RolePlug and add Porch Lights on plug 1", async () => {
    const added = await home.ask("POST", "/api/config/config_entries/flow", { handler: "roleplug" });
    expect(added.type).toBe("create_entry");
    await page.goto(`${home.address}/roleplug/add`);
    await page.getByRole("radio", { name: /^Something else/ }).click();
    await press(page, "Next");
    await page.getByRole("textbox", { name: "Name" }).fill("Porch Lights");
    await press(page, "Next");
    await page.getByRole("checkbox", { name: /^Plug 1/ }).check();
    await press(page, "Next");
    await page.getByRole("radio", { name: /^No/ }).click(); // no schedule
    await press(page, "Next");
    await press(page, "Create Porch Lights");
    await expect.poll(() => home.stateOf(PORCH).catch(() => "not there yet")).toBe("off");
  });

  await test.step("the Plugs tab tells switching from watching", async () => {
    await openPlugs(page);
    await page.getByRole("button", { name: FLAG }).click();
    await expect(page.getByRole("button", { name: /^Use Porch Lights instead/ })).toHaveCount(3);
    await expect(page.getByText("Also watched by", { exact: true })).toBeVisible();
    await expect(page.getByRole("link", { name: "Tell me" })).toBeVisible();
  });

  await test.step("one written by hand can't be changed here", async () => {
    await press(page, "Use Porch Lights instead of Plug 1 in Written by hand");
    await expect(page.getByText(/written by hand in YAML/)).toBeVisible();
    await press(page, "Close");
  });

  await test.step("change the automation", async () => {
    await press(page, "Use Porch Lights instead of Plug 1 in On at dusk");
    await expect(page.getByText("Turn on Plug 1 becomes Turn on Porch Lights")).toBeVisible();
    await press(page, "Change this automation");
    await expect(page.getByText("Now uses Porch Lights")).toBeVisible();
    await expect(page.getByRole("button", { name: /in On at dusk$/ })).toHaveCount(0); // no longer flagged
    expect(home.savedAutomations()).toContain(PORCH);
  });

  await test.step("it now goes through the virtual switch, so out of service stops it", async () => {
    await home.act("automation.trigger", DUSK);
    await expect.poll(() => home.stateOf(PLUG)).toBe("on");
    await home.act("switch.turn_off", PORCH);
    await expect.poll(() => home.stateOf(PLUG)).toBe("off");
    await home.act("switch.turn_off", `${PORCH}_in_service`);
    await home.act("automation.trigger", DUSK);
    expect(await home.stateOf(PLUG)).toBe("off");
  });

  await test.step("restart Home Assistant", async () => {
    await home.restart();
    expect(await home.stateOf(PORCH)).toBe("unavailable"); // still out of service
    expect(home.savedAutomations()).toContain(PORCH);
  });

  await test.step("undo", async () => {
    await openPlugs(page);
    await press(page, "Undo On at dusk");
    await expect(page.getByRole("region", { name: "Changed by RolePlug" })).toHaveCount(0);
    expect(home.savedAutomations()).toBe(before);
    await page.getByRole("button", { name: FLAG }).click();
    await expect(page.getByRole("button", { name: /in On at dusk$/ })).toBeVisible();
    await home.act("automation.trigger", DUSK);
    await expect.poll(() => home.stateOf(PLUG)).toBe("on"); // the plug itself again, in service or not
  });
});

test("a brightness goes along to a virtual light", async ({ page }) => {
  await home.ask("POST", "/api/config/config_entries/flow", { handler: "roleplug" });
  await home.send({ type: "roleplug/add_switch", settings: {
    name: "Desk Lamp", show_as: "light", plugs: ["light.plug_3"], virtual_switches: [], shows_on_when: "any",
    track_running: false, track_energy: false, schedule_switch: false,
  } });
  const brightness = async (light) => (await home.ask("GET", `/api/states/${light}`)).attributes.brightness;
  await openPlugs(page);
  await page.getByRole("button", { name: /switch Plug 3 directly/ }).click();
  await press(page, "Use Desk Lamp instead of Plug 3 in Reading light");
  await expect(page.getByText("Turn on Plug 3 at 40% becomes Turn on Desk Lamp at 40%")).toBeVisible();
  await press(page, "Change this automation");
  await expect(page.getByText("Now uses Desk Lamp")).toBeVisible();
  expect(home.savedAutomations()).toContain("light.desk_lamp");
  await home.act("automation.trigger", "automation.reading_light");
  await expect.poll(() => brightness("light.plug_3")).toBe(FORTY_PERCENT);
  await expect.poll(() => brightness("light.desk_lamp")).toBe(FORTY_PERCENT);
});
