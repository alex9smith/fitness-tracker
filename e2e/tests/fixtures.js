import { execFileSync } from "node:child_process";
import { test as base, expect } from "@playwright/test";
import { urls } from "../playwright.config.js";

export { expect };

const url = "/api/v1";

// Stands in for the real map, so that the tests don't depend on another website.
const style = {
  version: 8,
  sources: {},
  layers: [
    { id: "sea", type: "background", paint: { "background-color": "#cfe3ee" } },
  ],
};

// The same test files as the API tests use.
export function makeFit(daysAgo = 0, serial = 1, sport = "cycling") {
  return {
    name: "ride.fit",
    mimeType: "application/octet-stream",
    buffer: execFileSync("python3", [
      "../api/tests/fit_files.py",
      String(daysAgo),
      String(serial),
      sport,
    ]),
  };
}

export const test = base.extend({
  baseURL: async ({}, use, { parallelIndex }) => use(urls[parallelIndex]),

  // Starts each test with no activities, goals, equipment, routes or home.
  api: [
    async ({ request }, use) => {
      const json = async (response) => {
        expect(response.ok(), await response.text()).toBe(true);
        return response.status() === 204 ? null : response.json();
      };
      const api = {
        activities: async () => (await json(await request.get(`${url}/activities`))).activities,
        add: async (data) =>
          json(
            await request.post(`${url}/activities`, {
              data: { sport: "cycling", moving_time: 3600, allow_overlap: true, ...data },
            })
          ),
        setGoal: async (period, metric, target, sport = "cycling") =>
          json(await request.put(`${url}/goals/${sport}/${period}/${metric}`, { data: { target } })),
        addRoute: async (data) =>
          json(await request.post(`${url}/routes`, { data: { sport: "cycling", ...data } })),
        setHome: async (home) => json(await request.patch(`${url}/me`, { data: { home } })),
        upload: async (file) =>
          json(await request.post(`${url}/activities/upload`, { multipart: { file } })),
      };
      await json(
        await request.patch(`${url}/me`, {
          data: { units: "km", timezone: "Europe/London", week_start: 0, max_heart_rate: null, home: null },
        })
      );
      for (const period of ["week", "month", "year"]) {
        for (const metric of ["activities", "distance"]) {
          await api.setGoal(period, metric, null);
          await api.setGoal(period, metric, null, "running");
        }
      }
      for (let activities; (activities = await api.activities()).length; ) {
        for (const { id } of activities) {
          await json(await request.delete(`${url}/activities/${id}`));
        }
      }
      for (const { id } of (await json(await request.get(`${url}/equipment`))).equipment) {
        await json(await request.delete(`${url}/equipment/${id}`));
      }
      for (const { id } of await json(await request.get(`${url}/routes`))) {
        await json(await request.delete(`${url}/routes/${id}`));
      }
      await use(api);
    },
    { auto: true },
  ],

  // Fails the test if the page has an error.
  page: async ({ page }, use) => {
    await page.route("https://tiles.openfreemap.org/**", (route) => route.fulfill({ json: style }));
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
