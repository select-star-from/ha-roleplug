/*
 * RolePlug on a phone in a real Home Assistant, by touch: dimming, scrolling a long list, and getting
 * back to the rest of Home Assistant. It's a browser that behaves like a phone's, not a phone.
 */
import { devices, expect } from "@playwright/test";
import { EVERYDAY, addSwitch, installRolePlug, stateOnceThere, test } from "./pretend-home.js";

const { viewport, userAgent, deviceScaleFactor, isMobile, hasTouch } = devices["Pixel 7"];
const PORCH = "light.porch";
const DIMMER = "light.plug_3";
const STRINGS = 12; // more than a card shows at once
const FULL = 255;
const PERCENT = 100;
const SWIPE_STEPS = 20;
const STEP = 12; // pixels
const FRAME_MS = 16;
const NEARLY = 3; // a finger isn't exact

test.use({ viewport, userAgent, deviceScaleFactor, isMobile, hasTouch });

// Touch by touch: the browser's own "synthesizeScrollGesture" does nothing when it behaves like a phone.
async function swipeUp(page, element) {
  const { x, y, width, height } = await element.boundingBox();
  const browser = await page.context().newCDPSession(page);
  const finger = (type, moved) => browser.send("Input.dispatchTouchEvent", {
    type, touchPoints: type === "touchEnd" ? [] : [{ x: x + width / 2, y: y + height / 2 - moved }],
  });
  await finger("touchStart", 0);
  for (let step = 1; step <= SWIPE_STEPS; step += 1) {
    await finger("touchMove", step * STEP);
    await page.waitForTimeout(FRAME_MS);
  }
  await finger("touchEnd");
}

test("dimming, a long list and the menu work on a phone", async ({ page, home }) => {
  const percentOf = async (light) => {
    const { attributes } = await home.ask("GET", `/api/states/${light}`);
    return Math.round((attributes.brightness ?? 0) / FULL * PERCENT);
  };
  const nothingTooWide = async () => expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(viewport.width);

  await installRolePlug(home);
  const strings = [];
  for (let each = 1; each <= STRINGS; each += 1) {
    const made = await home.send({ type: "input_boolean/create", name: `String ${String(each).padStart(2, "0")}` });
    strings.push(`input_boolean.${made.id}`);
  }
  const porch = await addSwitch(home, { ...EVERYDAY, name: "Porch", show_as: "light", plugs: [DIMMER, ...strings] });
  await expect.poll(() => stateOnceThere(home, PORCH)).toBe("off");
  await page.goto(`${home.address}/roleplug/switch/${porch}`);
  const slider = page.getByRole("slider", { name: "Brightness of Porch" });

  await test.step("a tap on the brightness dims the plug, and turns the others on", async () => {
    await slider.tap(); // in the middle, once the page has stopped moving
    await expect.poll(async () => Math.abs((await percentOf(DIMMER)) - PERCENT / 2)).toBeLessThanOrEqual(NEARLY);
    await expect.poll(() => home.stateOf(strings.at(-1))).toBe("on");
    await expect(slider).toHaveValue(String(await percentOf(DIMMER)));
  });

  await test.step("dimmed on its own, the slider follows", async () => {
    await home.act("light.turn_on", DIMMER, { brightness_pct: 20 });
    await expect(slider).toHaveValue("20");
  });

  await test.step("the long list scrolls with a finger, down to the last plug", async () => {
    const list = page.getByRole("group", { name: "Assigned plugs" });
    const last = list.getByText(`String ${STRINGS}`);
    await list.scrollIntoViewIfNeeded();
    await expect(last).not.toBeInViewport();
    await swipeUp(page, list);
    await expect(last).toBeInViewport();
  });

  await test.step("no page is wider than the phone, and the menu opens", async () => {
    await nothingTooWide();
    for (const path of ["/roleplug", "/roleplug/plugs", "/roleplug/add"]) {
      await page.goto(home.address + path);
      await expect(page.locator("roleplug-panel").getByRole("button").first()).toBeVisible();
      await nothingTooWide();
    }
    await page.locator("ha-menu-button").first().tap();
    await expect(page.getByText("Notifications", { exact: true })).toBeInViewport();
  });
});
