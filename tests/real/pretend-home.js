/*
 * Gives each test its own running Home Assistant: `home`, with the browser page signed in to it.
 *
 * WHAT THIS DOES
 *     test: Playwright's test, with `home`. test.use({ startsWith: "v0.3.0" }) installs that release of
 *     RolePlug first, instead of the code in this folder; home.upgradeRolePlug() then swaps it.
 *     Afterwards, any error from RolePlug in Home Assistant's log fails the test.
 *     press, openPlugs: steps that several tests share.
 * WRITES
 *     On a failure, Home Assistant's log to test-results/, beside the screenshot.
 */
import { writeFileSync } from "node:fs";
import { expect, test as plainTest } from "@playwright/test";
import { HomeAssistant } from "./home-assistant.js";

export const test = plainTest.extend({
  startsWith: [null, { option: true }],
  home: async ({ page, startsWith }, use, info) => {
    const home = await HomeAssistant.start(startsWith);
    await home.signIn(page);
    await use(home);
    await page.goto("about:blank"); // or it keeps trying to reconnect
    const log = home.log();
    await home.stop();
    const errors = log.split("\n").filter((line) => / (ERROR|CRITICAL) /.test(line) && line.includes("roleplug"));
    if (info.status !== info.expectedStatus || errors.length) writeFileSync(info.outputPath("home-assistant.log"), log);
    expect(errors, "RolePlug's errors in Home Assistant's log").toEqual([]);
  },
});

export const press = (page, name) => page.getByRole("button", { name, exact: true }).click();

export const openPlugs = async (page, home) => {
  await page.goto(`${home.address}/roleplug/plugs`);
  await expect(page.getByText("switch.plug_1", { exact: true })).toBeVisible();
};
