import { languageTag } from "../src/i18n/locale";
import { messages, locales, directionOf } from "../src/i18n/messages";
import { expect, noCase, sessionAnonymous, sessionAuthenticated, startedCase, test, watchErrors } from "./api";

test.describe("hydration", () => {
  for (const locale of locales) {
    test(`landing /${locale}/ loads with no page or console error`, async ({ page, api }) => {
      api.set({ session: sessionAnonymous });
      const errors = watchErrors(page);
      await page.goto(`/${locale}/`);
      await expect(page.getByRole("navigation", { name: messages[locale].nav.label })).toBeVisible();
      // The session probe is the first client effect: once it ran, the page hydrated.
      await expect.poll(() => api.sessionGets).toBeGreaterThan(0);
      await expect(page.getByRole("link", { name: messages[locale].nav.login })).toBeVisible();
      expect(errors).toEqual([]);
    });
  }
});

test.describe("navbar", () => {
  test("anonymous visitors see login and signup", async ({ page, api }) => {
    api.set({ session: sessionAnonymous });
    await page.goto("/en/");
    const nav = page.getByRole("navigation", { name: messages.en.nav.label });
    await expect(nav.getByRole("link", { name: messages.en.nav.login })).toBeVisible();
    await expect(nav.getByRole("link", { name: messages.en.nav.signup })).toBeVisible();
    await expect(nav.getByRole("button", { name: messages.en.auth.logout })).toHaveCount(0);
  });

  test("signed-in visitors see their cases and logout instead", async ({ page, api }) => {
    // The landing page sends a signed-in visitor on, so the navbar is checked on the interview page.
    api.set({ session: sessionAuthenticated, getCase: noCase, postCase: startedCase() });
    await page.goto("/en/interview/");
    const nav = page.getByRole("navigation", { name: messages.en.nav.label });
    await expect(nav.getByRole("button", { name: messages.en.auth.logout })).toBeVisible();
    await expect(nav.getByRole("link", { name: messages.en.nav.cases })).toBeVisible();
    await expect(nav.getByRole("link", { name: messages.en.nav.login })).toHaveCount(0);
  });
});

test.describe("language selector", () => {
  for (const locale of ["en", "ar"] as const) {
    for (const width of [320, 390, 768, 1280]) {
      test(`the /${locale}/ menu opens inside a ${width}px viewport and closes on Escape or an outside press`, async ({ page, api }) => {
        api.set({ session: sessionAnonymous });
        await page.setViewportSize({ width, height: 900 });
        await page.goto(`/${locale}/`);
        await expect.poll(() => api.sessionGets).toBeGreaterThan(0);
        const nav = page.getByRole("navigation", { name: messages[locale].nav.label });
        const trigger = nav.locator("summary");
        const menu = nav.getByRole("list", { name: messages[locale].nav.language });
        await expect(menu).toBeHidden();

        await trigger.click();
        await expect(menu.getByRole("listitem")).toHaveCount(locales.length);
        const box = (await menu.boundingBox())!;
        expect(box.x).toBeGreaterThanOrEqual(0);
        expect(box.x + box.width).toBeLessThanOrEqual(width);

        await menu.getByRole("link").first().focus();
        await page.keyboard.press("Escape");
        await expect(menu).toBeHidden();
        await expect(trigger).toBeFocused();

        await trigger.click();
        await expect(menu).toBeVisible();
        await page.mouse.click(width / 2, 890);
        await expect(menu).toBeHidden();
      });
    }
  }
});

test.describe("direction", () => {
  for (const locale of locales) {
    test(`/${locale}/ is ${directionOf(locale)}`, async ({ page, api }) => {
      api.set({ session: sessionAnonymous });
      await page.goto(`/${locale}/`);
      const html = page.locator("html");
      await expect(html).toHaveAttribute("lang", languageTag(locale));
      await expect(html).toHaveAttribute("dir", directionOf(locale));
      expect(await page.locator("main").evaluate((el) => getComputedStyle(el).direction)).toBe(directionOf(locale));
    });
  }
});

test.describe("reduced motion", () => {
  test.describe("reduce", () => {
    test.use({ reducedMotion: "reduce" });
    test("scroll-behavior is auto", async ({ page, api }) => {
      api.set({ session: sessionAnonymous });
      await page.goto("/en/");
      expect(await page.locator("html").evaluate((el) => getComputedStyle(el).scrollBehavior)).toBe("auto");
    });
  });
  test.describe("no-preference", () => {
    test.use({ reducedMotion: "no-preference" });
    test("scroll-behavior is smooth", async ({ page, api }) => {
      api.set({ session: sessionAnonymous });
      await page.goto("/en/");
      expect(await page.locator("html").evaluate((el) => getComputedStyle(el).scrollBehavior)).toBe("smooth");
    });
  });
});

test.describe("session probe", () => {
  test("a failed session GET is not requested again", async ({ page, api }) => {
    api.set({ session: (route) => route.fulfill({ status: 500, body: "" }) });
    await page.goto("/en/");
    await expect.poll(() => api.sessionGets).toBeGreaterThan(0);
    // Settled: the nav shows the anonymous links once the probe has failed.
    await expect(page.getByRole("link", { name: messages.en.nav.login })).toBeVisible();
    const after = api.sessionGets;
    await page.waitForTimeout(3000);
    expect(api.sessionGets).toBe(after);
  });
});

test.describe("long words", () => {
  for (const locale of locales) {
    test(`no heading of /${locale}/ pushes a 320px page sideways when the reader's font is wide`, async ({ page, api }) => {
      await page.setViewportSize({ width: 320, height: 800 });
      api.set({ session: sessionAnonymous, getCase: noCase });
      for (const path of ["", "about/", "terms/", "privacy/", "results/"]) {
        await page.goto(`/${locale}/${path}`);
        await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
        // Fonts differ between systems, so the width is forced: the letter spacing of WCAG 1.4.12.
        await page.addStyleTag({ content: "h1, h2, h3, h4 { letter-spacing: 0.12em !important; }" });
        expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth), path).toBeLessThanOrEqual(0);
      }
    });
  }
});
