import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

import { noHeirOptions, parsePreview, PREVIEW_REASONS, type Case, type Preview } from "../api/case.ts";
import { locales, messages } from "../i18n/messages.ts";
import { previewFixtures } from "../test/preview-fixtures.ts";
import { acceptRevision, basisKey, previewKey, previewReady, previewRows, reconcile, shown, isPending } from "./preview.ts";

const dir = dirname(fileURLToPath(import.meta.url));
const read = (name: string) => JSON.parse(readFileSync(join(dir, "..", "..", "..", "api", "contracts", name), "utf8"));

/** The shared display of the old client: fraction and percent without a sign, an amount with no currency, no kirat. */
type Display = {
  rows: { heirId: string; blocked: boolean; fraction: string | null; percent: string | null; amount: string | null }[];
  unallocated: { fraction: string; percent: string } | null;
};
type Fixture = { title: string; case: Case; response: unknown; display: Display | null };
const displays = new Map((read("preview-fixtures.json") as { fixtures: { title: string; display: Display | null }[] }).fixtures.map((fixture) => [fixture.title, fixture.display]));
const fixtures: Fixture[] = previewFixtures.map((fixture) => ({ ...fixture, display: displays.get(fixture.title) ?? null }));
/** The digits of an amount text such as "SAR1,000.00", which carries a currency and grouping. */
const plain = (amount: string | null) => (amount === null ? null : amount.replace(/[^0-9.]/g, ""));
// This refusal is in the contract but has no shared fixture yet.
const layered = fixtures.find((fixture) => fixture.title === "Layered two under hanafi");
assert.ok(layered);
const layeredBasis = (layered.response as Exclude<Preview, { status: "not_ready" }>).basis;
fixtures.push({
  title: "Successive deaths are not supported for this case",
  case: layered.case,
  response: { status: "unavailable", madhab: "hanafi", reason: "manasikhat_unsupported", basis: layeredBasis, presented: (fixtures.find((fixture) => fixture.title === "Jafari is not supported")!.response as { presented: unknown }).presented },
  display: null,
});
const contract = read("interview.json") as { previewReasons: string[] };

const BASE: Case = {
  id: "c1",
  revision: 5,
  started_at: "2026-11-07T10:00:00Z",
  madhab: "hanbali",
  deceased: { gender: "male", estate: "8000" },
  heirs: [
    { id: "h1", relationship: "wife", gender: "female", name: "Amal", edit_options: noHeirOptions() },
    { id: "h2", relationship: "son", gender: "male", name: null, edit_options: noHeirOptions() },
  ],
  heir_options: { blocked: [], invalid: {}, room: {} },
  deaths: [],
};

test("every fixture response parses strictly and displays as the fixture says", () => {
  assert.ok(fixtures.length >= 12);
  for (const fixture of fixtures) {
    const preview = parsePreview(fixture.response);
    assert.ok(preview, fixture.title);
    assert.deepEqual(preview, fixture.response, fixture.title);
    if (preview.status === "available") {
      const result = previewRows(preview);
      // The strings are the server's: the same fractions, percentages and amounts the old client worked out.
      const rows = result.rows.map(({ kirat, relationship, percent, amount, bequest, ...row }) => {
        assert.equal(kirat === null, row.blocked, fixture.title);
        assert.equal(bequest, false, fixture.title);
        assert.equal(relationship.original.lang, "ar", fixture.title);
        return { ...row, percent: percent === null ? null : percent.replace("%", ""), amount: plain(amount) };
      });
      assert.deepEqual(rows, fixture.display?.rows, fixture.title);
      assert.equal(result.unallocated?.fraction ?? null, fixture.display?.unallocated?.fraction ?? null, fixture.title);
    } else {
      assert.equal(fixture.display, null, fixture.title);
    }
  }
});

test("every available fixture is the slim body: its PresentedResult and the Basis it was made for", () => {
  const available = fixtures.filter((fixture) => (fixture.response as Preview).status === "available");
  assert.ok(available.length >= 10);
  for (const fixture of available) {
    const preview = parsePreview(fixture.response) as Extract<Preview, { status: "available" }>;
    assert.ok(preview, fixture.title);
    assert.equal(preview.presented.version, 7, fixture.title);
    const keys = Object.keys(preview).sort();
    assert.deepEqual(keys, preview.madhab === null ? ["agreement", "basis", "madhab", "presented", "status"] : ["basis", "madhab", "presented", "status"], fixture.title);
  }
  assert.equal(available.filter((fixture) => (fixture.response as Exclude<Preview, { status: "not_ready" }>).basis.deaths).length, 13);
});

test("the fixtures cover every refusal reason and each kind of answer", () => {
  assert.deepEqual([...PREVIEW_REASONS], contract.previewReasons);
  const seen = new Set(fixtures.map((fixture) => (fixture.response as Preview & { reason?: string }).reason).filter(Boolean));
  // The Country reasons (Story 14.7) come only from a pinned Country, which the School fixtures never are.
  const country = ["facts_required", "sect_shia_unsupported", "sect_other_religion", "sect_unknown", "pregnancy_unsupported", "killing_unsupported", "mixed_religion_unsupported", "unknown_death_order_unsupported", "no_heirs_unsupported", "heir_without_share_unsupported", "bequest_family_unsupported", "bequest_above_part_unsupported", "death_before_law_unsupported", "religion_shia_unsupported", "religion_not_muslim", "religion_unknown", "other_law_unsupported", "grandfather_siblings_unsupported"];
  assert.deepEqual([...seen].sort(), PREVIEW_REASONS.filter((reason) => !country.includes(reason)).sort());
  const statuses = new Set(fixtures.map((fixture) => (fixture.response as Preview).status));
  assert.deepEqual([...statuses].sort(), ["available", "choose_school", "not_ready", "unavailable"]);
});

test("every refusal reason has a sentence in every language", () => {
  for (const locale of locales) {
    assert.deepEqual(Object.keys(messages[locale].interview.previewReasons).sort(), [...PREVIEW_REASONS].sort());
  }
  assert.ok(!("grandmother_line_unknown" in messages.en.interview.previewReasons));
});

test("the matrix's displayed rows", () => {
  const by = (title: string) => {
    const preview = parsePreview(fixtures.find((fixture) => fixture.title === title)?.response);
    assert.equal(preview?.status, "available", title);
    return previewRows(preview as Extract<Preview, { status: "available" }>);
  };
  assert.deepEqual(
    by("Hanbali wife and son with an estate").rows.map((row) => [row.fraction, row.percent, row.kirat, row.amount]),
    [
      ["1/8", "12.5%", "3.00", "SAR1,000.00"],
      ["7/8", "87.5%", "21.00", "SAR7,000.00"],
    ],
  );
  assert.ok(by("Hanbali wife and son without an estate").rows.every((row) => row.amount === null));
  const blocked = by("Father blocks the brother").rows[1];
  assert.deepEqual([blocked.heirId, blocked.blocked, blocked.fraction, blocked.percent, blocked.kirat, blocked.amount], ["h2", true, null, null, null, null]);
  // The remainder no heir takes: its share and, with an estate, its amount; rounding is separate.
  assert.deepEqual(by("Wife alone leaves an unallocated remainder").unallocated, { fraction: "3/4", amount: "SAR750.00" });
  assert.deepEqual(by("Grandfather and brother under Hanafi").rows.map((row) => row.blocked), [false, true]);
  // Every row carries its translated relationship and the Arabic original, with language and direction.
  const [wife] = by("Hanbali wife and son with an estate").rows;
  assert.deepEqual(wife.relationship.translated, { text: "Wife", lang: "en", dir: "ltr" });
  assert.deepEqual(wife.relationship.original, { text: "زوجة", lang: "ar", dir: "rtl" });
});

test("a preview without its PresentedResult shows no rows at all", () => {
  const preview = parsePreview(fixtures.find((fixture) => fixture.title === "Hanbali wife and son with an estate")?.response);
  assert.equal(preview?.status, "available");
  const bare = { ...(preview as Extract<Preview, { status: "available" }>), presented: undefined } as unknown as Extract<Preview, { status: "available" }>;
  assert.deepEqual(previewRows(bare), { rows: [], unallocated: null, rounding: null, bequest: null });
});

test("the key follows what changes a share and ignores names", () => {
  const key = previewKey(BASE);
  const renamed = { ...BASE, heirs: BASE.heirs.map((heir) => ({ ...heir, name: "Someone else" })) };
  assert.equal(previewKey(renamed), key);
  const changes: Case[] = [
    { ...BASE, id: "c2" },
    { ...BASE, madhab: "hanafi" },
    { ...BASE, madhab: null },
    { ...BASE, deceased: { gender: "female", estate: "8000" } },
    { ...BASE, deceased: { gender: "male", estate: "8001" } },
    { ...BASE, deceased: { gender: "male", estate: null } },
    { ...BASE, heirs: BASE.heirs.slice(0, 1) },
    { ...BASE, heirs: [...BASE.heirs].reverse() },
    { ...BASE, heirs: [{ ...BASE.heirs[0], relationship: "husband", gender: "male" }, BASE.heirs[1]] },
    { ...BASE, heirs: [{ ...BASE.heirs[0], id: "h9" }, BASE.heirs[1]] },
  ];
  for (const changed of changes) assert.notEqual(previewKey(changed), key, JSON.stringify(changed));
  assert.equal(new Set(changes.map(previewKey)).size, changes.length);
});

test("a case is ready with a deceased and an heir, whether or not it has a school", () => {
  assert.equal(previewReady(BASE), true);
  assert.equal(previewReady({ ...BASE, madhab: null }), true);
  assert.equal(previewReady({ ...BASE, deceased: null }), false);
  assert.equal(previewReady({ ...BASE, heirs: [] }), false);
});

test("an answer for another family is treated like a 409, and one for this family is kept", () => {
  const mine = fixtures.find((fixture) => fixture.title === "Hanbali wife and son with an estate");
  const refused = fixtures.find((fixture) => fixture.title === "Jafari is not supported");
  assert.ok(mine && refused);
  for (const fixture of [mine, refused]) {
    const preview = parsePreview(fixture.response) as Preview;
    const key = previewKey(fixture.case);
    assert.equal(key, basisKey(fixture.case.id, (preview as Exclude<Preview, { status: "not_ready" }>).basis), fixture.title);
    const outcome = { kind: "preview" as const, preview };
    assert.deepEqual(reconcile(key, fixture.case.id, outcome), outcome);
    const others: Case[] = [
      { ...fixture.case, madhab: "hanafi" },
      { ...fixture.case, deceased: { gender: "female", estate: fixture.case.deceased?.estate ?? null } },
      { ...fixture.case, deceased: { gender: "male", estate: "1" } },
      { ...fixture.case, heirs: fixture.case.heirs.slice(1) },
      { ...fixture.case, heirs: [...fixture.case.heirs, { id: "x", relationship: "son", gender: "male", name: null, edit_options: noHeirOptions() }] },
      { ...fixture.case, heirs: fixture.case.heirs.map((heir, i) => (i === 0 ? { ...heir, relationship: "daughter" as const, gender: "female" as const } : heir)) },
    ];
    for (const other of others) {
      assert.deepEqual(reconcile(previewKey(other), other.id, outcome), { kind: "replaced" }, fixture.title);
    }
  }
  const failed = { kind: "failed" as const };
  assert.equal(reconcile("k", "c", failed), failed);
  assert.deepEqual(reconcile("k", "c", { kind: "preview", preview: { status: "not_ready" } }), { kind: "replaced" });
});

test("a result is shown only for the key and attempt it was asked for", () => {
  const key = previewKey(BASE);
  const settled = { key, attempt: 0, outcome: "numbers" };
  assert.equal(shown({ key, attempt: 0 }, settled), "numbers");
  assert.equal(shown({ key: previewKey({ ...BASE, madhab: "hanafi" }), attempt: 0 }, settled), null);
  assert.equal(shown({ key, attempt: 1 }, settled), null);
  assert.equal(shown({ key, attempt: 0 }, null), null);
});

test("the estate hint asks for the amount after debts, funeral costs and bequests", () => {
  assert.match(messages.en.interview.estateHint, /debts, funeral costs and bequests/);
  assert.match(messages.fr.interview.estateHint, /dettes.*frais funéraires.*legs/);
  assert.match(messages.ar.interview.estateHint, /الديون.*الدفن.*الوصايا/);
  assert.match(messages.en.interview.estateHint, /Jointly owned.*named beneficiary/);
  assert.match(messages.fr.interview.estateHint, /détenus en commun.*bénéficiaire désigné/);
  assert.match(messages.ar.interview.estateHint, /بالاشتراك.*مستفيد/);
});

test("a case with no school: the agreeing body and the choose_school body parse, and nothing looser does", () => {
  type Body = Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any
  const source = (title: string) => fixtures.find((fixture) => fixture.title === title)!;
  const agree = source("Agree: wife, son and daughter in every school");
  const differ = source("Differ: grandfather and full brother");
  const refusal = source("Refusal: Malikiyya makes the schools differ");
  const parsed = parsePreview(agree.response);
  assert.ok(parsed && parsed.status === "available");
  assert.equal(parsed.madhab, null);
  assert.equal(parsed.agreement, "all");
  assert.equal(previewKey(agree.case), basisKey(agree.case.id, parsed.basis));
  const choice = parsePreview(differ.response);
  assert.ok(choice && choice.status === "choose_school");
  assert.deepEqual(choice.rules.map((rule) => rule.code), ["grandfather_blocks_siblings", "grandfather_shares_with_siblings"]);
  assert.deepEqual(choice.presented.comparison?.schools.map((school) => school.school), ["hanafi", "maliki", "shafii", "hanbali"]);
  assert.equal(previewKey(differ.case), basisKey(differ.case.id, choice.basis));
  const refused = parsePreview(refusal.response);
  assert.ok(refused && refused.status === "choose_school");
  assert.equal(refused.presented.comparison?.schools.find((school) => school.school === "maliki")?.status, "refused");
  assert.ok(refused.rules.some((rule) => rule.code === "malikiyya_disputed"));

  const fresh = (fixture: Fixture) => JSON.parse(JSON.stringify(fixture.response)) as Body;
  const breakers: [string, Fixture, (body: Body) => void][] = [
    ["a null school without agreement", agree, (body) => delete body.agreement],
    ["agreement with a school", agree, (body) => (body.madhab = "hanbali")],
    ["an unknown agreement", agree, (body) => (body.agreement = "some")],
    ["a basis with a school while the body has none", agree, (body) => (body.basis.madhab = "hanbali")],
    ["a school body with an agreement", source("Hanbali wife and son with an estate"), (body) => (body.agreement = "all")],
    ["the schools' own bodies", differ, (body) => (body.schools = {})],
    ["no PresentedResult", differ, (body) => delete body.presented],
    ["rules that are not a list", differ, (body) => (body.rules = null)],
    ["a rule with no label", differ, (body) => (body.rules[0] = { code: "x" })],
    ["a basis with a school", differ, (body) => (body.basis.madhab = "hanafi")],
    ["an extra key", differ, (body) => (body.shares = [])],
  ];
  for (const [name, fixture, breaker] of breakers) {
    const body = fresh(fixture);
    breaker(body);
    assert.equal(parsePreview(body), null, name);
  }
});

test("a choose_school body may have no rules, when the schools differ in fractions alone", () => {
  const body = JSON.parse(JSON.stringify(fixtures.find((fixture) => fixture.title === "Differ: grandfather and full brother")!.response));
  body.rules = [];
  const parsed = parsePreview(body);
  assert.ok(parsed && parsed.status === "choose_school");
  assert.deepEqual(parsed.rules, []);
});

test("a refusal every school shares has no school and no choice", () => {
  const presented = (fixtures.find((fixture) => fixture.title === "Impossible family")!.response as { presented: unknown }).presented;
  const body = { status: "unavailable", madhab: null, reason: "invalid_family", basis: { ...BASE, madhab: null, heirs: BASE.heirs.map(({ id, relationship }) => ({ id, relationship })) }, presented };
  const preview = parsePreview({ ...body, basis: { madhab: null, gender: "male", estate: "8000", heirs: body.basis.heirs } });
  assert.ok(preview && preview.status === "unavailable");
  assert.equal(preview.madhab, null);
});

test("a preview is kept only for the revision of the case on screen", () => {
  const preview = { status: "not_ready" } as const;
  assert.deepEqual(acceptRevision(4, { kind: "preview", preview, revision: 4 }), { kind: "preview", preview, revision: 4 });
  assert.equal(acceptRevision(4, { kind: "preview", preview, revision: 3 }), null, "an older preview is discarded");
  assert.deepEqual(acceptRevision(4, { kind: "preview", preview, revision: 5 }), { kind: "replaced" });
  assert.deepEqual(acceptRevision(4, { kind: "preview", preview }), { kind: "preview", preview }, "no revision, nothing to compare");
  assert.deepEqual(acceptRevision(4, { kind: "failed" }), { kind: "failed" });
});

test("every locale words the offline block", () => {
  for (const locale of locales) assert.ok(messages[locale].interview.offlineEditing.length > 0, locale);
});

test("a same-family revision change leaves the request pending", () => {
  const settled = { key: "k", attempt: 0, revision: 1, outcome: "x" };
  assert.equal(isPending(true, { key: "k", attempt: 0, revision: 1 }, settled), false);
  assert.equal(isPending(true, { key: "k", attempt: 0, revision: 2 }, settled), true);
  assert.equal(isPending(true, { key: "k", attempt: 1, revision: 1 }, settled), true);
  assert.equal(isPending(false, { key: "k", attempt: 1, revision: 1 }, settled), false);
});

test("previewRows exposes the served Obligatory bequest block and marks only its beneficiary rows", () => {
  const block = JSON.parse(readFileSync(join(dir, "..", "..", "..", "contracts", "fixtures", "presented_result", "country-bequest.json"), "utf8"));
  const base = previewFixtures.find((fixture) => fixture.title === "Hanbali wife and son with an estate")!.response as Record<string, unknown>;
  const heirs = ["W", "X", "G", "H"].map((id) => ({ id, relationship: id === "W" ? "wife" : id === "X" ? "son" : id === "G" ? "son_of_son" : "daughter_of_son" }));
  const { agreement: _agreement, ...rest } = base as Record<string, unknown>; // eslint-disable-line @typescript-eslint/no-unused-vars
  const preview = parsePreview({
    ...rest, madhab: null,
    basis: { ...(base.basis as object), madhab: null, heirs, country: { preset_id: "zy", preset_version: "2026-01-01" } },
    presented: block,
  }) as Extract<Preview, { status: "available" }>;
  assert.equal(preview.status, "available");
  const { rows, bequest } = previewRows(preview);
  assert.deepEqual(rows.filter((row) => row.bequest).map((row) => row.heirId), ["G", "H"]);
  assert.ok(bequest);
  assert.equal(bequest.fraction, block.bequest.share.text);
  assert.equal(bequest.amount, block.bequest.amount.text);
  assert.equal(bequest.positive, true);
  assert.deepEqual(bequest.beneficiaries, ["G", "H"]);
  assert.equal(bequest.remainder.text, block.bequest.remainder.text);
  assert.deepEqual(bequest.steps.map((step) => step.key), block.bequest.steps.map((step: { key: string }) => step.key));
  assert.ok(bequest.steps.every((step) => step.sources.length > 0));
});

test("the preview key names the currency of a case that has one of its own, and a legacy SAR case keeps its key", () => {
  const legacy = previewKey(BASE);
  assert.equal(previewKey({ ...BASE, currency: { code: "SAR", explicit: true } }), legacy);
  const euro = previewKey({ ...BASE, currency: { code: "EUR", explicit: false } });
  assert.notEqual(euro, legacy);
  assert.notEqual(previewKey({ ...BASE, currency: { code: "USD", explicit: false } }), euro);
  assert.notEqual(previewKey({ ...BASE, currency: { code: "SAR", explicit: false } }), legacy);
  // The server's basis says the same code, so a preview for this currency reconciles with the case.
  assert.equal(basisKey(BASE.id, { madhab: BASE.madhab, gender: "male", estate: null, heirs: [], currency: "EUR" }),
    previewKey({ ...BASE, deceased: { gender: "male", estate: null }, heirs: [], currency: { code: "EUR", explicit: false } }));
});
