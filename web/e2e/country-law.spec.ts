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

const bequestBlock = JSON.parse(readFileSync(join(process.cwd(), "..", "contracts", "fixtures", "presented_result", "country-bequest.json"), "utf8")) as Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any
const EG_NOTICE = (JSON.parse(readFileSync(join(process.cwd(), "..", "i18n", "terms", "ar.json"), "utf8")) as { terms: Record<string, { text: string }> }).terms["preset.eg.notice"].text;
const NAMES: Record<string, string> = { W: "Wafa", X: "Xavier", G: "Ghada", H: "Hamza" };
const bequestCase = {
  ...agree.case,
  deceased: { gender: "male", estate: "900" },
  heirs: [["W", "wife", "female"], ["X", "son", "male"], ["G", "son_of_son", "male"], ["H", "daughter_of_son", "female"]]
    .map(([id, relationship, gender]) => ({ id, relationship, gender, name: NAMES[id] })),
};

/** The server's answer for a Country law with an Obligatory bequest: the produced v7 fixture, for the four heirs above. */
function bequestResponse() {
  const body = agreeResponse as Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any
  const heirs = (bequestCase.heirs as { id: string; relationship: string }[]).map(({ id, relationship }) => ({ id, relationship }));
  return {
    status: "available", madhab: null,
    basis: { ...body.basis, madhab: null, heirs, estate: "900", country: { preset_id: "zy", preset_version: "2026-01-01" } },
    presented: bequestBlock,
  };
}

const FACT_OPTIONS = { sect: ["sunni", "shia", "other_religion", "unknown"] } as Record<string, unknown[]>;
const factList = (answers: Record<string, unknown>) =>
  ["sect", "pregnancy", "killing", "mixed_religion", "unknown_death_order"].map((question) => ({
    question, person: null, options: FACT_OPTIONS[question] ?? [true, false], value: answers[question] ?? null,
  }));

/** The server's answer while the law still needs facts: a refusal with no shares, and the questions. */
function factsRequiredResponse(answers: Record<string, unknown>, reason: string, text: string) {
  const answer = countryResponse() as Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any
  return {
    status: "unavailable", madhab: null, reason, basis: answer.basis,
    presented: {
      ...answer.presented, state: "refused", school_line: null, rows: [], rounding: null, unallocated: null, evidence: [], table: null,
      notices: [{ code: "disclaimer", text: "Mawareeth is a calculation aid, not a fatwa or legal advice." }],
      refusals: [{ school: "hanbali", reason, text }],
    },
    country_facts: factList(answers),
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

    test("an Obligatory bequest shows its group row, beneficiary text, remainder, table note and steps", async ({ page, api }) => {
      const block = bequestBlock.bequest;
      api.set({
        session: sessionAuthenticated,
        getCase: json(200, { case: fullCase(bequestCase, { basis: { kind: "country", preset_id: "zy", preset_version: "2026-01-01" } }) }),
        getPreview: json(200, bequestResponse()),
        getPresets: json(200, { choices: [ZZ] }),
        getNameSuggestion: json(200, { name: "Estate" }),
        getInvites: json(200, { invites: [] }),
      });
      await page.setViewportSize({ width: 320, height: 800 });
      await page.goto(`/${locale}/results/`);
      const group = page.locator("[data-bequest-group]");
      await expect(group).toBeVisible();
      await expect(group).toContainText(block.label);
      await expect(group).toContainText(block.share.text);
      await expect(group).toContainText(block.amount.text);
      await expect(group).toContainText(block.sources[0].text);
      await expect(group.locator("bdi", { hasText: "Ghada" })).toBeVisible();
      await expect(page.locator("tbody [data-bequest-beneficiary]")).toHaveCount(2);
      await expect(page.locator("tbody [data-bequest-beneficiary]").first()).toHaveText(text.bequest.beneficiaryNote);
      await expect(page.locator("[data-bequest-remainder]")).toContainText(block.remainder.text);
      await expect(page.locator("[data-bequest-table-note]")).toHaveText(block.remainder.text);
      // The steps open by keyboard, in order, each with its source.
      const toggle = page.getByRole("button", { name: text.bequest.stepsToggle, exact: true });
      await toggle.focus();
      await page.keyboard.press("Enter");
      await expect(toggle).toHaveAttribute("aria-expanded", "true");
      const steps = page.locator("[data-bequest-step]");
      await expect(steps).toHaveCount(block.steps.length);
      expect(await steps.evaluateAll((items) => items.map((item) => item.getAttribute("data-bequest-step")))).toEqual(block.steps.map((step: { key: string }) => step.key));
      await expect(steps.first()).toContainText(block.steps[0].sources[0].text);
      // No horizontal scroll of the page at 320px, and in Arabic the page is right to left.
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth)).toBe(true);
      if (locale === "ar") await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
      expect(await serious(page)).toEqual([]);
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

    test("a country law that needs facts asks them, sends the answer with the revision and then shows the shares", async ({ page, api }) => {
      const all = { pregnancy: false, killing: false, mixed_religion: false, unknown_death_order: false };
      let answers: Record<string, unknown> = { ...all };
      api.set({
        session: sessionAuthenticated,
        getCase: (route) => json(200, { case: fullCase(agree.case, { revision: answers.sect ? 2 : 1, basis: PIN }) })(route),
        getPreview: (route) => json(200, answers.sect
          ? { ...countryResponse(), revision: 2, country_facts: factList(answers) }
          : { ...factsRequiredResponse(answers, "facts_required", "This country's law needs a few answers about this family before shares can be shown."), revision: 1 })(route),
        getPresets: json(200, { choices: [ZZ] }),
        getNameSuggestion: json(200, { name: "Estate" }),
        getInvites: json(200, { invites: [] }),
        patchCase: (route) => {
          const sent = JSON.parse(route.request().postData() ?? "{}") as { answer: { question: string; value: unknown }; expected_revision?: number };
          if (sent.expected_revision !== 1) return json(409, { detail: "stale" })(route);
          answers = { ...answers, [sent.answer.question]: sent.answer.value };
          return json(200, { case: fullCase(agree.case, { revision: 2, basis: PIN }) })(route);
        },
      });
      await page.goto(`/${locale}/results/`);
      const group = page.getByRole("group", { name: text.countryFacts.legends.sect });
      await expect(group).toBeVisible();
      await expect(page.getByRole("region", { name: messages[locale].results.table.caption })).toHaveCount(0);
      await expect(page.getByRole("link", { name: messages[locale].results.contactHelp })).toBeVisible();
      await expect(page.getByRole("button", { name: text.countryLawLink, exact: true })).toBeVisible();
      const sunni = group.getByRole("radio", { name: text.countryFacts.sect.sunni });
      expect((await group.locator("label").first().boundingBox())!.height).toBeGreaterThanOrEqual(44);
      expect(await serious(page)).toEqual([]);
      await sunni.click();
      expect(api.casePatches.map((patch) => JSON.parse(patch.body))).toEqual([
        { answer: { question: "sect", person: null, value: "sunni" }, case_id: agree.case.id, expected_revision: 1 },
      ]);
      await expect(page.getByRole("region", { name: messages[locale].results.table.caption })).toBeVisible();
      await expect(page.getByText(LINE)).toBeVisible();
    });

    test("a country law that asks offsets: keyboard entry of an amount, a refused amount tied to its field, and None stores 0", async ({ page, api }) => {
      const offsetText = text.countryFacts.offsets;
      let revision = 1;
      let stored: Record<string, string | null> = { "gift:s1": null, "gift:g1": null };
      const items = () => Object.entries(stored).map(([key, amount]) => ({ kind: key.split(":")[0], person: key.split(":")[1], amount }));
      const refusal = (estateRequired = false) => ({
        ...factsRequiredResponse({}, "facts_required", "This country's law needs a few answers about this family before shares can be shown."),
        revision,
        country_facts: undefined,
        country_offsets: { items: items(), estate_required: estateRequired },
      });
      api.set({
        session: sessionAuthenticated,
        getCase: (route) => json(200, { case: fullCase(agree.case, { revision, basis: PIN }) })(route),
        getPreview: (route) => json(200, refusal())(route),
        getPresets: json(200, { choices: [ZZ] }),
        getNameSuggestion: json(200, { name: "Estate" }),
        getInvites: json(200, { invites: [] }),
        patchCase: (route) => {
          const sent = JSON.parse(route.request().postData() ?? "{}") as { offset: { kind: string; person: string; amount: string | null }; expected_revision?: number };
          if (sent.expected_revision !== revision) return json(409, { detail: "stale" })(route);
          if (sent.offset.amount !== null && /\.\d{3}/.test(sent.offset.amount)) return json(400, { detail: "Invalid input.", errors: { amount: "decimals" } })(route);
          stored = { ...stored, [`${sent.offset.kind}:${sent.offset.person}`]: sent.offset.amount };
          revision += 1;
          return json(200, { case: fullCase(agree.case, { revision, basis: PIN }) })(route);
        },
      });
      await page.goto(`/${locale}/results/`);
      const gift = page.locator("[data-offset=gift][data-offset-person=s1]");
      await expect(gift).toBeVisible();
      await expect(page.locator("[data-offsets-note]")).toHaveText(offsetText.estateNote);
      // Neither radio is checked while the fact is unknown, and the controls are at least 44px.
      await expect(gift.getByRole("radio", { name: offsetText.none })).not.toBeChecked();
      await expect(gift.getByRole("radio", { name: offsetText.amount })).not.toBeChecked();
      expect((await gift.locator("label").first().boundingBox())!.height).toBeGreaterThanOrEqual(44);
      // Keyboard: focus "An amount", press Space, type, press Enter.
      await gift.getByRole("radio", { name: offsetText.amount }).focus();
      await page.keyboard.press("Space");
      const field = gift.getByLabel(offsetText.amountLabel);
      await expect(field).toBeVisible();
      expect((await field.boundingBox())!.height).toBeGreaterThanOrEqual(44);
      await field.fill("12.345");
      await field.press("Enter");
      const error = gift.locator("[data-offset-error]");
      await expect(error).toHaveText(offsetText.errors.decimals);
      await expect(field).toHaveAttribute("aria-invalid", "true");
      await expect(field).toHaveAttribute("aria-describedby", (await error.getAttribute("id"))!);
      await expect(field).toHaveValue("12.345");
      expect(await serious(page)).toEqual([]);
      await field.fill("12.34");
      await gift.getByRole("button", { name: offsetText.save }).click();
      await expect.poll(() => api.casePatches.length).toBe(2);
      await page.waitForLoadState("networkidle"); // the reload that shows revision 2
      expect(api.casePatches.map((patch) => JSON.parse(patch.body).offset)).toEqual([
        { kind: "gift", person: "s1", amount: "12.345" }, { kind: "gift", person: "s1", amount: "12.34" },
      ]);
      // None stores "0".
      const other = page.locator("[data-offset=gift][data-offset-person=g1]");
      await other.getByRole("radio", { name: offsetText.none }).click();
      await expect.poll(() => api.casePatches.length).toBe(3);
      expect(JSON.parse(api.casePatches[2].body)).toEqual({ offset: { kind: "gift", person: "g1", amount: "0" }, case_id: agree.case.id, expected_revision: 2 });
      // The first two sent the revision they were shown (a refusal writes nothing); the third carries the one the save made.
      expect(api.casePatches.map((patch) => JSON.parse(patch.body).expected_revision)).toEqual([1, 1, 2]);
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

test.describe("Country facts in the mounted Interview", () => {
  test("an answer from the open preview sheet sends the revision, and no earlier share stays after the refusal", async ({ page, api }) => {
    const en = messages.en.interview;
    const all = { pregnancy: false, killing: false, mixed_religion: false, unknown_death_order: false };
    let answers: Record<string, unknown> = { ...all };
    const answered = () => answers.pregnancy === true;
    api.set({
      session: sessionAuthenticated,
      getCase: (route) => json(200, { case: fullCase(agree.case, { revision: answered() ? 2 : 1, basis: PIN }) })(route),
      getPreview: (route) => json(200, answered()
        ? { ...factsRequiredResponse(answers, "pregnancy_unsupported", "A pregnancy changes how the estate is divided."), revision: 2 }
        : { ...countryResponse(), revision: 1, country_facts: factList(answers).filter((fact) => fact.question !== "sect") })(route),
      getPresets: json(200, { choices: [ZZ] }),
      getNameSuggestion: json(200, { name: "Estate" }),
      getInvites: json(200, { invites: [] }),
      patchCase: (route) => {
        const sent = JSON.parse(route.request().postData() ?? "{}") as { answer: { question: string; value: unknown }; expected_revision?: number };
        if (sent.expected_revision !== 1) return json(409, { detail: "stale" })(route);
        answers = { ...answers, [sent.answer.question]: sent.answer.value };
        return json(200, { case: fullCase(agree.case, { revision: 2, basis: PIN }) })(route);
      },
    });
    await page.goto("/en/interview/");
    await page.getByRole("button", { name: en.resume }).click();
    await page.locator("[data-summary-expand], [data-summary-open]").first().click();
    const sheet = page.locator("dialog[open]");
    await expect(sheet.locator("ul li").first()).toBeVisible();
    const group = sheet.getByRole("group", { name: en.countryFacts.legends.pregnancy });
    await group.getByRole("radio", { name: en.countryFacts.yes }).click();
    expect(api.casePatches.map((patch) => JSON.parse(patch.body))).toEqual([
      { answer: { question: "pregnancy", person: null, value: true }, case_id: agree.case.id, expected_revision: 1 },
    ]);
    await expect(sheet.getByText("A pregnancy changes how the estate is divided.")).toBeVisible();
    await expect(sheet.locator("ul li")).toHaveCount(0);
    await expect(sheet.getByText(LINE)).toHaveCount(0);
    await expect(sheet.getByRole("group", { name: en.countryFacts.legends.pregnancy })).toBeVisible();
  });
});

// Story 15.4: the Egypt preset's Arabic story family, from the presented fixture the real producer wrote.
const egBlock = JSON.parse(readFileSync(join(process.cwd(), "..", "contracts", "fixtures", "presented_result", "country-bequest-eg-ar.json"), "utf8")) as Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any
const EG_PIN = { kind: "country", preset_id: "eg", preset_version: "1946-08-01" };
const EG_NAMES: Record<string, string> = { W: "وفاء", HS: "حسن", MO: "منى", G: "غادة", H: "حمزة" };
const egCase = {
  ...agree.case,
  deceased: { gender: "male", estate: "36000" },
  heirs: [["W", "wife", "female"], ["HS", "son", "male"], ["MO", "daughter", "female"], ["G", "son_of_son", "male"], ["H", "daughter_of_son", "female"]]
    .map(([id, relationship, gender]) => ({ id, relationship, gender, name: EG_NAMES[id] })),
};

function egResponse() {
  const body = agreeResponse as Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any
  const heirs = (egCase.heirs as { id: string; relationship: string }[]).map(({ id, relationship }) => ({ id, relationship }));
  return {
    status: "available", madhab: null,
    basis: { ...body.basis, madhab: null, heirs, estate: "36000", country: { preset_id: "eg", preset_version: "1946-08-01" } },
    presented: { ...egBlock, notices: [egBlock.notices[0], { code: "country_notice", text: EG_NOTICE }, ...egBlock.notices.slice(1)] },
  };
}

test.describe("The Egypt preset in the Interview summary sheet in ar", () => {
  test("the served Country notice shows once in the sheet at 320px, with no button", async ({ page, api }) => {
    const ar = messages.ar.interview;
    api.set({
      session: sessionAuthenticated,
      getCase: json(200, { case: fullCase(egCase, { basis: EG_PIN }) }),
      getPreview: json(200, egResponse()),
      getPresets: json(200, { choices: [{ preset_id: "eg", preset_version: "1946-08-01", name: "مصر", version_label: "1 أغسطس 1946", beta: true }] }),
      getNameSuggestion: json(200, { name: "Estate" }),
      getInvites: json(200, { invites: [] }),
    });
    await page.setViewportSize({ width: 320, height: 800 });
    await page.goto("/ar/interview/");
    await page.getByRole("button", { name: ar.resume }).click();
    await expect(page.locator("[data-summary-bar]")).toBeVisible();
    await page.locator("[data-summary-expand], [data-summary-open]").first().click();
    const sheet = page.locator("dialog[open]");
    const notice = sheet.locator("[data-notice=country_notice]");
    await expect(notice).toHaveCount(1);
    await expect(notice).toBeVisible();
    await expect(notice).toHaveText(EG_NOTICE);
    await expect(notice.locator("button")).toHaveCount(0);
    await expect(sheet.locator("[data-notice=civil_law]")).toHaveCount(0);
  });
});

test.describe("The Egypt preset on Full results in ar", () => {
  const text = messages.ar.interview;

  test("the story family shows the art. 76 group row, beneficiaries, remainder, steps, Beta and the pinned version", async ({ page, api }) => {
    const block = egBlock.bequest;
    api.set({
      session: sessionAuthenticated,
      getCase: json(200, { case: fullCase(egCase, { basis: EG_PIN }) }),
      getPreview: json(200, egResponse()),
      getPresets: json(200, { choices: [{ preset_id: "eg", preset_version: "1946-08-01", name: "مصر", version_label: "1 أغسطس 1946", beta: true }] }),
      getNameSuggestion: json(200, { name: "Estate" }),
      getInvites: json(200, { invites: [] }),
    });
    await page.setViewportSize({ width: 320, height: 800 });
    await page.goto("/ar/results/");
    await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
    // the pinned version and the Beta notice
    await expect(page.getByText(egBlock.school_line.text)).toBeVisible();
    await expect(page.locator("[data-notice=country_beta]")).toBeVisible();
    // the served Country notice, readable at 320px and not dismissible
    const notice = page.locator("[data-notice=country_notice]");
    await expect(notice).toBeVisible();
    await expect(notice).toHaveText(EG_NOTICE);
    await expect(notice.locator("button")).toHaveCount(0);
    // the separate cited group row: the label, the fraction, the amount, art. 76 and the beneficiaries
    const group = page.locator("[data-bequest-group]");
    await expect(group).toBeVisible();
    await expect(group).toContainText(block.label);
    await expect(group).toContainText(block.share.text);
    await expect(group).toContainText(block.amount.text);
    await expect(group).toContainText(block.sources[0].text);
    expect(block.sources[0].text).toContain("76");
    await expect(group.locator("bdi", { hasText: EG_NAMES.G })).toBeVisible();
    await expect(group.locator("bdi", { hasText: EG_NAMES.H })).toBeVisible();
    // the beneficiary note, the remainder line and the table note
    await expect(page.locator("tbody [data-bequest-beneficiary]")).toHaveCount(2);
    await expect(page.locator("tbody [data-bequest-beneficiary]").first()).toHaveText(text.bequest.beneficiaryNote);
    await expect(page.locator("[data-bequest-remainder]")).toContainText(block.remainder.text);
    await expect(page.locator("[data-bequest-remainder]")).toContainText(block.remainder.amount.text);
    await expect(page.locator("[data-bequest-table-note]")).toHaveText(block.remainder.text);
    // the proof steps open by keyboard, in order, each cited
    const toggle = page.getByRole("button", { name: text.bequest.stepsToggle, exact: true });
    await toggle.focus();
    await page.keyboard.press("Enter");
    await expect(toggle).toHaveAttribute("aria-expanded", "true");
    const steps = page.locator("[data-bequest-step]");
    await expect(steps).toHaveCount(block.steps.length);
    expect(await steps.evaluateAll((items) => items.map((item) => item.getAttribute("data-bequest-step")))).toEqual(block.steps.map((step: { key: string }) => step.key));
    for (let index = 0; index < block.steps.length; index += 1) await expect(steps.nth(index)).toContainText(block.steps[index].sources[0].text);
    // no horizontal scroll at 320px
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth)).toBe(true);
    expect(await serious(page)).toEqual([]);
  });
});

// Story 15.5: the Morocco preset's French commentary example 2 (49/960), from the presented fixture the real producer wrote.
const maBlock = JSON.parse(readFileSync(join(process.cwd(), "..", "contracts", "fixtures", "presented_result", "country-bequest-ma-fr.json"), "utf8")) as Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any
const MA_PIN = { kind: "country", preset_id: "ma", preset_version: "2004-02-05" };
const MA_NAMES: Record<string, string> = { W: "Amina", S1: "Karim", S2: "Youssef", S3: "Hamza", S4: "Omar", T: "Salma", N1: "Rachid", N2: "Adil", M: "Nadia" };
const maCase = {
  ...agree.case,
  deceased: { gender: "male", estate: "345600" },
  heirs: [["W", "wife", "female"], ["S1", "son", "male"], ["S2", "son", "male"], ["S3", "son", "male"], ["S4", "son", "male"], ["T", "daughter", "female"],
    ["N1", "son_of_daughter", "male"], ["N2", "son_of_daughter", "male"], ["M", "daughter_of_daughter", "female"]]
    .map(([id, relationship, gender]) => ({ id, relationship, gender, name: MA_NAMES[id] })),
};

function maResponse() {
  const body = agreeResponse as Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any
  const heirs = (maCase.heirs as { id: string; relationship: string }[]).map(({ id, relationship }) => ({ id, relationship }));
  return {
    status: "available", madhab: null,
    basis: { ...body.basis, madhab: null, heirs, estate: "345600", country: { preset_id: "ma", preset_version: "2004-02-05" } },
    presented: maBlock,
  };
}

test.describe("The Morocco preset on Full results in fr", () => {
  const text = messages.fr.interview;

  test("commentary example 2 shows the art. 369/370 group row, beneficiaries, remainder, steps, Beta and the pinned version", async ({ page, api }) => {
    const block = maBlock.bequest;
    api.set({
      session: sessionAuthenticated,
      getCase: json(200, { case: fullCase(maCase, { basis: MA_PIN }) }),
      getPreview: json(200, maResponse()),
      getPresets: json(200, { choices: [{ preset_id: "ma", preset_version: "2004-02-05", name: "Maroc", version_label: "5 février 2004", beta: true }] }),
      getNameSuggestion: json(200, { name: "Estate" }),
      getInvites: json(200, { invites: [] }),
    });
    await page.setViewportSize({ width: 320, height: 800 });
    await page.goto("/fr/results/");
    await expect(page.locator("html")).toHaveAttribute("dir", "ltr");
    // the pinned version and the Beta notice
    await expect(page.getByText(maBlock.school_line.text)).toBeVisible();
    await expect(page.locator("[data-notice=country_beta]")).toBeVisible();
    // the separate cited group row: the label, the fraction 49/960, the amount, the articles and the beneficiaries
    const group = page.locator("[data-bequest-group]");
    await expect(group).toBeVisible();
    await expect(group).toContainText(block.label);
    await expect(group).toContainText(block.share.text);
    await expect(group).toContainText(block.amount.text);
    expect(block.share.fraction).toEqual({ numerator: 49, denominator: 960 });
    const sources = block.sources.map((source: { text: string }) => source.text) as string[];
    expect(sources.some((source) => source.endsWith("art. 369"))).toBe(true);
    expect(sources.some((source) => source.endsWith("art. 370"))).toBe(true);
    for (const source of sources) await expect(group).toContainText(source);
    for (const id of ["N1", "N2", "M"]) await expect(group.locator("bdi", { hasText: MA_NAMES[id] })).toBeVisible();
    // the beneficiary note, the remainder line and the table note
    await expect(page.locator("tbody [data-bequest-beneficiary]")).toHaveCount(3);
    await expect(page.locator("tbody [data-bequest-beneficiary]").first()).toHaveText(text.bequest.beneficiaryNote);
    await expect(page.locator("[data-bequest-remainder]")).toContainText(block.remainder.text);
    await expect(page.locator("[data-bequest-remainder]")).toContainText(block.remainder.amount.text);
    await expect(page.locator("[data-bequest-table-note]")).toHaveText(block.remainder.text);
    // the proof steps open by keyboard, in order, each cited
    const toggle = page.getByRole("button", { name: text.bequest.stepsToggle, exact: true });
    await toggle.focus();
    await page.keyboard.press("Enter");
    await expect(toggle).toHaveAttribute("aria-expanded", "true");
    const steps = page.locator("[data-bequest-step]");
    await expect(steps).toHaveCount(block.steps.length);
    expect(await steps.evaluateAll((items) => items.map((item) => item.getAttribute("data-bequest-step")))).toEqual(block.steps.map((step: { key: string }) => step.key));
    for (let index = 0; index < block.steps.length; index += 1) await expect(steps.nth(index)).toContainText(block.steps[index].sources[0].text);
    // no horizontal scroll at 320px
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth)).toBe(true);
    expect(await serious(page)).toEqual([]);
  });
});

// Story 15.6: the Obligatory-bequest prompt on a School or compare result, from the presented fixture the real producer wrote.
const promptBlock = JSON.parse(readFileSync(join(process.cwd(), "..", "contracts", "fixtures", "presented_result", "compare-bequest-prompt-ar.json"), "utf8")) as Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any
const EG_CHOICE = { preset_id: "eg", preset_version: "1946-08-01", name: "مصر", version_label: "١ أغسطس ١٩٤٦", beta: true };
const PROMPT_TEXT = promptBlock.notices.find((notice: { code: string }) => notice.code === "obligatory_bequest_prompt").text as string;
const promptCase = {
  ...agree.case,
  deceased: { gender: "male", estate: null },
  heirs: [["W", "wife", "female"], ["S", "son", "male"], ["D", "daughter", "female"], ["G", "son_of_son", "male"], ["H", "daughter_of_son", "female"]]
    .map(([id, relationship, gender]) => ({ id, relationship, gender })),
};

function promptResponse(shown: boolean) {
  const body = agreeResponse as Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any
  const heirs = (promptCase.heirs as { id: string; relationship: string }[]).map(({ id, relationship }) => ({ id, relationship }));
  const notices = promptBlock.notices.filter((notice: { code: string }) => shown || notice.code !== "obligatory_bequest_prompt");
  return {
    status: "available", madhab: null, agreement: "all",
    basis: { ...body.basis, madhab: null, heirs, estate: null },
    presented: { ...promptBlock, notices },
    ...(shown ? { bequest_prompt: { choices: [EG_CHOICE] } } : {}),
  };
}

test.describe("The Obligatory-bequest prompt in ar at 320px", () => {
  const text = messages.ar.interview;
  const stubs = (api: Parameters<Parameters<typeof test>[2]>[0]["api"]) => {
    let dismissed = false;
    let pin: Record<string, string> | null = null;
    api.set({
      session: sessionAuthenticated,
      getCase: (route) => json(200, { case: fullCase(promptCase, { revision: dismissed ? 2 : 1, ...(pin ? { basis: pin } : {}) }) })(route),
      getPreview: (route) => json(200, pin ? countryResponse() : { ...promptResponse(!dismissed), revision: dismissed ? 2 : 1 })(route),
      getPresets: json(200, { choices: [EG_CHOICE] }),
      getNameSuggestion: json(200, { name: "Estate" }),
      getInvites: json(200, { invites: [] }),
      patchCase: (route) => {
        const sent = JSON.parse(route.request().postData() ?? "{}") as { basis?: Record<string, string>; dismiss_bequest_prompt?: boolean; expected_revision?: number };
        if (sent.expected_revision !== 1) return json(409, { detail: "stale" })(route);
        if (sent.dismiss_bequest_prompt) dismissed = true;
        if (sent.basis) pin = sent.basis;
        return json(200, { case: fullCase(promptCase, { revision: 2, ...(pin ? { basis: pin } : {}) }) })(route);
      },
    });
  };

  test("the preview sheet shows the prompt after the shares; Not now sends the dismissal, hides it and keeps the link", async ({ page, api }) => {
    stubs(api);
    await page.setViewportSize({ width: 320, height: 800 });
    await page.goto("/ar/interview/");
    await page.getByRole("button", { name: text.resume }).click();
    await page.locator("[data-summary-expand], [data-summary-open]").first().click();
    const sheet = page.locator("dialog[open]");
    const prompt = sheet.locator("[data-bequest-prompt]");
    await expect(prompt).toBeVisible();
    await expect(prompt).toHaveAttribute("aria-label", text.bequestPromptLabel);
    await expect(prompt).toContainText(PROMPT_TEXT);
    const choice = prompt.getByRole("button", { name: /مصر/ });
    await expect(choice).toBeVisible();
    await expect(choice.locator("[data-badge-beta]")).toHaveText(text.countryLawBeta);
    expect((await choice.boundingBox())!.height).toBeGreaterThanOrEqual(44);
    const dismiss = prompt.getByRole("button", { name: text.bequestPromptNotNow, exact: true });
    expect((await dismiss.boundingBox())!.height).toBeGreaterThanOrEqual(44);
    // After the shares: below the rows, above the country-law link.
    const rows = await sheet.locator("[data-preview-body]").boundingBox();
    const box = await prompt.boundingBox();
    const link = await sheet.locator("[data-country-law-link]").boundingBox();
    expect(box!.y).toBeGreaterThan(rows!.y);
    expect(link!.y).toBeGreaterThan(box!.y);
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth)).toBe(true);
    await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
    expect(await serious(page)).toEqual([]);

    await dismiss.click();
    expect(api.casePatches.map((patch) => JSON.parse(patch.body))).toEqual([
      { dismiss_bequest_prompt: true, case_id: agree.case.id, expected_revision: 1 },
    ]);
    await expect(sheet.locator("[data-bequest-prompt]")).toHaveCount(0);
    await expect(sheet.locator("[data-country-law-link]")).toBeVisible();
    await expect(sheet.locator("[data-country-law-link]")).toBeFocused();
  });

  test("choosing Egypt from the prompt sends the Country Basis", async ({ page, api }) => {
    stubs(api);
    await page.setViewportSize({ width: 320, height: 800 });
    await page.goto("/ar/interview/");
    await page.getByRole("button", { name: text.resume }).click();
    await page.locator("[data-summary-expand], [data-summary-open]").first().click();
    await page.locator("dialog[open] [data-bequest-prompt]").getByRole("button", { name: /مصر/ }).click();
    expect(api.casePatches.map((patch) => JSON.parse(patch.body).basis)).toEqual([EG_PIN]);
  });

  test("Full results shows the prompt after the shares, and Not now removes it and leaves the link", async ({ page, api }) => {
    stubs(api);
    await page.setViewportSize({ width: 320, height: 800 });
    await page.goto("/ar/results/");
    const prompt = page.locator("[data-bequest-prompt]");
    await expect(prompt).toBeVisible();
    await expect(prompt).toContainText(PROMPT_TEXT);
    const shares = await page.locator("#results-shares").boundingBox();
    expect((await prompt.boundingBox())!.y).toBeGreaterThan(shares!.y);
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth)).toBe(true);
    expect(await serious(page)).toEqual([]);
    await prompt.getByRole("button", { name: text.bequestPromptNotNow, exact: true }).click();
    await expect(page.locator("[data-bequest-prompt]")).toHaveCount(0);
    await expect(page.getByRole("button", { name: text.countryLawLink, exact: true })).toBeVisible();
    expect(api.casePatches.map((patch) => JSON.parse(patch.body).dismiss_bequest_prompt)).toEqual([true]);
  });
});
