// Story 20.4: a Case link from a real calculation, opened against the real API (local only; project `live`).
import { expect, test, type Page } from "@playwright/test";
import { readFileSync } from "node:fs";

import { openPreview } from "../e2e/family";
import { messages } from "../src/i18n/messages";
import { add, expectInSync, serverCase, startCase, type Locale } from "./live";

type Row = Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any

// The badge of `next dev` covers the summary bar's button in a right-to-left page; the site itself has no badge.
test.beforeEach(async ({ page }) => {
  await page.addInitScript(() => {
    document.addEventListener("DOMContentLoaded", () => {
      const style = document.createElement("style");
      style.textContent = "nextjs-portal { display: none }";
      document.head.append(style);
    });
  });
});

/** A real calculation with names, a later death that repeats a person, and a gift. */
async function calculate(page: Page, locale: Locale): Promise<Row> {
  const response = await page.request.post("/api/public/v1/calculate/", {
    data: {
      family: {
        deceased: { gender: "male" },
        heirs: [
          { id: "ZebedeeW", relationship: "wife", name: "Quillon" },
          { id: "ZebedeeS", relationship: "son", name: "Barnaby" },
          { id: "ZebedeeD", relationship: "daughter" },
        ],
        deaths: [{ person: "ZebedeeS", heirs: [
          { id: "ZebedeeW", relationship: "mother" }, { id: "ZebedeeG", relationship: "son" },
        ] }],
      },
      basis: { kind: "school", school: "hanafi" },
      estate: { amount: "120000", currency: "SAR" },
      locale,
    },
  });
  expect(response.status(), await response.text()).toBe(200);
  const body = await response.json();
  expect(body.status).toBe("calculated");
  return body;
}

/** The path and fragment of the link: `next dev` serves the page on its own port. */
const linkOf = (answer: Row) => { const url = new URL(answer.case_link.url); return url.pathname + url.hash; };

/** The Interview shows the family and the shares of the answer. */
async function expectAnswer(page: Page, answer: Row, locale: Locale) {
  const t = messages[locale];
  await expect(page).toHaveURL(new RegExp(`/${locale}/interview/$`));
  // Straight to the family: no question about resuming.
  await expect(page.getByRole("heading", { name: t.interview.started, exact: true })).toBeVisible();
  const kase = await serverCase(page);
  expect(kase.heirs.map((h: Row) => h.relationship)).toEqual(["wife", "son", "daughter"]);
  expect(JSON.stringify(kase)).not.toMatch(/Zebedee|Quillon|Barnaby/);
  for (const heir of kase.heirs) await expect(page.locator(`[data-tree] [data-node="${heir.id}"]`)).toBeVisible();
  await page.locator("[data-preview-state='ready']").waitFor({ state: "attached" });
  const sheet = await openPreview(page);
  await expect(sheet.locator("[data-notice='disclaimer']")).toHaveText(answer.disclaimer);
  await expect(sheet.locator("[data-school-agreement]")).toHaveText(answer.school_line.text);
  const rows = sheet.getByRole("list", { name: t.interview.previewHeading }).getByRole("listitem");
  await expect(rows).toHaveCount(answer.heirs.length);
  for (const [i, heir] of answer.heirs.entries()) await expect(rows.nth(i)).toContainText(heir.share.text);
  return { kase, sheet };
}

for (const locale of ["en", "ar"] as const) {
  test(`a calculated family opens from its link once, to the draft PDF, in ${locale}`, async ({ page, browser }) => {
    const t = messages[locale];
    const answer = await calculate(page, locale);
    const link = linkOf(answer);
    expect(await page.context().cookies()).toEqual([]);

    const urls: string[] = [];
    page.on("request", (request) => { urls.push(request.url(), request.headers().referer ?? ""); });
    await page.goto(link);
    const open = page.getByRole("button", { name: t.prefill.open, exact: true });
    await expect(open).toBeVisible();
    await expect(page).toHaveURL(new RegExp(`/${locale}/open/$`));
    await page.reload(); // Loading again consumes nothing.
    await open.click();

    const { sheet } = await expectAnswer(page, answer, locale);
    const session = (await page.context().cookies()).find((cookie) => cookie.name === "sessionid");
    expect(session?.httpOnly).toBe(true);

    await sheet.getByRole("link", { name: t.interview.previewResultsLink }).click();
    await expect(page).toHaveURL(new RegExp(`/${locale}/results/$`));
    const download = page.waitForEvent("download");
    await page.getByRole("button", { name: t.results.pdfDownload, exact: true }).click();
    const pdf = readFileSync(await (await download).path());
    expect(pdf.subarray(0, 5).toString()).toBe("%PDF-");
    expect(pdf.length).toBeGreaterThan(5_000);
    expect(urls.filter((url) => url.includes(link.split("#")[1]))).toEqual([]);

    // Another visitor finds the link used up.
    const other = await browser.newContext({ baseURL: new URL(page.url()).origin });
    const second = await other.newPage();
    await second.goto(link);
    await expect(second.getByRole("heading", { name: t.interview.expiredTitle })).toBeVisible();
    await expect(second.locator("main button, main a")).toHaveCount(1);
    await other.close();
  });
}

test("an unsaved case stays until the visitor agrees, and the link opens in the language of the answer", async ({ page }) => {
  const t = messages.en;
  await startCase(page, "en");
  await add(page, "daughter");
  const mine = await expectInSync(page);
  const answer = await calculate(page, "ar");

  await page.goto(linkOf(answer).replace("/ar/", "/en/"));
  const open = page.getByRole("button", { name: t.prefill.open, exact: true });
  const keep = page.getByRole("button", { name: t.interview.startOverNo, exact: true });
  await open.click();
  await expect(keep).toBeFocused();
  await keep.click();
  expect(await serverCase(page)).toEqual(mine);

  await open.click();
  await page.getByRole("button", { name: t.prefill.replaceYes, exact: true }).click();
  const { kase } = await expectAnswer(page, answer, "ar");
  expect(kase.id).not.toBe(mine.id);
  expect(kase.revision).toBe(2);
});
