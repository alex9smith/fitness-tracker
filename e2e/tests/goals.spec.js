import { expect, test } from "./fixtures.js";

// Today and a year ago, as the clock shows in London.
function londonTime(yearsAgo = 0) {
  const now = new Date().toLocaleString("sv", { timeZone: "Europe/London" });
  const year = Number(now.slice(0, 4)) - yearsAgo;
  return `${year}${yearsAgo ? "-06-15" : now.slice(4, 10)}T00:00:00`;
}

test("an activity counts towards its goals", async ({ page, api }) => {
  await page.goto("/");
  await page.getByRole("link", { name: "Set a goal" }).click();
  const week = page.getByRole("group", { name: "Each week" });
  await week.getByLabel("Rides").fill("2");
  await week.getByLabel("Distance").fill("30");
  await page.getByRole("button", { name: "Save goals" }).click();
  await expect(page.getByRole("status").getByText("Saved", { exact: true })).toBeVisible();

  await api.add({ local_start: londonTime(), distance: 20000 });
  await page.goto("/");
  await expect(page.getByText("1 ride to go")).toBeVisible();
  await expect(page.getByText("10.0 km to go")).toBeVisible();
  const bar = page.getByRole("progressbar", { name: "This week, distance of rides" });
  await expect(bar).toHaveJSProperty("position", 20 / 30);

  await api.add({ local_start: londonTime(), distance: 20000 });
  await page.reload();
  await expect(page.getByText("✓ Goal met")).toHaveCount(2);
  await expect(page.locator(".activity-item")).toHaveCount(2);

  await page.goto("/goals");
  await week.getByLabel("Rides").fill("");
  await page.getByRole("button", { name: "Save goals" }).click();
  await expect(page.getByRole("status").getByText("Saved", { exact: true })).toBeVisible();
  await page.goto("/");
  await expect(page.getByText("✓ Goal met")).toHaveCount(1);
});

test("goals in miles can be met exactly", async ({ page, api }) => {
  await page.goto("/settings");
  await page.getByLabel("Distances").selectOption("mi");
  await page.getByRole("button", { name: "Save preferences" }).click();
  await expect(page.getByRole("status").getByText("Saved", { exact: true })).toBeVisible();

  await page.goto("/goals");
  const year = page.getByRole("group", { name: "Each year" });
  await year.getByLabel("Distance").fill("1234.5");
  await page.getByRole("button", { name: "Save goals" }).click();
  await expect(page.getByRole("status").getByText("Saved", { exact: true })).toBeVisible();
  await page.reload();
  await expect(year.getByLabel("Distance")).toHaveValue("1234.5");

  await api.add({ local_start: londonTime(), distance: 1234.5 * 1609.344 });
  await page.goto("/");
  await expect(page.getByText("✓ Goal met")).toBeVisible();

  // Editing something else doesn't round the distance.
  const before = (await api.add({ local_start: londonTime(1), distance: 20000 })).id;
  await page.goto(`/activities/${before}`);
  await page.getByRole("button", { name: "Edit" }).click();
  await page.getByLabel("Name").fill("Renamed");
  await page.getByRole("button", { name: "Save" }).click();
  await expect(page.getByRole("heading", { name: "Renamed" })).toBeVisible();
  const activity = (await api.activities()).find(({ id }) => id === before);
  expect([activity.name, activity.distance, activity.moving_time]).toEqual(["Renamed", 20000, 3600]);
});

test("past periods are listed", async ({ page, api }) => {
  await api.add({ local_start: londonTime(1), distance: 42000 });
  await page.goto("/goals");
  const lastYear = londonTime(1).slice(0, 4);
  const row = page.getByRole("row", { name: new RegExp(`^${lastYear}`) });
  await expect(row).toContainText("42.0 km");
});

test("each sport has its own goals", async ({ page, api }) => {
  await api.add({ sport: "running", local_start: londonTime(), distance: 5000 });
  await page.goto("/goals");
  await expect(page.getByRole("link", { name: "Running" })).toHaveAttribute("aria-current", "page");
  const week = page.getByRole("group", { name: "Each week" });
  await week.getByLabel("Runs").fill("2");
  await page.getByRole("button", { name: "Save goals" }).click();
  await expect(page.getByRole("status").getByText("Saved", { exact: true })).toBeVisible();
  await page.getByRole("link", { name: "Cycling" }).click();
  await expect(week.getByLabel("Rides")).toHaveValue("");

  await page.goto("/");
  await expect(page.getByText("1 run to go")).toBeVisible();
  await expect(page.getByRole("region", { name: "Cycling" })).toHaveCount(0);
  await api.add({ local_start: londonTime(), distance: 20000 });
  await page.reload();
  await expect(page.getByRole("region", { name: "Cycling" })).toContainText("20.0 km");
});
