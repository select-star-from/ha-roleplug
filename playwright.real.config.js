// RolePlug in a real Home Assistant (tests/real/). Separate from the page's tests, so it can be left out.
import { defineConfig } from "@playwright/test";

const LONGEST_WAIT = 15_000; // for one step
const LONGEST_TEST = 300_000; // with starting Home Assistant twice

export default defineConfig({
  testDir: "tests/real",
  testMatch: "real-tests.js",
  outputDir: "test-results/real",
  timeout: LONGEST_TEST,
  forbidOnly: Boolean(process.env.CI),
  reporter: "list",
  expect: { timeout: LONGEST_WAIT },
  use: { browserName: "chromium", actionTimeout: LONGEST_WAIT, screenshot: "only-on-failure", viewport: { width: 1280, height: 900 } },
});
