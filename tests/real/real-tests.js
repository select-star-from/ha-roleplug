/*
 * RolePlug in a real, running Home Assistant, used through a real browser.
 *
 * Only whole journeys, and few of them: these are slow, and the details have quicker tests in
 * tests/ and tests/page/. Never replace one of those with one of these: this folder has to be
 * possible to switch off without leaving a gap.
 *
 * On a failure, the screenshot and Home Assistant's log are in test-results/.
 */
import { expect } from "@playwright/test";
import { EVERYDAY, addSwitch, installRolePlug, openPlugs, press, stateOnceThere, test } from "./pretend-home.js";

const PLUG = "switch.plug_1";
const PORCH = "switch.porch_lights";
const SCHEDULE = `${PORCH}_automatic_schedule`;
const DUSK = "automation.on_at_dusk";
const FLAG = /switch Plug 1 directly/;

const FORTY_PERCENT = 102; // of 255

test("move an automation from a plug to its virtual switch, restart, and undo it", async ({ page, home }) => {
  const before = home.savedAutomations();

  await test.step("install RolePlug and add Porch Lights on plug 1", async () => {
    await installRolePlug(home);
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
    await expect.poll(() => stateOnceThere(home, PORCH)).toBe("off");
  });

  await test.step("the Plugs tab tells switching from watching", async () => {
    await openPlugs(page, home);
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
    await expect(page.getByText("Now uses the virtual switch Porch Lights")).toBeVisible();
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
    await openPlugs(page, home);
    await press(page, "Undo On at dusk");
    await expect(page.getByRole("region", { name: "Changed by RolePlug" })).toHaveCount(0);
    expect(home.savedAutomations()).toBe(before);
    await page.getByRole("button", { name: FLAG }).click();
    await expect(page.getByRole("button", { name: /in On at dusk$/ })).toBeVisible();
    await home.act("automation.trigger", DUSK);
    await expect.poll(() => home.stateOf(PLUG)).toBe("on"); // the plug itself again, in service or not
  });
});

test("a brightness goes along to a virtual light", async ({ page, home }) => {
  await installRolePlug(home);
  await addSwitch(home, { ...EVERYDAY, name: "Desk Lamp", show_as: "light", plugs: ["light.plug_3"] });
  const brightness = async (light) => (await home.ask("GET", `/api/states/${light}`)).attributes.brightness;
  await openPlugs(page, home);
  await page.getByRole("button", { name: /switch Plug 3 directly/ }).click();
  await press(page, "Use Desk Lamp instead of Plug 3 in Reading light");
  await expect(page.getByText("Turn on Plug 3 at 40% becomes Turn on Desk Lamp at 40%")).toBeVisible();
  await press(page, "Change this automation");
  await expect(page.getByText("Now uses the virtual switch Desk Lamp")).toBeVisible();
  expect(home.savedAutomations()).toContain("light.desk_lamp");
  await home.act("automation.trigger", "automation.reading_light");
  await expect.poll(() => brightness("light.plug_3")).toBe(FORTY_PERCENT);
  await expect.poll(() => brightness("light.desk_lamp")).toBe(FORTY_PERCENT);
});

test("an automation is made to check the Automatic schedule, so pausing stops it, and it can be undone", async ({ page, home }) => {
  await installRolePlug(home);
  const id = await addSwitch(home, { ...EVERYDAY, name: "Porch Lights", plugs: [PLUG], schedule_switch: true });
  await expect.poll(() => stateOnceThere(home, SCHEDULE)).toBe("on");
  const turnOn = { action: "switch.turn_on", target: { entity_id: PORCH } };
  await home.ask("POST", "/api/config/automation/config/porch", { alias: "Porch at dusk", triggers: [], conditions: [], actions: [turnOn] });
  await home.ask("POST", "/api/config/automation/config/both", { alias: "Tell and light", triggers: [], conditions: [], actions: [turnOn, { event: "test_told" }] });
  await expect.poll(() => stateOnceThere(home, "automation.tell_and_light")).toBe("on");
  const before = home.savedAutomations();

  for (const [name, preview] of [["Porch at dusk", "Porch at dusk would do nothing."], ["Tell and light", "Tell and light would no longer switch Porch Lights."]]) {
    await page.goto(`${home.address}/roleplug/switch/${id}`);
    await press(page, `Add schedule check to ${name}`);
    await expect(page.getByText(preview)).toBeVisible();
    await press(page, "Change this automation");
    await expect(page.getByRole("button", { name: `Add schedule check to ${name}` })).toHaveCount(0);
    await expect(page.getByRole("button", { name: `Undo ${name}` })).toBeVisible();
  }

  const run = (automation) => home.act("automation.trigger", automation, { skip_condition: false });
  await home.act("switch.turn_off", SCHEDULE);
  await run("automation.porch_at_dusk");
  await run("automation.tell_and_light");
  expect(await home.stateOf(PLUG)).toBe("off");
  await home.act("switch.turn_on", SCHEDULE);
  for (const automation of ["automation.porch_at_dusk", "automation.tell_and_light"]) {
    await run(automation);
    await expect.poll(() => home.stateOf(PLUG)).toBe("on");
    await home.act("switch.turn_off", PORCH);
    await expect.poll(() => home.stateOf(PLUG)).toBe("off");
  }

  await press(page, "Undo Porch at dusk");
  await expect(page.getByRole("button", { name: "Add schedule check to Porch at dusk" })).toBeVisible();
  await press(page, "Undo Tell and light");
  await expect(page.getByRole("button", { name: "Add schedule check to Tell and light" })).toBeVisible();
  expect(home.savedAutomations()).toBe(before);
});
