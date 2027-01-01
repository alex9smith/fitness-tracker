import { execFileSync } from "node:child_process";
import { test as base, expect } from "@playwright/test";

export { expect };

const url = "/api/v1";

// The same test files as the API tests use.
export function makeFit(daysAgo = 0, serial = 1) {
  return {
    name: "ride.fit",
    mimeType: "application/octet-stream",
    buffer: execFileSync("python3", [
      "../api/tests/fit_files.py",
      String(daysAgo),
      String(serial),
    ]),
  };
}

export const test = base.extend({
  // Starts each test with no rides, goals or bikes.
  api: [
    async ({ request }, use) => {
      const json = async (response) => {
        expect(response.ok(), await response.text()).toBe(true);
        return response.status() === 204 ? null : response.json();
      };
      const api = {
        rides: async () => (await json(await request.get(`${url}/rides`))).rides,
        add: async (data) =>
          json(
            await request.post(`${url}/rides`, {
              data: { moving_time: 3600, allow_overlap: true, ...data },
            })
          ),
        setGoal: async (period, metric, target) =>
          json(await request.put(`${url}/goals/${period}/${metric}`, { data: { target } })),
        upload: async (file) =>
          json(await request.post(`${url}/rides/upload`, { multipart: { file } })),
      };
      await json(
        await request.patch(`${url}/me`, {
          data: { units: "km", timezone: "Europe/London", week_start: 0, max_heart_rate: null },
        })
      );
      for (const period of ["week", "month", "year"]) {
        for (const metric of ["rides", "distance"]) {
          await api.setGoal(period, metric, null);
        }
      }
      for (let rides; (rides = await api.rides()).length; ) {
        for (const { id } of rides) {
          await json(await request.delete(`${url}/rides/${id}`));
        }
      }
      for (const { id } of (await json(await request.get(`${url}/bikes`))).bikes) {
        await json(await request.delete(`${url}/bikes/${id}`));
      }
      await use(api);
    },
    { auto: true },
  ],

  // Fails the test if the page has an error.
  page: async ({ page }, use) => {
    const errors = [];
    page.on("pageerror", (error) => errors.push(error.message));
    page.on("console", (message) => {
      // The browser also logs each response such as a 409, which some tests cause on purpose.
      if (message.type() === "error" && !message.text().startsWith("Failed to load resource")) {
        errors.push(message.text());
      }
    });
    await use(page);
    expect(errors).toEqual([]);
  },
});
