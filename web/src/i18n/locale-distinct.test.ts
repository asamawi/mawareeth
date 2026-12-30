import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

import { type TermKey } from "./catalog.generated.ts";
import { terms } from "./terms.generated.ts";
import { messages } from "./messages.ts";
import { publicText } from "./public-pages.ts";

// Story 18.4: Indonesian and Malay are separate Locales, never copies of each other.
// The confirmed relationship terms where the owner's table gives two different words.
const DIFFERENT = [
  "son", "son_of_son", "daughter_of_son", "son_of_son_of_son", "daughter_of_son_of_son", "son_of_daughter", "daughter_of_daughter",
  "father", "grandfather", "maternal_grandfather", "paternal_grandmother", "maternal_grandmother", "wife",
  "brother", "sister", "paternal_brother", "paternal_sister", "maternal_brother", "son_of_brother", "son_of_paternal_brother",
  "uncle", "paternal_uncle", "son_of_uncle", "son_of_paternal_uncle", "paternal_aunt", "maternal_uncle", "maternal_aunt",
] as const;

function everyString(value: unknown, into: string[] = []): string[] {
  if (typeof value === "string") into.push(value);
  else if (Array.isArray(value)) value.forEach((item) => everyString(item, into));
  else if (value && typeof value === "object") Object.values(value).forEach((item) => everyString(item, into));
  return into;
}

test("the confirmed relationship terms differ between id and ms where the owner table gives different words", () => {
  for (const id of DIFFERENT) {
    const key = `relationship.${id}` as TermKey;
    assert.notEqual(terms.id[key], terms.ms[key], key);
  }
});

test("a son is Anak laki-laki in Indonesian and Anak lelaki in Malay", () => {
  assert.equal(terms.id["relationship.son"], "Anak laki-laki");
  assert.equal(terms.ms["relationship.son"], "Anak lelaki");
  assert.equal(terms.id["bequest.label"], "Wasiat wajibah");
  assert.equal(terms.ms["bequest.label"], "Wasiat wajibah");
  assert.equal(terms.id["comparison.same_in_all_schools"], "Hasil yang sama dalam keempat mazhab Sunni");
  assert.equal(terms.ms["comparison.same_in_all_schools"], "Keputusan yang sama dalam keempat-empat mazhab Sunni");
});

test("no Malay text says pewaris, the Indonesian word for the deceased", () => {
  const malay = [...Object.values(terms.ms), ...everyString(messages.ms), ...everyString(publicText.ms)];
  assert.ok(malay.length > 500);
  const offending = malay.filter((text) => /pewaris/i.test(text));
  assert.deepEqual(offending, []);
});

test("the two catalogs hold their own wording on every general term", () => {
  const same = (Object.keys(terms.id) as TermKey[]).filter((key) => terms.id[key] === terms.ms[key]);
  // Brand names, codes and a few shared words may coincide; the confirmed differing terms never do.
  for (const id of DIFFERENT) assert.ok(!same.includes(`relationship.${id}` as TermKey), id);
  assert.ok(same.length < Object.keys(terms.id).length / 2, `${same.length} of ${Object.keys(terms.id).length} terms are identical`);
});

// The owner-confirmed relationship terms (2026-12-21), the Q1 table in
// _bmad-output/implementation-artifacts/bmad-build-auto-result-18-4-use-mawareeth-in-indonesian-and-malay.md.
const CONFIRMED: readonly (readonly [string, string, string])[] = [
  ["relationship.son", "Anak laki-laki", "Anak lelaki"],
  ["relationship.daughter", "Anak perempuan", "Anak perempuan"],
  ["relationship.son_of_son", "Cucu laki-laki dari anak laki-laki", "Cucu lelaki daripada anak lelaki"],
  ["relationship.daughter_of_son", "Cucu perempuan dari anak laki-laki", "Cucu perempuan daripada anak lelaki"],
  ["relationship.son_of_son_of_son", "Cicit laki-laki dari garis laki-laki", "Cicit lelaki daripada jalur lelaki"],
  ["relationship.daughter_of_son_of_son", "Cicit perempuan dari garis laki-laki", "Cicit perempuan daripada jalur lelaki"],
  ["relationship.son_of_daughter", "Cucu laki-laki dari anak perempuan", "Cucu lelaki daripada anak perempuan"],
  ["relationship.daughter_of_daughter", "Cucu perempuan dari anak perempuan", "Cucu perempuan daripada anak perempuan"],
  ["relationship.father", "Ayah", "Bapa"],
  ["relationship.mother", "Ibu", "Ibu"],
  ["relationship.grandfather", "Kakek dari pihak ayah", "Datuk sebelah bapa"],
  ["relationship.maternal_grandfather", "Kakek dari pihak ibu", "Datuk sebelah ibu"],
  ["relationship.paternal_grandmother", "Nenek dari pihak ayah", "Nenek sebelah bapa"],
  ["relationship.maternal_grandmother", "Nenek dari pihak ibu", "Nenek sebelah ibu"],
  ["relationship.husband", "Suami", "Suami"],
  ["relationship.wife", "Istri", "Isteri"],
  ["relationship.brother", "Saudara laki-laki sekandung", "Saudara lelaki seibu sebapa"],
  ["relationship.sister", "Saudara perempuan sekandung", "Saudara perempuan seibu sebapa"],
  ["relationship.paternal_brother", "Saudara laki-laki seayah", "Saudara lelaki sebapa"],
  ["relationship.paternal_sister", "Saudara perempuan seayah", "Saudara perempuan sebapa"],
  ["relationship.maternal_brother", "Saudara laki-laki seibu", "Saudara lelaki seibu"],
  ["relationship.maternal_sister", "Saudara perempuan seibu", "Saudara perempuan seibu"],
  ["relationship.son_of_brother", "Anak laki-laki dari saudara laki-laki sekandung", "Anak lelaki kepada saudara lelaki seibu sebapa"],
  ["relationship.son_of_paternal_brother", "Anak laki-laki dari saudara laki-laki seayah", "Anak lelaki kepada saudara lelaki sebapa"],
  ["relationship.uncle", "Paman sekandung dari pihak ayah", "Bapa saudara seibu sebapa"],
  ["relationship.paternal_uncle", "Paman seayah dari pihak ayah", "Bapa saudara sebapa"],
  ["relationship.son_of_uncle", "Anak laki-laki dari paman sekandung", "Anak lelaki kepada bapa saudara seibu sebapa"],
  ["relationship.son_of_paternal_uncle", "Anak laki-laki dari paman seayah", "Anak lelaki kepada bapa saudara sebapa"],
  ["relationship.paternal_aunt", "Bibi dari pihak ayah", "Ibu saudara sebelah bapa"],
  ["relationship.maternal_uncle", "Paman dari pihak ibu", "Bapa saudara sebelah ibu"],
  ["relationship.maternal_aunt", "Bibi dari pihak ibu", "Ibu saudara sebelah ibu"],
];

test("every relationship term in both catalogs equals the owner-confirmed table value", () => {
  assert.equal(CONFIRMED.length, 31);
  const relationshipKeys = (Object.keys(terms.id) as TermKey[]).filter((key) => key.startsWith("relationship."));
  assert.equal(relationshipKeys.length, CONFIRMED.length);
  for (const [key, indonesian, malay] of CONFIRMED) {
    assert.equal(terms.id[key as TermKey], indonesian, `id ${key}`);
    assert.equal(terms.ms[key as TermKey], malay, `ms ${key}`);
  }
});

// Story 18.5: Turkish. The owner confirmed the Proposed column of the Q1 table on 2026-12-22. The test reads that table
// from the result file, so the catalog is held to the owner's words and not to a copy of them.
const here = dirname(fileURLToPath(import.meta.url));
const TURKISH_RESULT = join(here, "..", "..", "..", "_bmad-output", "implementation-artifacts", "bmad-build-auto-result-18-5-use-mawareeth-in-turkish.md");

function ownerTable(path = TURKISH_RESULT): Map<string, string> {
  const rows = new Map<string, string>();
  for (const line of readFileSync(path, "utf8").split(/\r?\n/)) {
    const cells = line.split("|").map((cell) => cell.trim());
    // | Key | English | Arabic | Proposed | Alternative |
    if (cells.length >= 6 && /^(relationship|bequest)\.[a-z_.]+$/.test(cells[1])) rows.set(cells[1], cells[4]);
  }
  return rows;
}

function turkishPoText(): string {
  return readFileSync(join(here, "..", "..", "..", "locale", "tr", "LC_MESSAGES", "django.po"), "utf8");
}

test("every Turkish relationship term and the Obligatory bequest equal the owner's Proposed column", () => {
  const owner = ownerTable();
  const relationshipKeys = (Object.keys(terms.tr) as TermKey[]).filter((key) => key.startsWith("relationship."));
  assert.equal(relationshipKeys.length, 31);
  for (const key of relationshipKeys) assert.equal(terms.tr[key], owner.get(key), key);
  assert.equal(terms.tr["bequest.label"], owner.get("bequest.label"));
  assert.equal(terms.tr["bequest.label"], "Vacip vasiyet");
});

test("the other confirmed Turkish terms are used verbatim", () => {
  assert.deepEqual(
    ["hanafi", "maliki", "shafii", "hanbali", "jafari"].map((id) => terms.tr[`school.${id}` as TermKey]),
    ["Hanefi", "Maliki", "Şafii", "Hanbeli", "Caferi"],
  );
  assert.equal(terms.tr["comparison.same_in_all_schools"], "Dört Sünni mezhepte de aynı sonuç");
  assert.ok(terms.tr["proof.step.radd"].startsWith("Redd"));
  assert.ok(terms.tr["proof.step.awl"].startsWith("Avl"));
  assert.equal(terms.tr["table.column.radd"], "Redd");
  assert.equal(terms.tr["table.column.radd_calc"], "Redd hesabı");
  assert.equal(terms.tr["table.column.awl"], "Avl");
  assert.ok(/Redd/.test(terms.tr["proof.school_rule.radd"]) && /Redd/.test(terms.tr["proof.school_rule.radd_later_scholars"]));
  assert.equal(messages.tr.interview.madhabLabel, "Mezhep");
  const po = turkishPoText();
  assert.match(po, /msgid "Shortage"\nmsgstr "Redd"/);
  assert.match(po, /msgid "Shortage calc"\nmsgstr "Redd hesabı"/);
  assert.match(po, /msgid "School"\nmsgstr "Mezhep"/);
});

test("the Turkish bequest texts say it goes to a child's descendants and is a fiqh rule, not civil law", () => {
  for (const key of ["bequest.step.eligibility", "bequest.beneficiary_note"] as const) {
    assert.match(terms.tr[key], /altsoy/, key);
    assert.match(terms.tr[key], /fıkıh/, key);
    assert.match(terms.tr[key], /medeni hukuk/, key);
  }
  assert.match(terms.tr["bequest.steps_heading"], /fıkıh/);
  const about = publicText.tr.about.limitsBody + publicText.tr.about.todayItems.join(" ");
  assert.ok(/vacip vasiyet/i.test(about) && /fıkıh/.test(about) && /medeni hukuk/.test(about));
  assert.ok(publicText.tr.faq.items.some((item) => /vacip vasiyet/i.test(item.a) && /fıkıh/.test(item.a)));
});

test("no Turkish text says üvey, and radd is never written as the everyday word red", () => {
  const texts: [string, string][] = [
    ...Object.entries(terms.tr).map(([key, text]): [string, string] => [`terms ${key}`, text]),
    ...everyString(messages.tr).map((text): [string, string] => ["messages.tr", text]),
    ...everyString(publicText.tr).map((text): [string, string] => ["publicText.tr", text]),
    ...turkishPoText().split("\n").filter((line) => line.startsWith("msgstr") || line.startsWith('"')).map((text): [string, string] => ["django.po", text]),
  ];
  assert.ok(texts.length > 1000);
  assert.deepEqual(texts.filter(([, text]) => /üvey/.test(text.toLocaleLowerCase("tr"))), []);
  assert.deepEqual(texts.filter(([, text]) => /(^|[^\p{L}])red([^\p{L}]|$)/u.test(text.toLocaleLowerCase("tr"))), []);
});

test("the Turkish catalog keeps dotted and dotless i", () => {
  assert.equal(terms.tr["relationship.son"].toLocaleUpperCase("tr"), "OĞUL");
  assert.equal("Miras bırakan".toLocaleUpperCase("tr"), "MİRAS BIRAKAN");
  assert.equal("İPTAL".toLocaleLowerCase("tr"), "iptal");
  assert.ok(/İ/.test(messages.tr.interview.deceasedCancel) && /ı/.test(terms.tr["relationship.paternal_grandmother"] + messages.tr.interview.heirsEmpty));
});

// Story 19.1: German. The owner confirmed the Proposed column of the Q1 table on 2026-12-29.
const GERMAN_RESULT = join(here, "..", "..", "..", "_bmad-output", "implementation-artifacts", "bmad-build-auto-result-19-1-publish-mawareeth-in-german.md");

function germanTexts(): [string, string][] {
  const po = readFileSync(join(here, "..", "..", "..", "locale", "de", "LC_MESSAGES", "django.po"), "utf8");
  return [
    ...Object.entries(terms.de).map(([key, text]): [string, string] => [`terms ${key}`, text]),
    ...everyString(messages.de).map((text): [string, string] => ["messages.de", text]),
    ...everyString(publicText.de).map((text): [string, string] => ["publicText.de", text]),
    ...po.split("\n").filter((line) => line.startsWith("msgstr") || line.startsWith('"')).map((text): [string, string] => ["django.po", text]),
  ];
}

test("every German relationship term and the Obligatory bequest equal the owner's Proposed column", () => {
  const owner = ownerTable(GERMAN_RESULT);
  const relationshipKeys = (Object.keys(terms.de) as TermKey[]).filter((key) => key.startsWith("relationship."));
  assert.equal(relationshipKeys.length, 31);
  for (const key of relationshipKeys) assert.equal(terms.de[key], owner.get(key), key);
  assert.equal(terms.de["bequest.label"], owner.get("bequest.label"));
  assert.equal(terms.de["bequest.label"], "Pflichtvermächtnis");
});

test("the other confirmed German terms are used verbatim", () => {
  assert.deepEqual(
    ["hanafi", "maliki", "shafii", "hanbali", "jafari"].map((id) => terms.de[`school.${id}` as TermKey]),
    ["Hanafitisch", "Malikitisch", "Schafiitisch", "Hanbalitisch", "Dschafaritisch"],
  );
  assert.equal(terms.de["comparison.same_in_all_schools"], "Gleiches Ergebnis in allen vier sunnitischen Rechtsschulen");
  assert.equal(terms.de["table.column.radd"], "Radd");
  assert.equal(terms.de["table.column.awl"], "Awl");
  assert.equal(messages.de.interview.madhabLabel, "Rechtsschule");
});

test("no German text says Stiefbruder or Stiefschwester, and Pflichtteil appears only to deny it", () => {
  const texts = germanTexts();
  assert.ok(texts.length > 1000);
  assert.deepEqual(texts.filter(([, text]) => /stiefbruder|stiefschwester|[\u0600-\u06ff]/i.test(text)), []);
  // The one permitted use denies it; anything left over, in any case, affirms it.
  assert.deepEqual(texts.filter(([, text]) => /pflichtteil/i.test(text.replaceAll("nicht der Pflichtteil", ""))), []);
});

test("the German Maliki texts name both grandmothers", () => {
  for (const key of ["proof.rule.grandfather_malikiyya", "refusal.malikiyya_disputed"] as const) {
    assert.match(terms.de[key], /Großmutter väterlicherseits/, key);
    assert.match(terms.de[key], /Großmutter mütterlicherseits/, key);
  }
});

// Story 19.2: Spanish. The owner confirmed the Proposed column of the Q1 table on 2026-12-29.
const SPANISH_RESULT = join(here, "..", "..", "..", "_bmad-output", "implementation-artifacts", "bmad-build-auto-result-19-2-publish-mawareeth-in-spanish.md");

function spanishTexts(): [string, string][] {
  const po = readFileSync(join(here, "..", "..", "..", "locale", "es", "LC_MESSAGES", "django.po"), "utf8");
  return [
    ...Object.entries(terms.es).map(([key, text]): [string, string] => [`terms ${key}`, text]),
    ...everyString(messages.es).map((text): [string, string] => ["messages.es", text]),
    ...everyString(publicText.es).map((text): [string, string] => ["publicText.es", text]),
    ...po.split("\n").filter((line) => line.startsWith("msgstr") || line.startsWith('"')).map((text): [string, string] => ["django.po", text]),
  ];
}

test("every Spanish relationship term and the Obligatory bequest equal the owner's Proposed column", () => {
  const owner = ownerTable(SPANISH_RESULT);
  const relationshipKeys = (Object.keys(terms.es) as TermKey[]).filter((key) => key.startsWith("relationship."));
  assert.equal(relationshipKeys.length, 31);
  for (const key of relationshipKeys) assert.equal(terms.es[key], owner.get(key), key);
  assert.equal(terms.es["bequest.label"], owner.get("bequest.label"));
  assert.equal(terms.es["bequest.label"], "Legado obligatorio");
});

test("the other confirmed Spanish terms are used verbatim", () => {
  assert.deepEqual(
    ["hanafi", "maliki", "shafii", "hanbali", "jafari"].map((id) => terms.es[`school.${id}` as TermKey]),
    ["Hanafí", "Malikí", "Shafií", "Hanbalí", "Yafarí"],
  );
  assert.equal(terms.es["comparison.same_in_all_schools"], "Mismo resultado en las cuatro escuelas suníes");
  assert.equal(terms.es["table.column.radd"], "Radd");
  assert.equal(terms.es["table.column.awl"], "Awl");
  assert.equal(messages.es.interview.madhabLabel, "Escuela");
});

test("no Spanish text says hermanastro or hermanastra, and legítima appears only to deny it", () => {
  const texts = spanishTexts();
  assert.ok(texts.length > 1000);
  assert.deepEqual(texts.filter(([, text]) => /hermanastr|[\u0600-\u06ff]/i.test(text)), []);
  // The one permitted use denies it; anything left over, in any case, affirms it.
  assert.deepEqual(texts.filter(([, text]) => /leg[ií]tima/i.test(text.normalize("NFC").replaceAll("no es la legítima", ""))), []);
});

test("the Spanish Maliki texts name both grandmothers", () => {
  for (const key of ["proof.rule.grandfather_malikiyya", "refusal.malikiyya_disputed"] as const) {
    assert.match(terms.es[key], /abuela \(paterna o materna\)|abuela paterna o materna/, key);
  }
});

// Story 19.3: Italian. The owner confirmed the Proposed column of the Q1 table on 2026-12-29.
const ITALIAN_RESULT = join(here, "..", "..", "..", "_bmad-output", "implementation-artifacts", "bmad-build-auto-result-19-3-publish-mawareeth-in-italian.md");

function italianTexts(): [string, string][] {
  const po = readFileSync(join(here, "..", "..", "..", "locale", "it", "LC_MESSAGES", "django.po"), "utf8");
  return [
    ...Object.entries(terms.it).map(([key, text]): [string, string] => [`terms ${key}`, text]),
    ...everyString(messages.it).map((text): [string, string] => ["messages.it", text]),
    ...everyString(publicText.it).map((text): [string, string] => ["publicText.it", text]),
    ...po.split("\n").filter((line) => line.startsWith("msgstr") || line.startsWith('"')).map((text): [string, string] => ["django.po", text]),
  ];
}

test("every Italian relationship term and the Obligatory bequest equal the owner's Proposed column", () => {
  const owner = ownerTable(ITALIAN_RESULT);
  const relationshipKeys = (Object.keys(terms.it) as TermKey[]).filter((key) => key.startsWith("relationship."));
  assert.equal(relationshipKeys.length, 31);
  for (const key of relationshipKeys) assert.equal(terms.it[key], owner.get(key), key);
  assert.equal(terms.it["bequest.label"], owner.get("bequest.label"));
  assert.equal(terms.it["bequest.label"], "Legato obbligatorio");
});

test("the other confirmed Italian terms are used verbatim", () => {
  assert.deepEqual(
    ["hanafi", "maliki", "shafii", "hanbali", "jafari"].map((id) => terms.it[`school.${id}` as TermKey]),
    ["Hanafita", "Malikita", "Sciafiita", "Hanbalita", "Giafarita"],
  );
  assert.equal(terms.it["comparison.same_in_all_schools"], "Stesso risultato in tutte e quattro le scuole sunnite");
  assert.equal(terms.it["table.column.radd"], "Radd");
  assert.equal(terms.it["table.column.awl"], "Awl");
  assert.equal(messages.it.interview.madhabLabel, "Scuola");
});

test("no Italian text says fratellastro or sorellastra, and legittima appears only to deny it", () => {
  const texts = italianTexts();
  assert.ok(texts.length > 1000);
  assert.deepEqual(texts.filter(([, text]) => /fratellastr|sorellastr|[\u0600-\u06ff]/i.test(text)), []);
  // The one permitted use denies it; anything left over, in any case, affirms it.
  assert.deepEqual(texts.filter(([, text]) => /legittima/i.test(text.normalize("NFC").replaceAll("non è la legittima", ""))), []);
});

test("the Italian Maliki texts name both grandmothers", () => {
  for (const key of ["proof.rule.grandfather_malikiyya", "refusal.malikiyya_disputed"] as const) {
    assert.match(terms.it[key], /nonna \(paterna o materna\)|nonna paterna o materna/, key);
  }
});

// Story 19.4: Simplified Chinese. The owner confirmed the Proposed column of the Q1 table on 2026-12-29.
const CHINESE_RESULT = join(here, "..", "..", "..", "_bmad-output", "implementation-artifacts", "bmad-build-auto-result-19-4-publish-mawareeth-in-simplified-chinese.md");

function chineseTexts(): [string, string][] {
  // The project's catalog, and the one that adds to Django's own messages.
  const po = ["zh", "zh_Hans"].map((name) => readFileSync(join(here, "..", "..", "..", "locale", name, "LC_MESSAGES", "django.po"), "utf8")).join("\n");
  return [
    ...Object.entries(terms.zh).map(([key, text]): [string, string] => [`terms ${key}`, text]),
    ...everyString(messages.zh).map((text): [string, string] => ["messages.zh", text]),
    ...everyString(publicText.zh).map((text): [string, string] => ["publicText.zh", text]),
    ...po.split("\n").filter((line) => line.startsWith("msgstr") || line.startsWith('"')).map((text): [string, string] => ["django.po", text]),
  ];
}

test("every Chinese relationship term and the Obligatory bequest equal the owner's Proposed column", () => {
  const owner = ownerTable(CHINESE_RESULT);
  const relationshipKeys = (Object.keys(terms.zh) as TermKey[]).filter((key) => key.startsWith("relationship."));
  assert.equal(relationshipKeys.length, 31);
  for (const key of relationshipKeys) assert.equal(terms.zh[key], owner.get(key), key);
  assert.equal(terms.zh["bequest.label"], owner.get("bequest.label"));
  assert.equal(terms.zh["bequest.label"], "强制遗赠");
});

test("the other confirmed Chinese terms are used verbatim", () => {
  assert.deepEqual(
    ["hanafi", "maliki", "shafii", "hanbali", "jafari"].map((id) => terms.zh[`school.${id}` as TermKey]),
    ["哈乃斐", "马立克", "沙斐仪", "罕百里", "贾法里"],
  );
  assert.equal(terms.zh["comparison.same_in_all_schools"], "四个逊尼派教法学派结果相同");
  assert.equal(terms.zh["table.column.radd"], "余额返还");
  assert.equal(terms.zh["table.column.awl"], "份额递减");
  assert.equal(messages.zh.interview.madhabLabel, "教法学派");
});

test("no Chinese text says step-sibling or Arabic, and 必留份 appears only to deny it", () => {
  const texts = chineseTexts();
  assert.ok(texts.length > 1000);
  assert.deepEqual(texts.filter(([, text]) => /继兄|继姐|继弟|继妹|[\u0600-\u06ff]/.test(text)), []);
  assert.deepEqual(texts.filter(([, text]) => text.replaceAll("不是必留份", "").replaceAll("并非必留份", "").includes("必留份")), []);
});

test("no Chinese text holds a character outside the Simplified set", () => {
  // GB 2312 leaves out nearly every Traditional-only character. Decoding every two-byte GB 2312 code gives its
  // characters; the few Traditional forms it does hold are taken out.
  const decoder = new TextDecoder("gbk");
  const simplified = new Set<string>();
  for (let high = 0xb0; high <= 0xf7; high += 1) {
    for (let low = 0xa1; low <= 0xfe; low += 1) simplified.add(decoder.decode(new Uint8Array([high, low])));
  }
  for (const traditional of "後於乾徵著麼") simplified.delete(traditional);
  const han = /\p{Script=Han}/u;
  const outside = chineseTexts().flatMap(([where, text]) => [...text].filter((c) => han.test(c) && !simplified.has(c)).map((c) => `${where}: ${c}`));
  assert.deepEqual(outside, []);
});

test("the Chinese Maliki texts name both grandmothers", () => {
  for (const key of ["proof.rule.grandfather_malikiyya", "refusal.malikiyya_disputed"] as const) {
    assert.match(terms.zh[key], /母亲（或者祖母或外祖母）/, key);
  }
});
