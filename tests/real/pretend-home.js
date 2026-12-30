/*
 * Gives each test its own running Home Assistant: `home`, with the browser page signed in to it.
 *
 * WHAT THIS DOES
 *     test: Playwright's test, with `home`. test.use({ startsWith: "v0.3.0" }) installs that release of
 *     RolePlug first, instead of the code in this folder; home.upgradeRolePlug() then swaps it.
 *     Afterwards, any error from RolePlug in Home Assistant's log fails the test.
 *     The rest are steps that several tests share.
 * WRITES
 *     On a failure, Home Assistant's log to test-results/, beside the screenshot. The end of it is
 *     printed too, with the entities RolePlug had by then.
 */
import { writeFileSync } from "node:fs";
import { expect, test as plainTest } from "@playwright/test";
import { HomeAssistant } from "./home-assistant.js";

const LAST_OF_LOG = 6000; // characters

export const test = plainTest.extend({
  startsWith: [null, { option: true }],
  home: async ({ page, startsWith }, use, info) => {
    const home = await HomeAssistant.start(startsWith);
    await home.signIn(page);
    await use(home);
    await page.goto("about:blank"); // or it keeps trying to reconnect
    const failed = info.status !== info.expectedStatus;
    const entities = failed && await madeByRolePlug(home).catch((error) => error.message);
    const log = home.log();
    await home.stop();
    const errors = log.split("\n").filter((line) => / (ERROR|CRITICAL) /.test(line) && line.includes("roleplug"));
    if (failed) console.log(info.title, entities, log.slice(-LAST_OF_LOG));
    if (failed || errors.length) writeFileSync(info.outputPath("home-assistant.log"), log);
    expect(errors, "RolePlug's errors in Home Assistant's log").toEqual([]);
  },
});

export const press = (page, name) => page.getByRole("button", { name, exact: true }).click();

export const openPlugs = async (page, home) => {
  await page.goto(`${home.address}/roleplug/plugs`);
  await expect(page.getByRole("switch", { name: "Plug 1 assignable" })).toBeVisible();
};

// The usual answers when adding a virtual switch. Each test adds what matters to it.
export const EVERYDAY = { show_as: "switch", shows_on_when: "any", track_running: false, track_energy: false, schedule_switch: false };

export async function installRolePlug(home) {
  const added = await home.ask("POST", "/api/config/config_entries/flow", { handler: "roleplug" });
  expect(added.type).toBe("create_entry");
}

// Returns its id.
export async function addSwitch(home, settings) {
  const answer = await home.send({ type: "roleplug/add_switch", settings });
  expect(answer).toEqual({ switch_id: expect.any(String) });
  return answer.switch_id;
}

// settings: all of them, as when adding it.
export async function changeSwitch(home, id, settings) {
  const changeable = { ...settings };
  delete changeable.show_as; // fixed once it's made
  const answer = await home.send({ type: "roleplug/update_switch", switch_id: id, settings: changeable });
  expect(answer).not.toHaveProperty("problems");
}

export const stateOnceThere = (home, entityId) => home.stateOf(entityId).catch(() => "not there yet");

export const numberOf = async (home, sensor) => Number(await home.stateOf(sensor));

// {entity id: state} of everything RolePlug made, leaving out the plugs.
export async function madeByRolePlug(home) {
  const entries = await home.send({ type: "config/entity_registry/list" });
  const states = new Map((await home.ask("GET", "/api/states")).map((each) => [each.entity_id, each.state]));
  return Object.fromEntries(entries.filter((each) => each.platform === "roleplug").map((each) => [each.entity_id, states.get(each.entity_id)]));
}
