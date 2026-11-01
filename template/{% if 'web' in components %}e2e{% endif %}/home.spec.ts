import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "./fixtures.ts";
import { DEFAULT_LOCALE, TEXT } from "./i18n.ts";
import { ERROR_PAGE_LOGS } from "./known-errors.ts";

const KEY_PAGES = [
  { path: "/", heading: TEXT.home.title },
  { path: "/missing", heading: TEXT.notFound.title },
  { path: "/test-only/throw", heading: TEXT.errorNotice.title },
];

test("home page shows translated text", async ({ page }) => {
  await page.goto("/");
  await expect(page.locator("html")).toHaveAttribute("lang", DEFAULT_LOCALE);
  await expect(page).toHaveTitle(TEXT.meta.title);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(TEXT.home.title);
  await expect(page.getByText(TEXT.home.description)).toBeVisible();
  await expect(page.getByRole("button", { name: TEXT.home.start })).toBeVisible();
});

test.describe("with the console errors of the error pages", () => {
  test.use({ allowedConsoleErrors: ERROR_PAGE_LOGS });

  test("key pages pass axe", async ({ page }) => {
    for (const { path, heading } of KEY_PAGES) {
      await page.goto(path);
      await expect(page.getByRole("heading", { level: 1 })).toHaveText(heading);
      const { violations } = await new AxeBuilder({ page }).analyze();
      expect(violations, path).toEqual([]);
    }
  });
});
