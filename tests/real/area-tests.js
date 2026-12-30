/*
 * "Turn off the playroom" in a real Home Assistant, from a dashboard or automation and by voice. It
 * turns the virtual switches there off, and leaves their In service and Automatic schedule alone.
 */
import { expect } from "@playwright/test";
import { EVERYDAY, addSwitch, installRolePlug, stateOnceThere, test } from "./pretend-home.js";

const TREE = "light.tree";
const FAN = "switch.fan";
const HELPERS = ["switch.tree_in_service", "switch.tree_automatic_schedule", "switch.fan_in_service", "switch.fan_automatic_schedule"];
const PLUGS = ["light.plug_3", "switch.plug_1"];

test("turning off a whole area puts nothing away and pauses nothing", async ({ home }) => {
  const states = (entityIds) => Promise.all(entityIds.map((each) => home.stateOf(each)));
  const say = async (text) => {
    const { response } = await home.ask("POST", "/api/conversation/process", { text, language: "en" });
    expect(response.response_type, response.speech?.plain?.speech).toBe("action_done");
  };
  const turnOn = async () => {
    await home.act("light.turn_on", TREE);
    await home.act("switch.turn_on", FAN);
    await expect.poll(() => states(PLUGS)).toEqual(["on", "on"]);
  };
  const allHelpersOn = async () => expect(await states(HELPERS)).toEqual(HELPERS.map(() => "on"));

  await installRolePlug(home);
  const { area_id: room } = await home.send({ type: "config/area_registry/create", name: "Playroom" });
  await addSwitch(home, { ...EVERYDAY, name: "Tree", show_as: "light", plugs: ["light.plug_3"], area: room, schedule_switch: true });
  await addSwitch(home, { ...EVERYDAY, name: "Fan", plugs: ["switch.plug_1"], area: room, schedule_switch: true });
  await expect.poll(() => stateOnceThere(home, FAN)).toBe("off");

  for (const action of ["homeassistant/turn_off", "homeassistant/toggle"]) {
    await test.step(`${action} for the area`, async () => {
      await turnOn();
      await home.ask("POST", `/api/services/${action}`, { area_id: room });
      await expect.poll(() => states(PLUGS)).toEqual(["off", "off"]);
      await allHelpersOn();
    });
  }

  await test.step("by voice", async () => {
    await turnOn();
    await say("turn off the lights in the playroom");
    await expect.poll(() => states(PLUGS)).toEqual(["off", "on"]);
    await say("turn off the fan");
    await expect.poll(() => states(PLUGS)).toEqual(["off", "off"]);
    await allHelpersOn();
  });
});
