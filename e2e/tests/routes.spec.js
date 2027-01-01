import { readFile } from "node:fs/promises";
import { expect, test } from "./fixtures.js";

const home = { name: "1 Sea View, Atlantis", latitude: 50, longitude: -20 };
const near = { latitude: 50.01, longitude: -20 };

test("plan a route, save it, change it and download it", async ({ page, api }) => {
  await api.setHome(home);
  await page.goto("/routes");
  await page.getByRole("link", { name: "Plan a route" }).click();
  const map = page.locator(".planner-map");
  const markers = map.locator(".waypoint-marker");
  const points = page.getByRole("region", { name: "Points" });
  const route = page.getByRole("region", { name: "Route" });
  const numbers = page.locator(".planner-numbers dd");
  const save = page.getByRole("button", { name: "Save route" });
  await expect(map).toHaveAttribute("data-loaded", "true");
  await points.getByRole("button", { name: "Add home" }).click();
  await expect(points.getByRole("listitem")).toHaveText([/Home/]);
  await expect(save).toBeDisabled();

  const box = await map.boundingBox();
  const at = (x, y) => ({ position: { x: box.width * x, y: box.height * y } });
  await map.click(at(0.8, 0.2));
  await expect(markers).toHaveCount(2);
  await expect(numbers.first()).toHaveText(/^\d+\.\d km$/);
  await expect(page.locator(".u-over")).toBeVisible();
  const distance = async () => parseFloat(await numbers.first().textContent());
  const oneWay = await distance();

  // On the line, which puts it in between.
  await map.click(at(0.65, 0.35));
  await expect(points.getByRole("listitem")).toHaveText([/Home/, /Point 2/, /Point 3/]);
  await points.getByRole("button", { name: "Back to start" }).click();
  await expect.poll(distance).toBeCloseTo(oneWay * 2, 0);
  await points.getByRole("button", { name: "Undo" }).click();
  await expect.poll(distance).toBeCloseTo(oneWay, 0);
  await points.getByRole("button", { name: "Remove point 2" }).click();
  await expect(markers).toHaveCount(2);

  const marker = await markers.nth(1).boundingBox();
  await page.mouse.move(marker.x + 13, marker.y + 13);
  await page.mouse.down();
  await page.mouse.move(marker.x - 100, marker.y + 60, { steps: 5 });
  await page.mouse.up();
  await expect.poll(distance).toBeLessThan(oneWay);
  await expect(markers).toHaveCount(2);

  await page.locator(".u-over").hover();
  await expect(map.locator(".map-point")).toBeVisible();

  await page.getByLabel("Name").fill("Sea loop");
  await save.click();
  await expect(page.getByRole("heading", { name: "Sea loop" })).toBeVisible();
  await expect(page).toHaveURL(/\/routes\/[0-9a-f-]{36}$/);
  const download = page.waitForEvent("download");
  await page.getByRole("link", { name: "Download as GPX" }).click();
  const file = await download;
  expect(file.suggestedFilename()).toBe("Sea loop.gpx");
  expect(await readFile(await file.path(), "utf8")).toContain("<ele>");

  // Leaving with a change asks first.
  await page.getByLabel("Name").fill("Sea loop 2");
  await page.getByRole("link", { name: "All routes" }).click();
  await page.getByRole("button", { name: "Stay here" }).click();
  await save.click();
  await expect(route.getByText("Saved")).toBeVisible();
  await page.getByRole("link", { name: "All routes" }).click();
  await page.getByRole("link", { name: "Sea loop 2", exact: true }).click();
  await expect(markers).toHaveCount(2);
  await page.getByRole("button", { name: "Delete" }).click();
  await page.getByRole("button", { name: "Delete route" }).click();
  await expect(page.getByText(/Plan a route on the map/)).toBeVisible();
});

test("a place that can't be reached", async ({ page, api }) => {
  await api.setHome({ ...home, latitude: 48.5 });
  await page.goto("/routes/new");
  await page.getByRole("button", { name: "Add home" }).click();
  await page.getByLabel("Add an address or place").fill("sea view");
  await page.getByRole("button", { name: "Search", exact: true }).click();
  await page.getByRole("button", { name: "1 Sea View, Atlantis" }).click();
  await expect(page.getByRole("alert")).toContainText("There's no way to get there");
  await page.getByLabel("Name").fill("Nowhere");
  await expect(page.getByRole("button", { name: "Save route" })).toBeDisabled();
  await page.getByRole("button", { name: "Undo" }).click();
  await expect(page.getByRole("alert")).toHaveCount(0);
});

test("the planner fits on a phone", async ({ page, api }) => {
  const { id } = await api.addRoute({ name: "There", waypoints: [near, { latitude: 50, longitude: -20 }] });
  await page.setViewportSize({ width: 375, height: 700 });
  await page.goto(`/routes/${id}`);
  await expect(page.locator(".waypoint-marker")).toHaveCount(2);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(375);
  await page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: "Home" }).click();
  await page.getByRole("link", { name: "Set a goal" }).click();
  await expect(page.getByRole("heading", { name: "Goals" })).toBeVisible();
});

test("adding an activity by hand on a saved route", async ({ page, api }) => {
  const far = { latitude: 50.1, longitude: -20 };
  const short = await api.addRoute({ name: "Short", sport: "running", waypoints: [home, near].map(({ latitude, longitude }) => ({ latitude, longitude })) });
  await api.addRoute({ name: "Long", waypoints: [far, near] });
  await page.goto(`/routes/${short.id}`);
  await page.getByRole("link", { name: "Add an activity on this route" }).click();
  const form = page.locator("form");
  await expect(form.getByLabel("Distance")).toHaveValue("1.11");
  await expect(form.getByLabel("Sport")).toHaveValue("running");
  await form.getByLabel("Planned route").selectOption("Long (10.0 km)");
  await expect(form.getByLabel("Sport")).toHaveValue("cycling");
  await expect(form.getByLabel("Name")).toHaveValue("Long");
  await expect(form.getByLabel("Climbing")).not.toHaveValue("");
  await form.getByLabel("Hours").fill("0");
  await form.getByLabel("Minutes").fill("30");
  await form.getByRole("button", { name: "Add activity" }).click();

  await expect(page.getByRole("heading", { name: "Long" })).toBeVisible();
  await expect(page.getByText("20.0 km/h")).toBeVisible();
  await expect(page.locator(".activity-map")).toHaveAttribute("data-drawn", "true");
  await expect(page.getByLabel("Colour by")).toHaveCount(0);
  await page.getByRole("button", { name: "Edit" }).click();
  await page.getByRole("dialog").getByLabel("Planned route").selectOption("None");
  await page.getByRole("button", { name: "Save" }).click();
  await expect(page.locator(".activity-map")).toHaveCount(0);
  await expect(page.getByText("20.0 km/h")).toBeVisible();
});
