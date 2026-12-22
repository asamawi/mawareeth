import assert from "node:assert/strict";
import { test } from "node:test";

import {
  checkEdit,
  dumpReview,
  locateTsLiteral,
  parseReview,
  parseTs,
  recordOutcome,
  replacePoMsgstr,
  replaceTsLiteral,
  resetOnEdit,
  resetStale,
  setCatalogReview,
  setCatalogText,
} from "./review-edit.ts";
import { parsePo, type CopyReview } from "./validate.ts";

const TS = [
  "const term = (key: string) => key;",
  "export const messages: Record<string, unknown> = {",
  "  ar: {",
  '    interview: {"previewFailed": "فشل", bare: \'it\\\'s\', quoted: "same"},',
  "    items: [{ title: `one`, body: \"b0\" }, { title: \"two\", body: \"b1\" }],",
  "    relationships: { son: term('relationship.son') },",
  "  },",
  "  fr: {",
  '    interview: {"previewFailed": "échec", bare: "same", quoted: "same"},',
  "  },",
  "};",
  "",
].join("\r\n");

function ok<T extends { ok: boolean }>(value: T): Extract<T, { ok: true }> {
  assert.equal(value.ok, true, JSON.stringify(value));
  return value as Extract<T, { ok: true }>;
}

test("replaceTsLiteral changes only the addressed literal, whatever the key and quote style", () => {
  const a = ok(replaceTsLiteral(TS, "messages", "ar", "interview.previewFailed", 'نص "جديد"'));
  assert.equal(a.source, TS.replace('"فشل"', '"نص \\"جديد\\""'));
  const b = ok(replaceTsLiteral(TS, "messages", "ar", "interview.bare", "don't"));
  assert.equal(b.source, TS.replace("'it\\'s'", "'don\\'t'"));
  // The same text under another key and another locale is untouched.
  const c = ok(replaceTsLiteral(TS, "messages", "fr", "interview.bare", "x"));
  assert.equal(c.source, TS.replace('bare: "same", quoted: "same"', 'bare: "x", quoted: "same"'));
  assert.ok(c.source.includes("\r\n"));
});

test("replaceTsLiteral follows array paths and template literals", () => {
  const a = ok(replaceTsLiteral(TS, "messages", "ar", "items[1].body", "B1"));
  assert.equal(a.source, TS.replace('"b1"', '"B1"'));
  const b = ok(replaceTsLiteral(TS, "messages", "ar", "items[0].title", "a`b${c}\nd"));
  assert.ok(b.source.includes("title: `a\\`b\\${c}\\nd`"));
});

test("a leaf that is not a string literal, or a missing path, is refused with a reason", () => {
  const call = replaceTsLiteral(TS, "messages", "ar", "relationships.son", "x");
  assert.equal(call.ok, false);
  assert.match((call as { reason: string }).reason, /not a plain string literal \(CallExpression\)/);
  assert.equal(replaceTsLiteral(TS, "messages", "ar", "interview.nope", "x").ok, false);
  assert.equal(replaceTsLiteral(TS, "nothing", "ar", "interview.bare", "x").ok, false);
  assert.equal(locateTsLiteral(parseTs(TS), "messages", "ar", "items[5].body").ok, false);
});

const PO = [
  "# header",
  'msgid ""',
  'msgstr ""',
  '"Language: fr\\n"',
  "",
  "#: calc/models.py:1",
  'msgid "Cancel"',
  'msgstr "Annuler"',
  "",
  "#: calc/models.py:2",
  'msgid ""',
  '"A long source line that wraps "',
  '"over two lines"',
  'msgstr ""',
  '"Une longue ligne "',
  '"sur deux lignes"',
  "",
  'msgctxt "menu"',
  'msgid "Open"',
  'msgstr "Ouvrir"',
  "",
  'msgid "item"',
  'msgid_plural "items"',
  'msgstr[0] "objet"',
  'msgstr[1] "objets"',
  "",
].join("\r\n");

test("replacePoMsgstr replaces a single-line msgstr and keeps the rest and the line endings", () => {
  const r = ok(replacePoMsgstr(PO, "Cancel", 'Annuler "tout"\nfin'));
  assert.equal(r.po.includes('msgstr ""\r\n"Annuler \\"tout\\"\\n"\r\n"fin"'), true, r.po);
  assert.equal(r.po.replace(/msgstr ""\r\n"Annuler[^]*?"fin"/, 'msgstr "Annuler"'), PO);
  const entries = parsePo(r.po).entries;
  assert.equal(entries.find((e) => e.msgid === "Cancel")?.msgstr[0], 'Annuler "tout"\nfin');
});

test("replacePoMsgstr handles multi-line msgstr, contexts and refuses plurals", () => {
  const long = "Un texte nettement plus long que la limite de soixante-dix-neuf colonnes, pour forcer le retour à la ligne.";
  const r = ok(replacePoMsgstr(PO, "A long source line that wraps over two lines", long));
  const entry = parsePo(r.po).entries.find((e) => e.msgid.startsWith("A long"));
  assert.equal(entry?.msgstr[0], long);
  assert.ok(r.po.split("\r\n").every((line) => line.length <= 80));
  const short = ok(replacePoMsgstr(PO, "A long source line that wraps over two lines", "Court"));
  assert.ok(short.po.includes('msgstr "Court"\r\n\r\nmsgctxt'));
  const ctx = ok(replacePoMsgstr(PO, "menu\u0004Open", "Ouvrir !"));
  assert.ok(ctx.po.includes('msgctxt "menu"\r\nmsgid "Open"\r\nmsgstr "Ouvrir !"'));
  assert.equal(replacePoMsgstr(PO, "item", "x").ok, false);
  assert.equal(replacePoMsgstr(PO, "absent", "x").ok, false);
});

const CATALOG = `${JSON.stringify(
  {
    locale: "fr",
    schema_version: 1,
    terms: {
      "refusal.x": { placeholders: {}, review: "pending", text: "Refus" },
      "refusal.y": { placeholders: {}, review: "pending", text: "Autre" },
      "basis.z": { placeholders: {}, review: "pending", text: "Base" },
    },
  },
  null,
  2,
)}\n`;

function review(): CopyReview {
  const state = () => ({ owner: "pending", native: "pending" });
  return {
    schema_version: 1,
    entries: [
      { key: "catalog:refusal", consumer: "c", backlog: [], topics: [], review: { ar: state(), fr: state() } },
      { key: "catalog:refusal.x", consumer: "c", backlog: [], topics: [], review: { ar: state(), fr: state() } },
      { key: "catalog:basis.z", consumer: "c", backlog: [], topics: [], review: { ar: { owner: "awaiting-scholar", native: "pending" }, fr: state() } },
      { key: "messages:interview.previewFailed", consumer: "c", backlog: [], topics: [], review: { ar: state(), fr: state() } },
      { key: "po:Cancel", consumer: "c", backlog: [], topics: [], review: { ar: state(), fr: state() } },
      { key: "po:Gone", status: "obsolete", evidence: "e", backlog: [] },
    ],
  };
}
const proof = { date: "2026-11-30", sha: "a".repeat(64) };

test("setCatalogText edits one term, resets its review and keeps the file shape", () => {
  const reviewed = CATALOG.replace('"review": "pending",\n      "text": "Refus"', '"review": "reviewed",\n      "text": "Refus"');
  const r = ok(setCatalogText(reviewed, "refusal.x", "Nouveau"));
  assert.equal(r.json, CATALOG.replace("Refus", "Nouveau"));
  assert.equal(setCatalogText(CATALOG, "missing", "x").ok, false);
});

test("setCatalogReview follows the owner-reviewed catalog entries, subtree included", () => {
  const owned = ok(recordOutcome(review(), "catalog:refusal", "fr", "owner-reviewed", proof));
  const json = setCatalogReview(CATALOG, owned.review, "fr");
  const terms = JSON.parse(json).terms;
  assert.deepEqual([terms["refusal.x"].review, terms["refusal.y"].review, terms["basis.z"].review], ["reviewed", "reviewed", "pending"]);
  const back = ok(recordOutcome(owned.review, "catalog:refusal", "fr", "pending", proof));
  assert.equal(setCatalogReview(json, back.review, "fr"), CATALOG);
});

test("checkEdit refuses empty text and changed placeholders", () => {
  assert.equal(checkEdit("Hello {heir}", "Bonjour {heir}", "messages"), null);
  assert.match(checkEdit("Hello {heir}", "  ", "messages") ?? "", /empty/);
  assert.match(checkEdit("Hello {heir}", "Bonjour", "messages") ?? "", /lacks \{heir\}/);
  assert.match(checkEdit("Hello", "Bonjour {x}", "catalog") ?? "", /adds \{x\}/);
  assert.match(checkEdit("Hello %(heir)s", "Bonjour", "po") ?? "", /heir/);
  assert.equal(checkEdit("Hello %(heir)s", "Bonjour %(heir)s", "po"), null);
});

test("resetOnEdit sends every covering entry of that locale back to pending and clears its proof", () => {
  let current = review();
  current = ok(recordOutcome(current, "catalog:refusal", "fr", "owner-reviewed", proof)).review;
  current = ok(recordOutcome(current, "catalog:refusal.x", "fr", "native-reviewed", { ...proof, nativeBy: "Amina" })).review;
  current = ok(recordOutcome(current, "catalog:refusal", "ar", "owner-reviewed", proof)).review;
  const { review: next, reset } = resetOnEdit(current, "catalog", "refusal.x", "fr");
  assert.deepEqual(reset, ["catalog:refusal", "catalog:refusal.x"]);
  const entry = (key: string, l: "ar" | "fr") => next.entries.find((e) => e.key === key)!.review![l];
  assert.deepEqual(entry("catalog:refusal", "fr"), { owner: "pending", native: "pending" });
  assert.deepEqual(entry("catalog:refusal.x", "fr"), { owner: "pending", native: "pending" });
  assert.equal(entry("catalog:refusal", "ar").owner, "owner-reviewed");
  assert.equal(resetOnEdit(current, "po", "refusal.x", "fr").reset.length, 0);
  assert.deepEqual(resetOnEdit(current, "po", "Cancel", "fr").reset, []);
  const poReviewed = ok(recordOutcome(current, "po:Cancel", "fr", "owner-reviewed", proof)).review;
  assert.deepEqual(resetOnEdit(poReviewed, "po", "Cancel", "fr").reset, ["po:Cancel"]);
});

test("recordOutcome fills in owner, date and sha, and clears them when the state moves away", () => {
  const r = ok(recordOutcome(review(), "messages:interview.previewFailed", "ar", "owner-reviewed", proof));
  assert.deepEqual(r.review.entries[3].review!.ar, { owner: "owner-reviewed", native: "pending", by: "owner", on: "2026-11-30", sha: proof.sha });
  assert.equal(review().entries[3].review!.ar.owner, "pending");
  const q = ok(recordOutcome(r.review, "messages:interview.previewFailed", "ar", "owner-question", proof));
  assert.deepEqual(q.review.entries[3].review!.ar, { owner: "owner-question", native: "pending" });
  assert.equal(ok(recordOutcome(q.review, "messages:interview.previewFailed", "ar", "rejected", proof)).review.entries[3].review!.ar.owner, "rejected");
  assert.equal(recordOutcome(q.review, "messages:interview.previewFailed", "ar", "bogus", proof).ok, false);
  assert.equal(recordOutcome(q.review, "po:Gone", "ar", "pending", proof).ok, false);
});

test("a native review needs a name and is stored in the native fields", () => {
  const none = recordOutcome(review(), "po:Cancel", "fr", "native-reviewed", proof);
  assert.equal(none.ok, false);
  assert.match((none as { reason: string }).reason, /name/);
  const r = ok(recordOutcome(review(), "po:Cancel", "fr", "native-reviewed", { ...proof, nativeBy: " Amina " }));
  assert.deepEqual(r.review.entries[4].review!.fr, { owner: "pending", native: "native-reviewed", native_by: "Amina", native_on: "2026-11-30", native_sha: proof.sha });
  assert.deepEqual(ok(recordOutcome(r.review, "po:Cancel", "fr", "native-pending", proof)).review.entries[4].review!.fr, { owner: "pending", native: "pending" });
});

test("an item awaiting a scholar cannot be owner-reviewed until it is switched to pending", () => {
  const blocked = recordOutcome(review(), "catalog:basis.z", "ar", "owner-reviewed", proof);
  assert.equal(blocked.ok, false);
  const pending = ok(recordOutcome(review(), "catalog:basis.z", "ar", "pending", proof));
  assert.equal(ok(recordOutcome(pending.review, "catalog:basis.z", "ar", "owner-reviewed", proof)).review.entries[2].review!.ar.owner, "owner-reviewed");
});

test("the checklist JSON round-trips byte for byte", () => {
  const json = dumpReview(review());
  assert.equal(dumpReview(parseReview(json)), json);
});

test("resetOnEdit keeps awaiting-scholar and owner-question, and resets reviewed, rejected and native-reviewed", () => {
  let current = review();
  current = ok(recordOutcome(current, "po:Cancel", "fr", "rejected", proof)).review;
  current = ok(recordOutcome(current, "po:Cancel", "fr", "native-reviewed", { ...proof, nativeBy: "A" })).review;
  const r = resetOnEdit(current, "po", "Cancel", "fr");
  assert.deepEqual(r.reset, ["po:Cancel"]);
  assert.deepEqual(r.review.entries[4].review!.fr, { owner: "pending", native: "pending" });
  for (const owner of ["awaiting-scholar", "owner-question"]) {
    const kept = review();
    kept.entries[4].review!.fr = { owner, native: "pending" };
    const out = resetOnEdit(kept, "po", "Cancel", "fr");
    assert.deepEqual(out.reset, []);
    assert.equal(out.review.entries[4].review!.fr.owner, owner);
  }
});

test("resetStale resets only reviews whose sha no longer matches", () => {
  let current = review();
  current = ok(recordOutcome(current, "po:Cancel", "fr", "owner-reviewed", proof)).review;
  current = ok(recordOutcome(current, "messages:interview.previewFailed", "fr", "owner-reviewed", proof)).review;
  const out = resetStale(current, (key) => (key === "po:Cancel" ? "b".repeat(64) : proof.sha));
  assert.deepEqual(out.reset, ["po:Cancel"]);
  assert.equal(out.review.entries[4].review!.fr.owner, "pending");
  assert.equal(out.review.entries[3].review!.fr.owner, "owner-reviewed");
});

test("an item awaiting a scholar accepts only pending among owner outcomes, but a native review", () => {
  for (const outcome of ["rejected", "owner-question", "owner-reviewed"]) {
    assert.equal(recordOutcome(review(), "catalog:basis.z", "ar", outcome, proof).ok, false);
  }
  assert.equal(recordOutcome(review(), "catalog:basis.z", "ar", "pending", proof).ok, true);
  assert.equal(recordOutcome(review(), "catalog:basis.z", "ar", "native-reviewed", { ...proof, nativeBy: "A" }).ok, true);
});

test("checkEdit treats an escaped %% as literal text", () => {
  assert.match(checkEdit("%(x)s", "%%(x)s", "po") ?? "", /lacks \{x\}/);
  assert.equal(checkEdit("100%% %(x)s", "100%% %(x)s", "po"), null);
  assert.equal(checkEdit("%(x)s", "%(x)s %%(x)d", "po"), null);
  assert.equal(checkEdit("%(n)d", "%(n)u", "po"), null);
});

test("checkEdit refuses a changed gettext conversion type", () => {
  assert.equal(checkEdit("Total: %(total)s", "Total : %(total)s", "po"), null);
  const changed = checkEdit("Total: %(total)s", "Total : %(total)d", "po") ?? "";
  assert.ok(changed.endsWith("%(total)d instead of %(total)s"));
  assert.match(checkEdit("%(a)s %(b)d", "%(a)d %(b)s", "po") ?? "", /conversion/);
  assert.equal(checkEdit("%(a)s %(b)d", "%(b)d … %(a)s", "po"), null);
  assert.match(checkEdit("%(x)s %(x)d", "%(x)s", "po") ?? "", /conversion/);
  assert.equal(checkEdit("%(x)s %(x)d", "%(x)d %(x)s", "po"), null);
  assert.match(checkEdit("%(total)s", "{total}", "po") ?? "", /none instead of %\(total\)s/);
  assert.match(checkEdit("{total}", "%(total)d", "po") ?? "", /%\(total\)d instead of none/);
  assert.match(checkEdit("%(x)s", "%(x)s %(x)04d", "po") ?? "", /conversion/);
  assert.match(checkEdit("%(x)s", "%(x)s %(x)x", "po") ?? "", /conversion/);
  assert.match(changed, /conversion/);
  assert.equal(checkEdit("%(n)d items", "%(n)i éléments", "po"), null);
  const missing = checkEdit("%(a)s %(b)s", "%(a)d", "po") ?? "";
  assert.match(missing, /lacks \{b\}/);
  assert.equal(checkEdit("Ticket {number}", "Ticket n° {number}", "po"), null);
  assert.equal(checkEdit("%(x)s and %(x)s", "%(x)s", "po"), null);
  assert.match(checkEdit("%(x)s", "%(x)s %(x)d", "po") ?? "", /%\(x\)/);
});

test("checkEdit refuses extra gettext placeholders", () => {
  assert.match(checkEdit("Hello", "Bonjour %(x)s", "po") ?? "", /adds \{x\}/);
  assert.match(checkEdit("Hello %(a)s", "Bonjour %(a)s {b}", "po") ?? "", /adds \{b\}/);
});
