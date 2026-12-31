/*
 * The Energy dashboard counts Tree twice, on its own and as part of Christmas: RolePlug says so, leads to
 * the right settings, and stops saying it once that's fixed there.
 */
import { expect } from "@playwright/test";
import { EVERYDAY, addSwitch, installRolePlug, press, stateOnceThere, test } from "./pretend-home.js";

const TREE = "sensor.tree_energy";
const CHRISTMAS = "sensor.christmas_energy";
const COUNTS = { ...EVERYDAY, track_energy: true };

test("energy counted twice is said, and fixed in the Energy settings", async ({ page, home }) => {
  await installRolePlug(home);
  const tree = await addSwitch(home, { ...COUNTS, name: "Tree", plugs: ["switch.plug_1"], power_sensors: ["sensor.plug_1_power"] });
  await addSwitch(home, { ...COUNTS, name: "Christmas", virtual_switches: [tree] });
  await expect.poll(() => stateOnceThere(home, CHRISTMAS)).toBe("0.0");
  // The old name for the electrical devices. Home Assistant 2027.1 calls them "devices", and takes this one until 2028.1.
  const inDashboard = (...devices) => home.send({ type: "energy/save_prefs", device_consumption: devices });
  const openTree = async () => {
    await page.goto(`${home.address}/roleplug/switch/${tree}`);
    await expect(page.getByRole("button", { name: "Change Name" })).toBeVisible();
  };
  const note = page.getByText(/^The Energy dashboard counts Tree twice/);

  await test.step("only Tree is in the dashboard: nothing to say", async () => {
    await inDashboard({ stat_consumption: TREE });
    await openTree();
    await expect(note).toHaveCount(0);
  });

  await test.step("Christmas too: the list and Tree's page say so", async () => {
    await inDashboard({ stat_consumption: TREE }, { stat_consumption: CHRISTMAS });
    await page.goto(`${home.address}/roleplug`);
    await expect(page.getByText(/energy counted twice/)).toHaveCount(2);
    await openTree();
    await expect(note).toBeVisible();
    await expect(note).toContainText("set Tree's Upstream device to Christmas");
  });

  await test.step("the button leads to the Energy settings, and Tree has an Upstream device there", async () => {
    await press(page, "Open Energy settings");
    await expect(page.getByText("Individual electrical devices")).toBeVisible();
    await expect(page.getByRole("link", { name: "Christmas", exact: true })).toBeVisible();
    await page.getByRole("link", { name: "Tree", exact: true }).click();
    await expect(page.getByText("Upstream device", { exact: true }).first()).toBeVisible(); // what the note calls it
  });

  await test.step("fixed as it said: nothing to say any more", async () => {
    await inDashboard({ stat_consumption: TREE, included_in_stat: CHRISTMAS }, { stat_consumption: CHRISTMAS });
    await openTree();
    await expect(note).toHaveCount(0);
  });
});
