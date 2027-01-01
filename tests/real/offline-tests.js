/*
 * A plug goes offline in a real Home Assistant: the Plug offline sensor, and the sump pump automation
 * exactly as the README has it, except for whose phone it tells and how long it waits.
 *
 * The notice in Repairs comes after an hour at least, so that one is only in tests/, where time can be moved.
 */
import { readFileSync } from "node:fs";
import { expect } from "@playwright/test";
import { EVERYDAY, addSwitch, changeSwitch, installRolePlug, openPlugs, stateOnceThere, test } from "./pretend-home.js";

const README = new URL("../../README.md", import.meta.url);
const PUMP = "switch.sump_pump";
const OFFLINE = "binary_sensor.sump_pump_plug_offline";
const UNPLUGGED = "input_boolean.inside_1_unplugged";
const TITLE = "Sump pump is offline";
const SETTINGS = { ...EVERYDAY, name: "Sump Pump", plugs: ["switch.plug_1"] };

function changed(text, from, to) {
  expect(text, "the README's example").toContain(from);
  return text.replace(from, to);
}

function sumpPumpAutomation() {
  const readme = readFileSync(README, "utf8");
  const example = readme.split("```yaml\n").map((part) => part.split("```")[0]).find((part) => part.startsWith(`alias: ${TITLE}`));
  return changed(changed(example ?? "", "minutes: 5", "seconds: 1"), "notify.mobile_app_your_phone", "notify.persistent_notification");
}

const timesTold = async (home) =>
  (await home.send({ type: "persistent_notification/get" })).filter((each) => each.title === TITLE).length;

test("a plug that goes offline sets off the README's automation", async ({ page, home }) => {
  await installRolePlug(home);
  const pump = await addSwitch(home, SETTINGS);
  await expect.poll(() => stateOnceThere(home, OFFLINE)).toBe("off");
  await home.act("switch.turn_on", PUMP);
  await home.addAutomation("sump_pump", sumpPumpAutomation());
  await expect.poll(() => stateOnceThere(home, "automation.sump_pump_is_offline")).toBe("on");

  await test.step("offline: the sensor turns on, the page says so, and the automation tells you once", async () => {
    await home.act("input_boolean.turn_on", UNPLUGGED);
    await expect.poll(() => home.stateOf(OFFLINE)).toBe("on");
    const { attributes } = await home.ask("GET", `/api/states/${OFFLINE}`);
    expect(attributes.plugs_offline).toEqual(["switch.plug_1"]);
    await openPlugs(page, home);
    await expect(page.getByText("Offline", { exact: true })).toBeVisible();
    await expect.poll(() => timesTold(home)).toBe(1);
  });

  await test.step("still offline after a restart: it tells you again", async () => {
    await home.restart(); // Home Assistant forgets its notifications
    await expect.poll(() => home.stateOf(OFFLINE)).toBe("on");
    await expect.poll(() => timesTold(home)).toBe(1);
  });

  await test.step("back: the sensor turns off, and the pump is still on and can be switched", async () => {
    await home.act("input_boolean.turn_off", UNPLUGGED);
    await expect.poll(() => home.stateOf(OFFLINE)).toBe("off");
    await expect.poll(() => home.stateOf(PUMP)).toBe("on");
    await home.act("switch.turn_off", PUMP);
    await expect.poll(() => home.stateOf("switch.plug_1")).toBe("off");
  });

  await test.step("out of service: a plug that's offline doesn't matter", async () => {
    await home.act("switch.turn_off", `${PUMP}_in_service`);
    await home.act("input_boolean.turn_on", UNPLUGGED);
    await expect.poll(() => home.stateOf("switch.plug_1")).toBe("unavailable");
    expect(await home.stateOf(OFFLINE)).toBe("off");
    await home.act("switch.turn_on", `${PUMP}_in_service`);
    await expect.poll(() => home.stateOf(OFFLINE)).toBe("on");
  });

  await test.step("another plug instead: the same sensor watches that one", async () => {
    await changeSwitch(home, pump, { ...SETTINGS, plugs: ["switch.plug_2"] });
    await expect.poll(() => stateOnceThere(home, OFFLINE)).toBe("off");
    await home.act("input_boolean.turn_on", "input_boolean.inside_2_unplugged");
    await expect.poll(() => home.stateOf(OFFLINE)).toBe("on");
  });
});
