// Story 12.2: the French Interview journey, on the stubbed API (runs in CI and in the epic gate).
// It mirrors the Arabic and English journeys of e2e-live/: family entry, edit, delete and Undo, Share preview,
// School choice, Full results, a refused add and a failed preview. Labels come from messages.fr. Text the
// server presents (the shared fixtures were served from another Locale) is checked by the fixture's own value.
import type { Page } from "@playwright/test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { gunzipSync } from "node:zlib";

import { messages } from "../src/i18n/messages";
import { expect, fullCase, json, sessionAnonymous, test, type Api, type Stubs } from "./api";
import { closePreview, openPreview, sheetOf } from "./family";

const fr = messages.fr.interview;
const escapeRe = (text: string): string => text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
const RAW_KEY = /^[a-z]+(\.[a-zA-Z_]+)+$/;

type Fixture = { title: string; case: Record<string, unknown>; response: Record<string, any> }; // eslint-disable-line @typescript-eslint/no-explicit-any
const contracts = join(process.cwd(), "..", "api", "contracts");
const served = JSON.parse(readFileSync(join(contracts, "preview-presented-fixtures.json"), "utf8")) as {
  presented: Record<string, unknown>;
  chosen: Record<string, Record<string, unknown>>;
};
// The shared preview fixtures as the server serves them, as interview.spec.ts loads them.
const fixtures = (JSON.parse(readFileSync(join(contracts, "preview-fixtures.json"), "utf8")) as { fixtures: Fixture[] }).fixtures.map((item) => {
  const response: Fixture["response"] = { ...item.response, presented: served.presented[item.title] };
  const chosen = served.chosen[item.title];
  if (chosen) {
    response.schools = Object.fromEntries(
      Object.entries(response.schools as Record<string, Record<string, unknown>>).map(([school, body]) => [school, { ...body, presented: chosen[school] }]),
    );
  }
  return { ...item, response };
});
const fixture = (title: string) => fixtures.find((item) => item.title === title)!;
const agree = fixture("Agree: wife, son and daughter in every school");

type Kase = Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any
const stamp = (kase: Kase, revision: number): Kase => ({ ...kase, revision, snapshot: { at: revision } });
const start = (): Kase => stamp(fullCase(agree.case) as Kase, 5);
const heirOf = (kase: Kase, relationship: string): Kase => kase.heirs.find((heir: Kase) => heir.relationship === relationship)!;
const son = (id: string): Kase => ({ id, relationship: "son", gender: "male", name: null, edit_options: { blocked: [], invalid: {}, room: {} } });
const addButton = (page: Page, relationship: string) =>
  page.getByRole("button", { name: fr.addRelative.replace("{relationship}", relationship), exact: true });

/** A restore POST body with its gzipped snapshot decoded, as interview.spec.ts reads it. */
function restoreBody(raw: string): Record<string, unknown> {
  const parsed = JSON.parse(raw) as Record<string, unknown>;
  if (typeof parsed.snapshot_gz === "string") {
    const { snapshot_gz, ...rest } = parsed;
    return { ...rest, snapshot: JSON.parse(gunzipSync(Buffer.from(snapshot_gz, "base64")).toString("utf8")) };
  }
  return parsed;
}

/** The page is French, left to right. */
async function isFrench(page: Page): Promise<void> {
  await expect(page.locator("html")).toHaveAttribute("lang", "fr");
  await expect(page.locator("html")).toHaveAttribute("dir", "ltr");
}

/**
 * No visible text in `main` (or an open sheet) is a raw message key, and no visible button, link, heading,
 * label or legend is empty. An icon-only control counts as named by its aria-label.
 */
async function noEmptyOrRawText(page: Page): Promise<void> {
  const bad = await page.evaluate((source) => {
    const rawKey = new RegExp(source);
    const found: string[] = [];
    for (const root of document.querySelectorAll("main, dialog[open]")) {
      const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
      for (let node = walker.nextNode(); node; node = walker.nextNode()) {
        const text = (node.textContent ?? "").trim();
        const element = node.parentElement;
        if (text !== "" && rawKey.test(text) && element?.checkVisibility()) found.push(`raw key: ${text}`);
        if (text !== "" && /\{[a-zA-Z_]+\}/.test(text) && element?.checkVisibility()) found.push(`placeholder: ${text}`);
      }
      for (const element of root.querySelectorAll<HTMLElement>("button, a[href], h1, h2, h3, legend, label")) {
        if (!element.checkVisibility()) continue;
        const named = (element.textContent ?? "").trim() !== "" || (element.getAttribute("aria-label") ?? "").trim() !== "" || element.hasAttribute("aria-labelledby");
        if (!named) found.push(`empty <${element.tagName.toLowerCase()}>`);
      }
    }
    return found;
  }, RAW_KEY.source);
  expect(bad).toEqual([]);
}

const open = async (page: Page, api: Api, kase: Kase, getPreview: Stubs["getPreview"] = json(200, agree.response)) => {
  api.set({ session: sessionAnonymous, getCase: json(200, { case: kase }), getPreview });
  await page.goto("/fr/interview/");
  await page.getByRole("button", { name: fr.resume }).click();
  await page.locator("#add-relatives-heading").waitFor();
  await isFrench(page);
};

test.describe("French Interview journey", () => {
  test("the Interview shows French labels, with no empty or raw-key text", async ({ page, api }) => {
    await open(page, api, start());
    await expect(page.getByRole("heading", { name: fr.addRelativesHeading })).toBeVisible();
    await expect(page.getByRole("heading", { name: fr.heirsHeading })).toBeVisible();
    await expect(addButton(page, fr.relationships.son)).toBeVisible();
    await expect(page.locator("[data-preview-state='ready']")).toBeAttached();
    await noEmptyOrRawText(page);
  });

  test("family entry: pressing an add button adds one numbered relative", async ({ page, api }) => {
    const kase = start();
    await open(page, api, kase);
    const added = stamp({ ...kase, heirs: [...kase.heirs, son("new-son")] }, kase.revision + 1);
    api.set({ postHeir: json(201, { case: added }) });
    await addButton(page, fr.relationships.son).click();
    const label = fr.heirNumbered.replace("{heir}", fr.relationships.son).replace("{n}", "2");
    await expect(page.locator("section[aria-labelledby='heirs-heading']").getByText(label, { exact: true }).first()).toBeVisible();
    await expect(page.locator("[data-node='new-son']")).toContainText(label);
    await expect(page.locator("[role='status'], [aria-live='polite']").filter({ hasText: fr.heirAdded.replace("{heir}", label) }).first()).toBeAttached();
    expect(api.heirPosts).toHaveLength(1);
    expect(JSON.parse(api.heirPosts[0].body)).toMatchObject({ relationship: "son", expected_revision: kase.revision });
    await noEmptyOrRawText(page);
  });

  test("edit: renaming a relative on the edit sheet saves the name once", async ({ page, api }) => {
    await page.setViewportSize({ width: 1280, height: 900 });
    const kase = start();
    await open(page, api, kase);
    const target = heirOf(kase, "son");
    const renamed = { ...kase, revision: kase.revision + 1, heirs: kase.heirs.map((heir: Kase) => (heir.id === target.id ? { ...heir, name: "Ali" } : heir)) };
    api.set({ putHeir: json(200, { case: renamed }) });
    const card = page.locator(`[data-node="${target.id}"]`);
    await card.focus();
    await card.press("Enter");
    const panel = page.locator("section[data-edit-sheet]");
    const name = panel.getByLabel(fr.heirNameLabel);
    await expect(name).toBeFocused();
    await expect(panel.getByRole("button", { name: fr.editClose })).toBeVisible();
    await name.fill("  Ali  ");
    await name.press("Tab");
    await expect(card).toContainText("Ali");
    await expect(name).toHaveValue("Ali");
    expect(api.heirPuts.map((body) => JSON.parse(body))).toEqual([{ case_id: kase.id, expected_revision: kase.revision, relationship: "son", name: "Ali" }]);
    await noEmptyOrRawText(page);
  });

  test("delete, then Undo restores the relative and says so", async ({ page, api }) => {
    const kase = start();
    await open(page, api, kase);
    const target = heirOf(kase, "daughter");
    const removed = stamp({ ...kase, heirs: kase.heirs.filter((heir: Kase) => heir.id !== target.id) }, kase.revision + 1);
    api.set({ deleteHeir: json(200, { case: removed }) });
    await page.locator(`[data-node="${target.id}"]`).press("Delete");
    await page.locator("[data-edit-sheet]").getByRole("button", { name: fr.heirRemoveYes }).click();
    await expect(page.locator(`[data-node="${target.id}"]`)).toHaveCount(0);
    api.set({ postRestore: json(200, { case: stamp(kase, kase.revision + 2) }) });
    await page.getByRole("button", { name: fr.undoLastChange, exact: true }).first().click();
    await expect(page.locator(`[data-node="${target.id}"]`)).toBeVisible();
    expect(api.restorePosts).toHaveLength(1);
    expect(restoreBody(api.restorePosts[0].body)).toEqual({ case_id: kase.id, expected_revision: removed.revision, snapshot: kase.snapshot });
    await expect(page.locator("[role='status'][aria-atomic='true']")).toHaveText(new RegExp(`^${escapeRe(fr.undoDone)}`));
    await noEmptyOrRawText(page);
  });

  test("the Share preview sheet is French and shows the served agreement line", async ({ page, api }) => {
    await open(page, api, start());
    await expect(page.locator("[data-preview-state='ready']")).toBeAttached();
    const sheet = await openPreview(page);
    await expect(sheet.locator("h2#preview-heading")).toHaveText(fr.previewHeading);
    // The agreement line is the server's own text, from the fixture.
    await expect(sheet.locator("[data-school-agreement]")).toHaveText(agree.response.presented.school_line.text);
    await expect(sheet.locator("ul > li").first()).toBeVisible();
    await expect(sheet.getByRole("link", { name: fr.previewResultsLink })).toBeVisible();
    await expect(sheet.getByRole("button", { name: fr.editClose, exact: true })).toBeVisible();
    await noEmptyOrRawText(page);
    await closePreview(page, "fr");
  });

  test("School choice on the Differ fixture, then Full results names the chosen School", async ({ page, api }) => {
    const differ = fixture("Differ: grandfather and full brother");
    const stored = fullCase(differ.case, { madhab: "hanafi" });
    let chosen = false;
    await open(page, api, fullCase(differ.case) as Kase, (route) => json(200, chosen ? differ.response.schools.hanafi : differ.response)(route));
    api.set({
      getCase: (route) => json(200, { case: chosen ? stored : fullCase(differ.case) })(route),
      patchCase: (route) => {
        chosen = true;
        return json(200, { case: stored })(route);
      },
    });
    const sheet = await openPreview(page);
    const choice = sheet.locator("[data-school-choice]");
    await expect(choice.getByText(fr.schoolsDiffer)).toBeVisible();
    await expect(choice.getByText(fr.schoolsDifferBecause)).toBeVisible();
    // The rules are the server's own labels.
    for (const rule of differ.response.rules) await expect(choice.getByText(rule.label, { exact: true })).toBeVisible();
    const group = sheet.getByRole("radiogroup", { name: fr.chooseSchool });
    await expect(group.getByRole("radio")).toHaveCount(4);
    await expect(group.getByRole("radio", { name: fr.madhabs.jafari.name })).toHaveCount(0);
    await sheet.getByRole("button", { name: fr.madhabContinue }).click();
    await expect(choice.getByRole("alert")).toHaveText(fr.chooseSchool);
    expect(api.casePatches).toHaveLength(0);
    await noEmptyOrRawText(page);
    await group.getByRole("radio", { name: fr.madhabs.hanafi.name }).check();
    await sheet.getByRole("button", { name: fr.madhabContinue }).click();
    await expect(page.getByText(`${fr.madhabLabel} :`).or(page.getByText(`${fr.madhabLabel}:`)).first()).toBeVisible();
    expect(api.casePatches).toHaveLength(1);
    expect(JSON.parse(api.casePatches[0].body)).toEqual({ madhab: "hanafi", case_id: differ.case.id, expected_revision: 1 });
    const chosenPresented = differ.response.schools.hanafi.presented;
    await expect(sheet.getByText(fr.previewSchool.split("{school}").join(chosenPresented.school_line.text))).toBeVisible();
    // Full results names the same School and lists the relative the School blocks.
    await sheet.getByRole("link", { name: fr.previewResultsLink }).click();
    await expect(page).toHaveURL(/\/fr\/results\//);
    await isFrench(page);
    await expect(page.getByRole("heading", { name: messages.fr.results.heading })).toBeVisible();
    await expect(page.getByText(messages.fr.results.school.split("{school}").join(chosenPresented.school_line.text))).toBeVisible();
    await expect(page.getByText(chosenPresented.rows[1].relationship.translated.text).first()).toBeVisible();
    await noEmptyOrRawText(page);
  });

  test("a refused add shows the 50-relative limit in French and leaves the family unchanged", async ({ page, api }) => {
    const kase = start();
    await open(page, api, kase);
    const nodes = page.locator("[data-node]");
    const rows = page.locator("section[aria-labelledby='heirs-heading'] ul > li:visible");
    await expect(nodes).toHaveCount(kase.heirs.length + 1);
    const nodeIds = () => nodes.evaluateAll((cards) => cards.map((card) => card.getAttribute("data-node")));
    const beforeNodes = await nodeIds();
    const beforeRows = await rows.allInnerTexts();
    api.set({ postHeir: json(400, { detail: "Invalid input.", errors: { heirs: "limit" } }) });
    await addButton(page, fr.relationships.son).click();
    await expect(page.getByRole("alert").filter({ hasText: fr.fieldErrors.heirs.limit }).first()).toBeVisible();
    expect(api.heirPosts).toHaveLength(1);
    expect(await nodeIds()).toEqual(beforeNodes);
    expect(await rows.allInnerTexts()).toEqual(beforeRows);
    await expect(page.locator("[data-undo-toast]")).toHaveCount(0);
    await expect(page.locator("[role='status']").filter({ hasText: fr.heirAdded.split("{heir}")[0].trim() })).toHaveCount(0);
    await noEmptyOrRawText(page);
  });

  test("a failed preview says so in French, keeps the family listed and can be retried", async ({ page, api }) => {
    const kase = start();
    await open(page, api, kase, json(500, {}));
    await expect(page.locator("[data-preview-state]")).toHaveAttribute("data-preview-state", "error", { timeout: 15000 });
    const bar = page.locator("[data-summary-bar]");
    await expect(bar.locator("[data-summary-text]")).toHaveText(fr.previewFailed);
    // The family is still there, in the tree and in the Heirs list.
    await expect(page.locator("[data-node]")).toHaveCount(kase.heirs.length + 1);
    await expect(page.locator("section[aria-labelledby='heirs-heading'] ul > li:visible")).toHaveCount(kase.heirs.length + 1);
    await noEmptyOrRawText(page);
    api.set({ getPreview: json(200, agree.response) });
    await bar.getByRole("button", { name: fr.previewRetry }).click();
    await expect(page.locator("[data-preview-state]")).toHaveAttribute("data-preview-state", "ready");
    await expect(sheetOf(page)).toBeHidden();
  });
});
