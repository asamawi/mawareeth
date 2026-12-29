import AxeBuilder from "@axe-core/playwright";
import type { Page } from "@playwright/test";

import { directionOf, locales, messages } from "../src/i18n/messages";
import { publicText } from "../src/i18n/public-pages";
import { abort, expect, json, sessionAnonymous, test, watchErrors } from "./api";

// Story 20.7: the page that explains the public API, its MCP server, the free limit and the terms.
const limit = (value: number) => json(200, { free_per_ip_per_hour: value });

async function serious(page: Page) {
  const { violations } = await new AxeBuilder({ page }).analyze();
  return violations
    .filter((violation) => violation.impact === "serious" || violation.impact === "critical")
    .map((violation) => `${violation.id} (${violation.impact}): ${violation.nodes.map((node) => node.target.join(" ")).join(", ")}`);
}

/** Every request the page makes to the public API, which would spend the visitor's free limit. */
function watchPublicApi(page: Page): string[] {
  const asked: string[] = [];
  page.on("request", (request) => { if (new URL(request.url()).pathname.startsWith("/api/public/")) asked.push(request.url()); });
  return asked;
}

const inSoon = () => new Date(Date.now() + 600_000).toISOString().slice(0, 19) + "Z";

for (const locale of locales) {
  const text = publicText[locale].api;
  const { contact, footer } = messages[locale];

  test(`the API page in ${locale} is complete, fits 320px and has no serious or critical violations`, async ({ page, api }) => {
    await page.setViewportSize({ width: 320, height: 800 });
    api.set({ session: sessionAnonymous, getPublicApi: limit(60) });
    const errors = watchErrors(page);
    const publicRequests = watchPublicApi(page);
    const retryAt = inSoon();
    await page.goto(`/${locale}/api/?retry_at=${retryAt}`);

    await expect(page.locator("html")).toHaveAttribute("dir", directionOf(locale));
    await expect(page.getByRole("heading", { level: 1 })).toHaveText(text.heading);
    const number = new Intl.NumberFormat(locale, { numberingSystem: "latn" }).format(60);
    await expect(page.locator("[data-free-limit]")).toHaveText(text.limitValue.replace("{limit}", number));
    const time = await page.evaluate(([iso, loc]) => new Date(iso).toLocaleTimeString(loc), [retryAt, locale]);
    await expect(page.locator("[data-retry-notice]").getByRole("status")).toHaveText(contact.retryAt.replace("{time}", time));
    await expect(page.locator("[data-retry-notice]").getByRole("link", { name: contact.requestApiKey })).toBeVisible();
    await expect(page.getByRole("link", { name: text.openapiLink })).toHaveAttribute("href", "/api/public/v1/openapi.json");
    await expect(page.getByRole("contentinfo").getByRole("link", { name: footer.api, exact: true })).toHaveAttribute("href", `/${locale}/api/`);
    await expect(page.locator("meta[name='robots']")).toHaveAttribute("content", /noindex/);

    const blocks = page.locator("main pre");
    await expect(blocks).toHaveCount(5);
    for (const block of await blocks.all()) {
      await expect(block).toHaveAttribute("dir", "ltr");
      await expect(block).toHaveCSS("direction", "ltr");
    }
    expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)).toBeLessThanOrEqual(0);
    expect(await serious(page)).toEqual([]);
    expect(publicRequests).toEqual([]);
    expect(errors).toEqual([]);
  });
}

test("the limit follows the server's setting", async ({ page, api }) => {
  api.set({ session: sessionAnonymous, getPublicApi: limit(25) });
  await page.goto("/en/api/");
  await expect(page.locator("[data-free-limit]")).toHaveText(publicText.en.api.limitValue.replace("{limit}", "25"));
  await expect(page.locator("[data-retry-notice]").getByRole("link")).toHaveCount(0);
});

for (const [name, answer] of [["a network error", abort], ["a 503", json(503, {})], ["a malformed answer", json(200, {})]] as const) {
  test(`${name} leaves the page complete and says the number could not be loaded`, async ({ page, api }) => {
    api.set({ session: sessionAnonymous, getPublicApi: answer });
    await page.goto("/en/api/");
    await expect(page.locator("[data-limit-unknown]")).toHaveText(publicText.en.api.limitUnknown);
    await expect(page.locator("[data-free-limit]")).toHaveText(publicText.en.api.limitValue.replace("{limit}", "…"));
    await expect(page.getByText(publicText.en.api.terms[0])).toBeVisible();
    await expect(page.locator("main pre")).toHaveCount(5);
  });
}

test.describe("without JavaScript", () => {
  test.use({ javaScriptEnabled: false });
  test("the page is complete and says the number could not be loaded", async ({ page }) => {
    await page.goto("/fr/api/");
    // Text selectors skip <noscript>, so the line is found by its place.
    await expect(page.locator("main noscript p")).toBeVisible();
    await expect(page.locator("main noscript p")).toHaveText(publicText.fr.api.limitUnknown);
    await expect(page.getByText(publicText.fr.api.terms[0])).toBeVisible();
    await expect(page.locator("main pre")).toHaveCount(5);
  });
});

test("by keyboard: a code block scrolls, is copied, and the key request opens Contact on API access", async ({ page, api, context }) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await page.setViewportSize({ width: 320, height: 800 });
  api.set({
    session: sessionAnonymous,
    getPublicApi: limit(60),
    getContactMeta: json(200, {
      topics: [{ code: "question_about_result", label: "Question about my result" }, { code: "api_access", label: "API access" }],
      form_token: "e2e-form-token",
      limits: { message_max: 5000 },
    }),
  });
  const text = publicText.ar.api;
  await page.goto("/ar/api/");

  // Tab alone goes from the example's copy button into its code, and on to the next button.
  const copy = page.getByRole("button", { name: text.copyName.replace("{name}", text.exampleCalculate), exact: true });
  const block = page.getByRole("region", { name: text.exampleCalculate });
  for (let presses = 0; presses < 40 && !(await copy.evaluate((node) => node === document.activeElement)); presses += 1) await page.keyboard.press("Tab");
  await expect(copy).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(block).toBeFocused();
  await page.keyboard.press("ArrowRight");
  await expect.poll(() => block.evaluate((node) => node.scrollLeft)).toBeGreaterThan(0);

  await copy.press("Enter");
  await expect(page.getByText(text.copied)).toBeVisible();
  expect(await page.evaluate(() => navigator.clipboard.readText())).toContain("/api/public/v1/calculate/");

  await page.evaluate(() => { navigator.clipboard.writeText = () => Promise.reject(new Error("denied")); });
  await copy.press("Enter");
  await expect(page.getByText(text.copyFailed)).toBeVisible();

  await page.locator("main").getByRole("link", { name: messages.ar.contact.requestApiKey }).press("Enter");
  await expect(page).toHaveURL(/\/ar\/contact\/\?topic=api_access$/);
  await expect(page.getByLabel(messages.ar.contact.topicLabel)).toHaveValue("api_access");
});
