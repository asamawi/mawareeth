// Story 18.2 (UJ-4): the Urdu journey, right to left, on the stubbed API. It serves the Urdu presented
// fixtures (api/contracts/preview-presented-fixtures.ur.json, the bridge's own output under translation.override('ur')),
// so every server-presented string is the Urdu the server makes. Labels come from messages.ur.
import type { Page } from "@playwright/test";
import { readFileSync } from "node:fs";
import { join } from "node:path";

import { terms } from "../src/i18n/catalog.generated";
import { messages } from "../src/i18n/messages";
import { expect, fullCase, json, sessionAnonymous, test, type Api } from "./api";
import { openPreview, sheetOf } from "./family";
import { noEmptyOrRawText } from "./journey";

const ur = messages.ur.interview;
const contracts = join(process.cwd(), "..", "api", "contracts");
type Fixture = { title: string; case: Record<string, unknown>; response: Record<string, any> }; // eslint-disable-line @typescript-eslint/no-explicit-any
const served = JSON.parse(readFileSync(join(contracts, "preview-presented-fixtures.ur.json"), "utf8")) as { presented: Record<string, any> }; // eslint-disable-line @typescript-eslint/no-explicit-any
const agree = (JSON.parse(readFileSync(join(contracts, "preview-fixtures.json"), "utf8")) as { fixtures: Fixture[] }).fixtures.find(
  (item) => item.title === "Agree: wife, son and daughter in every school",
)!;
const presented = served.presented[agree.title];
const response = { ...agree.response, presented };

type Kase = Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any
const stamp = (kase: Kase, revision: number): Kase => ({ ...kase, revision, snapshot: { at: revision } });
const start = (): Kase => stamp(fullCase(agree.case) as Kase, 5);
const son = (id: string): Kase => ({ id, relationship: "son", gender: "male", name: null, edit_options: { blocked: [], invalid: {}, room: {} } });
const addButton = (page: Page, relationship: string) =>
  page.getByRole("button", { name: ur.addRelative.replace("{relationship}", relationship), exact: true });

/** The page is Urdu, right to left. */
async function isUrdu(page: Page): Promise<void> {
  await expect(page.locator("html")).toHaveAttribute("lang", "ur");
  await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
}

/** The Beta pill and its note are in the scope, and the pill is the catalog's own word. */
async function hasBeta(scope: ReturnType<Page["locator"]>): Promise<void> {
  const beta = scope.locator("[data-notice='locale_beta']").first();
  await expect(beta).toBeVisible();
  await expect(beta.locator("[data-badge-beta]")).toHaveText(terms.ur["basis.beta"]);
  await expect(beta).toContainText(presented.notices.find((n: { code: string }) => n.code === "locale_beta").text);
}

const previewLanguages: (string | undefined)[] = [];
const open = async (page: Page, api: Api, kase: Kase) => {
  api.set({
    session: sessionAnonymous,
    getCase: json(200, { case: kase }),
    getPreview: (route) => {
      previewLanguages.push(route.request().headers()["accept-language"]);
      return json(200, response)(route);
    },
  });
  await page.goto("/ur/interview/");
  await page.getByRole("button", { name: ur.resume }).click();
  await page.locator("#add-relatives-heading").waitFor();
  await isUrdu(page);
};

/** No element with hidden or clipped overflow inside the tree or a results card is taller than its box. */
async function clipped(page: Page): Promise<string[]> {
  return page.evaluate(() => {
    const found: string[] = [];
    for (const element of document.querySelectorAll<HTMLElement>("main *, dialog[open] *")) {
      if (!element.checkVisibility() || (element.clientWidth <= 1 && element.clientHeight <= 1)) continue; // sr-only text is 1px by design
      const { overflowY, overflowX } = getComputedStyle(element);
      const hiddenX = (overflowX === "hidden" || overflowX === "clip") && element.scrollWidth > element.clientWidth + 1;
      if (hiddenX || ((overflowY === "hidden" || overflowY === "clip") && element.scrollHeight > element.clientHeight + 1)) {
        found.push(`${element.tagName.toLowerCase()}${element.dataset.node ? `[data-node=${element.dataset.node}]` : ""} ${element.scrollHeight}>${element.clientHeight}`);
      }
    }
    return found;
  });
}

test.describe("Urdu journey (UJ-4)", () => {
  test("picking اردو in the nav lands on /ur/ in right to left", async ({ page, api }) => {
    api.set({ session: sessionAnonymous });
    await page.goto("/en/");
    await expect(page.locator("html")).toHaveAttribute("lang", "en");
    await page.getByRole("navigation").locator("summary").click();
    const choice = page.getByRole("navigation").getByRole("link", { name: "اردو" });
    await expect(choice).toHaveAttribute("lang", "ur");
    await expect(choice).toHaveAttribute("dir", "rtl");
    await choice.click();
    await expect(page).toHaveURL(/\/ur\/$/);
    await isUrdu(page);
    // The choice is kept for the next visit to `/`, which Django redirects by this cookie.
    const saved = (await page.context().cookies()).find((cookie) => cookie.name === "django_language");
    expect(saved).toMatchObject({ value: "ur", path: "/", sameSite: "Lax" });
    expect(saved!.expires).toBeGreaterThan(Date.now() / 1000 + 300 * 24 * 3600);
    await expect(page.getByRole("navigation").locator("summary", { hasText: "اردو" })).toBeVisible();
    await expect(page.locator("footer [data-notice='locale_beta']")).toBeVisible();
  });

  test("add relatives: the buttons and rows read in Urdu, with no empty or raw-key text", async ({ page, api }) => {
    const kase = start();
    await open(page, api, kase);
    await expect(page.getByRole("heading", { name: ur.addRelativesHeading })).toBeVisible();
    await expect(addButton(page, ur.relationships.son)).toBeVisible();
    await expect(addButton(page, ur.relationships.daughter)).toBeVisible();
    await expect(page.locator("[data-preview-state='ready']")).toBeAttached();
    expect(previewLanguages.length).toBeGreaterThan(0);
    expect(previewLanguages.every((language) => language === "ur")).toBe(true);
    const added = stamp({ ...kase, heirs: [...kase.heirs, son("new-son")] }, kase.revision + 1);
    api.set({ postHeir: json(201, { case: added }) });
    await addButton(page, ur.relationships.son).click();
    const label = ur.heirNumbered.replace("{heir}", ur.relationships.son).replace("{n}", "2");
    await expect(page.locator("[data-node='new-son']")).toContainText(label);
    await expect(page.locator("section[aria-labelledby='heirs-heading']").getByText(label, { exact: true }).first()).toBeVisible();
    // Urdu typography as rendered: Naskh first, line height 1.7 of the font size, card text at least 0.9rem.
    const type = await page.evaluate(() => {
      const body = getComputedStyle(document.body);
      const name = getComputedStyle(document.querySelector("[data-node] .text-node-name")!);
      return { family: body.fontFamily, ratio: parseFloat(body.lineHeight) / parseFloat(body.fontSize), name: parseFloat(name.fontSize), root: parseFloat(getComputedStyle(document.documentElement).fontSize) };
    });
    expect(type.family.startsWith('"Noto Naskh Arabic"')).toBe(true);
    expect(type.family).not.toMatch(/nastaliq|jameel/i);
    expect(type.ratio).toBeCloseTo(1.7, 2);
    expect(type.name).toBeGreaterThanOrEqual(0.9 * type.root);
    await noEmptyOrRawText(page);
  });

  test("Share preview: Beta pill and note, the Urdu agreement line, the civil-law notice and Urdu relationships with the Arabic", async ({ page, api }) => {
    await open(page, api, start());
    await expect(page.locator("[data-preview-state='ready']")).toBeAttached();
    const sheet = await openPreview(page);
    await expect(sheet.locator("h2#preview-heading")).toHaveText(ur.previewHeading);
    await hasBeta(sheet);
    await expect(sheet.locator("[data-school-agreement]")).toHaveText("چاروں سنی مسالک میں ایک ہی نتیجہ");
    await expect(sheet.locator("[data-school-agreement]")).toHaveText(presented.school_line.text);
    await expect(sheet.locator("[data-notice='civil_law']")).toHaveText(presented.notices.find((n: { code: string }) => n.code === "civil_law").text);
    await expect(sheet.getByText("Calculated under")).toHaveCount(0);
    const first = presented.rows[0].relationship;
    await expect(sheet.locator(`bdi[lang='ur'][dir='rtl']`, { hasText: first.translated.text }).first()).toBeVisible();
    const arabic = sheet.locator("bdi[lang='ar'][dir='rtl']", { hasText: first.original.text });
    await expect(arabic.first()).toBeVisible();
    // A relationship label in a Share preview <small> is at least 0.9rem in Urdu.
    const small = sheet.locator("small").first();
    await expect(small).toBeVisible();
    expect(await small.evaluate((el) => parseFloat(getComputedStyle(el).fontSize) / parseFloat(getComputedStyle(document.documentElement).fontSize))).toBeGreaterThanOrEqual(0.9);
    await noEmptyOrRawText(page);
  });

  test("Full results, the footer Beta label and the PDF download for Locale ur", async ({ page, api }) => {
    await open(page, api, start());
    const sheet = await openPreview(page);
    await sheet.getByRole("link", { name: ur.previewResultsLink }).click();
    await expect(page).toHaveURL(/\/ur\/results\//);
    await isUrdu(page);
    await expect(page.getByRole("heading", { name: messages.ur.results.heading })).toBeVisible();
    const main = page.locator("main");
    await hasBeta(main);
    await hasBeta(page.locator("footer"));
    await expect(main.locator("[data-notice='civil_law']")).toHaveText(presented.notices.find((n: { code: string }) => n.code === "civil_law").text);
    await expect(main.getByText(presented.school_line.text).first()).toBeVisible();
    await expect(main.getByText(messages.ur.results.school.split("{school}").map((part) => part.trim()).filter(Boolean)[0])).toHaveCount(0);
    await expect(main.getByText("Calculated under")).toHaveCount(0);
    await expect(main.locator("bdi[lang='ar'][dir='rtl']").first()).toBeVisible();
    await noEmptyOrRawText(page);

    api.set({ getDraftReport: (route) => route.fulfill({ status: 200, contentType: "application/pdf", body: "%PDF-1.4\n%stub\n" }) });
    const [download, request, reply] = await Promise.all([
      page.waitForEvent("download"),
      page.waitForRequest((r) => r.url().includes("/api/v1/reports/draft/")),
      page.waitForResponse((r) => r.url().includes("/api/v1/reports/draft/")),
      page.getByRole("button", { name: messages.ur.results.pdfDownload, exact: true }).click(),
    ]);
    expect(request.headers()["accept-language"]).toBe("ur");
    expect(request.headers()["accept"]).toBe("application/pdf");
    expect(reply.status()).toBe(200);
    expect(download.suggestedFilename()).toMatch(/\.pdf$/);
    await expect(page.getByRole("button", { name: messages.ur.results.pdfRetry, exact: true })).toHaveCount(0);
  });

  test("at 200% text-only zoom the tree and the results cards grow and do not clip", async ({ page, api }) => {
    await page.setViewportSize({ width: 1280, height: 900 });
    await open(page, api, start());
    await expect(page.locator("[data-node]").first()).toBeVisible();
    const nodeFit = () => page.locator("[data-node]").evaluateAll((cards) => cards.filter((card) => card.scrollHeight > card.clientHeight + 1 || card.scrollWidth > card.clientWidth + 1).map((card) => card.getAttribute("data-node")));
    expect(await nodeFit()).toEqual([]);
    await page.evaluate(() => { document.documentElement.style.fontSize = "200%"; });
    expect(await nodeFit()).toEqual([]);
    expect(await clipped(page)).toEqual([]);
    const sheet = await openPreview(page);
    await expect(sheetOf(page)).toBeVisible();
    expect(await clipped(page)).toEqual([]);
    await sheet.getByRole("link", { name: ur.previewResultsLink }).click();
    await expect(page).toHaveURL(/\/ur\/results\//);
    const region = page.locator("section[aria-labelledby=results-shares]");
    await expect(page.getByRole("heading", { name: messages.ur.results.heading })).toBeVisible();
    await page.evaluate(() => { document.documentElement.style.fontSize = ""; });
    const before = (await region.boundingBox())!.height;
    await page.evaluate(() => { document.documentElement.style.fontSize = "200%"; });
    await expect.poll(async () => (await region.boundingBox())!.height).toBeGreaterThan(before);
    expect(await clipped(page)).toEqual([]);
  });
});
