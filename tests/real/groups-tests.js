/*
 * Several plugs behind one virtual switch in a real Home Assistant: through a group made in Home
 * Assistant, and through other virtual switches. Christmas holds Tree (the group Yard) and Candles.
 */
import { expect } from "@playwright/test";
import { EVERYDAY, addSwitch, installRolePlug, press, stateOnceThere, test } from "./pretend-home.js";

const [PLUG_1, PLUG_2, CANDLE_PLUG] = ["switch.plug_1", "switch.plug_2", "light.plug_3"];
const YARD = "switch.yard";
const CHRISTMAS = "switch.christmas";
const PARTLY_ON = "binary_sensor.christmas_partly_on";

// As Settings > Helpers does it. Returns a function that changes who's in it.
async function makeGroup(home, name, members) {
  const flows = "/api/config/config_entries/flow";
  const { flow_id: flow } = await home.ask("POST", flows, { handler: "group" });
  await home.ask("POST", `${flows}/${flow}`, { next_step_id: "switch" });
  const made = await home.ask("POST", `${flows}/${flow}`, { name, entities: members, hide_members: false });
  expect(made.type).toBe("create_entry");
  return async (nowMembers) => {
    const options = "/api/config/config_entries/options/flow";
    const { flow_id: change } = await home.ask("POST", options, { handler: made.result.entry_id });
    const changed = await home.ask("POST", `${options}/${change}`, { entities: nowMembers, hide_members: false, all: false });
    expect(changed.type).toBe("create_entry");
    const members = async () => (await home.ask("GET", `/api/states/${YARD}`)).attributes.entity_id;
    await expect.poll(members).toEqual(nowMembers);
  };
}

test("everything behind a virtual switch goes along, through a group and other virtual switches", async ({ page, home }) => {
  const states = async (...plugs) => Promise.all(plugs.map((plug) => home.stateOf(plug)));
  const everyPlug = () => states(PLUG_1, PLUG_2, CANDLE_PLUG);

  await installRolePlug(home);
  const changeYard = await makeGroup(home, "Yard", [PLUG_1, PLUG_2]);
  await expect.poll(() => stateOnceThere(home, YARD)).toBe("off");
  const tree = await addSwitch(home, { ...EVERYDAY, name: "Tree", show_as: "light", plugs: [YARD] });
  const candles = await addSwitch(home, { ...EVERYDAY, name: "Candles", show_as: "light", plugs: [CANDLE_PLUG] });
  const christmas = await addSwitch(home, { ...EVERYDAY, name: "Christmas", virtual_switches: [tree, candles] });
  await expect.poll(() => stateOnceThere(home, CHRISTMAS)).toBe("off");

  await test.step("on and off reach every plug", async () => {
    await home.act("switch.turn_on", CHRISTMAS);
    await expect.poll(everyPlug).toEqual(["on", "on", "on"]);
    await home.act("switch.turn_off", CHRISTMAS);
    await expect.poll(everyPlug).toEqual(["off", "off", "off"]);
  });

  await test.step("one plug on by itself: partly on, and the page turns on the rest", async () => {
    await home.act("switch.turn_on", PLUG_2);
    await expect.poll(() => home.stateOf(PARTLY_ON)).toBe("on");
    await page.goto(`${home.address}/roleplug/switch/${christmas}`);
    await expect(page.getByText("Partly on: 1 of 3 plugs")).toBeVisible();
    await expect(page.getByText("Through Tree > Yard")).toHaveCount(2);
    await expect(page.getByText("Through Candles")).toBeVisible();
    await press(page, "Turn the rest on");
    await expect.poll(everyPlug).toEqual(["on", "on", "on"]);
    await expect.poll(() => home.stateOf(PARTLY_ON)).toBe("off");
    await expect(page.getByText(/^Partly on/)).toHaveCount(0);
  });

  await test.step("a plug taken out of the group in Home Assistant is left alone", async () => {
    await changeYard([PLUG_1]);
    await home.act("switch.turn_off", CHRISTMAS);
    await expect.poll(everyPlug).toEqual(["off", "on", "off"]);
    await expect.poll(() => home.stateOf(PARTLY_ON)).toBe("off"); // that one doesn't count any more
  });

  await test.step("a group that leads back to the virtual switch doesn't go round forever", async () => {
    await changeYard([PLUG_1, CHRISTMAS]);
    await home.act("switch.turn_on", CHRISTMAS);
    await expect.poll(everyPlug).toEqual(["on", "on", "on"]);
    await home.act("switch.turn_off", CHRISTMAS);
    await expect.poll(everyPlug).toEqual(["off", "on", "off"]);
    await changeYard([PLUG_1]);
  });

  await test.step("out of service takes everything in it along, also after a restart", async () => {
    const inService = () => states("switch.christmas_in_service", "switch.tree_in_service", "switch.candles_in_service");
    await home.act("switch.turn_off", "switch.christmas_in_service");
    await expect.poll(inService).toEqual(["off", "off", "off"]);
    await home.act("switch.turn_on", "switch.candles_in_service");
    await home.restart();
    await expect.poll(inService).toEqual(["off", "off", "on"]);
    await home.act("switch.turn_on", "switch.christmas_in_service");
    await expect.poll(inService).toEqual(["on", "on", "on"]);
    await home.act("switch.turn_on", CHRISTMAS);
    await expect.poll(() => states(PLUG_1, CANDLE_PLUG)).toEqual(["on", "on"]);
  });
});
