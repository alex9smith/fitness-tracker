import { test as base, expect } from "@playwright/test";

export { expect };

export const test = base.extend({
  // Fails the test if the page has an error.
  page: async ({ page }, use) => {
    const errors = [];
    page.on("pageerror", (error) => errors.push(error.message));
    await use(page);
    expect(errors).toEqual([]);
  },
});
