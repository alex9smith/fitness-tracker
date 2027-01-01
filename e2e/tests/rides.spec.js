import { expect, makeFit, test } from "./fixtures.js";

// Stands in for the real map, so that the tests don't depend on another website.
const style = {
  version: 8,
  sources: {},
  layers: [
    { id: "sea", type: "background", paint: { "background-color": "#cfe3ee" } },
  ],
};

test.beforeEach(async ({ page }) => {
  await page.route("https://tiles.openfreemap.org/**", (route) =>
    route.fulfill({ json: style })
  );
});

test("upload a ride and see its map and charts", async ({ page }) => {
  await page.goto("/add");
  const files = page.getByLabel(/FIT, GPX or TCX files/);
  await files.setInputFiles([
    makeFit(),
    { name: "bad.fit", mimeType: "application/octet-stream", buffer: Buffer.from("x") },
  ]);
  await expect(page.getByText(/bad.fit: That file couldn't be read/)).toBeVisible();
  await files.setInputFiles(makeFit());
  await expect(page.getByText(/You already have that ride|added/)).toBeVisible();

  await page.goto("/rides");
  await page.getByRole("link", { name: /ride.*4.8 km/ }).first().click();
  await expect(page.getByText("28.8 km/h")).toBeVisible();
  await expect(page.locator(".ride-map")).toHaveAttribute("data-drawn", "true");
  const charts = page.getByRole("region", { name: "Charts" });
  await expect(charts.locator("canvas")).toHaveCount(3);

  await expect(page.locator(".ride-map-marker")).toHaveCount(0);
  await charts.locator(".u-over").first().hover();
  await expect(page.locator(".ride-map-marker")).toBeVisible();
  await expect(charts.getByText(/\d+ bpm/)).toBeVisible();
  await expect(charts.getByText(/2\.\d km · 0:0\d:\d\d/)).toBeVisible();

  for (const [name, unit] of [
    ["Elevation", /\d+ m$/],
    ["Heart rate", /\d+ bpm/],
  ]) {
    await page.getByLabel("Colour by").selectOption({ label: name });
    await expect(page.locator(".ride-map-legend")).toHaveText(unit);
  }
  const download = page.waitForEvent("download");
  await page.getByRole("link", { name: "Download the original file" }).click();
  expect((await download).suggestedFilename()).toMatch(/\.fit$/);
});

test("time in heart rate zones", async ({ page, api }) => {
  const { id } = await api.upload(makeFit());
  await page.goto(`/rides/${id}`);
  await page.getByRole("link", { name: "Set your highest heart rate" }).click();
  await page.getByLabel("Your highest heart rate").fill("180");
  await page.getByRole("button", { name: "Save preferences" }).click();
  await expect(page.getByRole("status").getByText("Saved")).toBeVisible();

  await page.goto(`/rides/${id}`);
  const zones = page.getByRole("region", { name: "Heart rate zones" });
  await expect(zones.getByRole("listitem")).toHaveCount(5);
  // The heart rate goes from 110 to 150.
  await expect(zones.getByRole("listitem").nth(1)).toContainText(/Zone 2.*108–125 bpm.*\d:\d\d:\d\d/);
  await expect(zones.getByRole("listitem").nth(4)).toContainText("0%");
});

test("heatmap of every ride", async ({ page, api }) => {
  await page.goto("/heatmap");
  await expect(page.getByText(/no rides with a route/)).toBeVisible();

  await api.upload(makeFit(1, 1));
  await api.upload(makeFit(400, 2));
  await page.goto("/rides");
  await page.getByRole("link", { name: "Heatmap" }).click();
  await expect(page.locator(".heatmap")).toHaveAttribute("data-drawn", "true");
  await expect(page.getByText("2 rides")).toBeVisible();
  await page.getByLabel("Year").selectOption({ index: 1 });
  await expect(page.getByText("1 ride", { exact: true })).toBeVisible();
});

test("add, change and delete a ride by hand", async ({ page }) => {
  await page.goto("/add");
  await page.getByLabel("Started").fill("2026-06-10T18:00");
  await page.getByLabel("Hours").fill("1");
  await page.getByLabel("Minutes").fill("30");
  await page.getByLabel("Distance").fill("30.5");
  await page.getByLabel(/Indoor/).check();
  await page.getByRole("button", { name: "Add ride" }).click();
  await expect(page.getByRole("heading", { name: "Indoor ride" })).toBeVisible();
  await expect(page.getByText("30.5 km")).toBeVisible();
  await expect(page.getByText("1 h 30 min")).toBeVisible();
  await expect(page.locator(".ride-map, .ride-chart")).toHaveCount(0);

  await page.getByRole("button", { name: "Edit" }).click();
  await expect(page.getByLabel("Distance")).toHaveValue("30.5");
  await page.getByLabel("Name").fill("Spin class");
  await page.getByLabel("Distance").fill("");
  await page.getByRole("button", { name: "Save" }).click();
  await expect(page.getByRole("heading", { name: "Spin class" })).toBeVisible();
  await expect(page.getByText("30.5 km")).toHaveCount(0);

  await page.getByRole("button", { name: "Delete" }).click();
  await page.getByRole("button", { name: "Delete ride" }).click();
  await expect(page.getByText("There are no rides here yet.")).toBeVisible();
});

test("adding a ride at the same time asks first", async ({ page, api }) => {
  await api.add({ name: "Commute", local_start: "2026-06-10T18:00:00" });
  await page.goto("/add");
  await page.getByLabel("Started").fill("2026-06-10T18:30");
  await page.getByRole("button", { name: "Add ride" }).click();
  await expect(page.getByRole("alert")).toHaveText(/already have.*Commute/);
  await page.getByRole("button", { name: "Add it anyway" }).click();
  await expect(page.getByRole("heading", { name: "Evening ride" })).toBeVisible();
  expect(await api.rides()).toHaveLength(2);
});

test("the timeline has months, a filter and more pages", async ({ page, api }) => {
  for (let day = 1; day <= 28; day++) {
    const date = String(day).padStart(2, "0");
    await api.add({ local_start: `2026-05-${date}T10:00:00`, distance: 10000 });
    await api.add({ local_start: `2026-04-${date}T10:00:00`, indoor: day === 1 });
  }
  await page.goto("/rides");
  await expect(page.getByText("28 rides · 280 km · 28 h 00 min")).toBeVisible();
  await page.getByRole("button", { name: "Show more rides" }).scrollIntoViewIfNeeded();
  await expect(page.locator(".ride-item")).toHaveCount(56);
  await expect(page.getByRole("button", { name: "Show more rides" })).toHaveCount(0);

  await page.getByRole("link", { name: "Indoor", exact: true }).click();
  await expect(page.locator(".ride-item")).toHaveCount(1);
  await expect(page.getByRole("heading", { name: "April 2026" })).toBeVisible();
});

test("fits on a phone", async ({ page, api }) => {
  await page.setViewportSize({ width: 375, height: 700 });
  const { id } = await api.upload(makeFit());
  for (const path of ["/", "/rides", `/rides/${id}`, "/heatmap", "/bikes", "/goals", "/stats", "/add", "/settings"]) {
    await page.goto(path);
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await page.waitForLoadState("networkidle");
    const width = await page.evaluate(() => document.documentElement.scrollWidth);
    expect(width, path).toBe(375);
  }
});
