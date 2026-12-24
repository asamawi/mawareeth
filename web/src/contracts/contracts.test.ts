import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { test } from "node:test";

import { MADHAB_IDS, RELATIONSHIP_IDS, isGender } from "../api/case.ts";

import {
  CODES, CONTRACT_VERSIONS, ContractError, dumpBasis, dumpCatalog, dumpComparison, dumpFamily, dumpPresentedResult,
  dumpPreset, dumpResult, parseBasis, parseCatalog, parseComparison, parseFamily, parsePresentedResult, parsePreset,
  parseResult,
} from "./index.ts";

const contractsUrl = (path: string) => new URL(`../../../contracts/${path}`, import.meta.url);
const readJson = (path: string) => JSON.parse(readFileSync(contractsUrl(path), "utf8"));

const PARSERS: Record<string, [(data: unknown) => unknown, (value: never) => unknown]> = {
  family: [parseFamily, dumpFamily],
  basis: [parseBasis, dumpBasis],
  result: [parseResult, dumpResult],
  comparison: [parseComparison, dumpComparison],
  presented_result: [parsePresentedResult, dumpPresentedResult],
  preset: [parsePreset, dumpPreset],
  catalog: [parseCatalog, dumpCatalog],
};

test("every valid fixture round-trips", () => {
  for (const [name, [parse, dump]] of Object.entries(PARSERS)) {
    const files = readdirSync(contractsUrl(`fixtures/${name}/`)).filter((f) => f.endsWith(".json"));
    assert.ok(files.length > 0, name);
    for (const file of files) {
      const document = readJson(`fixtures/${name}/${file}`);
      assert.deepEqual(dump(parse(document) as never), document, `${name}/${file}`);
    }
  }
});

test("every invalid fixture throws its exact code, except resolver-only cases", () => {
  for (const [name, [parse]] of Object.entries(PARSERS)) {
    const cases: { name: string; input: unknown; error: string; presets?: unknown }[] = readJson(`fixtures/invalid/${name}.json`);
    assert.ok(cases.length > 0, name);
    for (const c of cases) {
      if (c.presets !== undefined && c.error === "preset_unavailable") continue;
      assert.throws(
        () => parse(c.input),
        (error: unknown) => {
          assert.ok(error instanceof ContractError, `${name}: ${c.name}`);
          assert.equal(error.code, c.error, `${name}: ${c.name}`);
          assert.deepEqual(Object.keys(error.toDict()).sort(), ["detail", "error"]);
          assert.equal(typeof error.detail, "string");
          return true;
        },
        `${name}: ${c.name}`,
      );
    }
  }
});

test("fractions are exact and never normalised", () => {
  const blocked = readJson("fixtures/result/blocked.json");
  const withShare = (share: unknown) => {
    const copy = structuredClone(blocked);
    copy.allocations[0].share = share;
    return copy;
  };
  assert.deepEqual(parseResult(withShare({ numerator: 1, denominator: 6 })).allocations[0].share, { numerator: 1, denominator: 6 });
  for (const share of [
    0.5, { numerator: 2, denominator: 4 }, { numerator: 1, denominator: 0 }, { numerator: -1, denominator: 6 },
    { numerator: true, denominator: 6 }, { numerator: 2 ** 53, denominator: 1 },
  ]) {
    assert.throws(() => parseResult(withShare(share)), (e: unknown) => e instanceof ContractError && e.code === "invalid_contract");
  }
});

test("codes.ts equals codes.json and the versions equal the manifest", () => {
  assert.deepEqual(CODES, readJson("codes.json"));
  assert.deepEqual(CONTRACT_VERSIONS, readJson("manifest.json"));
});

test("the web app's own code lists equal the shared vocabulary", () => {
  const shared = readJson("codes.json");
  assert.deepEqual([...MADHAB_IDS], shared.schools);
  assert.deepEqual([...RELATIONSHIP_IDS], shared.relationships);
  for (const gender of shared.genders) assert.ok(isGender(gender), gender);
  for (const other of ["other", "", "Male", null]) assert.ok(!isGender(other), String(other));
});

test("a family heir number is optional, a whole number from 1, and unique per relationship in an estate", () => {
  const document = readJson("fixtures/family/numbered-heirs.json");
  const withNumber = (number: unknown) => {
    const copy = structuredClone(document);
    copy.estates[0].heirs[0].number = number;
    return copy;
  };
  for (const bad of [0, -1, 1.5, "2", null, true]) {
    assert.throws(() => parseFamily(withNumber(bad)), (e: unknown) => e instanceof ContractError && e.code === "invalid_contract");
  }
  const repeated = structuredClone(document);
  repeated.estates[1].heirs[1].number = 1;
  repeated.estates[1].heirs[0].number = 1;
  repeated.estates[1].heirs[0].relationship = "wife";
  repeated.estates[1].heirs[1].relationship = "wife";
  assert.throws(() => parseFamily(repeated), (e: unknown) => e instanceof ContractError && e.code === "invalid_contract");
  assert.equal(parseFamily(document).estates[0].heirs[0].number, 2);
});

test("a died-before person's number is optional, a whole number from 1, refused on others and unique with the first estate", () => {
  const document = readJson("fixtures/family/numbered-heirs.json");
  const died = (doc: typeof document) => doc.persons.find((p: { status: string }) => p.status === "died_before_or_with");
  const refused = (doc: unknown) => assert.throws(() => parseFamily(doc), (e: unknown) => e instanceof ContractError && e.code === "invalid_contract");
  assert.equal(parseFamily(document).persons.find((p) => p.status === "died_before_or_with")?.number, 2);
  for (const bad of [0, -1, 1.5, "2", null, true]) {
    const copy = structuredClone(document);
    died(copy).number = bad;
    refused(copy);
  }
  const alive = structuredClone(document);
  alive.persons.find((p: { status: string }) => p.status === "alive").number = 1;
  refused(alive);
  const clash = structuredClone(document);
  died(clash).number = 1;
  refused(clash);
  const plain = structuredClone(document);
  delete died(plain).number;
  assert.equal(parseFamily(plain).persons.find((p) => p.status === "died_before_or_with")?.number, undefined);
});

test("a living spouse of someone who died before or with the root may carry no relationship", () => {
  const document = (kind: string, status = "alive") => ({
    version: 1, root: "root",
    persons: [
      { id: "S", gender: "male", name: null, relationship: "son", status: "died_before_or_with", death_order: null },
      { id: "W", gender: "female", name: null, relationship: null, status, death_order: null },
    ],
    edges: [{ kind, from: "W", to: "S" }],
    estates: [{ order: 1, deceased: "root", heirs: [] }], answers: [], gifts: [], bequests: [],
    estate: { amount_minor: null, currency: null },
  });
  assert.equal(parseFamily(document("spouse_of")).persons[1].relationship, null);
  assert.deepEqual(dumpFamily(parseFamily(document("spouse_of"))), document("spouse_of"));
  for (const bad of [document("parent_of"), document("spouse_of", "died_before_or_with")]) {
    assert.throws(() => parseFamily(bad), (e: unknown) => e instanceof ContractError && e.code === "invalid_contract");
  }
});

test("the Egypt codes parse in a result allocation and in presented evidence", () => {
  const blocked = readJson("fixtures/result/blocked.json");
  const pairs: [string, string | null, string | null][] = [
    ["grandfather_by_siblings_present", "with_siblings", "muqasama"],
    ["grandfather_by_siblings_present", "with_siblings", "residue_after_shares"],
    ["grandfather_by_siblings_present", "with_siblings", "sixth_of_estate"],
    ["distant_kin_ranked", "distant_class_1", null],
    ["distant_kin_ranked", "distant_class_2", null],
    ["distant_kin_ranked", "distant_class_4", null],
    ["distant_kin_ranked", "distant_class_4_equal", null],
  ];
  const presented = readJson("fixtures/presented_result/country-bequest-eg-ar.json");
  for (const [rule, condition, option] of pairs) {
    const copy = structuredClone(blocked);
    Object.assign(copy.allocations[0], { kind: "residue", stage: null, rule, condition, option, blocked_by: null });
    const parsed = parseResult(copy).allocations[0];
    assert.deepEqual([parsed.rule, parsed.condition, parsed.option], [rule, condition, option]);
    const shown = structuredClone(presented);
    const heir = shown.evidence[0].heirs[0];
    const label = (code: string | null) => (code === null ? null : { code, text: code });
    Object.assign(heir, { rule: label(rule), condition: label(condition), option: label(option), blocked_by: null });
    assert.equal(parsePresentedResult(shown).evidence[0].heirs[0].rule.code, rule);
  }
});

test("a result refused for a death before the law parses", () => {
  const document = readJson("fixtures/result/refused.json");
  document.refusal = { reason: "death_before_law_unsupported" };
  assert.equal(parseResult(document).refusal?.reason, "death_before_law_unsupported");
});

test("a preset's applies_from must be a real date", () => {
  const document = readJson("fixtures/preset/zz-2019-07-02.json");
  assert.equal(parsePreset(document).settings.applies_from, "2019-07-02");
  for (const bad of ["2019-02-30", true, 2019, "2 July 2019"]) {
    assert.throws(() => parsePreset({ ...document, settings: { applies_from: bad } }),
      (e: unknown) => e instanceof ContractError && e.code === "invalid_contract", String(bad));
  }
});

test("the Morocco codes parse in a result allocation, in blocked rows and in presented evidence", () => {
  const blocked = readJson("fixtures/result/blocked.json");
  const presented = readJson("fixtures/presented_result/country-bequest-ma-fr.json");
  const rows: [string, string | null, string | null, string | null, string, number][] = [
    ["grandfather_malikiyya", "with_siblings", "residue_after_shares", null, "residue", 0],
    ["blocked", null, null, "not_an_heir", "blocked", 2],
  ];
  for (const [rule, condition, option, blockedBy, kind, index] of rows) {
    const copy = structuredClone(blocked);
    Object.assign(copy.allocations[index], { kind, stage: null, rule, condition, option, blocked_by: blockedBy });
    const parsed = parseResult(copy).allocations[index];
    assert.deepEqual([parsed.rule, parsed.condition, parsed.option, parsed.blocked_by], [rule, condition, option, blockedBy]);
    const shown = structuredClone(presented);
    const heir = shown.evidence[0].heirs[0];
    const label = (code: string | null) => (code === null ? null : { code, text: code });
    Object.assign(heir, { rule: label(rule), condition: label(condition), option: label(option), blocked_by: label(blockedBy) });
    assert.equal(parsePresentedResult(shown).evidence[0].heirs[0].rule.code, rule);
  }
});
