/*
 * Upgrading RolePlug in a real Home Assistant: from its first release and from its newest one, to the
 * code in this folder. Nothing anyone set up, counted or named may be lost.
 */
import { expect } from "@playwright/test";
import { FIRST_RELEASE, newestRelease } from "./home-assistant.js";
import { test } from "./pretend-home.js";

const PORCH = "light.porch_lights";
const FOUNTAIN = "switch.fountain";
const ENERGY = "sensor.porch_lights_energy";
const LOTS_OF_WATTS = 100_000; // so the energy total has something in it within a second
const DAY_MS = 24 * 60 * 60 * 1000;
const inDays = (days) => new Date(Date.now() + days * DAY_MS).toISOString().slice("2026-".length, "2026-12-31".length); // "12-31"
const EVERYDAY = { shows_on_when: "any", track_running: false, track_energy: false, schedule_switch: false };
const PORCH_SETTINGS = {
  ...EVERYDAY, name: "Porch Lights", show_as: "light", icon: "mdi:string-lights", plugs: ["switch.plug_1"], schedule_switch: true,
  track_running: true, track_energy: true, power_sensors: ["sensor.plug_1_power"], running_above_watts: 12, running_for_seconds: 1,
};
const FOUNTAIN_SETTINGS = {
  ...EVERYDAY, name: "Fountain", show_as: "switch", plugs: ["switch.plug_2"], shows_on_when: "all",
  in_service_from: inDays(60), in_service_until: inDays(90),
};
// Came after the first release.
const OUTSIDE_SETTINGS = { ...EVERYDAY, name: "Outside", show_as: "switch", stopped_for_seconds: 90, warn_offline_after: "8" };

const number = async (home, sensor) => Number(await home.stateOf(sensor));

// {entity id: state} of everything RolePlug made, leaving out the plugs.
async function madeByRolePlug(home) {
  const entries = await home.send({ type: "config/entity_registry/list" });
  const states = new Map((await home.ask("GET", "/api/states")).map((each) => [each.entity_id, each.state]));
  return Object.fromEntries(entries.filter((each) => each.platform === "roleplug").map((each) => [each.entity_id, states.get(each.entity_id)]));
}

// {name: settings} as RolePlug itself reads them. A setting it no longer finds would be the default here.
async function settingsInUse(home) {
  const { switches } = await home.send({ type: "roleplug/switches" });
  const pages = await Promise.all(switches.map(({ id }) => home.send({ type: "roleplug/switch", switch_id: id })));
  return Object.fromEntries(pages.map((page) => [page.name, page.settings]));
}

async function setUp(home, hasOutside) {
  await home.ask("POST", "/api/config/config_entries/flow", { handler: "roleplug" });
  await home.send({ type: "roleplug/add_switch", settings: PORCH_SETTINGS });
  await home.send({ type: "roleplug/add_switch", settings: FOUNTAIN_SETTINGS });
  if (hasOutside) {
    const { switches } = await home.send({ type: "roleplug/switches" });
    const porch = switches.find((each) => each.name === "Porch Lights");
    await home.send({ type: "roleplug/add_switch", settings: { ...OUTSIDE_SETTINGS, virtual_switches: [porch.id] } });
  }
  await home.send({ type: "roleplug/set_assignable", entity_id: "light.plug_3", assignable: false });
  await expect.poll(() => home.stateOf(`${FOUNTAIN}_in_service`).catch(() => "not there yet")).toBe("off"); // by its dates
}

async function useIt(home) {
  await home.act("light.turn_on", PORCH);
  await home.act("switch.turn_off", `${PORCH.replace("light", "switch")}_automatic_schedule`);
  await home.act("input_number.set_value", "input_number.inside_1_watts", { value: LOTS_OF_WATTS });
  await expect.poll(() => home.stateOf("binary_sensor.porch_lights_running")).toBe("on");
  await home.act("input_number.set_value", "input_number.inside_1_watts", { value: 0 });
  await expect.poll(() => number(home, ENERGY)).toBeGreaterThan(0);
  await expect.poll(() => home.stateOf("binary_sensor.porch_lights_running")).toBe("off");
}

for (const [which, release] of [["first", FIRST_RELEASE], ["newest", newestRelease()]]) {
  test.describe(`from the ${which} release`, () => {
    test.use({ startsWith: release });

    test("an upgrade keeps every switch, setting, entity ID and total", async ({ page, home }) => {
      test.info().annotations.push({ type: "release", description: release });
      await test.step(`set up and use RolePlug ${release}`, async () => {
        await setUp(home, which === "newest");
        await useIt(home);
      });
      const before = await madeByRolePlug(home);
      const settingsBefore = await settingsInUse(home);
      expect(settingsBefore["Porch Lights"]).toMatchObject({ running_above_watts: PORCH_SETTINGS.running_above_watts });
      expect(before).toMatchObject({ [PORCH]: "on", [FOUNTAIN]: "unavailable", [`${FOUNTAIN}_in_service`]: "off" });

      await home.end();
      const saved = home.savedSwitches();
      home.useThisRolePlug();
      await home.startAgain();

      await test.step("everything is as it was", async () => {
        await expect.poll(() => madeByRolePlug(home)).toMatchObject(before);
        expect(await settingsInUse(home)).toMatchObject(settingsBefore);
        const { plugs } = await home.send({ type: "roleplug/plugs" });
        expect(plugs.find((plug) => plug.entity_id === "light.plug_3").assignable).toBe(false);
      });

      await test.step("it still works", async () => {
        await home.act("light.turn_off", PORCH);
        await expect.poll(() => home.stateOf("switch.plug_1")).toBe("off");
        await home.act("switch.turn_on", `${FOUNTAIN}_in_service`);
        await home.act("switch.turn_on", FOUNTAIN);
        await expect.poll(() => home.stateOf("switch.plug_2")).toBe("on");
        await page.goto(`${home.address}/roleplug`);
        await page.getByText("Porch Lights", { exact: true }).first().click();
        await expect(page.getByRole("heading", { name: "Porch Lights" })).toBeVisible();
      });

      await home.end(); // it saves what it was still holding
      expect(home.savedSwitches()).toMatchObject(saved);
    });
  });
}
