import AxeBuilder from "@axe-core/playwright";
import type { Page } from "@playwright/test";

import { contactWhatsappHref } from "../src/i18n/paths";
import { messages } from "../src/i18n/messages";
import { abort, expect, json, sessionAnonymous, test } from "./api";

// UJ-5: a visitor asks for help from Contact. Every string below comes from the message catalog, except the topic
// labels, which the API serves (they are the server's translations of the same topic codes).
const LOCALES = ["ar", "en", "fr"] as const;
const TOPIC_LABELS = {
  ar: ["سؤال عن نتيجتي", "الوصول إلى واجهة البرمجة (API)", "شيء آخر"],
  en: ["Question about my result", "API access", "Something else"],
  fr: ["Question sur mon résultat", "Accès à l'API", "Autre chose"],
} as const;
const CODES = ["question_about_result", "api_access", "something_else"] as const;
// The build has no default number; CI and the README build the export with WHATSAPP_NUMBER=+15555550100.
const NUMBER = "15555550100";
const EMAIL = "visitor@example.org";
const CASE_LINK = "https://mawareeth.com/en/results/";
const TYPED = "My sister inherits less than I expected.";

const contactMeta = (locale: (typeof LOCALES)[number]) =>
  json(200, {
    topics: CODES.map((code, index) => ({ code, label: TOPIC_LABELS[locale][index] })),
    form_token: "e2e-form-token",
    limits: { message_max: 5000 },
  });

function fmt(template: string, values: Record<string, string | number>): string {
  return template.replace(/\{(\w+)\}/g, (_, key: string) => String(values[key] ?? `{${key}}`));
}

async function serious(page: Page) {
  const { violations } = await new AxeBuilder({ page }).analyze();
  return violations
    .filter((violation) => violation.impact === "serious" || violation.impact === "critical")
    .map((violation) => `${violation.id} (${violation.impact}): ${violation.nodes.map((node) => node.target.join(" ")).join(", ")}`);
}

async function open(page: Page, locale: (typeof LOCALES)[number]) {
  await page.goto(`/${locale}/contact/`);
  await expect(page.getByLabel(messages[locale].contact.topicLabel)).toBeEnabled();
}

for (const locale of LOCALES) {
  const text = messages[locale].contact;
  const whatsapp = contactWhatsappHref(NUMBER, text.whatsappGreeting);

  test.describe(`Contact journey /${locale}/`, () => {
    test.beforeEach(async ({ api }) => {
      api.set({ session: sessionAnonymous, getContactMeta: contactMeta(locale) });
    });

    test("choosing 'Question about my result' without a Case link shows the numbered acknowledgement", async ({ page, api }) => {
      api.set({ postTicket: json(201, { ticket: { number: 4217 }, email: "sent" }) });
      await open(page, locale);
      await page.getByLabel(text.topicLabel).selectOption({ label: TOPIC_LABELS[locale][0] });
      await page.getByLabel(text.messageLab).fill(TYPED);
      await page.getByLabel(text.emailLabel).fill(EMAIL);
      await page.getByRole("button", { name: text.submit }).click();
      await expect(page.getByRole("status")).toHaveText(fmt(text.successSent, { number: 4217 }));
      expect(api.ticketPosts).toHaveLength(1);
      const sent = JSON.parse(api.ticketPosts[0].body) as Record<string, string>;
      expect(sent).toMatchObject({ topic: "question_about_result", message: TYPED, email: EMAIL, case_link: "", locale, website: "" });
      expect(api.ticketPosts[0].csrf).toBe("e2e-token");
    });

    test("a 400 field error keeps the typed message and email, marks the field and shows the WhatsApp link", async ({ page, api }) => {
      api.set({ postTicket: json(400, { error: "invalid", fields: { email: "invalid" } }) });
      await open(page, locale);
      await page.getByLabel(text.messageLab).fill(TYPED);
      await page.getByLabel(text.emailLabel).fill("not-an-email");
      await page.getByRole("button", { name: text.submit }).click();
      await expect(page.getByText(text.emailInvalid).first()).toBeVisible();
      await expect(page.getByLabel(text.messageLab)).toHaveValue(TYPED);
      await expect(page.getByLabel(text.emailLabel)).toHaveValue("not-an-email");
      await expect(page.getByLabel(text.emailLabel)).toHaveAttribute("aria-invalid", "true");
      await expect(page.getByRole("link", { name: text.whatsappLabel })).toHaveAttribute("href", whatsapp);
    });

    test("a filled honeypot is sent as website and the rejection shows", async ({ page, api }) => {
      api.set({ postTicket: json(400, { error: "rejected" }) });
      await open(page, locale);
      await page.locator("input[name=website]").fill("spam", { force: true });
      await page.getByLabel(text.messageLab).fill(TYPED);
      await page.getByLabel(text.emailLabel).fill(EMAIL);
      await page.getByRole("button", { name: text.submit }).click();
      await expect(page.getByRole("alert").filter({ hasText: text.errorRejected })).toBeVisible();
      expect(JSON.parse(api.ticketPosts[0].body)).toMatchObject({ website: "spam" });
    });

    test("a 413 shows the message-too-long text on the message field and offers WhatsApp", async ({ page, api }) => {
      api.set({ postTicket: json(413, { error: "too_large" }) });
      await open(page, locale);
      await page.getByLabel(text.messageLab).fill(TYPED);
      await page.getByLabel(text.emailLabel).fill(EMAIL);
      await page.getByRole("button", { name: text.submit }).click();
      await expect(page.getByText(fmt(text.messageTooLong, { limit: 5000 })).first()).toBeVisible();
      await expect(page.getByLabel(text.messageLab)).toHaveAttribute("aria-invalid", "true");
      await expect(page.getByLabel(text.messageLab)).toHaveValue(TYPED);
      await expect(page.getByRole("link", { name: text.whatsappLabel })).toHaveAttribute("href", whatsapp);
    });

    test("a 429 announces the try-again time, keeps the text and offers a key request and WhatsApp", async ({ page, api }) => {
      const retryAt = "2030-01-01T12:34:56Z";
      api.set({ postTicket: json(429, { error: "rate_limited", retry_after: 1800, retry_at: retryAt }) });
      await open(page, locale);
      await page.getByLabel(text.messageLab).fill(TYPED);
      await page.getByLabel(text.emailLabel).fill(EMAIL);
      await page.getByLabel(text.caseLinkLabel).fill(CASE_LINK);
      await page.getByRole("button", { name: text.submit }).click();
      const time = await page.evaluate(([iso, loc]) => new Date(iso).toLocaleTimeString(loc), [retryAt, locale]);
      await expect(page.getByRole("status")).toHaveText(fmt(text.retryAt, { time }));
      await expect(page.getByLabel(text.messageLab)).toHaveValue(TYPED);
      await expect(page.getByLabel(text.emailLabel)).toHaveValue(EMAIL);
      await expect(page.getByRole("link", { name: text.whatsappLabel })).toHaveAttribute("href", whatsapp);
      await expect(page.getByRole("link", { name: text.apiPageLink })).toHaveAttribute("href", `/${locale}/api/`);
      expect(await serious(page)).toEqual([]);
      await page.getByRole("button", { name: text.requestApiKey }).click();
      await expect(page.getByLabel(text.topicLabel)).toHaveValue("api_access");
      await expect(page.getByLabel(text.topicLabel)).toBeFocused();
      await expect(page.getByLabel(text.messageLab)).toHaveValue(TYPED);
      await expect(page.getByLabel(text.emailLabel)).toHaveValue(EMAIL);
      await page.getByRole("button", { name: text.submit }).click();
      await expect.poll(() => api.ticketPosts.length).toBe(2);
      expect(JSON.parse(api.ticketPosts[1].body)).toMatchObject({ topic: "api_access", message: TYPED, email: EMAIL, case_link: CASE_LINK });
    });

    for (const [name, stub, shown] of [["a 503", json(503, { error: "unavailable" }), text.errorUnknown], ["a network failure", abort, text.errorNetwork]] as const) {
      test(`${name} keeps the typed message and email and shows the WhatsApp link`, async ({ page, api }) => {
        api.set({ postTicket: stub });
        await open(page, locale);
        await page.getByLabel(text.messageLab).fill(TYPED);
        await page.getByLabel(text.emailLabel).fill(EMAIL);
        await page.getByRole("button", { name: text.submit }).click();
        await expect(page.getByRole("alert").filter({ hasText: shown })).toBeVisible();
        await expect(page.getByLabel(text.messageLab)).toHaveValue(TYPED);
        await expect(page.getByLabel(text.emailLabel)).toHaveValue(EMAIL);
        const link = page.getByRole("link", { name: text.whatsappLabel });
        await expect(link).toBeVisible();
        const href = (await link.getAttribute("href")) ?? "";
        expect(href.startsWith(`https://wa.me/${NUMBER}?text=`)).toBe(true);
        expect(href).toBe(whatsapp);
        expect(decodeURIComponent(href.split("?text=")[1])).toBe(text.whatsappGreeting);
      });
    }

    test("the form is completed with the keyboard only", async ({ page, api }) => {
      api.set({ postTicket: json(201, { ticket: { number: 4218 }, email: "pending" }) });
      await open(page, locale);
      await page.getByLabel(text.topicLabel).focus();
      await page.keyboard.press("ArrowDown");
      await page.keyboard.press("ArrowUp");
      await page.keyboard.press("Tab");
      await expect(page.getByLabel(text.messageLab)).toBeFocused();
      await page.keyboard.type(TYPED);
      await page.keyboard.press("Tab");
      await expect(page.getByLabel(text.emailLabel)).toBeFocused();
      await page.keyboard.type(EMAIL);
      await page.keyboard.press("Tab");
      await expect(page.getByLabel(text.caseLinkLabel)).toBeFocused();
      await page.keyboard.press("Tab");
      await expect(page.getByRole("button", { name: text.submit })).toBeFocused();
      await page.keyboard.press("Enter");
      await expect(page.getByRole("status")).toHaveText(fmt(text.successPending, { number: 4218 }));
      expect(JSON.parse(api.ticketPosts[0].body)).toMatchObject({ message: TYPED, email: EMAIL });
    });

    test("the page direction is right, and at 320px nothing scrolls sideways", async ({ page }) => {
      await page.setViewportSize({ width: 320, height: 800 });
      await open(page, locale);
      await expect(page.locator("html")).toHaveAttribute("dir", locale === "ar" ? "rtl" : "ltr");
      await expect(page.locator("html")).toHaveAttribute("lang", locale);
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
      expect(overflow).toBeLessThanOrEqual(0);
    });

    for (const scheme of ["light", "dark"] as const) {
      test(`has no serious or critical axe violations in ${scheme} mode, before and after an error`, async ({ page, api }) => {
        api.set({ postTicket: json(429, { error: "rate_limited", retry_after: 60, retry_at: "2030-01-01T00:00:00Z" }) });
        await page.emulateMedia({ colorScheme: scheme });
        await open(page, locale);
        expect(await serious(page)).toEqual([]);
        await page.getByLabel(text.messageLab).fill(TYPED);
        await page.getByLabel(text.emailLabel).fill(EMAIL);
        await page.getByRole("button", { name: text.submit }).click();
        await expect(page.getByRole("link", { name: text.whatsappLabel })).toBeVisible();
        expect(await serious(page)).toEqual([]);
      });
    }
  });
}
