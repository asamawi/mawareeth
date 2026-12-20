/**
 * Pure helpers behind the local translation review UI (web/scripts/review-ui.mjs): replacing one
 * string in a source file, checking an edit, and recording review outcomes in the checklist.
 * No file or network access, so every function can be tested with small fixtures.
 */

import ts from "typescript";

import {
  covers,
  idOf,
  parsePo,
  placeholdersOf,
  poPlaceholders,
  splitCopyKey,
  type CopyEntry,
  type CopyReview,
  type ReviewState,
} from "./validate.ts";

export type Failure = { ok: false; reason: string };
export type Edited<K extends string> = { ok: true } & Record<K, string>;

const fail = (reason: string): Failure => ({ ok: false, reason });

// ---------------------------------------------------------------------------------------------
// TypeScript string literals (messages.ts, public-pages.ts)

export type Located = { ok: true; start: number; end: number; quote: string } | Failure;

export function parseTs(source: string): ts.SourceFile {
  return ts.createSourceFile("source.ts", source, ts.ScriptTarget.Latest, true, ts.ScriptKind.TS);
}

function unwrap(node: ts.Expression): ts.Expression {
  let current = node;
  while (ts.isAsExpression(current) || ts.isSatisfiesExpression(current) || ts.isParenthesizedExpression(current) || ts.isTypeAssertionExpression(current)) {
    current = current.expression;
  }
  return current;
}

const nameOf = (name: ts.PropertyName): string | undefined =>
  ts.isIdentifier(name) || ts.isStringLiteral(name) || ts.isNumericLiteral(name) || ts.isNoSubstitutionTemplateLiteral(name) ? name.text : undefined;

/** Splits `a.b[2].c` into `["a", "b", 2, "c"]`. */
export function pathSegments(path: string): (string | number)[] {
  return [...path.matchAll(/\[(\d+)\]|([^.[\]]+)/g)].map((m) => (m[1] !== undefined ? Number(m[1]) : m[2]));
}

/** Finds the string literal at `<rootName>.<locale>.<path>`, or says why it is not a plain literal. */
export function locateTsLiteral(sf: ts.SourceFile, rootName: string, locale: string, path: string): Located {
  let node: ts.Expression | undefined;
  for (const statement of sf.statements) {
    if (!ts.isVariableStatement(statement)) continue;
    for (const declaration of statement.declarationList.declarations) {
      if (ts.isIdentifier(declaration.name) && declaration.name.text === rootName && declaration.initializer) node = unwrap(declaration.initializer);
    }
  }
  if (!node) return fail(`no object named ${rootName} in the file`);
  for (const segment of [locale, ...pathSegments(path)]) {
    node = unwrap(node);
    if (typeof segment === "number") {
      if (!ts.isArrayLiteralExpression(node)) return fail(`[${segment}] is not inside an array literal (${ts.SyntaxKind[node.kind]})`);
      const item: ts.Expression | undefined = node.elements[segment];
      if (!item) return fail(`no element [${segment}]`);
      node = item;
    } else {
      if (!ts.isObjectLiteralExpression(node)) return fail(`${segment} is not inside an object literal (${ts.SyntaxKind[node.kind]})`);
      const found: ts.ObjectLiteralElementLike | undefined = node.properties.find((p) => ts.isPropertyAssignment(p) && nameOf(p.name) === segment);
      if (!found || !ts.isPropertyAssignment(found)) return fail(`no plain property ${segment}`);
      node = found.initializer;
    }
  }
  node = unwrap(node);
  if (ts.isStringLiteral(node) || ts.isNoSubstitutionTemplateLiteral(node)) {
    const start = node.getStart();
    return { ok: true, start, end: node.end, quote: node.getText()[0] };
  }
  return fail(`not a plain string literal (${ts.SyntaxKind[node.kind]})`);
}

/** The source text of a string literal for `text`, in the given quote style. */
export function encodeLiteral(text: string, quote: string): string {
  let body = text.split("\\").join("\\\\").split("\r").join("\\r").split("\n").join("\\n");
  body = body.split(String.fromCharCode(0x2028)).join("\\u2028").split(String.fromCharCode(0x2029)).join("\\u2029");
  if (quote === "`") body = body.replace(/`/g, "\\`").replace(/\$\{/g, "\\${");
  else body = body.split(quote).join(`\\${quote}`);
  return `${quote}${body}${quote}`;
}

/** Replaces exactly one string literal; everything else in the file stays byte for byte. */
export function replaceTsLiteral(source: string, rootName: string, locale: string, path: string, text: string): Edited<"source"> | Failure {
  const found = locateTsLiteral(parseTs(source), rootName, locale, path);
  if (!found.ok) return found;
  return { ok: true, source: source.slice(0, found.start) + encodeLiteral(text, found.quote) + source.slice(found.end) };
}

// ---------------------------------------------------------------------------------------------
// gettext

const poEncode = (text: string): string => text.replace(/\\/g, "\\\\").replace(/"/g, '\\"').replace(/\r/g, "\\r").replace(/\n/g, "\\n").replace(/\t/g, "\\t");

function poLines(text: string): string[] {
  const encoded = poEncode(text);
  if (encoded.length + 9 <= 79 && !text.includes("\n")) return [`msgstr "${encoded}"`];
  const pieces = encoded.match(/.*?(?: |\\n|$)/g)?.filter((p) => p !== "") ?? [encoded];
  const chunks: string[] = [];
  let line = "";
  for (const piece of pieces) {
    if (line !== "" && line.length + piece.length > 76) {
      chunks.push(line);
      line = "";
    }
    line += piece;
    if (piece.endsWith("\\n")) {
      chunks.push(line);
      line = "";
    }
  }
  if (line !== "") chunks.push(line);
  return ['msgstr ""', ...chunks.map((chunk) => `"${chunk}"`)];
}

/** Replaces the msgstr of one gettext entry (`id` is the msgid, or `ctxt\u0004msgid`). Plural entries are refused. */
export function replacePoMsgstr(po: string, id: string, text: string): Edited<"po"> | Failure {
  const eol = po.includes("\r\n") ? "\r\n" : "\n";
  const lines = po.split(/\r?\n/);
  let from = 0;
  while (from <= lines.length) {
    while (from < lines.length && lines[from].trim() === "") from++;
    if (from >= lines.length) break;
    let to = from;
    while (to < lines.length && lines[to].trim() !== "") to++;
    const block = lines.slice(from, to);
    const [entry] = parsePo(block.join("\n")).entries;
    if (entry && idOf(entry) === id) {
      if (entry.msgidPlural !== undefined) return fail("plural entries are not editable here");
      const at = block.findIndex((line) => /^msgstr(\s|")/.test(line.trim()));
      if (at < 0) return fail("the entry has no msgstr line");
      let end = at + 1;
      while (end < block.length && block[end].trim().startsWith('"')) end++;
      const next = [...block.slice(0, at), ...poLines(text), ...block.slice(end)];
      return { ok: true, po: [...lines.slice(0, from), ...next, ...lines.slice(to)].join(eol) };
    }
    from = to;
  }
  return fail("no such msgid in the file");
}

// ---------------------------------------------------------------------------------------------
// JSON stores (i18n/terms/<lang>.json, i18n/copy-review.json)

type CatalogJson = { terms: Record<string, { text: string; review: string; placeholders: Record<string, string> }> };

const parseJson = <T>(text: string): T => JSON.parse(text) as T;
const dumpJson = (value: unknown): string => `${JSON.stringify(value, null, 2)}\n`;

/** Replaces the text of one catalog term; the term goes back to `pending` review. */
export function setCatalogText(catalogJson: string, key: string, text: string): Edited<"json"> | Failure {
  const catalog = parseJson<CatalogJson>(catalogJson);
  const term = catalog.terms[key];
  if (!term) return fail(`no catalog term ${key}`);
  term.text = text;
  term.review = "pending";
  return { ok: true, json: dumpJson(catalog) };
}

/** Sets each catalog term's review from the checklist: `reviewed` when an owner-reviewed catalog entry covers it. */
export function setCatalogReview(catalogJson: string, review: CopyReview, locale: string): string {
  const catalog = parseJson<CatalogJson>(catalogJson);
  const claiming = review.entries.filter((entry) => entry.status === undefined && entry.key.startsWith("catalog:") && entry.review?.[locale as "ar"]?.owner === "owner-reviewed");
  for (const [key, term] of Object.entries(catalog.terms)) {
    term.review = claiming.some((entry) => covers(entry.key.slice("catalog:".length), key)) ? "reviewed" : "pending";
  }
  return dumpJson(catalog);
}

export const parseReview = (json: string): CopyReview => parseJson<CopyReview>(json);
export const dumpReview = (review: CopyReview): string => dumpJson(review);

// ---------------------------------------------------------------------------------------------
// Edit checks and checklist state

/** Name -> conversion characters used for each named python-format placeholder (i and u count as d). */
function poConversions(text: string): Map<string, Set<string>> {
  const found = new Map<string, Set<string>>();
  for (const match of text.matchAll(/%\(([A-Za-z_][A-Za-z0-9_]*)\)[#0 +\-]*\d*(?:\.\d+)?([diouxXeEfFgGcrsa])/g)) {
    const set = found.get(match[1]) ?? new Set<string>();
    set.add(match[2] === "i" || match[2] === "u" ? "d" : match[2]);
    found.set(match[1], set);
  }
  return found;
}

/** A refusal when a named placeholder's set of conversion types differs between `en` and `text`; else null. */
function conversionMismatch(en: string, text: string): string | null {
  const want = poConversions(en);
  const have = poConversions(text);
  for (const name of new Set([...want.keys(), ...have.keys()])) {
    const types = want.get(name) ?? new Set<string>();
    const used = have.get(name) ?? new Set<string>();
    if (used.size === types.size && [...used].every((t) => types.has(t))) continue;
    const forms = (set: Set<string>) => [...set].map((t) => `%(${name})${t}`).join(", ") || "none";
    return `the placeholder %(${name}) uses a different conversion from the English text: ${forms(used)} instead of ${forms(types)}`;
  }
  return null;
}

/** Why `text` may not replace the English `en`: empty, or its named placeholders differ. Null when fine. */
export function checkEdit(en: string, text: string, kind: "messages" | "public" | "po" | "catalog"): string | null {
  if (text.trim() === "") return "the text is empty";
  if (kind === "po") {
    const have = poPlaceholders(text);
    const want = poPlaceholders(en);
    const missing = [...want].filter((name) => !have.has(name));
    const extra = [...have].filter((name) => !want.has(name));
    if (missing.length === 0 && extra.length === 0) return conversionMismatch(en, text);
    const parts: string[] = [];
    if (missing.length > 0) parts.push(`lacks ${missing.map((n) => `{${n}}`).join(", ")}`);
    if (extra.length > 0) parts.push(`adds ${extra.map((n) => `{${n}}`).join(", ")}`);
    return `the placeholders differ from the English text: the text ${parts.join(" and ")}`;
  }
  const mine = placeholdersOf(text);
  const theirs = placeholdersOf(en);
  const lost = [...theirs].filter((name) => !mine.has(name));
  const extra = [...mine].filter((name) => !theirs.has(name));
  if (lost.length === 0 && extra.length === 0) return null;
  const parts: string[] = [];
  if (lost.length > 0) parts.push(`lacks ${lost.map((n) => `{${n}}`).join(", ")}`);
  if (extra.length > 0) parts.push(`adds ${extra.map((n) => `{${n}}`).join(", ")}`);
  return `the placeholders differ from the English text: the text ${parts.join(" and ")}`;
}

const clone = <T>(value: T): T => JSON.parse(JSON.stringify(value)) as T;

function clearProof(state: ReviewState, kind: "owner" | "native") {
  if (kind === "owner") {
    delete state.by;
    delete state.on;
    delete state.sha;
  } else {
    delete state.native_by;
    delete state.native_on;
    delete state.native_sha;
  }
}

/** Does the entry cover the edited leaf (`kind` is messages/public/po/catalog, `path` the leaf path)? */
function entryCovers(entry: CopyEntry, kind: string, path: string): boolean {
  const parts = splitCopyKey(entry.key);
  if (!parts || entry.status !== undefined || parts.kind !== kind) return false;
  return kind === "po" ? parts.path === path : covers(parts.path, path);
}

/** Sends reviewed states back to pending and clears their proof; awaiting-scholar and owner-question stay. True when anything changed. */
function resetState(state: ReviewState, owner: boolean, native: boolean): boolean {
  const before = JSON.stringify(state);
  if (owner && (state.owner === "owner-reviewed" || state.owner === "rejected")) {
    state.owner = "pending";
    clearProof(state, "owner");
  }
  if (native && state.native === "native-reviewed") {
    state.native = "pending";
    clearProof(state, "native");
  }
  return JSON.stringify(state) !== before;
}

/** Resets every recorded owner or native review whose sha no longer matches the current text (`shaOf` gives null when unknown). */
export function resetStale(review: CopyReview, shaOf: (key: string, locale: string) => string | null): { review: CopyReview; reset: string[] } {
  const next = clone(review);
  const reset: string[] = [];
  for (const entry of next.entries) {
    if (entry.status !== undefined || !entry.review) continue;
    let changed = false;
    for (const [locale, state] of Object.entries(entry.review)) {
      const sha = shaOf(entry.key, locale);
      if (sha === null) continue;
      const ownerStale = state.owner === "owner-reviewed" && state.sha !== sha;
      const nativeStale = state.native === "native-reviewed" && (state.native_sha ?? state.sha) !== sha;
      if (resetState(state, ownerStale, nativeStale)) changed = true;
    }
    if (changed) reset.push(entry.key);
  }
  return { review: next, reset };
}

/** After an edit, every entry covering the leaf goes back to pending in that locale, and its proofs are cleared. */
export function resetOnEdit(review: CopyReview, kind: string, path: string, locale: string): { review: CopyReview; reset: string[] } {
  const next = clone(review);
  const reset: string[] = [];
  for (const entry of next.entries) {
    const state = entry.review?.[locale as "ar"];
    if (!state || !entryCovers(entry, kind, path)) continue;
    if (resetState(state, true, true)) reset.push(entry.key);
  }
  return { review: next, reset };
}

export const OWNER_OUTCOMES = ["owner-reviewed", "rejected", "owner-question", "pending"] as const;
export const NATIVE_OUTCOMES = ["native-reviewed", "native-pending"] as const;
export type Outcome = (typeof OWNER_OUTCOMES)[number] | (typeof NATIVE_OUTCOMES)[number];

/** Records one outcome for one entry and locale. `sha` is the hash of the current text; the date and name are the caller's. */
export function recordOutcome(
  review: CopyReview,
  key: string,
  locale: string,
  outcome: string,
  proof: { date: string; sha: string; nativeBy?: string },
): { ok: true; review: CopyReview } | Failure {
  const next = clone(review);
  const entry = next.entries.find((e) => e.key === key);
  if (!entry || entry.status !== undefined || !entry.review) return fail(`no active checklist entry ${key}`);
  const state = entry.review[locale as "ar"];
  if (!state) return fail(`entry ${key} has no ${locale} state`);
  if ((OWNER_OUTCOMES as readonly string[]).includes(outcome)) {
    if (state.owner === "awaiting-scholar" && outcome !== "pending") return fail("this item awaits a scholar: switch it to pending first");
    if (outcome === "owner-reviewed") {
      if (state.owner === "awaiting-scholar") return fail("this item awaits a scholar: switch it to pending first");
      state.owner = "owner-reviewed";
      state.by = "owner";
      state.on = proof.date;
      state.sha = proof.sha;
    } else {
      state.owner = outcome;
      clearProof(state, "owner");
    }
  } else if (outcome === "native-reviewed") {
    const name = (proof.nativeBy ?? "").trim();
    if (name === "") return fail("a native review needs the reviewer's name");
    state.native = "native-reviewed";
    state.native_by = name;
    state.native_on = proof.date;
    state.native_sha = proof.sha;
  } else if (outcome === "native-pending") {
    state.native = "pending";
    clearProof(state, "native");
  } else {
    return fail(`unknown outcome ${outcome}`);
  }
  return { ok: true, review: next };
}
