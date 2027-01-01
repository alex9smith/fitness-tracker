import { expect, test } from "./fixtures.js";

test("bikes and their parts", async ({ page, api }) => {
  await api.add({ name: "Old ride", local_start: "2026-01-05T10:00:00", distance: 50000 });
  await page.goto("/");
  await page.getByRole("link", { name: "Equipment" }).click();
  await page.getByRole("button", { name: "Add a bike" }).click();
  await page.getByLabel("Name").fill("Road bike");
  await page.getByLabel(/Distance before/).fill("1000");
  await page.getByRole("button", { name: "Save" }).click();
  const bike = page.getByRole("region", { name: "Road bike", exact: true });
  await expect(bike).toContainText("1,000 km");
  await bike.getByRole("button", { name: "Add rides without a bike" }).click();
  await page.getByRole("button", { name: "Save" }).click();
  await expect(bike).toContainText("1,050 km");

  await bike.getByRole("button", { name: "Add a part" }).click();
  await page.getByLabel("Name").fill("Chain");
  await page.getByLabel(/last done/).fill("2026-01-01");
  await page.getByLabel(/Needs doing/).fill("40");
  await page.getByRole("button", { name: "Save" }).click();
  await expect(bike.getByText("Due now")).toBeVisible();
  await page.getByRole("link", { name: "Home" }).first().click();
  await expect(page.getByText("Due for maintenance: Chain on Road bike.")).toBeVisible();
  await page.getByRole("link", { name: "See your equipment" }).click();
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

  await page.goto("/equipment");
  await bike.getByRole("button", { name: "Edit bike" }).click();
  await page.getByRole("button", { name: "Delete" }).click();
  await page.getByRole("button", { name: "Delete bike" }).click();
  await expect(bike).toHaveCount(0);
});

test("running shoes", async ({ page, api }) => {
  for (const [day, distance] of [["01", 400000], ["20", 10000]]) {
    await api.add({ sport: "running", name: `Run ${day}`, local_start: `2026-01-${day}T10:00:00`, distance });
  }
  await page.goto("/equipment");
  await page.getByRole("button", { name: "Add shoes" }).click();
  await page.getByLabel("Name").fill("Old pair");
  await page.getByLabel(/Distance before/).fill("495");
  await page.getByLabel(/Replace after/).fill("500");
  await page.getByRole("button", { name: "Save" }).click();
  const old = page.getByRole("region", { name: "Old pair" });
  await expect(old).toContainText("0 runs · Replace after 500 km · Used for new runs");
  await expect(old.getByRole("button", { name: "Add a part" })).toHaveCount(0);

  // Only the runs from that day on.
  await old.getByRole("button", { name: "Add runs without shoes" }).click();
  await page.getByLabel("From").fill("2026-01-10");
  await page.getByRole("button", { name: "Save" }).click();
  await expect(old).toContainText("1 run ·");
  await expect(old.getByText("505 km")).toBeVisible();
  await expect(old.getByText("Time to replace")).toBeVisible();
  await page.getByRole("link", { name: "Home" }).first().click();
  await expect(page.getByText("Time to replace: Old pair.")).toBeVisible();
  await page.getByRole("link", { name: "See your equipment" }).click();

  await old.getByRole("button", { name: "Retire" }).click();
  await expect(old).toContainText("Retired");
  await expect(old.getByText("Time to replace")).toHaveCount(0);
  await page.getByRole("button", { name: "Add shoes" }).click();
  await page.getByLabel("Name").fill("New pair");
  await page.getByRole("button", { name: "Save" }).click();
  await expect(page.getByRole("region", { name: "New pair" })).toContainText("Used for new runs");

  // Retired shoes aren't offered, except where they were used.
  const activities = await api.activities();
  const open = async (name) => {
    await page.goto(`/activities/${activities.find((item) => item.name === name).id}`);
    await page.getByRole("button", { name: "Edit" }).click();
  };
  await open("Run 20");
  await expect(page.getByLabel(/^Shoes/).locator("option")).toHaveText(["None", "New pair", "Old pair"]);
  await open("Run 01");
  await expect(page.getByLabel(/^Shoes/).locator("option")).toHaveText(["None", "New pair"]);
  await page.getByLabel(/^Shoes/).selectOption("New pair");
  await page.getByRole("button", { name: "Save" }).click();
  await expect(page.getByText(/· New pair/)).toBeVisible();
});
