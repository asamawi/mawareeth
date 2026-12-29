import assert from "node:assert/strict";
import { test } from "node:test";

import {
  REQUIRED_TOPICS,
  copyReviewDriftErrors,
  copySha,
  driftErrors,
  generateLocaleFiles,
  generateModule,
  parsePo,
  renderCopyReview,
  requiredKeys,
  resolveCopy,
  textSha,
  validateCatalogs,
  validateCopyReview,
  validatePo,
  validateRegistry,
  validateTrees,
  type Catalog,
  type Codes,
  type CopyEntry,
  type CopyReview,
  type CopySources,
  type Registry,
} from "./validate.ts";

const entry = (code: string, direction: "rtl" | "ltr" = "ltr") => ({
  code, direction, babel_locale: code, numbering_system: "latn", default_currency: "USD", own_name: code.toUpperCase(),
  pdf_font_stack: ["Noto Sans"], published: true, review: "pending" as const,
});
test("direction comes from the registry: an RTL ur fixture reads rtl, a non-locale ltr", async () => {
  const { directionFrom } = await import("./messages.ts");
  const fixture = { locales: [entry("ar", "rtl"), entry("en"), entry("ur", "rtl")] };
  assert.equal(directionFrom(fixture, "ur"), "rtl");
  assert.equal(directionFrom(fixture, "en"), "ltr");
  assert.equal(directionFrom(fixture, "xx"), "ltr");
});

const registry = (): Registry => ({
  schema_version: 1, default_locale: "ar", fallback_locale: "en",
  locales: [entry("ar", "rtl"), entry("en"), entry("fr")],
});
const codes: Codes = {
  relationships: ["father", "uncle"], schools: ["hanafi"], basis_kinds: ["compare"], refusal_reasons: ["invalid_family"],
  proof_rules: ["fixed"], proof_conditions: [], blocked_by: [], proof_options: [], school_rules: [], proof_steps: ["base"],
};
const term = (text: string, placeholders: Record<string, string> = {}) => ({ text, review: "pending", placeholders });
function catalogs(): Record<string, Catalog> {
  const make = (locale: string, text: string): Catalog => ({
    schema_version: 1, locale,
    terms: Object.fromEntries(requiredKeys(codes).map((key) => [key, term(`${text} ${key}`)])),
  });
  return { ar: make("ar", "عربي"), en: make("en", "en"), fr: make("fr", "fr") };
}
const check = (c: Record<string, unknown>) => validateCatalogs(c, registry(), codes);

test("a clean registry and catalogs have no errors", () => {
  assert.deepEqual(validateRegistry(registry(), ["ar", "en", "fr"]), []);
  assert.deepEqual(check(catalogs()), []);
});

test("required keys come from the code vocabularies", () => {
  assert.deepEqual(requiredKeys(codes), [
    "basis.beta", "basis.compare", "basis.country_line", "basis.country_newer", "basis.country_stamp",
    "bequest.beneficiaries", "bequest.beneficiary_note", "bequest.label", "bequest.method.two_pass", "bequest.method.two_phase", "bequest.remainder", "bequest.source", "bequest.step.already_inherited", "bequest.step.cap_reduced", "bequest.step.cap_within", "bequest.step.eligibility", "bequest.step.eligibility_none", "bequest.step.excluded_heirs", "bequest.step.hypothetical_share", "bequest.step.hypothetical_share_factor", "bequest.step.offset_gift", "bequest.step.offset_none", "bequest.step.offset_root", "bequest.step.offset_top_up", "bequest.step.offset_voluntary", "bequest.step.offsets_rounded", "bequest.step.reduced_obligatory_first", "bequest.step.reduced_person", "bequest.step.reduced_proportional", "bequest.step.split_equal", "bequest.step.split_equal_own_gifts", "bequest.step.split_male_double", "bequest.step.split_male_double_own_gifts", "bequest.steps_heading", "bequest.steps_toggle", "bequest.voluntary_label",
    "citation.gap_provision", "citation.gap_provision_no_school", "citation.gap_provision_sharia", "citation.gap_provision_sharia_suitable", "citation.gap_school", "citation.statute", "comparison.same_in_all_schools", "notice.civil_law", "notice.country_beta", "notice.disclaimer", "notice.locale_beta", "notice.obligatory_bequest_prompt", "notice.supplied_facts", "notice.supplied_facts_no_amount", "preset.ae.notice", "preset.dz.notice", "preset.eg.notice", "preset.jo.notice", "preset.lb.notice", "preset.ma.notice", "preset.sa.notice", "proof.group.shared", "proof.rule.fixed", "proof.school_rule_statute.father_blocks_his_mother", "proof.school_rule_statute.grandfather_blocks_siblings", "proof.school_rule_statute.grandfather_shares_with_all_siblings", "proof.school_rule_statute.grandfather_shares_with_siblings", "proof.school_rule_statute.grandmother_inherits_with_her_son", "proof.school_rule_statute.mushtaraka", "proof.school_rule_statute.no_mushtaraka", "proof.step.base", "proof.verse.quran_4_11", "proof.verse.quran_4_12",
    "proof.verse.quran_4_176", "refusal.invalid_family", "refusal.other_law_unsupported_lb", "relationship.father", "relationship.uncle",
    "school.hanafi", "school.hanafi.description", "statute.ae_personal_status_41_2024", "statute.dz_family_code_84_11", "statute.eg_inheritance_77_1943", "statute.eg_law_1_2000", "statute.eg_wills_71_1946", "statute.jo_personal_status_15_2019", "statute.lb_family_code_13_2025", "statute.lb_sharia_courts_1962", "statute.ma_family_code_70_03", "statute.sa_psl_m73", "table.column.awl", "table.column.base", "table.column.correction",
    "table.column.radd", "table.column.radd_calc", "table.column.radd_union", "table.column.remainder",
  ]);
});

test("a missing catalog key names the file, locale and key", () => {
  const c = catalogs();
  delete c.fr.terms["relationship.uncle"];
  assert.deepEqual(check(c), ["i18n/terms/fr.json: fr: missing key relationship.uncle"]);
});

test("a catalog missing the civil-law notice names the key", () => {
  const c = catalogs();
  delete c.ar.terms["notice.civil_law"];
  assert.deepEqual(check(c), ["i18n/terms/ar.json: ar: missing key notice.civil_law"]);
});

test("an extra catalog key is an error", () => {
  const c = catalogs();
  c.en.terms["relationship.cousin"] = term("Cousin");
  assert.deepEqual(check(c), ["i18n/terms/en.json: en: extra key relationship.cousin"]);
});

test("an empty or whitespace-only term is an error", () => {
  for (const text of ["", "   "]) {
    const c = catalogs();
    c.en.terms["basis.compare"] = term(text);
    assert.deepEqual(check(c), ["i18n/terms/en.json: en: empty text for key basis.compare"]);
  }
});

test("a placeholder declared differently across locales names both sets", () => {
  const c = catalogs();
  c.en.terms["basis.compare"] = term("Base {base}", { base: "int" });
  c.fr.terms["basis.compare"] = term("Base {base}", { base: "fraction" });
  c.ar.terms["basis.compare"] = term("Base {base}", { base: "int" });
  assert.deepEqual(check(c), ["i18n/terms/fr.json: fr: key basis.compare: placeholders {base:fraction} differ from en {base:int}"]);
});

test("text placeholders must match the declared ones", () => {
  const c = catalogs();
  c.en.terms["basis.compare"] = term("Base {base}");
  assert.match(check(c)[0], /^i18n\/terms\/en\.json: en: key basis\.compare: the \{placeholders\}/);
});

test("Arabic script outside the ar catalog is an error", () => {
  const c = catalogs();
  c.en.terms["basis.compare"] = term("Compare أب");
  assert.deepEqual(check(c), ["i18n/terms/en.json: en: key basis.compare: Arabic script in a non-Arabic catalog"]);
});

test("Arabic script is allowed in an RTL catalog that is not ar, and still rejected in an LTR one", () => {
  const reg = (): Registry => ({ ...registry(), locales: [entry("ar", "rtl"), entry("en"), entry("fr"), entry("ur", "rtl")] });
  const c = catalogs();
  c.ur = { schema_version: 1, locale: "ur", terms: Object.fromEntries(requiredKeys(codes).map((key) => [key, term(`اردو ${key}`)])) };
  assert.deepEqual(validateCatalogs(c, reg(), codes), []);
  c.fr.terms["basis.compare"] = term("Comparer أب");
  assert.deepEqual(validateCatalogs(c, reg(), codes), ["i18n/terms/fr.json: fr: key basis.compare: Arabic script in a non-Arabic catalog"]);
});

test("the rule follows the registry direction of any code, not an ar/ur allowlist", () => {
  const withQab = (direction: "rtl" | "ltr"): Registry => ({ ...registry(), locales: [entry("ar", "rtl"), entry("en"), entry("fr"), entry("qab", direction)] });
  const c = catalogs();
  c.qab = { schema_version: 1, locale: "qab", terms: Object.fromEntries(requiredKeys(codes).map((key) => [key, term(`اختبار ${key}`)])) };
  assert.deepEqual(validateCatalogs(c, withQab("rtl"), codes), []);
  const errors = validateCatalogs(c, withQab("ltr"), codes);
  assert.ok(errors.length > 0);
  assert.ok(errors.every((error) => error.startsWith("i18n/terms/qab.json: qab: key ") && error.endsWith("Arabic script in a non-Arabic catalog")));
});

test("registry errors name the locale and field", () => {
  const bad = registry();
  bad.locales[1].direction = "up" as "ltr";
  bad.locales[2].pdf_font_stack = [];
  bad.locales.push(entry("fr"));
  delete (bad.locales[0] as Partial<(typeof bad.locales)[0]>).own_name;
  bad.default_locale = "de";
  const errors = validateRegistry(bad, ["ar", "en"]);
  assert.ok(errors.includes("i18n/locales.json: en: field direction must be rtl or ltr"));
  assert.ok(errors.includes("i18n/locales.json: fr: field pdf_font_stack must be a non-empty array of family names"));
  assert.ok(errors.includes("i18n/locales.json: fr: duplicate code"));
  assert.ok(errors.includes("i18n/locales.json: ar: field own_name must be a non-empty string"));
  assert.ok(errors.includes("i18n/locales.json: fr: no catalog file i18n/terms/fr.json"));
  assert.ok(errors.includes("i18n/locales.json: -: field default_locale must be a published locale code"));
});

test("an unpublished fallback is rejected", () => {
  const bad = registry();
  bad.locales[1].published = false;
  assert.ok(validateRegistry(bad, ["ar", "en", "fr"]).includes("i18n/locales.json: -: field fallback_locale must be a published locale code"));
});

test("message trees: parity, empty text and placeholder mismatch", () => {
  const trees = {
    ar: { a: "x {name}", b: "y", c: "z" },
    en: { a: "x {heir}", b: "  ", d: "w" },
    fr: { a: "x {heir}", b: "y", c: "z", d: "w" },
  };
  const errors = validateTrees("web/src/i18n/messages.ts", trees, registry());
  assert.ok(errors.includes("web/src/i18n/messages.ts: ar: key a: placeholders {name} differ from en {heir}"));
  assert.ok(errors.includes("web/src/i18n/messages.ts: en: empty text for key b"));
  assert.ok(errors.includes("web/src/i18n/messages.ts: en: missing key c"));
  assert.ok(errors.includes("web/src/i18n/messages.ts: ar: missing key d"));
  assert.equal(errors.length, 4);
});

const po = (body: string) => `msgid ""\nmsgstr ""\n"Language: x\\n"\n"Plural-Forms: nplurals=2; plural=(n > 1);\\n"\n\n${body}`;

test("parsePo handles headers, multi-line strings, plurals, flags and obsolete entries", () => {
  const file = parsePo(
    po(
      '#, fuzzy\n#: a.py:1\nmsgid "Hello"\nmsgstr "Bonjour"\n\n' +
        'msgid ""\n"Two "\n"lines"\nmsgstr ""\n"Deux "\n"lignes"\n\n' +
        'msgid "%(n)s item"\nmsgid_plural "%(n)s items"\nmsgstr[0] "%(n)s a"\nmsgstr[1] "%(n)s b"\n\n' +
        '#~ msgid "Old"\n#~ msgstr ""\n\n' +
        'msgctxt "menu"\nmsgid "Open"\nmsgstr "Ouvrir"\n',
    ),
  );
  assert.equal(file.header.Language, "x");
  assert.equal(file.entries.length, 4);
  assert.deepEqual(file.entries[0].flags, ["fuzzy"]);
  assert.equal(file.entries[1].msgid, "Two lines");
  assert.equal(file.entries[1].msgstr[0], "Deux lignes");
  assert.deepEqual(file.entries[2].msgstr, ["%(n)s a", "%(n)s b"]);
  assert.equal(file.entries[3].ctxt, "menu");
});

test("po checks: header is metadata, empty and fuzzy entries and placeholder loss are errors", () => {
  const files = {
    ar: po('msgid "A"\nmsgstr "ا"\n\nmsgid "N %(n)s"\nmsgstr "ن"\n'),
    en: po('msgid "A"\nmsgstr "A"\n\nmsgid "N %(n)s"\nmsgstr "N %(n)s"\n'),
    fr: po('#, fuzzy\nmsgid "A"\nmsgstr "A"\n\nmsgid "N %(n)s"\nmsgstr "N {n}"\n\nmsgid "P"\nmsgid_plural "Ps"\nmsgstr[0] "p"\nmsgstr[1] ""\n'),
  };
  const errors = validatePo(files, registry());
  assert.ok(errors.includes('locale/ar/LC_MESSAGES/django.po: ar: msgid "N %(n)s": msgstr lacks placeholders {n} of the msgid'));
  assert.ok(errors.includes('locale/fr/LC_MESSAGES/django.po: fr: fuzzy entry "A"'));
  assert.ok(errors.includes('locale/fr/LC_MESSAGES/django.po: fr: empty msgstr for msgid "P" form 1'));
  assert.ok(errors.includes('locale/ar/LC_MESSAGES/django.po: ar: msgid "P" is missing (present in another locale)'));
  assert.ok(errors.includes('locale/en/LC_MESSAGES/django.po: en: msgid "P" is missing (present in another locale)'));
  assert.ok(!errors.some((e) => e.includes('msgid ""')));
  assert.equal(validatePo({ ar: files.en, en: files.en, fr: files.en }, registry()).length, 0);
});

test("an empty msgstr in a po file names file, locale and msgid", () => {
  const good = po('msgid "Cancel"\nmsgstr "Cancel"\n');
  const errors = validatePo({ ar: po('msgid "Cancel"\nmsgstr ""\n'), en: good, fr: good }, registry());
  assert.deepEqual(errors, ['locale/ar/LC_MESSAGES/django.po: ar: empty msgstr for msgid "Cancel"']);
});

test("po checks: a changed placeholder conversion type is an error, aliases and flags are not", () => {
  const run = (body: string) => {
    const good = po('msgid "A"\nmsgstr "A"\n');
    return validatePo({ ar: po(body), en: good, fr: good }, registry()).filter((e) => !e.includes("is missing"));
  };
  const withA = (body: string) => body + '\n\nmsgid "A"\nmsgstr "A"\n';
  assert.deepEqual(run(withA('msgid "%(total)s due"\nmsgstr "مستحق %(total)s"\n')), []);
  assert.deepEqual(run(withA('msgid "%(total)s due"\nmsgstr "%(total)d dû"\n')), [
    'locale/ar/LC_MESSAGES/django.po: ar: msgid "%(total)s due": placeholder %(total) uses %(total)d instead of %(total)s of the msgid',
  ]);
  assert.deepEqual(run(withA('msgid "%(n)d"\nmsgstr "%(n)i"\n\nmsgid "%(m)d"\nmsgstr "%(m)03d"\n')), []);
  assert.deepEqual(
    run(withA('msgid "%(count)d file"\nmsgid_plural "%(count)d files"\nmsgstr[0] "%(count)d f"\nmsgstr[1] "%(count)s fichiers"\n')),
    ['locale/ar/LC_MESSAGES/django.po: ar: msgid "%(count)d file" form 1: placeholder %(count) uses %(count)s instead of %(count)d of the msgid'],
  );
  assert.deepEqual(run(withA('msgid "One file"\nmsgid_plural "%(count)d files"\nmsgstr[0] "%(count)d ملفات"\nmsgstr[1] "%(count)d ملفات"\n')), []);
  assert.deepEqual(run(withA('msgid "%(a)s %(b)d"\nmsgstr "%(a)d %(b)s"\n')), [
    'locale/ar/LC_MESSAGES/django.po: ar: msgid "%(a)s %(b)d": placeholder %(a) uses %(a)d instead of %(a)s of the msgid',
    'locale/ar/LC_MESSAGES/django.po: ar: msgid "%(a)s %(b)d": placeholder %(b) uses %(b)s instead of %(b)d of the msgid',
  ]);
  assert.deepEqual(run(withA('msgid "%(x)s %(x)d"\nmsgstr "%(x)s"\n')), [
    'locale/ar/LC_MESSAGES/django.po: ar: msgid "%(x)s %(x)d": placeholder %(x) uses %(x)s instead of %(x)d, %(x)s of the msgid',
  ]);
  assert.deepEqual(run(withA('msgid "%(n)d"\nmsgstr "%(n)u"\n')), []);
  assert.deepEqual(run(withA('msgid "%(n)d"\nmsgstr "%(n)ld"\n')), []);
  assert.deepEqual(run(withA('msgid "%(x)s"\nmsgstr "%(x)s %%(x)d"\n')), []);
  assert.deepEqual(run(withA('msgid "100%%(x)s"\nmsgstr "100%%"\n')), []);
  assert.deepEqual(run(withA('msgid "%(x)s"\nmsgstr "%%(x)s"\n')), [
    'locale/ar/LC_MESSAGES/django.po: ar: msgid "%(x)s": msgstr lacks placeholders {x} of the msgid',
  ]);
});

test("the generated module is deterministic and lists the published locales", () => {
  const a = generateModule(registry(), catalogs());
  const b = generateModule(registry(), catalogs());
  assert.equal(a, b);
  assert.ok(a.endsWith("\n") && !a.includes("\r"));
  assert.ok(a.includes('export const locales = ["ar", "en", "fr"] as const;'));
  assert.ok(!a.includes("fr relationship.uncle"), "the registry module carries no text");
  assert.ok(a.startsWith("// Generated by web/scripts/i18n.mjs"));
  const files = generateLocaleFiles(registry(), catalogs());
  assert.deepEqual(files, generateLocaleFiles(registry(), catalogs()));
  const fr = files["web/src/i18n/locales/fr.terms.generated.ts"];
  assert.ok(fr.endsWith("\n") && !fr.includes("\r"));
  assert.ok(fr.includes('"relationship.uncle": "fr relationship.uncle",'));
  assert.ok(files["web/src/i18n/messages.generated.ts"].includes('import { messages as messages_fr } from "./locales/fr.messages.ts";'));
  assert.ok(files["web/src/i18n/public-pages.generated.ts"].includes('  "fr": publicText_fr,'));
});

test("a stale, hand-edited or missing generated module is drift; CRLF alone is not", () => {
  const fresh = generateModule(registry(), catalogs());
  const drift = ["web/src/i18n/catalog.generated.ts: -: generated output drift: run npm run i18n:write"];
  const terms = "web/src/i18n/locales/fr.terms.generated.ts";
  const text = generateLocaleFiles(registry(), catalogs())[terms];
  assert.deepEqual(driftErrors(text.replace("fr relationship.uncle", "edited"), text, terms), [`${terms}: -: generated output drift: run npm run i18n:write`]);
  assert.deepEqual(driftErrors(fresh, fresh), []);
  assert.deepEqual(driftErrors(fresh.replace(/\n/g, "\r\n"), fresh), []);
  assert.deepEqual(driftErrors(fresh.replace('babelLocale: "fr"', "edited"), fresh), drift);
  assert.deepEqual(driftErrors(null, fresh), drift);
});

test("every locale requires a three-letter uppercase default currency", () => {
  for (const value of [undefined, "usd", "US", "USDD", 123]) {
    const bad = registry();
    (bad.locales[0] as unknown as Record<string, unknown>).default_currency = value;
    assert.ok(validateRegistry(bad, ["ar", "en", "fr"]).includes("i18n/locales.json: ar: field default_currency must be a currency code"));
  }
  assert.ok(generateModule(registry(), catalogs()).includes('defaultCurrency: "USD"'));
});

// ---------------------------------------------------------------------------------------------
// The keyed copy-review checklist

const F = "i18n/copy-review.json";
const maps = (ar: Record<string, string>, en: Record<string, string> = ar, fr: Record<string, string> = ar) => ({
  ar: new Map(Object.entries(ar)),
  en: new Map(Object.entries(en)),
  fr: new Map(Object.entries(fr)),
});
function copySources(): CopySources {
  return {
    messages: maps({ "interview.heading": "ar heading", "interview.a.one": "ar one", "interview.a.two": "ar two" }),
    public: maps({ "terms.title": "terms" }),
    po: maps({ Cancel: "cancel" }),
    catalogs: {
      ar: { "notice.disclaimer": { text: "ar note", review: "pending" } },
      en: { "notice.disclaimer": { text: "en note", review: "pending" } },
      fr: { "notice.disclaimer": { text: "fr note", review: "pending" } },
    },
  };
}
const pending = { owner: "pending", native: "pending" };
const blank = () => ({ ar: { ...pending }, fr: { ...pending } });
const ref = ["deferred-work.md: Some section — Native review of the new text"];
// Not-built fillers give every required topic an entry, so a test sees only its own error.
function topicFillers(): CopyEntry[] {
  return REQUIRED_TOPICS.map((topic) => ({ key: `po:filler ${topic}`, status: "not-built" as const, topics: [topic], evidence: "no key yet", backlog: ref }));
}
function checklist(...entries: CopyEntry[]): CopyReview {
  return { schema_version: 1, entries: [...entries, ...topicFillers()] };
}
const active = (key: string, extra: Partial<CopyEntry> = {}): CopyEntry => ({ key, consumer: "A page", backlog: ref, topics: [], review: blank(), ...extra });
const run = (review: CopyReview, sources = copySources()) => validateCopyReview(review, sources);
const ownerState = (sha: string, extra: Record<string, unknown> = {}) => ({ owner: "owner-reviewed", native: "pending", by: "owner", on: "2026-11-01", sha, ...extra });

test("a clean checklist has no errors", () => {
  assert.deepEqual(run(checklist(active("messages:interview.heading"), active("po:Cancel"), active("catalog:notice.disclaimer"), active("public:terms"))), []);
});

test("an active key that does not resolve names the key", () => {
  assert.deepEqual(run(checklist(active("messages:interview.gone"))), [
    `${F}: ar: key messages:interview.gone does not resolve`,
    `${F}: fr: key messages:interview.gone does not resolve`,
  ]);
});

test("a subtree key covers every leaf under it, and a prefix of a word is not a subtree", () => {
  const sources = copySources();
  assert.equal(resolveCopy("messages:interview.a", "ar", sources)?.leaves.length, 2);
  assert.equal(resolveCopy("messages:interview.hea", "ar", sources), null);
  assert.equal(resolveCopy("messages:interview.heading", "ar", sources)?.exact, true);
});

test("an obsolete key that still resolves is not obsolete", () => {
  const stale: CopyEntry = { key: "messages:interview.heading", status: "obsolete", evidence: "grep", backlog: ref };
  assert.ok(run(checklist(stale)).includes(`${F}: ar: key messages:interview.heading is still present, so it is not obsolete`));
  const gone: CopyEntry = { key: "messages:interview.gone", status: "obsolete", evidence: "grep", backlog: ref };
  assert.deepEqual(run(checklist(gone)), []);
});

test("an obsolete or not-built entry needs evidence", () => {
  for (const status of ["obsolete", "not-built"] as const) {
    const entry = { key: "messages:interview.gone", status, backlog: ref, topics: [] } as CopyEntry;
    assert.ok(run(checklist(entry)).includes(`${F}: -: key messages:interview.gone: a ${status} entry needs evidence`));
  }
});

test("a moved_from key must not resolve", () => {
  assert.ok(run(checklist(active("po:Cancel", { moved_from: "messages:interview.heading" }))).includes(`${F}: ar: key po:Cancel: moved_from messages:interview.heading still resolves`));
  assert.deepEqual(run(checklist(active("po:Cancel", { moved_from: "messages:landing" }))), []);
});

test("duplicate keys are rejected", () => {
  assert.ok(run(checklist(active("po:Cancel"), active("po:Cancel"))).includes(`${F}: -: duplicate key po:Cancel`));
});

test("text changed after owner review needs renewed owner review", () => {
  const sources = copySources();
  const sha = copySha(resolveCopy("messages:interview.heading", "ar", sources)!);
  const reviewed = checklist(active("messages:interview.heading", { review: { ar: ownerState(sha), fr: { ...pending } } }));
  assert.deepEqual(run(reviewed, sources), []);
  sources.messages.ar.set("interview.heading", "changed");
  assert.deepEqual(run(reviewed, sources), [`${F}: ar: key messages:interview.heading: changed since owner review on 2026-11-01: needs renewed owner review`]);
});

test("text changed after native review needs renewed native review", () => {
  const sources = copySources();
  const state = { owner: "pending", native: "native-reviewed", by: "Layla", on: "2026-11-02", sha: textSha(["ar heading"]) };
  const reviewed = checklist(active("messages:interview.heading", { review: { ar: state, fr: { ...pending } } }));
  assert.deepEqual(run(reviewed, sources), []);
  sources.messages.ar.set("interview.heading", "changed");
  assert.deepEqual(run(reviewed, sources), [`${F}: ar: key messages:interview.heading: changed since native review on 2026-11-02: needs renewed native review`]);
});

test("a subtree hash covers the sorted path and text lines", () => {
  const sources = copySources();
  const resolved = resolveCopy("messages:interview.a", "ar", sources)!;
  assert.equal(copySha(resolved), textSha(["interview.a.one\tar one", "interview.a.two\tar two"]));
  sources.messages.ar.set("interview.a.two", "edited");
  assert.notEqual(copySha(resolveCopy("messages:interview.a", "ar", sources)!), copySha(resolved));
});

test("an owner review by anyone but the owner, or without a date or hash, is an error", () => {
  const sha = copySha(resolveCopy("po:Cancel", "ar", copySources())!);
  const withState = (state: Record<string, unknown>) => checklist(active("po:Cancel", { review: { ar: state as never, fr: { ...pending } } }));
  assert.ok(run(withState(ownerState(sha, { by: "ai" }))).includes(`${F}: ar: key po:Cancel: owner review needs by "owner"`));
  assert.ok(run(withState(ownerState(sha, { on: undefined }))).includes(`${F}: ar: key po:Cancel: owner review needs a real date on, not after today`));
  assert.ok(run(withState(ownerState(sha, { sha: undefined }))).includes(`${F}: ar: key po:Cancel: owner review needs the sha of the reviewed text`));
});

test("a catalog term reviewed in the catalog needs an owner-reviewed entry with a matching sha", () => {
  const sources = copySources();
  sources.catalogs.ar["notice.disclaimer"].review = "reviewed";
  const missing = `${F}: ar: catalog term notice.disclaimer is reviewed in i18n/terms/ar.json but has no owner-reviewed checklist entry with a matching sha`;
  assert.deepEqual(run(checklist(active("catalog:notice.disclaimer")), sources), [missing]);
  const sha = copySha(resolveCopy("catalog:notice.disclaimer", "ar", sources)!);
  assert.deepEqual(run(checklist(active("catalog:notice.disclaimer", { review: { ar: ownerState(sha), fr: { ...pending } } })), sources), []);
  const stale = active("catalog:notice.disclaimer", { review: { ar: ownerState("0".repeat(64)), fr: { ...pending } } });
  assert.ok(run(checklist(stale), sources).includes(missing));
});

test("an entry cannot claim owner-reviewed while the catalog term is pending", () => {
  const sources = copySources();
  const sha = copySha(resolveCopy("catalog:notice.disclaimer", "ar", sources)!);
  const claim = active("catalog:notice.disclaimer", { review: { ar: ownerState(sha), fr: { ...pending } } });
  assert.deepEqual(run(checklist(claim), sources), [`${F}: ar: key catalog:notice.disclaimer: checklist says owner-reviewed but the term is pending in i18n/terms/ar.json`]);
});

test("a missing required topic is named", () => {
  const review = checklist(active("po:Cancel"));
  review.entries = review.entries.filter((entry) => !(entry.topics ?? []).includes("undo"));
  assert.deepEqual(run(review), [`${F}: -: missing topic undo`]);
});

test("a proof, refusal or fiqh entry needs follow_up story-12.3", () => {
  for (const topic of ["proof", "refusal", "fiqh"]) {
    assert.ok(run(checklist(active("po:Cancel", { topics: [topic] }))).includes(`${F}: -: key po:Cancel: topic ${topic} needs follow_up "story-12.3"`));
    assert.deepEqual(run(checklist(active("po:Cancel", { topics: [topic], follow_up: "story-12.3" }))), []);
  }
});

test("owner and native states are separate and only known values pass", () => {
  const bad = active("po:Cancel", { review: { ar: { owner: "approved", native: "pending" }, fr: { owner: "pending", native: "owner-reviewed" } } });
  assert.deepEqual(run(checklist(bad)), [
    `${F}: ar: key po:Cancel: owner state must be pending|owner-reviewed|rejected|awaiting-scholar|owner-question`,
    `${F}: fr: key po:Cancel: native state must be pending|native-reviewed`,
  ]);
});

test("a malformed key or backlog reference is an error", () => {
  assert.ok(run(checklist(active("cases.rename"))).some((error) => error.includes("key must be messages:<path>")));
  assert.ok(run(checklist(active("po:Cancel", { backlog: [] }))).includes(`${F}: -: key po:Cancel: backlog must be a non-empty list of deferred-work.md or EXPERIENCE.md references`));
});

test("the owner view lists every row, states the rule and drifts when the JSON changes", () => {
  const sources = copySources();
  const gone: CopyEntry = { key: "messages:interview.gone", status: "obsolete", evidence: "grep", backlog: ref };
  const view = renderCopyReview(checklist(active("messages:interview.a"), active("po:Cancel", { moved_from: "messages:landing" }), gone), sources);
  assert.ok(view.includes("Only the owner sets `owner-reviewed`. No test, AI edit or browser test may."));
  assert.ok(view.includes("### deferred-work.md: Some section — Native review of the new text"));
  assert.ok(view.includes("2 strings; first: ar one"));
  assert.ok(view.includes("(moved from `messages:landing`)"));
  assert.ok(view.includes("## Obsolete") && view.includes("`messages:interview.gone`"));
  assert.ok(view.endsWith("\n") && !view.includes("\r"));
  assert.deepEqual(copyReviewDriftErrors(view, view), []);
  assert.deepEqual(copyReviewDriftErrors(view.replace(/\n/g, "\r\n"), view), []);
  assert.deepEqual(copyReviewDriftErrors(view.replace("## Obsolete", "## Gone"), view), [
    "_bmad-output/implementation-artifacts/epic-12-copy-review-checklist.md: -: generated output drift: run npm run i18n:write",
  ]);
  assert.equal(copyReviewDriftErrors(null, view).length, 1);
});

test("the shipped checklist keeps the female-deceased wording an owner question", async () => {
  const { readFileSync } = await import("node:fs");
  const shipped = JSON.parse(readFileSync(new URL("../../../i18n/copy-review.json", import.meta.url), "utf8")) as CopyReview;
  const female = shipped.entries.find((entry) => entry.key === "messages:interview.treeDeceased");
  assert.equal(female?.review?.ar.owner, "owner-question");
});

test("an impossible or future review date is an error", () => {
  const sha = copySha(resolveCopy("po:Cancel", "ar", copySources())!);
  const withDate = (on: string) => checklist(active("po:Cancel", { review: { ar: ownerState(sha, { on }) as never, fr: { ...pending } } }));
  const bad = `${F}: ar: key po:Cancel: owner review needs a real date on, not after today`;
  for (const on of ["2026-13-45", "2026-02-30", "2999-01-01"]) assert.ok(run(withDate(on)).includes(bad), on);
  assert.deepEqual(run(withDate("2026-11-01")), []);
});

test("changing only the English text leaves an ar owner review valid", () => {
  const sources = copySources();
  const sha = copySha(resolveCopy("messages:interview.heading", "ar", sources)!);
  const reviewed = checklist(active("messages:interview.heading", { review: { ar: ownerState(sha), fr: { ...pending } } }));
  sources.messages.en.set("interview.heading", "changed english");
  assert.deepEqual(run(reviewed, sources), []);
});

test("a catalog missing preset.eg.notice fails, naming the key", () => {
  const broken = catalogs();
  delete broken.fr.terms["preset.eg.notice"];
  assert.ok(check(broken).some((error) => error.includes("preset.eg.notice")));
});
