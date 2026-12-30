/**
 * Pure checks for the Locale registry, the fiqh term catalogs, the UI message trees and the
 * gettext catalogs, plus the generator of the typed Next.js module. No file or network access:
 * web/scripts/i18n.mjs reads the files and hands the data here.
 *
 * Every error names the file, the Locale and the key or msgid path.
 */

import { createHash } from "node:crypto";

export const REGISTRY_FILE = "i18n/locales.json";
export const LOCALES_DIR = "web/src/i18n/locales";
export const GENERATED_FILE = "web/src/i18n/catalog.generated.ts";
export const PAGE_ERRORS_FILE = "web/src/i18n/page-errors.generated.ts";
export const COPY_REVIEW_FILE = "i18n/copy-review.json";
export const COPY_REVIEW_VIEW_FILE = "_bmad-output/implementation-artifacts/epic-12-copy-review-checklist.md";

export const messagesFile = (code: string): string => `${LOCALES_DIR}/${code}.messages.ts`;
export const publicPagesFile = (code: string): string => `${LOCALES_DIR}/${code}.public.ts`;
export const termsFile = (code: string): string => `${LOCALES_DIR}/${code}.terms.generated.ts`;
export const catalogFile = (code: string): string => `i18n/terms/${code}.json`;
export const poFile = (code: string): string => `locale/${code}/LC_MESSAGES/django.po`;

/** The drift error when the committed generated module (null when absent) differs from a fresh generation. */
export function driftErrors(current: string | null, generated: string, file = GENERATED_FILE): string[] {
  const normalized = current === null ? null : current.replace(/\r\n/g, "\n");
  return normalized === generated ? [] : [`${file}: -: generated output drift: run npm run i18n:write`];
}

const ARABIC_SCRIPT = /[؀-ۿݐ-ݿࢠ-ࣿﭐ-﷿ﹰ-﻿]/;
const KEY_RE = /^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)*$/;
const TAG_RE = /^[a-z]{2,3}(-[A-Za-z0-9]+)*$/;
const DIRECTIONS = ["rtl", "ltr"];
const REVIEW_STATES = ["reviewed", "pending"];
const PARAM_TYPES = ["int", "fraction", "person", "code", "citation"];

export type Codes = Record<string, string[]>;
export type LocaleEntry = {
  code: string;
  direction: "rtl" | "ltr";
  babel_locale: string;
  numbering_system: string;
  default_currency: string;
  own_name: string;
  pdf_font_stack: string[];
  published: boolean;
  review: "reviewed" | "pending";
  /** The tag of every reader-facing language mark; the code when left out. */
  language_tag?: string;
  /** The pair round the Arabic term beside a relationship name; ASCII parentheses when left out. */
  term_parentheses?: string[];
};
export type Registry = {
  schema_version: 1;
  default_locale: string;
  fallback_locale: string;
  locales: LocaleEntry[];
};
export type Term = { text: string; review: string; placeholders: Record<string, string> };
export type Catalog = { schema_version: 1; locale: string; terms: Record<string, Term> };

const isObject = (value: unknown): value is Record<string, unknown> =>
  typeof value === "object" && value !== null && !Array.isArray(value);

const sorted = (items: Iterable<string>): string[] => [...items].sort();
const fmt = (items: Iterable<string>): string => `{${sorted(items).join(", ")}}`;
const sameSet = (a: Set<string>, b: Set<string>): boolean => a.size === b.size && [...a].every((item) => b.has(item));

export function placeholdersOf(text: string): Set<string> {
  return new Set([...text.matchAll(/\{([^{}]*)\}/g)].map((match) => match[1]));
}

// ---------------------------------------------------------------------------------------------
// Required keys

/** The term keys every catalog must have, derived from the shared code vocabularies. */
export function requiredKeys(codes: Codes): string[] {
  const keys: string[] = ["notice.disclaimer", "notice.country_beta", "notice.civil_law", "notice.locale_beta", "basis.country_line", "notice.supplied_facts", "notice.supplied_facts_no_amount", "notice.obligatory_bequest_prompt", "comparison.same_in_all_schools", "proof.group.shared", "basis.beta", "basis.country_stamp", "basis.country_newer", "citation.statute", "citation.gap_school", "citation.gap_provision", "citation.gap_provision_no_school", "citation.gap_provision_sharia", "citation.gap_provision_sharia_suitable", "proof.school_rule_statute.grandfather_shares_with_siblings", "proof.school_rule_statute.mushtaraka", "proof.school_rule_statute.no_mushtaraka", "proof.school_rule_statute.father_blocks_his_mother", "proof.school_rule_statute.grandfather_blocks_siblings", "proof.school_rule_statute.grandfather_shares_with_all_siblings", "proof.school_rule_statute.grandmother_inherits_with_her_son", "statute.sa_psl_m73", "statute.lb_sharia_courts_1962", "statute.lb_family_code_13_2025", "refusal.other_law_unsupported_lb", "statute.eg_inheritance_77_1943", "statute.eg_wills_71_1946", "statute.eg_law_1_2000", "statute.jo_personal_status_15_2019", "statute.ae_personal_status_41_2024", "statute.dz_family_code_84_11", "statute.ma_family_code_70_03",
    "bequest.label", "bequest.method.two_pass", "bequest.method.two_phase", "bequest.step.eligibility", "bequest.step.excluded_heirs", "bequest.step.already_inherited", "bequest.step.hypothetical_share", "bequest.step.hypothetical_share_factor", "bequest.step.cap_within", "bequest.step.cap_reduced", "bequest.step.offset_root", "bequest.voluntary_label", "bequest.step.offset_gift", "bequest.step.offset_voluntary", "bequest.step.offset_top_up",
  "bequest.step.reduced_obligatory_first", "bequest.step.reduced_proportional", "bequest.step.reduced_person", "bequest.step.offset_none", "bequest.step.offsets_rounded", "bequest.step.split_male_double", "bequest.step.split_male_double_own_gifts", "bequest.step.split_equal", "bequest.step.split_equal_own_gifts", "bequest.remainder", "bequest.step.eligibility_none",
    "bequest.beneficiary_note", "bequest.beneficiaries", "bequest.steps_heading", "bequest.steps_toggle", "bequest.source",
    ...["sa", "eg", "jo", "ma", "lb", "ae", "dz"].map((id) => `preset.${id}.notice`)];
  for (const id of codes.relationships) keys.push(`relationship.${id}`);
  for (const id of codes.schools) keys.push(`school.${id}`, `school.${id}.description`);
  for (const id of codes.basis_kinds) keys.push(`basis.${id}`);
  for (const id of codes.refusal_reasons) keys.push(`refusal.${id}`);
  const proof: [string, string][] = [
    ["rule", "proof_rules"],
    ["condition", "proof_conditions"],
    ["blocked_by", "blocked_by"],
    ["school_rule", "school_rules"],
    ["option", "proof_options"],
    ["step", "proof_steps"],
  ];
  for (const [kind, vocabulary] of proof) for (const id of codes[vocabulary]) keys.push(`proof.${kind}.${id}`);
  for (const column of ["base", "awl", "radd", "remainder", "radd_calc", "radd_union", "correction"]) keys.push(`table.column.${column}`);
  for (const verse of ["4:11", "4:12", "4:176"]) keys.push(`proof.verse.quran_${verse.replace(":", "_")}`);
  return sorted(keys);
}

// ---------------------------------------------------------------------------------------------
// Registry

function isLocaleId(value: string): boolean {
  try {
    new Intl.Locale(value.replace(/_/g, "-"));
    return true;
  } catch {
    return false;
  }
}

export function validateRegistry(registry: unknown, catalogCodes: string[]): string[] {
  const errors: string[] = [];
  const add = (locale: string, message: string) => errors.push(`${REGISTRY_FILE}: ${locale}: ${message}`);
  if (!isObject(registry)) return [`${REGISTRY_FILE}: -: the registry must be an object`];
  if (registry.schema_version !== 1) add("-", "schema_version must be 1");
  if (!Array.isArray(registry.locales) || registry.locales.length === 0) {
    add("-", "locales must be a non-empty array");
    return errors;
  }
  const seen = new Set<string>();
  const tags = new Map<string, string>();
  const published = new Set<string>();
  for (const [index, raw] of registry.locales.entries()) {
    const entry = isObject(raw) ? raw : {};
    const code = typeof entry.code === "string" && TAG_RE.test(entry.code) ? entry.code : `locales[${index}]`;
    if (code.startsWith("locales[")) add(code, "field code must be a language tag");
    const repeated = seen.has(code);
    if (repeated) add(code, "duplicate code");
    seen.add(code);
    if (!DIRECTIONS.includes(entry.direction as string)) add(code, "field direction must be rtl or ltr");
    for (const field of ["babel_locale", "numbering_system", "own_name"]) {
      const value = entry[field];
      if (typeof value !== "string" || value.trim() === "") add(code, `field ${field} must be a non-empty string`);
      else if (field === "babel_locale" && !isLocaleId(value)) add(code, "field babel_locale must be a locale identifier");
    }
    if (typeof entry.default_currency !== "string" || !/^[A-Z]{3}$/.test(entry.default_currency)) {
      add(code, "field default_currency must be a currency code");
    }
    const stack = entry.pdf_font_stack;
    if (!Array.isArray(stack) || stack.length === 0 || stack.some((f) => typeof f !== "string" || f.trim() === "")) {
      add(code, "field pdf_font_stack must be a non-empty array of family names");
    }
    const tag = entry.language_tag;
    if (tag !== undefined && (typeof tag !== "string" || !TAG_RE.test(tag) || !isLocaleId(tag) || tag.split("-")[0] !== code.split("-")[0])) {
      add(code, "field language_tag must be a language tag of the code's language");
    }
    const effective = (typeof tag === "string" ? tag : code).toLowerCase();
    if (tags.has(effective) && !repeated) add(code, `the language tag ${effective} is already used by ${tags.get(effective)}`);
    tags.set(effective, code);
    const pair = entry.term_parentheses;
    if (pair !== undefined && (!Array.isArray(pair) || pair.length !== 2 || pair.some((p) => typeof p !== "string" || p.trim() === ""))) {
      add(code, "field term_parentheses must be an array of two non-empty strings");
    }
    if (typeof entry.published !== "boolean") add(code, "field published must be a boolean");
    else if (entry.published) published.add(code);
    if (!REVIEW_STATES.includes(entry.review as string)) add(code, "field review must be reviewed or pending");
    if (!catalogCodes.includes(code)) add(code, `no catalog file ${catalogFile(code)}`);
  }
  for (const field of ["default_locale", "fallback_locale"]) {
    const value = registry[field];
    if (typeof value !== "string" || !published.has(value)) add("-", `field ${field} must be a published locale code`);
  }
  return errors;
}

// ---------------------------------------------------------------------------------------------
// Term catalogs

/** Checks every published Locale's catalog; `catalogs` maps a code to the parsed JSON file. */
export function validateCatalogs(catalogs: Record<string, unknown>, registry: Registry, codes: Codes): string[] {
  const errors: string[] = [];
  const required = requiredKeys(codes);
  const requiredSet = new Set(required);
  const parsed: Record<string, Record<string, Term>> = {};
  for (const { code, published, direction } of registry.locales) {
    if (!published) continue;
    const file = catalogFile(code);
    const add = (message: string) => errors.push(`${file}: ${code}: ${message}`);
    const catalog = catalogs[code];
    if (!isObject(catalog)) {
      add("the catalog must be an object");
      continue;
    }
    if (catalog.schema_version !== 1) add("schema_version must be 1");
    if (catalog.locale !== code) add(`field locale must be ${code}`);
    if (!isObject(catalog.terms)) {
      add("field terms must be an object");
      continue;
    }
    const terms: Record<string, Term> = {};
    for (const [key, raw] of Object.entries(catalog.terms)) {
      if (!KEY_RE.test(key)) {
        add(`key ${key} must be dotted snake_case`);
        continue;
      }
      if (!requiredSet.has(key)) add(`extra key ${key}`);
      if (!isObject(raw) || sorted(Object.keys(raw)).join() !== "placeholders,review,text") {
        add(`key ${key} must have exactly text, review and placeholders`);
        continue;
      }
      const { text, review, placeholders } = raw;
      if (typeof text !== "string" || text.trim() === "") {
        add(`empty text for key ${key}`);
        continue;
      }
      if (!REVIEW_STATES.includes(review as string)) add(`key ${key}: review must be reviewed or pending`);
      if (!isObject(placeholders) || Object.values(placeholders).some((type) => !PARAM_TYPES.includes(type as string))) {
        add(`key ${key}: placeholders must map names to ${PARAM_TYPES.join("|")}`);
        continue;
      }
      if (!sameSet(placeholdersOf(text), new Set(Object.keys(placeholders)))) {
        add(`key ${key}: the {placeholders} in the text ${fmt(placeholdersOf(text))} must equal the declared ${fmt(Object.keys(placeholders))}`);
      }
      if (direction !== "rtl" && ARABIC_SCRIPT.test(text)) add(`key ${key}: Arabic script in a non-Arabic catalog`);
      terms[key] = { text, review: review as string, placeholders: placeholders as Record<string, string> };
    }
    for (const key of required) if (!(key in terms) && !(key in catalog.terms)) add(`missing key ${key}`);
    parsed[code] = terms;
  }
  const reference = parsed[registry.fallback_locale];
  if (reference) {
    for (const [code, terms] of Object.entries(parsed)) {
      if (code === registry.fallback_locale) continue;
      for (const [key, term] of Object.entries(terms)) {
        const base = reference[key];
        if (!base) continue;
        const mine = Object.entries(term.placeholders).map(([name, type]) => `${name}:${type}`);
        const theirs = Object.entries(base.placeholders).map(([name, type]) => `${name}:${type}`);
        if (!sameSet(new Set(mine), new Set(theirs))) {
          errors.push(`${catalogFile(code)}: ${code}: key ${key}: placeholders ${fmt(mine)} differ from ${registry.fallback_locale} ${fmt(theirs)}`);
        }
      }
    }
  }
  return errors;
}

// ---------------------------------------------------------------------------------------------
// Message trees (locales/<code>.messages.ts, locales/<code>.public.ts)

/** The string leaves of a tree, by path such as `a.b[2].c`. */
export function flatten(value: unknown, path = ""): Map<string, string> {
  const out = new Map<string, string>();
  const walk = (node: unknown, at: string) => {
    if (typeof node === "string") out.set(at, node);
    else if (Array.isArray(node)) node.forEach((item, index) => walk(item, `${at}[${index}]`));
    else if (isObject(node)) for (const [key, item] of Object.entries(node)) walk(item, at ? `${at}.${key}` : key);
  };
  walk(value, path);
  return out;
}

/** Key parity, non-empty text and placeholder parity of one tree per Locale; `file` names a Locale's source. */
export function validateTrees(file: string | ((code: string) => string), trees: Record<string, unknown>, registry: Registry): string[] {
  const fileOf = typeof file === "function" ? file : () => file;
  const errors: string[] = [];
  const codes = registry.locales.filter((l) => l.published).map((l) => l.code);
  const flat: Record<string, Map<string, string>> = {};
  for (const code of codes) {
    if (!(code in trees)) {
      errors.push(`${fileOf(code)}: ${code}: no text for this locale`);
      continue;
    }
    flat[code] = flatten(trees[code]);
  }
  const all = new Set<string>();
  for (const map of Object.values(flat)) for (const key of map.keys()) all.add(key);
  const reference = flat[registry.fallback_locale];
  for (const [code, map] of Object.entries(flat)) {
    for (const key of sorted(all)) {
      const text = map.get(key);
      if (text === undefined) {
        errors.push(`${fileOf(code)}: ${code}: missing key ${key}`);
        continue;
      }
      if (text.trim() === "") errors.push(`${fileOf(code)}: ${code}: empty text for key ${key}`);
      const base = reference?.get(key);
      if (base !== undefined && code !== registry.fallback_locale) {
        const mine = placeholdersOf(text);
        const theirs = placeholdersOf(base);
        if (!sameSet(mine, theirs)) {
          errors.push(`${fileOf(code)}: ${code}: key ${key}: placeholders ${fmt(mine)} differ from ${registry.fallback_locale} ${fmt(theirs)}`);
        }
      }
    }
  }
  return errors;
}

// ---------------------------------------------------------------------------------------------
// gettext catalogs

export type PoEntry = { ctxt?: string; msgid: string; msgidPlural?: string; msgstr: string[]; flags: string[] };
export type PoFile = { header: Record<string, string>; entries: PoEntry[] };

function unquote(raw: string): string {
  const body = raw.trim().replace(/^"/, "").replace(/"$/, "");
  return body.replace(/\\(n|t|r|"|\\)/g, (_match, ch: string) => ({ n: "\n", t: "\t", r: "\r", '"': '"', "\\": "\\" })[ch] as string);
}

/** Parses a .po file: multi-line strings, plurals and flags; obsolete `#~` lines are skipped and the header is metadata. */
export function parsePo(text: string): PoFile {
  const entries: PoEntry[] = [];
  let current: PoEntry | null = null;
  let target: { set: (value: string) => void } | null = null;
  let sawMsgstr = false;
  const push = () => {
    if (current && (current.msgid !== "" || current.msgstr.length > 0 || current.ctxt !== undefined)) entries.push(current);
    current = null;
    target = null;
    sawMsgstr = false;
  };
  const start = (): PoEntry => (current ??= { msgid: "", msgstr: [], flags: [] });
  for (const line of text.split(/\r?\n/)) {
    const trimmed = line.trim();
    if (trimmed === "") {
      push();
    } else if (trimmed.startsWith("#~")) {
      continue;
    } else if (trimmed.startsWith("#")) {
      if (sawMsgstr) push();
      if (trimmed.startsWith("#,")) {
        start().flags.push(...trimmed.slice(2).split(",").map((flag) => flag.trim()).filter(Boolean));
      }
    } else if (trimmed.startsWith("msgctxt")) {
      if (sawMsgstr) push();
      const entry = start();
      entry.ctxt = unquote(trimmed.slice(7));
      target = { set: (value) => (entry.ctxt = (entry.ctxt ?? "") + value) };
    } else if (trimmed.startsWith("msgid_plural")) {
      const entry = start();
      entry.msgidPlural = unquote(trimmed.slice(12));
      target = { set: (value) => (entry.msgidPlural = (entry.msgidPlural ?? "") + value) };
    } else if (trimmed.startsWith("msgid")) {
      if (sawMsgstr) push();
      const entry = start();
      entry.msgid = unquote(trimmed.slice(5));
      target = { set: (value) => (entry.msgid += value) };
    } else if (trimmed.startsWith("msgstr")) {
      const entry = start();
      sawMsgstr = true;
      const match = trimmed.match(/^msgstr(?:\[(\d+)\])?\s*(.*)$/);
      const index = match?.[1] === undefined ? 0 : Number(match[1]);
      entry.msgstr[index] = unquote(match?.[2] ?? "");
      target = { set: (value) => (entry.msgstr[index] += value) };
    } else if (trimmed.startsWith('"')) {
      target?.set(unquote(trimmed));
    }
  }
  push();
  const header: Record<string, string> = {};
  const headerIndex = entries.findIndex((entry) => entry.msgid === "" && entry.ctxt === undefined);
  if (headerIndex >= 0) {
    const [head] = entries.splice(headerIndex, 1);
    for (const row of (head.msgstr[0] ?? "").split("\n")) {
      const at = row.indexOf(":");
      if (at > 0) header[row.slice(0, at).trim()] = row.slice(at + 1).trim();
    }
  }
  return { header, entries };
}

const PO_CONVERSION = String.raw`%%|%\(([A-Za-z_][A-Za-z0-9_]*)\)[#0 +\-]*\d*(?:\.\d+)?[hlL]?([diouxXeEfFgGcrsa])`;

export function poPlaceholders(text: string): Set<string> {
  const found = new Set<string>();
  for (const match of text.matchAll(new RegExp(String.raw`${PO_CONVERSION}|\{([A-Za-z_][A-Za-z0-9_]*)\}`, "g"))) {
    if (match[0] === "%%") continue;
    found.add(match[1] ?? match[3]);
  }
  return found;
}

/** Name -> conversion characters used for each named python-format placeholder (i and u count as d; %% is literal). */
export function poConversions(text: string): Map<string, Set<string>> {
  const found = new Map<string, Set<string>>();
  for (const match of text.matchAll(new RegExp(PO_CONVERSION, "g"))) {
    if (match[0] === "%%") continue;
    const set = found.get(match[1]) ?? new Set<string>();
    set.add(match[2] === "i" || match[2] === "u" ? "d" : match[2]);
    found.set(match[1], set);
  }
  return found;
}

export const idOf = (entry: PoEntry): string => (entry.ctxt === undefined ? entry.msgid : `${entry.ctxt}\u0004${entry.msgid}`);
const shown = (id: string): string => JSON.stringify(id.replace("\u0004", " | "));

/** Empty or fuzzy entries, lost placeholders and msgid parity across the published Locales. */
export function validatePo(files: Record<string, string>, registry: Registry): string[] {
  const errors: string[] = [];
  const keys: Record<string, Set<string>> = {};
  for (const { code, published } of registry.locales) {
    if (!published) continue;
    const file = poFile(code);
    if (!(code in files)) {
      errors.push(`${file}: ${code}: no gettext catalog`);
      continue;
    }
    keys[code] = new Set();
    for (const entry of parsePo(files[code]).entries) {
      const id = idOf(entry);
      keys[code].add(id);
      if (entry.flags.includes("fuzzy")) errors.push(`${file}: ${code}: fuzzy entry ${shown(id)}`);
      const forms = entry.msgstr.length > 0 ? entry.msgstr : [""];
      for (let index = 0; index < forms.length; index++) {
        const msgstr = forms[index] ?? "";
        const where = forms.length > 1 ? `${shown(id)} form ${index}` : shown(id);
        if (msgstr.trim() === "") {
          errors.push(`${file}: ${code}: empty msgstr for msgid ${where}`);
          continue;
        }
        const source = index > 0 && entry.msgidPlural !== undefined ? entry.msgidPlural : entry.msgid;
        const mine = poPlaceholders(msgstr);
        const missing = [...poPlaceholders(source)].filter((name) => !mine.has(name));
        if (missing.length > 0) {
          errors.push(`${file}: ${code}: msgid ${where}: msgstr lacks placeholders ${fmt(missing)} of the msgid`);
        }
        const theirs = poConversions(msgstr);
        const wanted = poConversions(source);
        for (const [name, used] of theirs) {
          const types = wanted.get(name);
          if (types === undefined || (used.size === types.size && [...used].every((t) => types.has(t)))) continue;
          const forms = (set: Set<string>) => [...set].map((t) => `%(${name})${t}`).sort().join(", ");
          errors.push(`${file}: ${code}: msgid ${where}: placeholder %(${name}) uses ${forms(used)} instead of ${forms(types)} of the msgid`);
        }
      }
    }
  }
  const all = new Set<string>();
  for (const set of Object.values(keys)) for (const id of set) all.add(id);
  for (const [code, set] of Object.entries(keys)) {
    for (const id of sorted(all)) {
      if (!set.has(id)) errors.push(`${poFile(code)}: ${code}: msgid ${shown(id)} is missing (present in another locale)`);
    }
  }
  return errors;
}

// ---------------------------------------------------------------------------------------------
// Generated module

const q = (value: string): string => JSON.stringify(value);

/** The typed Next.js module for the published Locales. Deterministic: sorted keys, LF, trailing newline. */
export function generateModule(registry: Registry, catalogs: Record<string, Catalog>): string {
  const published = registry.locales.filter((entry) => entry.published);
  const codes = published.map((entry) => entry.code);
  const reference = catalogs[registry.fallback_locale];
  const keys = sorted(Object.keys(reference.terms));
  const lines: string[] = [
    "// Generated by web/scripts/i18n.mjs from i18n/locales.json and i18n/terms/*.json. Do not edit.",
    "// Run `npm run i18n:write` to regenerate it.",
    "",
    `export const locales = [${codes.map(q).join(", ")}] as const;`,
    "",
    "export type Locale = (typeof locales)[number];",
    "",
    `export const defaultLocale: Locale = ${q(registry.default_locale)};`,
    "",
    `export const fallbackLocale: Locale = ${q(registry.fallback_locale)};`,
    "",
    "export type LocaleConfig = {",
    '  direction: "rtl" | "ltr";',
    "  ownName: string;",
    "  numberingSystem: string;",
    "  babelLocale: string;",
    "  defaultCurrency: string;",
    "  published: boolean;",
    '  review: "reviewed" | "pending";',
    "  languageTag: string;",
    "  termParentheses: readonly [string, string];",
    "};",
    "",
    "export const localeConfig: Record<Locale, LocaleConfig> = {",
  ];
  for (const entry of published) {
    lines.push(
      `  ${q(entry.code)}: {`,
      `    direction: ${q(entry.direction)},`,
      `    ownName: ${q(entry.own_name)},`,
      `    numberingSystem: ${q(entry.numbering_system)},`,
      `    babelLocale: ${q(entry.babel_locale)},`,
      `    defaultCurrency: ${q(entry.default_currency)},`,
      `    published: ${entry.published},`,
      `    review: ${q(entry.review)},`,
      `    languageTag: ${q(entry.language_tag ?? entry.code)},`,
      `    termParentheses: [${(entry.term_parentheses ?? ["(", ")"]).map(q).join(", ")}],`,
      "  },",
    );
  }
  lines.push("};", "", "export type TermKey =");
  for (const key of keys) lines.push(`  | ${q(key)}`);
  lines[lines.length - 1] += ";";
  lines.push("", "export const termPlaceholders: Record<TermKey, Record<string, string>> = {");
  for (const key of keys) {
    const entries = Object.entries(reference.terms[key].placeholders).sort(([a], [b]) => (a < b ? -1 : 1));
    lines.push(`  ${q(key)}: {${entries.map(([name, type]) => ` ${q(name)}: ${q(type)}`).join(",")}${entries.length ? " " : ""}},`);
  }
  lines.push("};", "");
  return lines.join("\n");
}

const GENERATED_HEAD = (from: string): string[] => [`// Generated by web/scripts/i18n.mjs from ${from}. Do not edit.`, "// Run `npm run i18n:write` to regenerate it.", ""];

/** An index that maps each published Locale to the export `name` of its `locales/<code>.<suffix>` file. */
function indexModule(codes: string[], name: string, suffix: string, type: string, typeImport: string): string {
  const id = (code: string) => `${name}_${code.replace(/-/g, "_")}`;
  return [
    ...GENERATED_HEAD("i18n/locales.json"),
    'import type { Locale } from "./catalog.generated.ts";',
    typeImport,
    ...codes.map((code) => `import { ${name} as ${id(code)} } from "./locales/${code}.${suffix}";`),
    "",
    `export const ${name}: Record<Locale, ${type}> = {`,
    ...codes.map((code) => `  ${q(code)}: ${id(code)},`),
    "};",
    "",
  ].join("\n");
}

/** The generated per-Locale term modules and the indexes of every Locale's text, by repo path. */
export function generateLocaleFiles(registry: Registry, catalogs: Record<string, Catalog>): Record<string, string> {
  const codes = registry.locales.filter((entry) => entry.published).map((entry) => entry.code);
  const keys = sorted(Object.keys(catalogs[registry.fallback_locale].terms));
  const files: Record<string, string> = {};
  for (const code of codes) {
    files[termsFile(code)] = [
      ...GENERATED_HEAD(`i18n/terms/${code}.json`),
      'import type { TermKey } from "../catalog.generated.ts";',
      "",
      "export const terms: Record<TermKey, string> = {",
      ...keys.map((key) => `  ${q(key)}: ${q(catalogs[code].terms[key].text)},`),
      "};",
      "",
    ].join("\n");
  }
  files["web/src/i18n/terms.generated.ts"] = indexModule(codes, "terms", "terms.generated.ts", "Record<TermKey, string>", 'import type { TermKey } from "./catalog.generated.ts";');
  files["web/src/i18n/messages.generated.ts"] = indexModule(codes, "messages", "messages.ts", "Messages", 'import type { Messages } from "./messages.ts";');
  files["web/src/i18n/public-pages.generated.ts"] = indexModule(codes, "publicText", "public.ts", "PublicPageText", 'import type { PublicPageText } from "./public-pages.ts";');
  return files;
}

/** The one text an error page needs in every Locale: it replaces the layout, so it gets no props. */
export function generatePageErrors(registry: Registry, messages: Record<string, { pageError: Record<string, string> }>): string {
  return [
    ...GENERATED_HEAD("the `pageError` text of locales/<code>.messages.ts"),
    'import type { Locale } from "./catalog.generated.ts";',
    'import type { Messages } from "./messages.ts";',
    "",
    'export const pageErrors: Record<Locale, Messages["pageError"]> = {',
    ...registry.locales
      .filter((entry) => entry.published)
      .map((entry) => `  ${q(entry.code)}: {${Object.entries(messages[entry.code].pageError).map(([key, text]) => ` ${key}: ${q(text)}`).join(",")} },`),
    "};",
    "",
  ].join("\n");
}

// ---------------------------------------------------------------------------------------------
// General-copy review checklist (i18n/copy-review.json)

const OWNER_STATES = ["pending", "owner-reviewed", "rejected", "awaiting-scholar", "owner-question"];
const NATIVE_STATES = ["pending", "native-reviewed"];
const COPY_KINDS = ["messages", "public", "po", "catalog"];
const FOLLOW_UP_TOPICS = ["proof", "refusal", "fiqh"];
const FOLLOW_UP = "story-12.3";
const BACKLOG_RE = /^(deferred-work\.md: .+ — .+|EXPERIENCE\.md Voice and Tone: .+)$/;
const ISO_DATE = /^\d{4}-\d{2}-\d{2}$/;

/** A real calendar date (it round-trips through Date) that is not after today, UTC. */
function isPastDate(value: string): boolean {
  if (!ISO_DATE.test(value)) return false;
  const date = new Date(`${value}T00:00:00Z`);
  return !Number.isNaN(date.getTime()) && date.toISOString().slice(0, 10) === value && value <= new Date().toISOString().slice(0, 10);
}

/** The Voice-and-Tone and wave-1 topics that at least one entry must carry. */
export const REQUIRED_TOPICS = [
  "deceased", "died-before", "died-later", "edit-status", "breadcrumb", "blocked", "agreement", "preview", "full-results",
  "disclaimer", "beta-law", "beta-translation", "smart-prompt", "undo", "refused-add", "heir-limit", "female-deceased",
];

/** `by`, `on` and `sha` record the owner review; `native_*` record a native review made after an owner review. */
export type ReviewState = {
  owner: string;
  native: string;
  by?: string;
  on?: string;
  sha?: string;
  native_by?: string;
  native_on?: string;
  native_sha?: string;
};
export type CopyEntry = {
  key: string;
  status?: "obsolete" | "not-built";
  consumer?: string;
  backlog: string[];
  topics?: string[];
  evidence?: string;
  follow_up?: string;
  moved_from?: string;
  proposal?: { ar?: string; fr?: string };
  note?: string;
  review?: { ar: ReviewState; fr: ReviewState; en?: ReviewState };
};
export type CopyReview = { schema_version: 1; entries: CopyEntry[] };

/** The live text per Locale: flattened trees, gettext msgid -> msgstr, and the catalog terms. */
export type CopySources = {
  messages: Record<string, Map<string, string>>;
  public: Record<string, Map<string, string>>;
  po: Record<string, Map<string, string>>;
  catalogs: Record<string, Record<string, { text: string; review: string }>>;
};
export type Resolved = { leaves: [string, string][]; exact: boolean };

/** The gettext msgid (with its context, if any) -> msgstr of one .po file; plural forms are joined by a newline. */
export function poTexts(text: string): Map<string, string> {
  return new Map(parsePo(text).entries.map((entry) => [idOf(entry), entry.msgstr.join("\n")]));
}

export function splitCopyKey(key: string): { kind: string; path: string } | null {
  const at = key.indexOf(":");
  if (at < 0) return null;
  const kind = key.slice(0, at);
  const path = key.slice(at + 1);
  return COPY_KINDS.includes(kind) && path !== "" ? { kind, path } : null;
}

export const covers = (path: string, leaf: string): boolean => leaf === path || leaf.startsWith(`${path}.`) || leaf.startsWith(`${path}[`);

function textsOf(kind: string, locale: string, sources: CopySources): Map<string, string> | undefined {
  if (kind === "catalog") {
    const terms = sources.catalogs[locale];
    return terms === undefined ? undefined : new Map(Object.entries(terms).map(([key, term]) => [key, term.text]));
  }
  return (sources as unknown as Record<string, Record<string, Map<string, string>>>)[kind]?.[locale];
}

/** The strings a checklist key names in one Locale: the leaf itself, or every leaf under a subtree; null when none. */
export function resolveCopy(key: string, locale: string, sources: CopySources): Resolved | null {
  const parts = splitCopyKey(key);
  if (!parts) return null;
  const map = textsOf(parts.kind, locale, sources);
  if (!map) return null;
  const leaves: [string, string][] = [];
  for (const [path, text] of map) {
    if (parts.kind === "po" ? path === parts.path : covers(parts.path, path)) leaves.push([path, text]);
  }
  if (leaves.length === 0) return null;
  leaves.sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0));
  return { leaves, exact: leaves.length === 1 && leaves[0][0] === parts.path };
}

/** The sha256 hex of the texts joined by a newline. */
export function textSha(texts: string[]): string {
  return createHash("sha256").update(texts.join("\n")).digest("hex");
}

/** The hash of what an entry names: the text itself for one leaf, the sorted `path\ttext` lines for a subtree. */
export function copySha(resolved: Resolved): string {
  return resolved.exact ? textSha([resolved.leaves[0][1]]) : textSha(resolved.leaves.map(([path, text]) => `${path}\t${text}`));
}

function copyLocales(sources: CopySources): string[] {
  const all = new Set<string>();
  for (const group of [sources.messages, sources.public, sources.po, sources.catalogs]) for (const code of Object.keys(group)) all.add(code);
  return sorted(all);
}

/** The by/on/sha of one review kind. A native review uses the `native_*` fields when present, else the shared ones. */
function proofOf(state: ReviewState, kind: "owner" | "native"): { by?: string; on?: string; sha?: string } {
  if (kind === "native" && (state.native_on !== undefined || state.owner === "owner-reviewed")) {
    return { by: state.native_by, on: state.native_on, sha: state.native_sha };
  }
  return { by: state.by, on: state.on, sha: state.sha };
}

/**
 * Checks the keyed copy-review checklist against the live sources. Each problem is an error string in the
 * `file: locale: detail` style; entry-level problems use `-` for the locale.
 */
export function validateCopyReview(review: unknown, sources: CopySources): string[] {
  const errors: string[] = [];
  const add = (locale: string, message: string) => errors.push(`${COPY_REVIEW_FILE}: ${locale}: ${message}`);
  if (!isObject(review)) return [`${COPY_REVIEW_FILE}: -: the checklist must be an object`];
  if (review.schema_version !== 1) add("-", "schema_version must be 1");
  if (!Array.isArray(review.entries)) {
    add("-", "entries must be an array");
    return errors;
  }
  const allLocales = copyLocales(sources);
  const seen = new Set<string>();
  const topics = new Set<string>();
  const activeCatalog: { entry: CopyEntry; locales: string[] }[] = [];
  for (const [index, raw] of review.entries.entries()) {
    const entry = (isObject(raw) ? raw : {}) as Partial<CopyEntry> & Record<string, unknown>;
    const key = typeof entry.key === "string" ? entry.key : "";
    if (key === "" || !splitCopyKey(key)) {
      add("-", `entries[${index}]: key must be messages:<path>, public:<path>, po:<msgid> or catalog:<term key>`);
      continue;
    }
    if (seen.has(key)) add("-", `duplicate key ${key}`);
    seen.add(key);
    const backlog = entry.backlog;
    if (!Array.isArray(backlog) || backlog.length === 0 || backlog.some((ref) => typeof ref !== "string" || !BACKLOG_RE.test(ref))) {
      add("-", `key ${key}: backlog must be a non-empty list of deferred-work.md or EXPERIENCE.md references`);
    }
    const status = entry.status;
    if (status !== undefined && status !== "obsolete" && status !== "not-built") {
      add("-", `key ${key}: status must be obsolete or not-built`);
      continue;
    }
    if (status !== undefined) {
      if (typeof entry.evidence !== "string" || entry.evidence.trim() === "") add("-", `key ${key}: a ${status} entry needs evidence`);
      if (entry.review !== undefined) add("-", `key ${key}: a ${status} entry has no review`);
    }
    if (status === "obsolete") {
      for (const locale of allLocales) {
        if (resolveCopy(key, locale, sources)) add(locale, `key ${key} is still present, so it is not obsolete`);
      }
      continue;
    }
    const entryTopics = entry.topics;
    if (!Array.isArray(entryTopics) || entryTopics.some((topic) => typeof topic !== "string")) {
      add("-", `key ${key}: topics must be a list`);
    } else {
      for (const topic of entryTopics) topics.add(topic);
      const needing = entryTopics.filter((topic) => FOLLOW_UP_TOPICS.includes(topic));
      if (needing.length > 0 && entry.follow_up !== FOLLOW_UP) add("-", `key ${key}: topic ${needing.join(", ")} needs follow_up "${FOLLOW_UP}"`);
    }
    if (status === "not-built") continue;
    if (typeof entry.consumer !== "string" || entry.consumer.trim() === "") add("-", `key ${key}: consumer must be a non-empty string`);
    if (entry.follow_up !== undefined && typeof entry.follow_up !== "string") add("-", `key ${key}: follow_up must be a string`);
    if (entry.moved_from !== undefined) {
      const from = entry.moved_from;
      if (typeof from !== "string" || !splitCopyKey(from)) add("-", `key ${key}: moved_from must be a checklist key`);
      else for (const locale of allLocales) if (resolveCopy(from, locale, sources)) add(locale, `key ${key}: moved_from ${from} still resolves`);
    }
    const states = (isObject(entry.review) ? entry.review : null) as Record<string, unknown> | null;
    if (!states || !isObject(states.ar) || !isObject(states.fr)) {
      add("-", `key ${key}: review must have ar and fr states`);
      continue;
    }
    const locales = Object.keys(states);
    if (key.startsWith("catalog:")) activeCatalog.push({ entry: entry as CopyEntry, locales });
    for (const locale of locales) {
      const state = states[locale];
      if (!isObject(state)) {
        add(locale, `key ${key}: review state must be an object`);
        continue;
      }
      const resolved = resolveCopy(key, locale, sources);
      if (!resolved) add(locale, `key ${key} does not resolve`);
      if (!OWNER_STATES.includes(state.owner as string)) add(locale, `key ${key}: owner state must be ${OWNER_STATES.join("|")}`);
      if (!NATIVE_STATES.includes(state.native as string)) add(locale, `key ${key}: native state must be ${NATIVE_STATES.join("|")}`);
      for (const [kind, label] of [["owner", "owner-reviewed"], ["native", "native-reviewed"]] as const) {
        if (state[kind] !== label) continue;
        const proof = proofOf(state as ReviewState, kind);
        if (kind === "owner" && proof.by !== "owner") add(locale, `key ${key}: owner review needs by "owner"`);
        if (kind === "native" && (typeof proof.by !== "string" || proof.by.trim() === "")) add(locale, `key ${key}: native review needs by`);
        if (typeof proof.on !== "string" || !isPastDate(proof.on)) add(locale, `key ${key}: ${kind} review needs a real date on, not after today`);
        if (typeof proof.sha !== "string" || !/^[0-9a-f]{64}$/.test(proof.sha)) add(locale, `key ${key}: ${kind} review needs the sha of the reviewed text`);
        else if (resolved && proof.sha !== copySha(resolved)) {
          add(locale, `key ${key}: changed since ${kind} review on ${proof.on}: needs renewed ${kind} review`);
        }
      }
    }
  }
  // The AD-21 catalog review and the checklist must agree in both directions.
  for (const [locale, terms] of Object.entries(sources.catalogs)) {
    for (const [term, { review: termReview }] of Object.entries(terms)) {
      const claimed = activeCatalog.filter(
        ({ entry, locales }) =>
          locales.includes(locale) && covers(entry.key.slice("catalog:".length), term) && (entry.review as Record<string, ReviewState>)[locale]?.owner === "owner-reviewed",
      );
      if (termReview === "reviewed") {
        const matching = claimed.some(({ entry }) => {
          const resolved = resolveCopy(entry.key, locale, sources);
          return resolved !== null && (entry.review as Record<string, ReviewState>)[locale].sha === copySha(resolved);
        });
        if (!matching) add(locale, `catalog term ${term} is reviewed in ${catalogFile(locale)} but has no owner-reviewed checklist entry with a matching sha`);
      } else if (claimed.length > 0) {
        add(locale, `key catalog:${term}: checklist says owner-reviewed but the term is ${termReview} in ${catalogFile(locale)}`);
      }
    }
  }
  for (const topic of REQUIRED_TOPICS) if (!topics.has(topic)) add("-", `missing topic ${topic}`);
  return errors;
}

/** The drift error when the committed owner view (null when absent) differs from a fresh render. */
export function copyReviewDriftErrors(current: string | null, rendered: string): string[] {
  const normalized = current === null ? null : current.replace(/\r\n/g, "\n");
  return normalized === rendered ? [] : [`${COPY_REVIEW_VIEW_FILE}: -: generated output drift: run npm run i18n:write`];
}

const cell = (text: string): string => text.replace(/\|/g, "\\|").replace(/\s*\n\s*/g, " ").trim();
const code = (text: string): string => `\`${text.replace(/`/g, "'")}\``;
const clip = (text: string): string => (text.length > 80 ? `${text.slice(0, 80)}…` : text);

function shownText(entry: CopyEntry, locale: string, sources: CopySources): string {
  const resolved = resolveCopy(entry.key, locale, sources);
  if (!resolved) return "—";
  if (resolved.exact) return cell(resolved.leaves[0][1]);
  return cell(`${resolved.leaves.length} strings; first: ${clip(resolved.leaves[0][1])}`);
}

function shownState(state: ReviewState | undefined): string {
  if (!state) return "—";
  const owner = state.owner === "owner-reviewed" ? `${state.owner} (${proofOf(state, "owner").on})` : state.owner;
  const native = state.native === "native-reviewed" ? `${state.native} (${proofOf(state, "native").on})` : state.native;
  return `owner: ${owner}<br>native: ${native}`;
}

/** The owner-readable markdown view of the checklist. Deterministic: LF, trailing newline. */
export function renderCopyReview(review: CopyReview, sources: CopySources): string {
  const entries = review.entries;
  const active = entries.filter((entry) => entry.status === undefined);
  const obsolete = entries.filter((entry) => entry.status === "obsolete");
  const notBuilt = entries.filter((entry) => entry.status === "not-built");
  const questions = active.filter((entry) => entry.review?.ar.owner === "owner-question" || entry.review?.fr.owner === "owner-question");
  const count = (locale: "ar" | "fr", field: "owner" | "native", value: string) =>
    active.filter((entry) => entry.review?.[locale][field] === value).length;
  const lines: string[] = [
    "# Epic 12 copy review checklist",
    "",
    "Generated by `npm run i18n:write` from `i18n/copy-review.json` and the live text sources. Do not edit by hand: change the JSON, then regenerate. `npm run i18n` fails when this file drifts.",
    "",
    "To review and edit the text, run `npm run i18n:review-ui` in `web/`. It opens a page on localhost where the owner reads en/ar/fr side by side, edits the Arabic and French text in place, and records review outcomes with the date and sha filled in.",
    "",
    "**Only the owner sets `owner-reviewed`. No test, AI edit or browser test may.** A native-speaker review is recorded separately as `native-reviewed`. Each review records who, the date and the sha256 of the reviewed text, so a later change to that text makes `npm run i18n` fail until the owner reviews it again. Nothing here is an outside legal or scholarly sign-off. Items that need a qualified scholar stay `awaiting-scholar` and link to Story 12.3.",
    "",
    "## Summary",
    "",
    `- Active entries: ${active.length}. Obsolete: ${obsolete.length}. Not built yet: ${notBuilt.length}. Owner questions: ${questions.length}.`,
    `- Arabic: owner-reviewed ${count("ar", "owner", "owner-reviewed")}, native-reviewed ${count("ar", "native", "native-reviewed")}, awaiting scholar ${count("ar", "owner", "awaiting-scholar")}.`,
    `- French: owner-reviewed ${count("fr", "owner", "owner-reviewed")}, native-reviewed ${count("fr", "native", "native-reviewed")}, awaiting scholar ${count("fr", "owner", "awaiting-scholar")}.`,
    "- The legal pages (`public:terms`, `public:privacy`) are reviewed section by section in `epic-12-legal-review-checklist.md`. The rows here record the page-level state.",
    "",
    "## Rows by backlog reference",
    "",
    "An entry appears under every backlog reference it answers. A subtree entry shows its number of strings and the first one.",
  ];
  const groups = new Map<string, CopyEntry[]>();
  for (const entry of active) for (const ref of entry.backlog) groups.set(ref, [...(groups.get(ref) ?? []), entry]);
  const head = "| Key | Consumer | English | Arabic | French | Arabic state | French state | Follow-up and proposal |";
  const rule = "| --- | --- | --- | --- | --- | --- | --- | --- |";
  const row = (entry: CopyEntry): string => {
    const consumer = entry.moved_from ? `${entry.consumer} (moved from ${code(entry.moved_from)})` : (entry.consumer ?? "");
    const extra: string[] = [];
    if (entry.follow_up) extra.push(`follow-up: ${entry.follow_up}`);
    if (entry.proposal?.ar) extra.push(`proposal ar: ${entry.proposal.ar}`);
    if (entry.proposal?.fr) extra.push(`proposal fr: ${entry.proposal.fr}`);
    if (entry.note) extra.push(`note: ${entry.note}`);
    return `| ${code(entry.key)} | ${cell(consumer)} | ${shownText(entry, "en", sources)} | ${shownText(entry, "ar", sources)} | ${shownText(entry, "fr", sources)} | ${shownState(entry.review?.ar)} | ${shownState(entry.review?.fr)} | ${cell(extra.join("; "))} |`;
  };
  for (const ref of [...groups.keys()].sort()) lines.push("", `### ${cell(ref)}`, "", head, rule, ...groups.get(ref)!.map(row));
  lines.push("", "## Owner questions", "");
  if (questions.length === 0) lines.push("None.");
  else lines.push(head, rule, ...questions.map(row));
  lines.push("", "## Not built yet", "", "Copy with no key yet. These rows are never checked against the sources.", "");
  if (notBuilt.length === 0) lines.push("None.");
  else {
    lines.push("| Key | Topics | Evidence | Backlog |", "| --- | --- | --- | --- |");
    for (const entry of notBuilt) {
      lines.push(`| ${code(entry.key)} | ${cell((entry.topics ?? []).join(", "))} | ${cell(entry.evidence ?? "")} | ${cell(entry.backlog.join("; "))} |`);
    }
  }
  lines.push("", "## Obsolete", "", "Keys that no longer exist in any source. The checker fails if one comes back.", "");
  if (obsolete.length === 0) lines.push("None.");
  else {
    lines.push("| Key | Evidence | Backlog |", "| --- | --- | --- |");
    for (const entry of obsolete) lines.push(`| ${code(entry.key)} | ${cell(entry.evidence ?? "")} | ${cell(entry.backlog.join("; "))} |`);
  }
  lines.push("");
  return lines.join("\n");
}
