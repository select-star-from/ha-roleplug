/*
 * Two virtual switches on one plug in a real Home Assistant: only the one in service may switch it, and
 * only that one is running and uses energy. All of it is the same after a restart.
 */
import { expect } from "@playwright/test";
import { EVERYDAY, addSwitch, installRolePlug, madeByRolePlug, numberOf, press, stateOnceThere, test } from "./pretend-home.js";

const PLUG = "switch.plug_1";
const WATTS = "input_number.inside_1_watts";
const LOTS_OF_WATTS = 100_000; // so an energy total has something in it within a second
const MEASURED = { ...EVERYDAY, plugs: [PLUG], power_sensors: ["sensor.plug_1_power"], track_running: true, track_energy: true, running_for_seconds: 1 };
const TREE = "light.tree";
const FAN = "switch.fan";

const inService = (entityId) => `switch.${entityId.split(".")[1]}_in_service`;
const running = (entityId) => `binary_sensor.${entityId.split(".")[1]}_running`;
const energy = (entityId) => `sensor.${entityId.split(".")[1]}_energy`;

async function useSomePower(home, whose) {
  const before = await numberOf(home, energy(whose));
  await home.act("input_number.set_value", WATTS, { value: LOTS_OF_WATTS });
  await expect.poll(() => home.stateOf(running(whose))).toBe("on");
  await home.act("input_number.set_value", WATTS, { value: 0 });
  await expect.poll(() => home.stateOf(running(whose))).toBe("off");
  await expect.poll(() => numberOf(home, energy(whose))).toBeGreaterThan(before);
}

test("two switches share a plug, and only the one in service counts", async ({ page, home }) => {
  await installRolePlug(home);
  await addSwitch(home, { ...MEASURED, name: "Tree", show_as: "light" });
  await expect.poll(() => stateOnceThere(home, TREE)).toBe("off");
  await addSwitch(home, { ...MEASURED, name: "Fan" });
  await expect.poll(() => stateOnceThere(home, FAN)).toBe("unavailable"); // the plug is taken

  await test.step("Tree is in service: it runs and uses energy, and Fan doesn't", async () => {
    await home.act("light.turn_on", TREE);
    await useSomePower(home, TREE);
    expect(await home.stateOf(running(FAN))).not.toBe("on");
    expect(await numberOf(home, energy(FAN))).toBe(0);
  });

  await test.step("Fan can't switch the plug", async () => {
    await home.act("switch.turn_off", FAN);
    expect(await home.stateOf(PLUG)).toBe("on");
  });

  const usedByTree = await home.stateOf(energy(TREE));
  await test.step("Fan's page puts it in service instead, and Tree goes out", async () => {
    await page.goto(`${home.address}/roleplug`);
    await page.getByText("Fan", { exact: true }).first().click();
    await page.getByRole("switch", { name: /In service/ }).click();
    await press(page, "Take Tree out and put Fan in service");
    await expect.poll(() => home.stateOf(inService(FAN))).toBe("on");
    await expect.poll(() => home.stateOf(inService(TREE))).toBe("off");
    await expect.poll(() => home.stateOf(TREE)).toBe("unavailable");
  });

  await test.step("now Fan runs and uses energy, and Tree doesn't", async () => {
    await home.act("switch.turn_on", FAN);
    await useSomePower(home, FAN);
    expect(await home.stateOf(energy(TREE))).toBe(usedByTree);
  });

  await test.step("all of it is the same after a restart, and energy carries on from there", async () => {
    const before = await madeByRolePlug(home);
    await home.restart();
    await expect.poll(() => madeByRolePlug(home)).toEqual(before);
    await useSomePower(home, FAN);
    expect(await home.stateOf(energy(TREE))).toBe(usedByTree);
  });
});
