import { expect, makeFit, test } from "./fixtures.js";

test("can be installed", async ({ page, request }) => {
  await page.goto("/");
  // Chrome's own opinion of whether the site can be installed.
  const session = await page.context().newCDPSession(page);
  const { errors, url } = await session.send("Page.getAppManifest");
  expect(errors).toEqual([]);
  expect(url).toMatch(/manifest\.webmanifest$/);
  const { installabilityErrors } = await session.send("Page.getInstallabilityErrors");
  // Tests run in a private window, which can't install anything.
  expect(
    installabilityErrors.map(({ errorId }) => errorId).filter((id) => id !== "in-incognito")
  ).toEqual([]);

  const response = await request.get("/manifest.webmanifest");
  expect(response.headers()["content-type"]).toContain("application/manifest+json");
  const { icons } = await response.json();
  for (const src of [...icons.map((icon) => icon.src), "/apple-touch-icon.png"]) {
    expect((await request.get(src)).headers()["content-type"], src).toBe("image/png");
  }
});

test("refreshes after a while away", async ({ page, api }) => {
  await page.clock.install();
  await page.goto("/");
  await expect(page.getByText("There are no activities yet.")).toBeVisible();
  await api.upload(makeFit());
  const setHidden = (hidden) =>
    page.evaluate((value) => {
      Object.defineProperty(document, "hidden", { value, configurable: true });
      document.dispatchEvent(new Event("visibilitychange"));
    }, hidden);
  await setHidden(true);
  await page.clock.fastForward("10:00");
  await expect(page.locator(".activity-item")).toHaveCount(0);
  await setHidden(false);
  await expect(page.locator(".activity-item")).toHaveCount(1);
});
