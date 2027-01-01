import { defineConfig } from "@playwright/test";

// To go faster, run more copies of the app, each with its own DEV_USER_EMAIL, and list them all with commas between.
// Two tests can't use the same copy at once, because each test deletes what the user has.
export const urls = (process.env.APP_URLS ?? "http://127.0.0.1:8080").split(",");

export default defineConfig({
  testDir: "tests",
  workers: urls.length,
  fullyParallel: true,
  timeout: 30_000,
  expect: { timeout: 10_000 },
  forbidOnly: Boolean(process.env.CI),
  reporter: "list",
  webServer: {
    command: "node fake-services.js",
    url: "http://127.0.0.1:8099",
    reuseExistingServer: true,
  },
  use: {
    channel: "chrome",
    viewport: { width: 1400, height: 1000 },
    actionTimeout: 10_000,
  },
});
