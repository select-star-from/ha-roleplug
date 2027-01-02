/*
 * The life of one virtual switch in a real Home Assistant, all through the browser: added, changed on
 * the page and in Home Assistant's own form, renamed along with its entity IDs, and deleted.
 *
 * RolePlug starts again after each of these, and the page has to stay where it is meanwhile.
 */
import { expect } from "@playwright/test";
import { installRolePlug, madeByRolePlug, numberOf, openPlugs, press, stateOnceThere, test } from "./pretend-home.js";

const WATTS = "input_number.inside_1_watts";
const LOTS_OF_WATTS = 100_000; // so the energy total has something in it within a second

const next = (page) => press(page, "Next");
const answer = (page, start) => page.getByRole("radio", { name: start }).click();

async function addPump(page, home) {
  await page.goto(`${home.address}/roleplug/add`);
  await answer(page, /^An appliance/);
  await next(page);
  await page.getByRole("textbox", { name: "Name" }).fill("Pump");
  await next(page);
  await page.getByRole("checkbox", { name: /^Plug 1/ }).check();
  await next(page);
  await answer(page, /^No/); // no schedule
  await next(page);
  await press(page, "Change Running and energy"); // the pretend plug's power sensor is on its own
  await page.getByRole("checkbox", { name: /^Plug 1 power/ }).check();
  await next(page);
  await answer(page, /^No/); // it doesn't have to say when it's running
  await next(page);
  await answer(page, /^Yes/); // but it does count energy
  await next(page);
}

// As Reconfigure on RolePlug's own page in Home Assistant does it.
async function reconfigure(home, switchId, section, answers) {
  const flows = "/api/config/config_entries/subentries/flow";
  const [roleplug] = (await home.send({ type: "config_entries/get", domain: "roleplug" }));
  const menu = await home.ask("POST", flows, { handler: [roleplug.entry_id, "virtual_switch"], subentry_id: switchId });
  await home.ask("POST", `${flows}/${menu.flow_id}`, { next_step_id: section });
  return home.ask("POST", `${flows}/${menu.flow_id}`, answers);
}

test("a virtual switch from adding it to deleting it", async ({ page, home }) => {
  const save = () => press(page, "Save");
  const staysOnPumpsPage = async () => {
    await expect(page.getByRole("button", { name: "Change Name" })).toBeVisible();
    expect(page.url()).toBe(`${home.address}/roleplug/switch/${pump}`);
  };
  let pump;

  await installRolePlug(home);
  await test.step("add Pump on the page", async () => {
    await addPump(page, home);
    await press(page, "Create Pump");
    await expect.poll(() => stateOnceThere(home, "switch.pump")).toBe("off");
    const { switches } = await home.send({ type: "roleplug/switches" });
    pump = switches[0].id;
  });

  await test.step("it works, from the page too", async () => {
    await page.goto(`${home.address}/roleplug/switch/${pump}`);
    await page.getByRole("switch", { name: "Pump on or off" }).click();
    await expect.poll(() => home.stateOf("switch.plug_1")).toBe("on");
    let watts = LOTS_OF_WATTS;
    await expect.poll(async () => { // energy is added up at each new reading
      await home.act("input_number.set_value", WATTS, { value: (watts -= 1) });
      return numberOf(home, "sensor.pump_energy");
    }).toBeGreaterThan(0);
    await home.act("input_number.set_value", WATTS, { value: 0 });
    await expect.poll(() => numberOf(home, "sensor.pump_power")).toBe(0);
  });
  const used = await home.stateOf("sensor.pump_energy");

  await test.step("swap its plug on the page", async () => {
    await press(page, "Add plug");
    await page.getByRole("checkbox", { name: /^Plug 1/ }).uncheck();
    await page.getByRole("checkbox", { name: /^Plug 2/ }).check();
    await save();
    await staysOnPumpsPage();
    await home.act("switch.turn_on", "switch.pump");
    await expect.poll(() => home.stateOf("switch.plug_2")).toBe("on");
  });

  await test.step("remove its plug, and Undo puts it back", async () => {
    const plugs = async () => (await home.send({ type: "roleplug/switch", switch_id: pump })).plugs.map((plug) => plug.entity_id);
    const before = await plugs();
    await page.getByRole("button", { name: /^Remove Plug 2 from Pump/ }).click();
    await expect.poll(plugs).toEqual([]);
    await page.getByRole("button", { name: "Undo removing Plug 2" }).click();
    await expect.poll(plugs).toEqual(before);
    await staysOnPumpsPage();
  });

  await test.step("rename it, and its entity IDs with it", async () => {
    await press(page, "Change Name");
    await page.getByRole("textbox", { name: "Name" }).fill("Fountain");
    await save();
    await press(page, "Change entity IDs");
    await staysOnPumpsPage();
    await expect.poll(() => stateOnceThere(home, "switch.fountain")).toBe("on");
    expect(Object.keys(await madeByRolePlug(home)).filter((id) => id.includes("pump"))).toEqual([]);
    await expect.poll(() => stateOnceThere(home, "sensor.fountain_energy")).toBe(used);
  });

  await test.step("add an Automatic schedule in Home Assistant's own form, and the page shows it when opened again", async () => {
    await reconfigure(home, pump, "schedule_switch", { schedule_switch: true });
    await expect.poll(() => stateOnceThere(home, "switch.fountain_automatic_schedule")).toBe("on");
    await staysOnPumpsPage();
    await page.reload(); // it doesn't look for changes made elsewhere while it's open
    await expect(page.getByRole("switch", { name: /Automatic schedule/ })).toBeVisible();
  });

  await test.step("delete it: everything it had is gone, and the plug isn't touched", async () => {
    await press(page, "Delete Fountain");
    await expect(page.getByText("sensor.fountain_energy")).toBeVisible();
    await press(page, "Delete Fountain");
    await expect(page.getByText("Fountain", { exact: true })).toHaveCount(0);
    await expect.poll(() => madeByRolePlug(home)).toEqual({});
    expect(await home.stateOf("switch.plug_2")).toBe("on");
    await home.restart();
    expect(await madeByRolePlug(home)).toEqual({});
  });
});

test("entity IDs show as the user's Home Assistant profile says, until the page's own switch is used", async ({ page, home }) => {
  await installRolePlug(home);
  const id = page.getByText("switch.plug_1", { exact: true });
  await openPlugs(page, home);
  await expect(id).toHaveCount(0);
  await home.send({ type: "frontend/set_user_data", key: "core", value: { showEntityIdPicker: true } });
  await openPlugs(page, home);
  await expect(id).toBeVisible();
  await page.getByRole("switch", { name: "Show entity IDs" }).click();
  await expect(id).toHaveCount(0);
  await openPlugs(page, home);
  await expect(id).toHaveCount(0);
});
