// Story 18.3: the Hindi journey, left to right, on the stubbed API. It serves the Hindi presented
// fixtures (api/contracts/preview-presented-fixtures.hi.json, the bridge's own output under translation.override('hi')),
// so every server-presented string is the Hindi the server makes. Labels come from messages.hi.
import type { Page } from "@playwright/test";
import { readFileSync } from "node:fs";
import { join } from "node:path";

import { terms } from "../src/i18n/catalog.generated";
import { messages } from "../src/i18n/messages";
import { expect, fullCase, json, sessionAnonymous, test, type Api } from "./api";
import { openPreview, sheetOf } from "./family";
import { noEmptyOrRawText } from "./journey";

const hi = messages.hi.interview;
const contracts = join(process.cwd(), "..", "api", "contracts");
type Fixture = { title: string; case: Record<string, unknown>; response: Record<string, any> }; // eslint-disable-line @typescript-eslint/no-explicit-any
const served = JSON.parse(readFileSync(join(contracts, "preview-presented-fixtures.hi.json"), "utf8")) as { presented: Record<string, any> }; // eslint-disable-line @typescript-eslint/no-explicit-any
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
  page.getByRole("button", { name: hi.addRelative.replace("{relationship}", relationship), exact: true });

/** The page is Hindi, left to right. */
async function isHindi(page: Page): Promise<void> {
  await expect(page.locator("html")).toHaveAttribute("lang", "hi");
  await expect(page.locator("html")).toHaveAttribute("dir", "ltr");
}

/** The Beta pill and its note are in the scope, and the pill is the catalog's own word. */
async function hasBeta(scope: ReturnType<Page["locator"]>): Promise<void> {
  const beta = scope.locator("[data-notice='locale_beta']").first();
  await expect(beta).toBeVisible();
  await expect(beta.locator("[data-badge-beta]")).toHaveText(terms.hi["basis.beta"]);
  await expect(beta).toContainText(presented.notices.find((n: { code: string }) => n.code === "locale_beta").text);
}

const PAIRS = [["पत्नी", "زوجة"], ["बेटा", "ابن"], ["बेटी", "بنت"]] as const;

/** Each row of the family shows its own Hindi term and, beside it, its own Arabic original in bdi[lang=ar][dir=rtl]. */
async function rowsShowTheirPairs(scope: ReturnType<Page["locator"]>): Promise<void> {
  expect(presented.rows.map((row: any) => [row.relationship.translated.text, row.relationship.original.text])).toEqual(PAIRS.map((pair) => [...pair])); // eslint-disable-line @typescript-eslint/no-explicit-any
  for (const [term, arabic] of PAIRS) {
    const hindi = scope.locator("bdi[lang='hi'][dir='ltr']", { hasText: term }).first();
    await expect(hindi).toBeVisible();
    await expect(hindi.locator("xpath=..").locator("bdi[lang='ar'][dir='rtl']", { hasText: arabic }).first()).toBeVisible();
  }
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
  await page.goto("/hi/interview/");
  await page.getByRole("button", { name: hi.resume }).click();
  await page.locator("#add-relatives-heading").waitFor();
  await isHindi(page);
};

/** No element with hidden or clipped overflow inside the tree or a results card is smaller than its content. */
async function clipped(page: Page): Promise<string[]> {
  return page.evaluate(() => {
    const found: string[] = [];
    for (const element of document.querySelectorAll<HTMLElement>("main *, dialog[open] *")) {
      if (!element.checkVisibility() || (element.clientWidth <= 1 && element.clientHeight <= 1)) continue; // sr-only text is 1px by design
      const { overflowY, overflowX } = getComputedStyle(element);
      const hiddenX = (overflowX === "hidden" || overflowX === "clip") && element.scrollWidth > element.clientWidth + 1;
      const hiddenY = (overflowY === "hidden" || overflowY === "clip") && element.scrollHeight > element.clientHeight + 1;
      if (hiddenX || hiddenY) {
        found.push(`${element.tagName.toLowerCase()}${element.dataset.node ? `[data-node=${element.dataset.node}]` : ""} ${element.scrollWidth}x${element.scrollHeight}>${element.clientWidth}x${element.clientHeight}`);
      }
    }
    return found;
  });
}

test.describe("Hindi journey", () => {
  test("picking हिन्दी in the nav lands on /hi/ left to right", async ({ page, api }) => {
    api.set({ session: sessionAnonymous });
    await page.goto("/en/");
    await expect(page.locator("html")).toHaveAttribute("lang", "en");
    await page.getByRole("navigation").locator("summary").click();
    const choice = page.getByRole("navigation").getByRole("link", { name: "हिन्दी" });
    await expect(choice).toHaveAttribute("lang", "hi");
    await choice.click();
    await expect(page).toHaveURL(/\/hi\/$/);
    await isHindi(page);
    await expect(page.getByRole("navigation").locator("summary", { hasText: "हिन्दी" })).toBeVisible();
    await expect(page.locator("footer [data-notice='locale_beta']")).toBeVisible();
  });

  test("add relatives: the buttons and rows read in Hindi, with no empty or raw-key text", async ({ page, api }) => {
    const kase = start();
    await open(page, api, kase);
    await expect(page.getByRole("heading", { name: hi.addRelativesHeading })).toBeVisible();
    await expect(addButton(page, hi.relationships.son)).toBeVisible();
    await expect(addButton(page, hi.relationships.daughter)).toBeVisible();
    await expect(page.locator("[data-preview-state='ready']")).toBeAttached();
    expect(previewLanguages.length).toBeGreaterThan(0);
    expect(previewLanguages.every((language) => language === "hi")).toBe(true);
    const added = stamp({ ...kase, heirs: [...kase.heirs, son("new-son")] }, kase.revision + 1);
    api.set({ postHeir: json(201, { case: added }) });
    await addButton(page, hi.relationships.son).click();
    const label = hi.heirNumbered.replace("{heir}", hi.relationships.son).replace("{n}", "2");
    await expect(page.locator("[data-node='new-son']")).toContainText(label);
    await expect(page.locator("section[aria-labelledby='heirs-heading']").getByText(label, { exact: true }).first()).toBeVisible();
    // Hindi typography as rendered: Devanagari first, line height at least 1.6 of the font size (stacked marks), no synthesis.
    const type = await page.evaluate(() => {
      const body = getComputedStyle(document.body);
      return { family: body.fontFamily, ratio: parseFloat(body.lineHeight) / parseFloat(body.fontSize), synthesis: body.fontSynthesis };
    });
    expect(type.family.startsWith('"Noto Sans Devanagari"')).toBe(true);
    expect(type.ratio).toBeGreaterThanOrEqual(1.6 - 0.001);
    expect(type.synthesis).toBe("none");
    await noEmptyOrRawText(page);
  });

  test("Share preview: Beta pill and note, the Hindi agreement line, the civil-law notice and Hindi relationships with the Arabic", async ({ page, api }) => {
    await open(page, api, start());
    await expect(page.locator("[data-preview-state='ready']")).toBeAttached();
    const sheet = await openPreview(page);
    await expect(sheet.locator("h2#preview-heading")).toHaveText(hi.previewHeading);
    await hasBeta(sheet);
    await expect(sheet.locator("[data-school-agreement]")).toHaveText("चारों सुन्नी मसलकों में एक ही परिणाम");
    await expect(sheet.locator("[data-school-agreement]")).toHaveText(presented.school_line.text);
    await expect(sheet.locator("[data-notice='civil_law']")).toHaveText(presented.notices.find((n: { code: string }) => n.code === "civil_law").text);
    await expect(sheet.getByText("Calculated under")).toHaveCount(0);
    await rowsShowTheirPairs(sheet);
    await noEmptyOrRawText(page);
  });

  test("Full results, the footer Beta label and the PDF download for Locale hi", async ({ page, api }) => {
    await open(page, api, start());
    const sheet = await openPreview(page);
    const requestsBefore = previewLanguages.length;
    await sheet.getByRole("link", { name: hi.previewResultsLink }).click();
    await expect(page).toHaveURL(/\/hi\/results\//);
    await isHindi(page);
    await expect(page.getByRole("heading", { name: messages.hi.results.heading })).toBeVisible();
    const main = page.locator("main");
    await hasBeta(main);
    await hasBeta(page.locator("footer"));
    await expect(main.locator("[data-notice='civil_law']")).toHaveText(presented.notices.find((n: { code: string }) => n.code === "civil_law").text);
    await expect(main.getByText(presented.school_line.text).first()).toBeVisible();
    await expect(main.getByText("Calculated under")).toHaveCount(0);
    await expect(main.getByText(messages.hi.results.school.split("{school}").map((part) => part.trim()).filter(Boolean)[0])).toHaveCount(0);
    await rowsShowTheirPairs(main);
    await noEmptyOrRawText(page);
    // The Full-results preview request itself asked for Hindi.
    const fromResults = previewLanguages.slice(requestsBefore);
    expect(fromResults.length).toBeGreaterThan(0);
    expect(fromResults.every((language) => language === "hi")).toBe(true);

    api.set({ getDraftReport: (route) => route.fulfill({ status: 200, contentType: "application/pdf", body: "%PDF-1.4\n%stub\n" }) });
    const [download, request, reply] = await Promise.all([
      page.waitForEvent("download"),
      page.waitForRequest((r) => r.url().includes("/api/v1/reports/draft/")),
      page.waitForResponse((r) => r.url().includes("/api/v1/reports/draft/")),
      page.getByRole("button", { name: messages.hi.results.pdfDownload, exact: true }).click(),
    ]);
    expect(request.headers()["accept-language"]).toBe("hi");
    expect(request.headers()["accept"]).toBe("application/pdf");
    expect(reply.status()).toBe(200);
    expect(download.suggestedFilename()).toMatch(/\.pdf$/);
    await expect(page.getByRole("button", { name: messages.hi.results.pdfRetry, exact: true })).toHaveCount(0);
  });

  test("at 200% text-only zoom the tree and the results cards grow and do not clip", async ({ page, api }) => {
    await page.setViewportSize({ width: 1280, height: 900 });
    await open(page, api, start());
    await expect(page.locator("[data-node]").first()).toBeVisible();
    const nodeFit = () => page.locator("[data-node]").evaluateAll((cards) => cards.filter((card) => card.scrollHeight > card.clientHeight + 1 || card.scrollWidth > card.clientWidth + 1).map((card) => card.getAttribute("data-node")));
    expect(await nodeFit()).toEqual([]);
    const nodeCount = await page.locator("[data-node]").count();
    expect(nodeCount).toBeGreaterThan(0);
    await page.evaluate(() => { document.documentElement.style.fontSize = "200%"; });
    expect(await page.locator("[data-node]").count()).toBe(nodeCount);
    expect(await nodeFit()).toEqual([]);
    expect(await clipped(page)).toEqual([]);
    const sheet = await openPreview(page);
    await expect(sheetOf(page)).toBeVisible();
    expect(await clipped(page)).toEqual([]);
    await sheet.getByRole("link", { name: hi.previewResultsLink }).click();
    await expect(page).toHaveURL(/\/hi\/results\//);
    const region = page.locator("section[aria-labelledby=results-shares]");
    await expect(page.getByRole("heading", { name: messages.hi.results.heading })).toBeVisible();
    await page.evaluate(() => { document.documentElement.style.fontSize = ""; });
    const before = (await region.boundingBox())!.height;
    await page.evaluate(() => { document.documentElement.style.fontSize = "200%"; });
    await expect.poll(async () => (await region.boundingBox())!.height).toBeGreaterThan(before);
    expect(await clipped(page)).toEqual([]);
  });
});
