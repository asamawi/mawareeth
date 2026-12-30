// One Interview-to-PDF journey for any published Locale, on the stubbed API (Epic 18 retro A-4: one function, not a
// copy per language). It serves the Locale's presented fixtures (api/contracts/preview-presented-fixtures.<code>.json,
// the bridge's own output under translation.override(code)), so every server-presented string is the server's own.
import type { Page } from "@playwright/test";
import { readFileSync } from "node:fs";
import { join } from "node:path";

import type { Locale } from "../src/i18n/messages";
import { messages } from "../src/i18n/messages";
import { terms } from "../src/i18n/terms.generated";
import { expect, fullCase, json, sessionAnonymous, test, type Api } from "./api";
import { openPreview, sheetOf } from "./family";
import { noEmptyOrRawText } from "./journey";

export type LocaleJourney = {
  /** The registry code, the route prefix and the Accept-Language value. */
  code: Locale;
  ownName: string;
  /** The `lang` attribute of the page and of its terms. */
  languageTag: string;
  /** [term, Arabic original] of wife, son and daughter, in the order the fixture presents them. */
  pairs: readonly (readonly [string, string])[];
  /** Characters of the script that must reach the screen unchanged, typed into a name. */
  characters: string;
  /** Characters the Locale's own texts are known to use, so the catalog did not fall back to plain letters. */
  catalogCharacters?: string;
  /** A family name the body font stack must contain. */
  font?: string;
  /** The brackets round the Arabic original. */
  parentheses?: readonly [string, string];
  /** The brackets must be outside the Arabic `bdi`, so that they are not mirrored. */
  outsideParentheses?: boolean;
  /** The body must not draw a fake bold or italic. */
  noSynthesis?: boolean;
};

export function localeJourney({ code, ownName, languageTag, pairs, characters, catalogCharacters, font = "system-ui", parentheses = ["(", ")"], outsideParentheses = false, noSynthesis = false }: LocaleJourney): void {
  const text = messages[code].interview;
  const contracts = join(process.cwd(), "..", "api", "contracts");
  type Fixture = { title: string; case: Record<string, unknown>; response: Record<string, any> }; // eslint-disable-line @typescript-eslint/no-explicit-any
  const served = JSON.parse(readFileSync(join(contracts, `preview-presented-fixtures.${code}.json`), "utf8")) as { presented: Record<string, any> }; // eslint-disable-line @typescript-eslint/no-explicit-any
  const agree = (JSON.parse(readFileSync(join(contracts, "preview-fixtures.json"), "utf8")) as { fixtures: Fixture[] }).fixtures.find(
    (item) => item.title === "Agree: wife, son and daughter in every school",
  )!;
  const presented = served.presented[agree.title];
  const response = { ...agree.response, presented };
  const notice = (name: string): string => presented.notices.find((n: { code: string }) => n.code === name).text;
  // "Calculated under {school}" in full, with each School's served name: an answer all four agree on never shows it.
  const chosen = Object.values((served as unknown as { chosen: Record<string, Record<string, any>> }).chosen)[0]; // eslint-disable-line @typescript-eslint/no-explicit-any
  const schoolNames: string[] = Object.values(chosen).map((result) => result.school_line.text);
  const calculatedUnder = (template: string) => schoolNames.map((school) => template.split("{school}").join(school));
  const escaped = (value: string) => value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const exactly = (value: string) => new RegExp(`^${escaped(value)}$`);
  // The longest relationship label of the Locale, on the son's row of an answer with no table, so it is a results card.
  const longestKey = (Object.keys(terms[code]) as (keyof (typeof terms)[Locale])[])
    .filter((key) => key.startsWith("relationship."))
    .reduce((longest, key) => (terms[code][key].length > terms[code][longest].length ? key : longest), "relationship.son");
  const longest = terms[code][longestKey];
  const longestArabic = terms.ar[longestKey];
  const longResponse = {
    ...agree.response,
    table: null,
    presented: {
      ...presented,
      table: null,
      rows: presented.rows.map((row: any, index: number) => index !== 1 ? row : { // eslint-disable-line @typescript-eslint/no-explicit-any
        ...row,
        relationship: { translated: { ...row.relationship.translated, text: longest }, original: { ...row.relationship.original, text: longestArabic } },
      }),
    },
  };

  type Kase = Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any
  const stamp = (kase: Kase, revision: number): Kase => ({ ...kase, revision, snapshot: { at: revision } });
  const start = (): Kase => stamp(fullCase(agree.case) as Kase, 5);
  const son = (id: string): Kase => ({ id, relationship: "son", gender: "male", name: null, edit_options: { blocked: [], invalid: {}, room: {} } });
  const addButton = (page: Page, relationship: string) =>
    page.getByRole("button", { name: text.addRelative.replace("{relationship}", relationship), exact: true });

  /** The page is in this Locale, left to right. */
  async function isLocale(page: Page): Promise<void> {
    await expect(page.locator("html")).toHaveAttribute("lang", languageTag);
    await expect(page.locator("html")).toHaveAttribute("dir", "ltr");
  }

  /** The Beta pill and its note are in the scope, and the pill is the catalog's own word. */
  async function hasBeta(scope: ReturnType<Page["locator"]>): Promise<void> {
    const beta = scope.locator("[data-notice='locale_beta']").first();
    await expect(beta).toBeVisible();
    await expect(beta.locator("[data-badge-beta]")).toHaveText(terms[code]["basis.beta"]);
    await expect(beta).toContainText(notice("locale_beta"));
  }

  /** The element that holds the term holds its own Arabic original too, in bdi[lang=ar][dir=rtl] and in brackets. */
  async function showsPair(scope: ReturnType<Page["locator"]>, term: string, arabic: string): Promise<void> {
    const translated = scope.locator(`bdi[lang='${languageTag}'][dir='ltr']`, { hasText: exactly(term) }).first();
    await expect(translated).toBeVisible();
    const row = translated.locator("xpath=..");
    const [before, after] = parentheses;
    // The brackets may be inside the Arabic bdi or beside it; the row's text is asserted to have them either way.
    const original = outsideParentheses ? exactly(arabic) : new RegExp(`^(${escaped(before)})?${escaped(arabic)}(${escaped(after)})?$`);
    await expect(row.locator("bdi[lang='ar'][dir='rtl']", { hasText: original })).toBeVisible();
    await expect(row).toContainText(new RegExp(`${escaped(term)}\\s*${escaped(before)}${escaped(arabic)}${escaped(after)}`));
  }

  /** Each row of the family shows its own term and, beside it, its own Arabic original. */
  async function rowsShowTheirPairs(scope: ReturnType<Page["locator"]>): Promise<void> {
    expect(presented.rows.map((row: any) => [row.relationship.translated.text, row.relationship.original.text])).toEqual(pairs.map((pair) => [...pair])); // eslint-disable-line @typescript-eslint/no-explicit-any
    for (const [term, arabic] of pairs) await showsPair(scope, term, arabic);
  }

  const open = async (page: Page, api: Api, kase: Kase, served: object = response): Promise<(string | undefined)[]> => {
    const previewLanguages: (string | undefined)[] = [];
    api.set({
      session: sessionAnonymous,
      getCase: json(200, { case: kase }),
      getPreview: (route) => {
        previewLanguages.push(route.request().headers()["accept-language"]);
        return json(200, served)(route);
      },
    });
    await page.goto(`/${code}/interview/`);
    await page.getByRole("button", { name: text.resume }).click();
    await page.locator("#add-relatives-heading").waitFor();
    await isLocale(page);
    return previewLanguages;
  };

  /** No element with hidden or clipped overflow inside the tree or a results card is smaller than its content. */
  async function clipped(page: Page, selector = "main *, dialog[open] *"): Promise<string[]> {
    return page.evaluate((within) => {
      const found: string[] = [];
      for (const element of document.querySelectorAll<HTMLElement>(within)) {
        if (!element.checkVisibility() || (element.clientWidth <= 1 && element.clientHeight <= 1)) continue; // sr-only text is 1px by design
        const { overflowY, overflowX } = getComputedStyle(element);
        const hiddenX = (overflowX === "hidden" || overflowX === "clip") && element.scrollWidth > element.clientWidth + 1;
        const hiddenY = (overflowY === "hidden" || overflowY === "clip") && element.scrollHeight > element.clientHeight + 1;
        if (hiddenX || hiddenY) {
          found.push(`${element.tagName.toLowerCase()}${element.dataset.node ? `[data-node=${element.dataset.node}]` : ""} ${element.scrollWidth}x${element.scrollHeight}>${element.clientWidth}x${element.clientHeight}`);
        }
      }
      return found;
    }, selector);
  }

  /** Buttons and badges whose text is wider than their box. */
  async function spilling(page: Page): Promise<string[]> {
    return page.evaluate(() => [...document.querySelectorAll<HTMLElement>("main button, main [data-badge-beta], dialog[open] button")]
      .filter((element) => element.checkVisibility() && element.clientWidth > 1 && element.scrollWidth > element.clientWidth + 1)
      .map((element) => element.textContent ?? element.tagName));
  }

  test.describe(`${ownName} journey`, () => {
    test(`picking ${ownName} in the nav lands on /${code}/ left to right`, async ({ page, api }) => {
      api.set({ session: sessionAnonymous });
      await page.goto("/en/");
      await expect(page.locator("html")).toHaveAttribute("lang", "en");
      await page.getByRole("navigation").locator("summary").click();
      const choice = page.getByRole("navigation").getByRole("link", { name: ownName });
      await expect(choice).toHaveAttribute("lang", languageTag);
      expect((await choice.boundingBox())!.height).toBeGreaterThanOrEqual(44);
      await choice.click();
      await expect(page).toHaveURL(new RegExp(`/${code}/$`));
      await isLocale(page);
      // Django reads this cookie at `/`: it holds the code, never the language tag.
      expect((await page.context().cookies()).find((cookie) => cookie.name === "django_language")?.value).toBe(code);
      await expect(page.getByRole("navigation").locator("summary", { hasText: ownName })).toBeVisible();
      await expect(page.locator("footer [data-notice='locale_beta']")).toBeVisible();
    });

    test(`add relatives: the buttons and rows read in ${ownName}, with no empty or raw-key text`, async ({ page, api }) => {
      const kase = start();
      const previewLanguages = await open(page, api, kase);
      await expect(page.getByRole("heading", { name: text.addRelativesHeading })).toBeVisible();
      await expect(addButton(page, text.relationships.son)).toBeVisible();
      await expect(addButton(page, text.relationships.daughter)).toBeVisible();
      await expect(page.locator("[data-preview-state='ready']")).toBeAttached();
      expect(previewLanguages.length).toBeGreaterThan(0);
      expect(previewLanguages.every((language) => language === code)).toBe(true);
      const added = stamp({ ...kase, heirs: [...kase.heirs, son("new-son")] }, kase.revision + 1);
      api.set({ postHeir: json(201, { case: added }) });
      const baseline = previewLanguages.length;
      await addButton(page, text.relationships.son).click();
      const label = text.heirNumbered.replace("{heir}", text.relationships.son).replace("{n}", "2");
      await expect(page.locator("[data-node='new-son']")).toContainText(label);
      await expect(page.locator("section[aria-labelledby='heirs-heading']").getByText(label, { exact: true }).first()).toBeVisible();
      // After the add, every recorded preview request still carries the Locale.
      await expect.poll(() => previewLanguages.length).toBeGreaterThan(baseline);
      expect(previewLanguages.every((language) => language === code)).toBe(true);
      // The default left-to-right body font: no web font for this Locale.
      const type = await page.evaluate(() => {
        const body = getComputedStyle(document.body);
        return { family: body.fontFamily, synthesis: body.getPropertyValue("font-synthesis"), dir: getComputedStyle(document.documentElement).direction };
      });
      expect(type.family).toContain(font);
      if (noSynthesis) expect(type.synthesis).toBe("none");
      expect(type.dir).toBe("ltr");
      await noEmptyOrRawText(page);
    });

    test("Share preview: Beta pill and note, the agreement line, the civil-law notice and the relationships with the Arabic", async ({ page, api }) => {
      await open(page, api, start());
      await expect(page.locator("[data-preview-state='ready']")).toBeAttached();
      const sheet = await openPreview(page);
      await expect(sheet.locator("h2#preview-heading")).toHaveText(text.previewHeading);
      await hasBeta(sheet);
      await expect(sheet.locator("[data-school-agreement]")).toHaveText(terms[code]["comparison.same_in_all_schools"]);
      await expect(sheet.locator("[data-school-agreement]")).toHaveText(presented.school_line.text);
      await expect(sheet.locator("[data-notice='civil_law']")).toHaveText(notice("civil_law"));
      for (const line of calculatedUnder(text.previewSchool)) await expect(sheet.getByText(line)).toHaveCount(0);
      await rowsShowTheirPairs(sheet);
      await noEmptyOrRawText(page);
    });

    test(`Full results, the footer Beta label and the PDF download for Locale ${code}`, async ({ page, api }) => {
      const previewLanguages = await open(page, api, start());
      const sheet = await openPreview(page);
      const requestsBefore = previewLanguages.length;
      await sheet.getByRole("link", { name: text.previewResultsLink }).click();
      await expect(page).toHaveURL(new RegExp(`/${code}/results/`));
      await isLocale(page);
      await expect(page.getByRole("heading", { name: messages[code].results.heading })).toBeVisible();
      const main = page.locator("main");
      await hasBeta(main);
      await hasBeta(page.locator("footer"));
      await expect(main.locator("[data-notice='civil_law']")).toHaveText(notice("civil_law"));
      await expect(main.getByText(presented.school_line.text).first()).toBeVisible();
      for (const line of calculatedUnder(messages[code].results.school)) await expect(main.getByText(line)).toHaveCount(0);
      await rowsShowTheirPairs(main);
      await noEmptyOrRawText(page);
      // The Full-results preview request itself asked for this Locale.
      const fromResults = previewLanguages.slice(requestsBefore);
      expect(fromResults.length).toBeGreaterThan(0);
      expect(fromResults.every((language) => language === code)).toBe(true);

      api.set({ getDraftReport: (route) => route.fulfill({ status: 200, contentType: "application/pdf", body: "%PDF-1.4\n%stub\n" }) });
      const [download, request, reply] = await Promise.all([
        page.waitForEvent("download"),
        page.waitForRequest((r) => r.url().includes("/api/v1/reports/draft/")),
        page.waitForResponse((r) => r.url().includes("/api/v1/reports/draft/")),
        page.getByRole("button", { name: messages[code].results.pdfDownload, exact: true }).click(),
      ]);
      expect(request.headers()["accept-language"]).toBe(code);
      expect(request.headers()["accept"]).toBe("application/pdf");
      expect(reply.status()).toBe(200);
      expect(download.suggestedFilename()).toMatch(/\.pdf$/);
      await expect(page.getByRole("button", { name: messages[code].results.pdfRetry, exact: true })).toHaveCount(0);
    });

    test(`${characters} reach the screen unchanged`, async ({ page, api }) => {
      const kase = start();
      const name = `Name ${characters}`;
      kase.heirs[0].name = name;
      await open(page, api, kase);
      // A regular expression keeps the case; a plain string would not.
      await expect(page.locator("[data-node] bdi", { hasText: exactly(name) }).first()).toBeVisible();
      const catalog = JSON.stringify([messages[code], terms[code]]);
      for (const character of catalogCharacters ?? "") expect(catalog, character).toContain(character);
      await noEmptyOrRawText(page);
    });

    // The tree cards have a fixed height (a known deferral: see deferred-work.md, Stories 18.2 to 18.4), so at 200% zoom
    // only the results cards are asserted to grow without clipping; the tree is asserted to fit at normal size.
    test("at 200% text-only zoom the results cards grow and do not clip", async ({ page, api }) => {
      await page.setViewportSize({ width: 1280, height: 900 });
      await open(page, api, start());
      await expect(page.locator("[data-node]").first()).toBeVisible();
      const nodeFit = () => page.locator("[data-node]").evaluateAll((cards) => cards.filter((card) => card.scrollHeight > card.clientHeight + 1 || card.scrollWidth > card.clientWidth + 1).map((card) => card.getAttribute("data-node")));
      expect(await nodeFit()).toEqual([]);
      const sheet = await openPreview(page);
      await expect(sheetOf(page)).toBeVisible();
      await sheet.getByRole("link", { name: text.previewResultsLink }).click();
      await expect(page).toHaveURL(new RegExp(`/${code}/results/`));
      const region = page.locator("section[aria-labelledby=results-shares]");
      await expect(page.getByRole("heading", { name: messages[code].results.heading })).toBeVisible();
      const cards = region.locator("tbody tr, ul > li");
      await expect(cards.first()).toBeVisible();
      const before = (await region.boundingBox())!.height;
      const cardCount = await cards.count();
      expect(cardCount).toBeGreaterThan(0);
      await page.evaluate(() => { document.documentElement.style.fontSize = "200%"; });
      await expect.poll(async () => (await region.boundingBox())!.height).toBeGreaterThan(before);
      expect(await cards.count()).toBe(cardCount);
      expect(await clipped(page)).toEqual([]);
      expect(await spilling(page)).toEqual([]);
    });

    test("at 320px the Full results cards and buttons do not clip", async ({ page, api }) => {
      await page.setViewportSize({ width: 320, height: 1000 });
      await open(page, api, start());
      await page.goto(`/${code}/results/`);
      await expect(page.locator("section[aria-labelledby=results-shares]")).toBeVisible();
      await rowsShowTheirPairs(page.locator("main"));
      expect(await clipped(page)).toEqual([]);
      expect(await spilling(page)).toEqual([]);
      expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)).toBeLessThanOrEqual(0);
    });

    for (const [title, width, zoom] of [["at 200% text-only zoom", 1280, true], ["at 320px", 320, false]] as const) {
      test(`${title} a results card with the longest relationship label shows it and does not clip`, async ({ page, api }) => {
        await page.setViewportSize({ width, height: 1000 });
        await open(page, api, start(), longResponse);
        await page.goto(`/${code}/results/`);
        const region = page.locator("section[aria-labelledby=results-shares]");
        await expect(region.locator("ul > li").first()).toBeVisible();
        await expect(region.locator("table")).toHaveCount(0);
        const card = region.locator("ul > li").filter({ has: page.locator(`bdi[lang='${languageTag}']`, { hasText: exactly(longest) }) });
        await expect(card).toHaveCount(1);
        if (zoom) {
          const before = (await region.boundingBox())!.height;
          await page.evaluate(() => { document.documentElement.style.fontSize = "200%"; });
          await expect.poll(async () => (await region.boundingBox())!.height).toBeGreaterThan(before);
        }
        await showsPair(card, longest, longestArabic);
        expect(await card.evaluate((element) => [element.scrollWidth - element.clientWidth, element.scrollHeight - element.clientHeight].every((over) => over <= 1))).toBe(true);
        const box = (await card.boundingBox())!;
        const label = (await card.locator(`bdi[lang='${languageTag}']`, { hasText: exactly(longest) }).boundingBox())!;
        expect(label.x).toBeGreaterThanOrEqual(box.x - 1);
        expect(label.x + label.width).toBeLessThanOrEqual(box.x + box.width + 1);
        expect(await clipped(page, "section[aria-labelledby=results-shares] *")).toEqual([]);
        expect(await spilling(page)).toEqual([]);
      });
    }
  });
}
