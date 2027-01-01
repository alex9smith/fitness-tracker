import { expect, test } from "./fixtures.js";

const disconnected = { connected: false };
const connected = {
  connected: true,
  syncing: false,
  activities_added: 0,
  importing_history: false,
  needs_new_key: false,
  key_expires_on: "2099-01-01",
  key_days_left: 300,
  last_worked_at: new Date(Date.now() - 12 * 60 * 1000).toISOString(),
  last_error: null,
};

// Stands in for the part of the API that needs a real Garmin key. The API's own tests cover that part.
async function fakeGarmin(page, status) {
  const garmin = { status, sent: [], refuse: null };
  await page.route("**/api/v1/garmin**", async (route) => {
    const request = route.request();
    const call = `${request.method()} ${new URL(request.url()).pathname.replace("/api/v1", "")}`;
    if (call !== "GET /garmin") {
      garmin.sent.push([call, request.postDataJSON()]);
      if (garmin.refuse) {
        return route.fulfill({ status: 409, json: { detail: garmin.refuse } });
      }
      const syncing = call !== "DELETE /garmin";
      garmin.status = syncing ? { ...connected, syncing } : disconnected;
    }
    await route.fulfill({ json: garmin.status });
  });
  return garmin;
}

test("connect, get activities and disconnect", async ({ page, api }) => {
  const garmin = await fakeGarmin(page, disconnected);
  await page.goto("/");
  await page.getByRole("link", { name: "connect to Garmin" }).click();
  await page.getByLabel("Key", { exact: true }).fill("a-key");
  await page.getByLabel("The key lasts for").selectOption("90 days");
  await page.getByRole("button", { name: "Save key" }).click();
  await expect(page.getByRole("button", { name: "Updating…" })).toBeDisabled();
  await expect(page.getByLabel("Key", { exact: true })).toHaveCount(0);
  expect(garmin.sent).toEqual([["PUT /garmin", { key: "a-key", valid_days: 90 }]]);

  // The new activity shows up without opening the page again.
  await page.getByRole("link", { name: "Home" }).first().click();
  await expect(page.locator(".activity-item")).toHaveCount(0);
  await api.add({ local_start: "2026-06-10T10:00:00" });
  garmin.status = { ...connected, activities_added: 1 };
  await expect(page.getByText("1 new activity.")).toBeVisible();
  await expect(page.locator(".activity-item")).toHaveCount(1);

  await page.getByRole("link", { name: "Settings" }).first().click();
  await page.getByRole("button", { name: "Disconnect" }).click();
  await page.getByRole("button", { name: "Disconnect now" }).click();
  await expect(page.getByLabel("Key", { exact: true })).toBeVisible();
});

test("update now", async ({ page }) => {
  const garmin = await fakeGarmin(page, connected);
  await page.goto("/");
  await expect(page.getByText("Garmin checked 12 minutes ago.")).toBeVisible();
  await page.getByRole("button", { name: "Update now" }).click();
  await expect(page.getByText("Looking for new activities…")).toBeVisible();
  garmin.status = connected;
  await expect(page.getByText("Up to date.")).toBeVisible();

  garmin.refuse = "The app checked less than a minute ago. Try again shortly.";
  await page.getByRole("button", { name: "Update now" }).click();
  await expect(page.getByText(garmin.refuse)).toBeVisible();
});

test("says when the key needs replacing", async ({ page }) => {
  const garmin = await fakeGarmin(page, { ...connected, key_days_left: 9 });
  await page.goto("/");
  await expect(page.getByText(/stops working in 9 days/)).toBeVisible();

  const lastError = "Garmin didn't accept your key.";
  garmin.status = { ...connected, needs_new_key: true, last_error: lastError };
  await page.reload();
  await page.getByRole("link", { name: "Add a key in Settings" }).click();
  await expect(page.getByRole("alert")).toContainText(lastError);
  await expect(page.getByLabel("Key", { exact: true })).toBeVisible();
});
