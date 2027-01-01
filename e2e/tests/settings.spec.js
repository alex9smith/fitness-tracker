import { expect, test } from "./fixtures.js";

test("settings are saved", async ({ page }) => {
  await page.goto("/settings");
  for (const [units, day] of [
    ["mi", "6"],
    ["km", "0"],
  ]) {
    await page.getByLabel("Distances").selectOption(units);
    await page.getByLabel("Weeks start on").selectOption(day);
    await page.getByRole("button", { name: "Save preferences" }).click();
    await expect(page.getByRole("status").getByText("Saved", { exact: true })).toBeVisible();
    await page.reload();
    await expect(page.getByLabel("Distances")).toHaveValue(units);
    await expect(page.getByLabel("Weeks start on")).toHaveValue(day);
  }
});

test("home address", async ({ page }) => {
  await page.goto("/settings");
  const home = page.getByRole("region", { name: "Home address" });
  const search = home.getByLabel("Find your address");
  await search.fill("nowhere");
  await home.getByRole("button", { name: "Search" }).click();
  await expect(home.getByText(/Nothing found/)).toBeVisible();
  await search.fill("1 sea view");
  await search.press("Enter");
  await home.getByRole("button", { name: "1 Sea View, Atlantis" }).click();
  await expect(home.getByText("Home saved")).toBeVisible();
  await page.reload();
  await expect(home.getByText("1 Sea View, Atlantis")).toBeVisible();
  await expect(home.locator(".maplibregl-marker")).toBeVisible();

  await home.locator(".home-map").click({ position: { x: 100, y: 100 } });
  await expect(home.getByText("Chosen on the map")).toBeVisible();
  await home.getByRole("button", { name: "Remove home" }).click();
  await expect(home.getByText("Home removed")).toBeVisible();
  await expect(home.locator(".maplibregl-marker")).toHaveCount(0);
});

test("download everything", async ({ page, api }) => {
  await api.add({ local_start: "2026-06-10T10:00:00" });
  await page.goto("/settings");
  const download = page.waitForEvent("download");
  await page.getByRole("link", { name: "Download everything" }).click();
  expect((await download).suggestedFilename()).toMatch(/^fitness-.*\.zip$/);
  expect(await (await download).failure()).toBeNull();
});

test("the timezone comes from the browser on the first visit", async ({ page }) => {
  let saved;
  await page.route("**/api/v1/me", async (route) => {
    const user = { email: "a@example.com", units: "km", week_start: 0, timezone: null };
    if (route.request().method() === "PATCH") {
      saved = route.request().postDataJSON();
      user.timezone = saved.timezone;
    }
    await route.fulfill({ json: user });
  });
  await page.goto("/settings");
  await expect(page.getByLabel("Timezone")).toBeVisible();
  await expect(page.getByLabel("Timezone")).not.toHaveValue("UTC");
  expect(saved.timezone).toBe(await page.getByLabel("Timezone").inputValue());
});

test.use({ timezoneId: "America/New_York" });
