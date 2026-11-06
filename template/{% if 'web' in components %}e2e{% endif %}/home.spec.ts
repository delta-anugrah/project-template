import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "./fixtures.ts";
import { DEFAULT_LOCALE, TEXT } from "./i18n.ts";

const NOT_FOUND = 404;
// What the browser logs on a not-found page: the status of the failed document request.
const NOT_FOUND_LOG = /status of 404/;

test("home page shows translated text", async ({ page }) => {
  await page.goto("/");
  await expect(page.locator("html")).toHaveAttribute("lang", DEFAULT_LOCALE);
  await expect(page).toHaveTitle(TEXT.meta.title);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(TEXT.home.title);
  await expect(page.getByText(TEXT.home.description)).toBeVisible();
  await expect(page.getByRole("button", { name: TEXT.home.start })).toBeVisible();
});

test("key pages pass axe", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(TEXT.home.title);
  const { violations } = await new AxeBuilder({ page }).analyze();
  expect(violations).toEqual([]);
});

test.describe("with the console error of a not-found page", () => {
  test.use({ allowedConsoleErrors: NOT_FOUND_LOG });

  test("not found page is translated", async ({ page }) => {
    const response = await page.goto("/missing");
    expect(response?.status()).toBe(NOT_FOUND);
    await expect(page.locator("html")).toHaveAttribute("lang", DEFAULT_LOCALE);
    await expect(page.getByRole("heading", { level: 1 })).toHaveText(TEXT.notFound.title);
    await expect(page.getByText(TEXT.notFound.description)).toBeVisible();
    await expect(page.getByRole("link", { name: TEXT.notFound.home })).toHaveAttribute("href", "/");
  });

  test("not found page passes axe", async ({ page }) => {
    await page.goto("/missing");
    await expect(page.getByRole("heading", { level: 1 })).toHaveText(TEXT.notFound.title);
    const { violations } = await new AxeBuilder({ page }).analyze();
    expect(violations).toEqual([]);
  });
});
