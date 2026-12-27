import AxeBuilder from "@axe-core/playwright";
import type { Page } from "@playwright/test";
import { readFileSync } from "node:fs";
import { join } from "node:path";

import { messages } from "../src/i18n/messages";
import { openPreview } from "./family";
import { expect, fullCase, json, sessionAnonymous, test } from "./api";

type Fixture = { title: string; case: Record<string, unknown>; response: Record<string, unknown> };
const contracts = join(process.cwd(), "..", "api", "contracts");
const fixtures = (JSON.parse(readFileSync(join(contracts, "preview-fixtures.json"), "utf8")) as { fixtures: Fixture[] }).fixtures;
const presented = (JSON.parse(readFileSync(join(contracts, "preview-presented-fixtures.json"), "utf8")) as { presented: Record<string, unknown> }).presented;
const agree = fixtures.find((item) => item.title === "Agree: wife, son and daughter in every school")!;
const answer = presented[agree.title] as {
  notices: { code: string; text: string }[]; school_line: { text: string }; rows: { person: string; share: { text: string } }[];
};
const preview = { ...agree.response, presented: answer };
const redeemed = () => fullCase(agree.case, { revision: 2 });
const TOKEN = "t".repeat(43);

async function serious(page: Page) {
  const { violations } = await new AxeBuilder({ page }).analyze();
  return violations
    .filter((violation) => violation.impact === "serious" || violation.impact === "critical")
    .map((violation) => `${violation.id} (${violation.impact}): ${violation.nodes.map((node) => node.target.join(" ")).join(", ")}`);
}

for (const locale of ["en", "ar"] as const) {
  const text = messages[locale];
  const ready = json(200, { status: "ready", locale, expires_at: "2027-01-03T00:00:00Z" });

  test.describe(`Prefilled link in ${locale}`, () => {
    test("asks before replacing a case, then opens the Interview on the new one", async ({ page, api }) => {
      let asked = false;
      api.set({
        session: sessionAnonymous,
        postPrefill: ready,
        postPrefillRedeem: (route) => {
          const reply = asked
            ? json(200, { case: redeemed(), locale })
            : json(409, { error: "case_exists", case_id: "old", revision: 4 });
          asked = true;
          return reply(route);
        },
        getCase: json(200, { case: redeemed() }),
        getPreview: json(200, preview),
        getPresets: json(200, { choices: [] }),
      });
      await page.goto(`/${locale}/open/#${TOKEN}`);
      const open = page.getByRole("button", { name: text.prefill.open, exact: true });
      await expect(open).toBeVisible();
      await expect(page).toHaveURL(new RegExp(`/${locale}/open/$`));
      expect(api.prefillRedeemPosts).toEqual([]);
      expect(await serious(page)).toEqual([]);

      await open.click();
      const keep = page.getByRole("button", { name: text.interview.startOverNo, exact: true });
      await expect(keep).toBeFocused();
      expect(await serious(page)).toEqual([]);

      await page.getByRole("button", { name: text.prefill.replaceYes, exact: true }).click();
      await expect(page).toHaveURL(new RegExp(`/${locale}/interview/$`));
      await expect(page.getByRole("heading", { name: text.interview.started, exact: true })).toBeVisible();
      expect(JSON.parse(api.prefillRedeemPosts[1])).toEqual({ token: TOKEN, replace: true, case_id: "old", revision: 4 });

      // The family, the shares, the notice and the agreement of the answer, and the way to the draft PDF.
      for (const { person } of answer.rows) await expect(page.locator(`[data-tree] [data-node="${person}"]`)).toBeVisible();
      await page.locator("[data-preview-state='ready']").waitFor({ state: "attached" });
      const sheet = await openPreview(page);
      await expect(sheet.locator("[data-notice='disclaimer']")).toHaveText(answer.notices.find((n) => n.code === "disclaimer")!.text);
      await expect(sheet.locator("[data-school-agreement]")).toHaveText(answer.school_line.text);
      const rows = sheet.getByRole("list", { name: text.interview.previewHeading }).getByRole("listitem");
      await expect(rows).toHaveCount(answer.rows.length);
      for (const [i, row] of answer.rows.entries()) await expect(rows.nth(i)).toContainText(row.share.text);
      await sheet.getByRole("link", { name: text.interview.previewResultsLink }).click();
      await expect(page).toHaveURL(new RegExp(`/${locale}/results/$`));
      api.set({ getDraftReport: (route) => route.fulfill({ status: 200, contentType: "application/pdf", body: "%PDF-1.4\n%stub\n" }) });
      const download = page.waitForEvent("download");
      await page.getByRole("button", { name: text.results.pdfDownload, exact: true }).click();
      expect((await download).suggestedFilename()).toMatch(/\.pdf$/);
    });

    test("opens the Interview in the language of the calculation", async ({ page, api }) => {
      const other = locale === "en" ? "ar" : "en";
      api.set({
        session: sessionAnonymous,
        postPrefill: json(200, { status: "ready", locale: other, expires_at: "2027-01-03T00:00:00Z" }),
        postPrefillRedeem: json(200, { case: redeemed(), locale: other }),
        getCase: json(200, { case: redeemed() }),
        getPreview: json(200, preview),
        getPresets: json(200, { choices: [] }),
      });
      await page.goto(`/${locale}/open/#${TOKEN}`);
      await page.getByRole("button", { name: text.prefill.open, exact: true }).click();
      await expect(page).toHaveURL(new RegExp(`/${other}/interview/$`));
      await expect(page.getByRole("heading", { name: messages[other].interview.started, exact: true })).toBeVisible();
    });

    test("an unusable link shows the expired state with one action", async ({ page, api }) => {
      api.set({ session: sessionAnonymous, postPrefill: json(410, { error: "used" }) });
      await page.goto(`/${locale}/open/#${TOKEN}`);
      await expect(page.getByRole("heading", { name: text.interview.expiredTitle })).toBeVisible();
      await expect(page.locator("main")).toContainText(text.prefill.expiredBody);
      await expect(page.locator("main button, main a")).toHaveCount(1);
      expect(await serious(page)).toEqual([]);
    });
  });
}
