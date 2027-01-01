import { expect, test } from "./fixtures.js";

test("totals, records and streaks", async ({ page, api }) => {
  await page.goto("/stats");
  await expect(page.getByText(/once you add an activity/)).toBeVisible();

  await api.add({ name: "Long one", local_start: "2024-05-05T10:00:00", distance: 80000, moving_time: 14400 });
  await api.add({ name: "Quick one", local_start: "2023-03-05T10:00:00", distance: 30000 });
  await page.reload();
  // Starts with this year, although there is nothing in it yet.
  const year = page.getByLabel("Year");
  await expect(year).toHaveValue(String(new Date().getFullYear()));
  await expect(page.getByRole("listitem", { name: "May: 0.0 km" })).toBeVisible();
  await year.selectOption("2024");
  await expect(page.getByRole("listitem", { name: "May: 80.0 km" })).toBeVisible();
  await year.selectOption("2023");
  const march = page.getByRole("listitem", { name: "March: 30.0 km" });
  await march.hover();
  await expect(march.getByText("30.0 km")).toBeVisible();
  await expect(page.getByRole("row", { name: /^All 2 110 km/ })).toBeVisible();

  const records = page.getByRole("listitem");
  await expect(records.filter({ hasText: "Fastest average" })).toContainText("30.0 km/h");
  await records.filter({ hasText: "Longest distance" }).getByRole("link").click();
  await expect(page.getByRole("heading", { name: "Long one" })).toBeVisible();
});
