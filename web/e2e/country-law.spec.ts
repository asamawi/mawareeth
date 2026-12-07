import AxeBuilder from "@axe-core/playwright";
import type { Page } from "@playwright/test";
import { readFileSync } from "node:fs";
import { join } from "node:path";

import { messages } from "../src/i18n/messages";
import { expect, fullCase, json, sessionAuthenticated, test } from "./api";

const fixtures = JSON.parse(readFileSync(join(process.cwd(), "..", "api", "contracts", "preview-fixtures.json"), "utf8")) as {
  fixtures: { title: string; case: Record<string, unknown>; response: Record<string, unknown> }[];
};
const served = JSON.parse(readFileSync(join(process.cwd(), "..", "api", "contracts", "preview-presented-fixtures.json"), "utf8")) as { presented: Record<string, unknown> };
const agree = fixtures.fixtures.find((item) => item.title === "Agree: wife, son and daughter in every school")!;
const agreeResponse = { ...agree.response, presented: served.presented[agree.title] };

const PIN = { kind: "country", preset_id: "zz", preset_version: "2026-01-01" };
const ZZ = { preset_id: "zz", preset_version: "2026-01-01", name: "Zedland", version_label: "January 1, 2026", beta: true };
const LINE = "Country law: Zedland, version of January 1, 2026";
const BETA = "Beta: this country preset has not yet been reviewed by a qualified scholar.";
/** The producer's source of a heir that no switchable rule decided, under the zz preset (default School Hanbali). */
const GAP = { key: null, kind: "gap", text: "Default School for gaps: Hanbali", context: null };

/** The server's answer for the same family under the pinned Country version: one result, the Country line, the Beta notice. */
function countryResponse(version = "2026-01-01", line = LINE) {
  const body = agreeResponse as Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any
  return {
    ...body,
    madhab: null,
    agreement: undefined,
    basis: { ...body.basis, madhab: null, country: { preset_id: "zz", preset_version: version } },
    presented: {
      ...body.presented,
      evidence: body.presented.evidence.map((estate: { heirs: object[] }) => ({ ...estate, heirs: estate.heirs.map((heir) => ({ ...heir, sources: [GAP] })) })),
      basis: { ...PIN, preset_version: version },
      comparison_outcome: null,
      school_line: { code: "country", text: line },
      notices: [{ code: "disclaimer", text: "Mawareeth is a calculation aid, not a fatwa or legal advice." }, { code: "country_beta", text: BETA }],
    },
  };
}

async function serious(page: Page) {
  const { violations } = await new AxeBuilder({ page }).analyze();
  return violations
    .filter((violation) => violation.impact === "serious" || violation.impact === "critical")
    .map((violation) => `${violation.id} (${violation.impact}): ${violation.nodes.map((node) => node.target.join(" ")).join(", ")}`);
}

for (const locale of ["en", "ar"] as const) {
  const text = messages[locale].interview;

  test.describe(`Calculate under a country's law on Full results in ${locale}`, () => {
    test("link, list, choose, Country line and Beta, then Back to compare", async ({ page, api }) => {
      let pinned = false;
      api.set({
        session: sessionAuthenticated,
        getCase: (route) => json(200, { case: fullCase(agree.case, { basis: pinned ? PIN : { kind: "compare" } }) })(route),
        getPreview: (route) => json(200, pinned ? countryResponse() : agreeResponse)(route),
        getPresets: json(200, { choices: [ZZ] }),
        getNameSuggestion: json(200, { name: "Estate" }),
        getInvites: json(200, { invites: [] }),
        patchCase: (route) => {
          const sent = JSON.parse(route.request().postData() ?? "{}") as { basis: { kind: string } };
          pinned = sent.basis.kind === "country";
          return json(200, { case: fullCase(agree.case, { revision: 2, basis: pinned ? PIN : { kind: "compare" } }) })(route);
        },
      });
      await page.goto(`/${locale}/results/`);
      const link = page.getByRole("button", { name: text.countryLawLink, exact: true });
      await expect(link).toBeVisible();
      expect((await link.boundingBox())!.height).toBeGreaterThanOrEqual(44);
      await link.click();
      const dialog = page.locator("dialog[open]");
      await expect(dialog).toBeVisible();
      await expect(dialog.getByRole("button", { name: /Zedland/ })).toBeVisible();
      await expect(dialog.getByText(text.countryLawBetaNote)).toBeVisible();
      expect(await serious(page)).toEqual([]);

      // Escape returns focus to the link that opened the list.
      await page.keyboard.press("Escape");
      await expect(dialog).toHaveCount(0);
      await expect(link).toBeFocused();

      await link.click();
      await dialog.getByRole("button", { name: /Zedland/ }).click();
      expect(api.casePatches.map((patch) => JSON.parse(patch.body).basis)).toEqual([PIN]);
      await expect(page.getByText(LINE)).toBeVisible();
      await expect(page.locator("[data-notice=country_beta]")).toContainText(BETA);
      await expect(page.locator("[data-notice=country_beta] [data-badge-beta]")).toHaveText(text.countryLawBeta);

      // The proof of one heir cites the default School for gaps, in the server's own words.
      await page.getByRole("region", { name: messages[locale].results.table.caption }).locator("button[aria-controls]").first().click();
      await expect(page.locator("[data-proof-source]").first()).toContainText(GAP.text);

      await page.getByRole("button", { name: text.countryLawLink, exact: true }).click();
      await expect(dialog.getByRole("button", { name: /Zedland/ })).toHaveAttribute("aria-pressed", "true");
      await dialog.getByRole("button", { name: text.countryLawBack, exact: true }).click();
      expect(api.casePatches.map((patch) => JSON.parse(patch.body).basis)).toEqual([PIN, { kind: "compare" }]);
      await expect(page.locator("[data-notice=country_beta]")).toHaveCount(0);
      await expect(page.getByText(LINE)).toHaveCount(0);
    });

    test("an unavailable choice keeps the list open with an alert", async ({ page, api }) => {
      api.set({
        session: sessionAuthenticated,
        getCase: json(200, { case: fullCase(agree.case) }),
        getPreview: json(200, agreeResponse),
        getPresets: json(200, { choices: [ZZ] }),
        getNameSuggestion: json(200, { name: "Estate" }),
        getInvites: json(200, { invites: [] }),
        patchCase: json(400, { detail: "no", code: "preset_unavailable" }),
      });
      await page.goto(`/${locale}/results/`);
      await page.getByRole("button", { name: text.countryLawLink, exact: true }).click();
      const dialog = page.locator("dialog[open]");
      await dialog.getByRole("button", { name: /Zedland/ }).click();
      await expect(dialog.getByRole("alert").filter({ hasText: text.countryLawGone })).toBeVisible();
      await expect(dialog.getByRole("button", { name: /Zedland/ })).toHaveAttribute("aria-pressed", "false");
    });

    test("a newer version is offered and Recalculate sends the PATCH with it", async ({ page, api }) => {
      const NEWER = "2026-06-01";
      const NEWER_LINE = "Country law: Zedland, version of June 1, 2026";
      const update = {
        pinned: { preset_id: "zz", preset_version: "2026-01-01", version_label: "January 1, 2026" },
        newer: { preset_id: "zz", preset_version: NEWER, version_label: "June 1, 2026" },
      };
      let pin: Record<string, string> = PIN;
      api.set({
        session: sessionAuthenticated,
        getCase: (route) => json(200, { case: fullCase(agree.case, pin.preset_version === NEWER ? { revision: 2, basis: pin } : { basis: pin }) })(route),
        getPreview: (route) => json(200, pin.preset_version === NEWER
          ? { ...countryResponse(NEWER, NEWER_LINE), revision: 2, country_update: { pinned: update.newer, newer: null } }
          : { ...countryResponse(), country_update: update })(route),
        getPresets: json(200, { choices: [ZZ] }),
        getNameSuggestion: json(200, { name: "Estate" }),
        getInvites: json(200, { invites: [] }),
        patchCase: (route) => {
          const sent = JSON.parse(route.request().postData() ?? "{}") as { basis: Record<string, string>; expected_revision?: number };
          // The case shown is at revision 1: a missing or stale revision is a conflict and changes nothing.
          if (sent.expected_revision !== 1) return json(409, { detail: "stale", code: "case_revision_stale" })(route);
          pin = sent.basis;
          return json(200, { case: fullCase(agree.case, { revision: 2, basis: pin }) })(route);
        },
      });
      await page.goto(`/${locale}/results/`);
      const offer = page.locator("[data-country-recalculate]");
      await expect(offer).toContainText("2026");
      await offer.getByRole("button", { name: text.countryRecalculate, exact: true }).click();
      expect(api.casePatches.map((patch) => JSON.parse(patch.body))).toEqual([{ basis: { ...PIN, preset_version: NEWER }, case_id: agree.case.id, expected_revision: 1 }]);
      // The reloaded results are under the newer version: its Country line and the shares are on the page.
      await expect(page.locator("[data-country-recalculate]")).toHaveCount(0);
      await expect(page.getByText(NEWER_LINE)).toBeVisible();
      await expect(page.getByText(LINE)).toHaveCount(0);
      await expect(page.getByRole("region", { name: messages[locale].results.table.caption })).toBeVisible();
    });

    test("an empty registry says no country law is available", async ({ page, api }) => {
      api.set({
        session: sessionAuthenticated,
        getCase: json(200, { case: fullCase(agree.case) }),
        getPreview: json(200, agreeResponse),
        getPresets: json(200, { choices: [] }),
        getNameSuggestion: json(200, { name: "Estate" }),
        getInvites: json(200, { invites: [] }),
      });
      await page.goto(`/${locale}/results/`);
      await page.getByRole("button", { name: text.countryLawLink, exact: true }).click();
      await expect(page.locator("dialog[open]").getByText(text.countryLawNone)).toBeVisible();
      expect(await serious(page)).toEqual([]);
    });
  });
}
