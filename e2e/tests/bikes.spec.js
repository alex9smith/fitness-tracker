import { expect, test } from "./fixtures.js";

test("bikes and their parts", async ({ page, api }) => {
  await api.add({ name: "Old ride", local_start: "2026-01-05T10:00:00", distance: 50000 });
  await page.goto("/activities");
  await page.getByRole("link", { name: "Bikes" }).click();
  await page.getByRole("button", { name: "Add a bike" }).click();
  await page.getByLabel("Name").fill("Road bike");
  await page.getByLabel(/Distance before/).fill("1000");
  await page.getByRole("button", { name: "Save" }).click();
  const bike = page.getByRole("region", { name: "Road bike" });
  await expect(bike).toContainText("1,000 km");
  await bike.getByRole("button", { name: "Add 1 ride without a bike" }).click();
  await expect(bike).toContainText("1,050 km");

  await bike.getByRole("button", { name: "Add a part" }).click();
  await page.getByLabel("Name").fill("Chain");
  await page.getByLabel(/last done/).fill("2026-01-01");
  await page.getByLabel(/Needs doing/).fill("40");
  await page.getByRole("button", { name: "Save" }).click();
  await expect(bike.getByText("Due now")).toBeVisible();
  await page.getByRole("link", { name: "Home" }).first().click();
  await expect(page.getByText("Due for maintenance: Chain on Road bike.")).toBeVisible();
  await page.getByRole("link", { name: "See your bikes" }).click();
  await bike.getByRole("button", { name: "Chain is done" }).click();
  await page.getByRole("button", { name: "Save" }).click();
  await expect(bike).toContainText("0.0 km of 40.0 km");
  await expect(bike.getByText("Due now")).toHaveCount(0);

  const [{ id }] = await api.activities();
  await page.goto(`/activities/${id}`);
  await expect(page.getByText(/· Road bike/)).toBeVisible();
  await page.getByRole("button", { name: "Edit" }).click();
  await page.getByLabel(/^Bike/).selectOption("None");
  await page.getByRole("button", { name: "Save" }).click();
  await expect(page.getByText(/· Road bike/)).toHaveCount(0);

  await page.goto("/bikes");
  await bike.getByRole("button", { name: "Edit bike" }).click();
  await page.getByRole("button", { name: "Delete" }).click();
  await page.getByRole("button", { name: "Delete bike" }).click();
  await expect(bike).toHaveCount(0);
});
