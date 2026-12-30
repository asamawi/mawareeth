import type { Locator, Page } from "@playwright/test";
import { readFileSync } from "node:fs";
import { join } from "node:path";

import { parsePresentedResult } from "../src/contracts/presented";
import { parsePreview } from "../src/api/case";
import { messages } from "../src/i18n/messages";
import { fullCase, json, sessionAnonymous, slimPreview, type Api } from "./api";

type Fixture = { title: string; case: Record<string, unknown>; response: Record<string, unknown> };
const contracts = join(process.cwd(), "..", "api", "contracts");
const served = JSON.parse(readFileSync(join(contracts, "preview-presented-fixtures.json"), "utf8")) as {
  presented: Record<string, unknown>;
};
const servedUrdu = JSON.parse(readFileSync(join(contracts, "preview-presented-fixtures.ur.json"), "utf8")) as { presented: Record<string, unknown> };
const servedHindi = JSON.parse(readFileSync(join(contracts, "preview-presented-fixtures.hi.json"), "utf8")) as { presented: Record<string, unknown> };
const servedIndonesian = JSON.parse(readFileSync(join(contracts, "preview-presented-fixtures.id.json"), "utf8")) as { presented: Record<string, unknown> };
const servedMalay = JSON.parse(readFileSync(join(contracts, "preview-presented-fixtures.ms.json"), "utf8")) as { presented: Record<string, unknown> };
const servedTurkish = JSON.parse(readFileSync(join(contracts, "preview-presented-fixtures.tr.json"), "utf8")) as { presented: Record<string, unknown> };
const servedGerman = JSON.parse(readFileSync(join(contracts, "preview-presented-fixtures.de.json"), "utf8")) as { presented: Record<string, unknown> };
const servedSpanish = JSON.parse(readFileSync(join(contracts, "preview-presented-fixtures.es.json"), "utf8")) as { presented: Record<string, unknown> };
const servedItalian = JSON.parse(readFileSync(join(contracts, "preview-presented-fixtures.it.json"), "utf8")) as { presented: Record<string, unknown> };
const servedChinese = JSON.parse(readFileSync(join(contracts, "preview-presented-fixtures.zh.json"), "utf8")) as { presented: Record<string, unknown> };
const servedByLocale: Partial<Record<string, { presented: Record<string, unknown> }>> = { ur: servedUrdu, hi: servedHindi, id: servedIndonesian, ms: servedMalay, tr: servedTurkish, de: servedGerman, es: servedSpanish, it: servedItalian, zh: servedChinese };
const agree = (JSON.parse(readFileSync(join(contracts, "preview-fixtures.json"), "utf8")) as { fixtures: Fixture[] }).fixtures.find(
  (item) => item.title === "Agree: wife, son and daughter in every school",
)!;

/** Opens the heirs screen: a saved deceased with heirs, resumed from an existing case. */
export async function openHeirsScreen(page: Page, api: Api, locale: "en" | "ar" | "fr" | "ur" | "hi" | "id" | "ms" | "tr" | "de" | "es" | "it" | "zh"): Promise<void> {
  api.set({
    session: sessionAnonymous,
    getCase: json(200, { case: fullCase(agree.case) }),
    getPreview: json(200, { ...agree.response, presented: (servedByLocale[locale] ?? served).presented[agree.title] }),
  });
  await page.goto(`/${locale}/interview/`);
  await page.getByRole("button", { name: messages[locale].interview.resume }).click();
  await page.locator("section[aria-labelledby='add-relatives-heading']").waitFor();
  // The accepted calculation is on the root's signal; the summary bar and sheet (story 11.3) draw from it.
  await page.locator("[data-preview-state='ready']").waitFor();
}

/** The Share preview's modal sheet (the only place its body is drawn). */
export const sheetOf = (page: Page): Locator => page.locator("dialog[data-summary-sheet]");

/**
 * Waits for the sheet's slide-up and scrim fade to finish. Until then the sheet is part-transparent, so
 * an axe contrast check run mid-fade measures blended colours and fails at random under load.
 */
export async function settleSheet(sheet: Locator): Promise<void> {
  await sheet.evaluate((el) => Promise.all(el.getAnimations({ subtree: true }).map((animation) => animation.finished)));
}

/** Opens the Share preview sheet from the summary bar's chevron and waits for its heading and open animation. */
export async function openPreview(page: Page): Promise<Locator> {
  await page.locator("[data-summary-expand]").click();
  const sheet = sheetOf(page);
  await sheet.locator("h2#preview-heading").waitFor();
  await settleSheet(sheet);
  return sheet;
}

/** Opens the sheet from whichever opener is visible: the bar's chevron, or the compact-landscape in-flow button. */
export async function openPreviewAnywhere(page: Page): Promise<Locator> {
  await page.locator("[data-summary-expand]:visible, [data-summary-open]:visible").first().click();
  const sheet = sheetOf(page);
  await sheet.locator("h2#preview-heading").waitFor();
  await settleSheet(sheet);
  return sheet;
}

/** Closes the sheet with its Close button; focus returns to the chevron. */
export async function closePreview(page: Page, locale: "en" | "ar" | "fr" | "ur" | "hi" | "id" | "ms" | "tr" | "de" | "es" | "it" | "zh" = "en"): Promise<void> {
  await sheetOf(page).getByRole("button", { name: messages[locale].interview.editClose, exact: true }).click();
  await sheetOf(page).waitFor({ state: "hidden" });
}

/** Shared lineage and blocked-evidence fixture, validated by the production readers. */
export function lineageFixture() {
  const fixtures = (JSON.parse(readFileSync(join(contracts, "preview-fixtures.json"), "utf8")) as { fixtures: Fixture[] }).fixtures;
  const layered = structuredClone(fixtures.find(f => f.title === "Layered three under hanafi")!);
  const blocked = parsePresentedResult(served.presented["Grandfather and brother under Hanafi"]);
  const presented = parsePresentedResult(served.presented[layered.title]);
  const evidence = blocked.evidence[0].heirs.find(h => h.rule.code === "blocked")!;
  presented.evidence[0].heirs = presented.evidence[0].heirs.map(h => h.person === "s2" ? { ...structuredClone(evidence), person: "s2" } : h);
  const grandchild = (value: unknown): void => {
    if (!value || typeof value !== "object") return;
    if (Array.isArray(value)) { value.forEach(grandchild); return; }
    const row = value as Record<string, unknown>;
    if ((row.id === "s2" || row.heir === "s2") && row.relationship === "son") row.relationship = "son_of_son";
    Object.values(row).forEach(grandchild);
  };
  grandchild(layered.case); grandchild(layered.response); grandchild(presented);
  parsePresentedResult(presented);
  const response = { ...layered.response, presented };
  if (!parsePreview(Object.fromEntries(Object.entries(slimPreview(response) as Row).filter(([key]) => key !== "revision")))) throw new Error("Lineage preview fixture failed parsePreview");
  const options = { blocked: [], invalid: {}, room: {} };
  const deaths = (layered.case.deaths as Record<string, unknown>[]).map(d => ({ ...d, heir_options: options, heirs: (d.heirs as Record<string, unknown>[]).map(h => ({ ...h, edit_options: options })) }));
  return { kase: fullCase(layered.case, {
    deaths,
    persons: [
      { id: "before", relationship: "son", gender: "male", name: null, status: "died_before_or_with", death_order: null },
      { id: "s2", relationship: "son_of_son", gender: "male", name: null, status: "alive", death_order: null },
    ],
    edges: [{ kind: "parent_of", from: "before", to: "s2" }], placement: {},
  }), response };
}
export async function openCanvasFixture(page: Page, api: Api, locale: "en" | "ar" | "fr" | "ur" | "hi" | "id" | "ms" | "tr" | "de" | "es" | "it" | "zh", kind: "lineage" | "empty" | "many" = "lineage") {
  const fixture = lineageFixture();
  const options = { blocked: [], invalid: {}, room: {} };
  const kase = kind === "lineage" ? fixture.kase : fullCase(agree.case, {
    deaths: [],
    heirs: kind === "empty" ? [] : Array.from({ length: 50 }, (_, i) => ({ id: `many${i}`, relationship: "son", gender: "male", name: null, edit_options: options })),
    placement: { root: [{ relationship: "father", link: "parent", blocked: false }, { relationship: "wife", link: "spouse", blocked: false }] },
  });
  api.set({ session: sessionAnonymous, getCase: json(200, { case: kase }), getPreview: json(200, kind === "lineage" ? fixture.response : { status: "not_ready" }) });
  await page.goto(`/${locale}/interview/`);
  await page.getByRole("button", { name: messages[locale].interview.resume }).click();
  await page.locator("section[data-tree] [data-tree-area]").waitFor();
  if (kind === "lineage") await page.locator('[data-node="s2"][data-state="blocked"]').waitFor();
}

type Row = Record<string, unknown>;

/**
 * The server's own answer for a Case of 50 Heirs (wide and deep lineage, long Arabic and English
 * names, a blocked grandchild, a person who died before, two later estates) and its Share preview.
 * `api/test_fifty_heir_fixture.py` builds and checks it; every name is made up.
 */
export function fiftyHeirFixture() {
  const data = JSON.parse(readFileSync(join(process.cwd(), "e2e", "fixtures", "fifty-heirs.json"), "utf8")) as { case: Row; preview: Row };
  const kase = data.case, response = data.preview;
  // The fixture is the server's own served body, so it parses as served: only the revision is stripped, as fetchPreview does.
  if (!parsePreview(Object.fromEntries(Object.entries(response).filter(([key]) => key !== "revision")))) throw new Error("Fifty-heir preview fixture failed parsePreview");
  const heirs = kase.heirs as Row[], deaths = kase.deaths as Row[];
  const dead = new Set(deaths.map(d => d.heir_id));
  const parents = new Set((kase.edges as Row[]).flatMap(e => [e.from, e.to]));
  // People with a plain card: alive, no estate of their own, no lineage links.
  const plain = heirs.filter(h => h.relationship === "son" && !dead.has(h.id) && !parents.has(h.id) && !h.same_as).map(h => h.id as string);
  const first = deaths[0].heirs as Row[];
  return {
    kase, response,
    /** A leaf child to edit, one to remove, one to mark as died later. */
    ids: { edit: plain[0], remove: plain[1], later: plain[2], estate: deaths[0].heir_id as string, estateHeir: first.find(h => !h.same_as && !dead.has(h.id))!.id as string },
  };
}

/** Opens the 50-Heir Case with the summary bar showing its ready preview. */
export async function openFiftyHeirs(page: Page, api: Api, locale: "en" | "ar" | "fr" | "ur" | "hi" | "id" | "ms" | "tr" | "de" | "es" | "it" | "zh", kase?: Record<string, unknown>) {
  const fixture = fiftyHeirFixture();
  api.set({ session: sessionAnonymous, getCase: json(200, { case: kase ?? fixture.kase }), getPreview: json(200, fixture.response) });
  await page.goto(`/${locale}/interview/`);
  await page.getByRole("button", { name: messages[locale].interview.resume }).click();
  await page.locator("section[data-tree] [data-tree-area]").waitFor();
  // A changed Case no longer matches the served preview's family, so only the served Case is ready.
  if (!kase) await page.locator("[data-preview-state='ready']").waitFor();
  return fixture;
}
