/*
 * The page, clicked through in a real browser the way a person would.
 *
 * Home Assistant is a stand-in (stand-in.js) that answers with what RolePlug really says. The house:
 * Pump is on plug A, Pond on plug B, and plug C is free. When a bug turns up in the page, add a test
 * here that shows it, then fix it.
 */
import { expect, test } from "@playwright/test";
import { contrastOf, failNext, MESSAGES, messagesSent, openPage } from "./stand-in.js";

const PHONE = { width: 375, height: 740 };
const PUMP_PAGE = "/switch/id_of_Pump";
const LOOKUP = "roleplug/plug_power_sensors";
const THEMES = ["light", "dark"];
const READABLE = 4.5; // DESIGN.md
const EVERY_VIEW = {
  "the list": (page) => openPage(page, ""),
  "the Plugs tab": (page) => openPage(page, "/plugs"),
  "a switch's page": (page) => openPage(page, PUMP_PAGE),
  "adding a switch": (page) => openPage(page, "/add"),
  "choosing its plugs": (page) => answerUpToThePlugs(page, "Fountain"),
};

const press = (page, name) => page.getByRole("button", { name, exact: true }).click();
const question = (page) => page.getByRole("heading", { level: 2 });

async function answerUpToThePlugs(page, name, options) {
  await openPage(page, "/add", options);
  await page.getByRole("radio", { name: /^An appliance/ }).click();
  await press(page, "Next");
  await page.getByRole("textbox", { name: "Name" }).fill(name);
  await press(page, "Next");
  await page.getByRole("checkbox", { name: /^Plug C/ }).check();
}

test.afterEach(({ page }) => {
  expect(page.wentWrong, "errors in the page").toEqual([]);
});

test("adding a switch asks every question and saves the answers", async ({ page }) => {
  await answerUpToThePlugs(page, "Fountain");
  await press(page, "Next");
  await expect(question(page)).toHaveText("Should Fountain control other virtual switches too?");
  await press(page, "Skip");
  await expect(question(page)).toHaveText("Do you want to know when Fountain is actually working?");
  await page.getByRole("radio", { name: /^Yes/ }).click();
  await press(page, "Next");
  await expect(question(page)).toHaveText("Keep a running total of the energy Fountain uses?");
  await page.getByRole("radio", { name: /^Yes/ }).click();
  await press(page, "Next");
  await expect(question(page)).toHaveText("Will automations turn Fountain on and off on a schedule?");
  await page.getByRole("radio", { name: /^No/ }).click();
  await press(page, "Next");
  await press(page, "Create Fountain");
  await expect(question(page)).toContainText("Fountain");
  expect((await messagesSent(page)).at(-1)).toEqual(MESSAGES["saved: Fountain added"]);
});

test("a failed power sensor lookup is said, and Next tries again", async ({ page }) => {
  await answerUpToThePlugs(page, "Fountain");
  await failNext(page, LOOKUP, "Connection lost");
  await press(page, "Next");
  await expect(page.getByRole("alert")).toContainText("Couldn't look up the plugs' power sensors: Connection lost.");
  await expect(question(page)).toHaveText("Which plugs power Fountain?");
  await expect(page.getByRole("checkbox", { name: /^Plug C/ })).toBeChecked();

  await press(page, "Next");
  await expect(page.getByRole("alert")).toHaveCount(0);
  await press(page, "Skip");
  await expect(question(page)).toHaveText("Do you want to know when Fountain is actually working?");
});

test("changing the name keeps every other setting", async ({ page }) => {
  await openPage(page, PUMP_PAGE);
  await press(page, "Change Name");
  await page.getByRole("textbox", { name: "Name" }).fill("Garden Pump");
  await press(page, "Save");
  await expect(page.getByRole("heading", { name: "Setup" })).toBeVisible();
  expect(await messagesSent(page)).toContainEqual(MESSAGES["saved: Pump renamed"]);
});

test("a refused save goes back to the question it's about, and says why", async ({ page }) => {
  await openPage(page, PUMP_PAGE);
  await press(page, "Add plug");
  await page.getByRole("checkbox", { name: /^Plug B/ }).check();
  await press(page, "Next");
  await expect(question(page)).toHaveText("When should Pump count as on?"); // new, now that there are two plugs
  await page.getByRole("radio", { name: /^Only when every plug is on/ }).click();
  await press(page, "Save");

  await expect(question(page)).toHaveText("Which plugs power Pump?");
  await expect(page.getByRole("alert")).toContainText("Pond is in service on one of these plugs");
  await expect(page.getByRole("button", { name: "Take Pond out of service and save" })).toBeVisible();
  expect(await messagesSent(page)).toContainEqual(MESSAGES["refused: Pump with plug B, where Pond is in service"]);
});

for (const [view, open] of Object.entries(EVERY_VIEW)) {
  test(`nothing is cut off or scrolls sideways on a phone: ${view}`, async ({ page }) => {
    await page.setViewportSize(PHONE);
    await open(page);
    await expect(page.locator("main")).not.toContainText("Loading");
    const tooWide = await page.locator("html, main, .card").evaluateAll((boxes) =>
      boxes.filter((box) => box.scrollWidth > box.clientWidth).map((box) => `${box.localName}.${box.className}`));
    expect(tooWide).toEqual([]);
  });
}

for (const theme of THEMES) {
  test(`whatever is red can be read: ${theme}`, async ({ page }) => {
    await answerUpToThePlugs(page, "Fountain", { theme });
    await failNext(page, LOOKUP, "Connection lost");
    await press(page, "Next");
    expect.soft(await contrastOf(page.getByText(/^Couldn't look up/)), "error message").toBeGreaterThanOrEqual(READABLE);

    await openPage(page, PUMP_PAGE, { theme });
    await press(page, "Delete Pump");
    const reallyDelete = page.getByRole("button", { name: "Delete Pump" });
    expect.soft(await contrastOf(reallyDelete), "Delete, when asked to confirm").toBeGreaterThanOrEqual(READABLE);
    await press(page, "Cancel");
    expect.soft(await contrastOf(page.getByRole("button", { name: "Delete Pump" })), "Delete").toBeGreaterThanOrEqual(READABLE);

    await openPage(page, "/plugs", { theme, changed: { "switch.plug_a": "unavailable" } });
    expect.soft(await contrastOf(page.getByText("· Unavailable")), "Unavailable").toBeGreaterThanOrEqual(READABLE);
  });
}
