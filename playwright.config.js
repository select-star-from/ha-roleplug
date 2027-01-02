// The page's tests (tests/page/), in Chromium, the browser most people use.
import { defineConfig } from "@playwright/test";

const LONGEST_WAIT = 5000; // for one step; nothing here waits on a network

export default defineConfig({
  testDir: "tests/page",
  testMatch: ["page-tests.js", "fields-tests.js"],
  fullyParallel: true,
  forbidOnly: Boolean(process.env.CI),
  reporter: "list",
  use: { browserName: "chromium", actionTimeout: LONGEST_WAIT },
});
