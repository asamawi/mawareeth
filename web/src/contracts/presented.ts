import { CODES } from "./codes.ts";
import { parseBasis, type Basis } from "./basis.ts";
import {
  CURRENCY_RE, LANG_RE, array, boolean, checkVersion, code, copy, dict, fail, fraction, ident, integer,
  nullable, obj, pattern, snake, string, unique, type Fraction,
} from "./values.ts";

type Text = { text: string; dir: "ltr" };
type Label = { code: string; text: string };
export type Segment = { text: string; lang: string; dir: string };
export type FractionText = Text & { fraction: Fraction };
export type Money = { amount_minor: number; currency: string; text: string; dir: "auto" };
export type Row = {
  person: string; name: { text: string; dir: "auto" } | null;
  relationship: { translated: Segment; original: Segment }; kind: string; blocked: boolean;
  share: FractionText; percent: Text; kirat: Text; amount: Money | null;
};
type Refusal = { reason: string; text: string };
type School = {
  school: string; label: string; status: string; refusal: Refusal | null;
  shares: { person: string; blocked: boolean; share: FractionText }[];
};
export type Source = { key: string | null; kind: "statute" | "gap"; text: string; context: string | null };
type Evidence = {
  order: number; deceased: string | null; inherited: FractionText | null;
  heirs: {
    person: string; stage: { step: string; base: number } | null; rule: Label;
    condition: Label | null; blocked_by: Label | null; school_rule: Label | null;
    option: Label | null; verses: Label[];
    group: { count: number; fraction: FractionText; share: FractionText; text: string } | null;
    sources: Source[] | null;
  }[];
  school_rules: Label[];
  steps: { step: string; text: string; params: Record<string, { type: string; value: unknown }> }[];
  unallocated: FractionText | null;
};
export type BequestStepKey = "eligibility" | "excluded_heirs" | "already_inherited" | "hypothetical_share" | "cap" | "offset" | "split" | "reduction" | "remainder";
export type BequestStep = { key: BequestStepKey; text: string; persons: string[]; sources: Source[] };
export type Bequest = {
  label: string; share: FractionText; amount: Money | null; beneficiaries: string[];
  /** The voluntary part above the obligatory one; absent when there is none. `share` never includes it. */
  voluntary?: { label: string; share: FractionText; amount: Money | null };
  method: { code: "two_pass" | "two_phase"; text: string }; sources: Source[];
  remainder: { share: FractionText; amount: Money | null; text: string };
  steps: BequestStep[];
};
export type PresentedResult = {
  version: number; locale: string; direction: string; basis: Basis; state: string; comparison_outcome: string | null;
  school_line: Label | null; rows: Row[]; rounding: Money | null;
  unallocated: (FractionText & { amount: Money | null }) | null;
  comparison: { schools: School[]; differing_persons: string[] } | null;
  evidence: Evidence[]; refusals: (Refusal & { school: string | null })[];
  notices: { code: string; text: string | null }[];
  table: PresentedTable | null;
  bequest: Bequest | null;
};
export type Num = { value: number | Fraction; text: string; dir: "ltr" };
export type TableColumn = { code: string; label: string; total: Num };
export type TableRow = {
  heir: string; blocked: boolean; group_span: number; prescribed: Num | null;
  cells: { value: Num | null; span: number }[];
};
export type SingleTable = { columns: TableColumn[]; rows: TableRow[] };
export type LayerTable = {
  order: number; heir: string | null; table: SingleTable; p: Num | null; base: Num; gcd: Num | null;
  old_multiplier: Num; new_multiplier: Num; relation: string | null; jamia: Num;
  parts: { heir: string; value: Num }[]; unallocated: Num; unallocated_cells: Num[];
};
export type LayeredTable = { layers: LayerTable[]; rows: { heir: string }[]; unallocated: boolean };
export type PresentedTable = SingleTable | LayeredTable;
const TABLE_COLUMNS = ["base", "awl", "radd", "remainder", "radd_calc", "radd_union", "correction"] as const;

type Reader = (value: unknown, path: string) => void;
const text: Reader = (v, p) => {
  const r = obj(v, p, ["text", "dir"]);
  string(r.text, `${p}.text`, true); code(r.dir, `${p}.dir`, ["ltr"]);
};
const fractionText: Reader = (v, p) => {
  const r = obj(v, p, ["fraction", "text", "dir"]);
  fraction(r.fraction, `${p}.fraction`); text({ text: r.text, dir: r.dir }, p);
};
const number: Reader = (v, p) => {
  const r = obj(v, p, ["value", "text", "dir"]);
  if (r.value !== null && typeof r.value === "object") fraction(r.value, `${p}.value`); else integer(r.value, `${p}.value`, 0);
  text({ text: r.text, dir: r.dir }, p);
};
function singleTable(v: unknown, p: string): void {
  const r = obj(v, p, ["columns", "rows"]);
  const columns = array(r.columns, `${p}.columns`);
  columns.forEach((c, i) => {
    const q = `${p}.columns[${i}]`;
    const column = obj(c, q, ["code", "label", "total"]);
    code(column.code, `${q}.code`, TABLE_COLUMNS); string(column.label, `${q}.label`, true); number(column.total, `${q}.total`);
  });
  const rows = array(r.rows, `${p}.rows`);
  rows.forEach((v, i) => {
    const q = `${p}.rows[${i}]`;
    const row = obj(v, q, ["heir", "blocked", "group_span", "prescribed", "cells"]);
    ident(row.heir, `${q}.heir`); boolean(row.blocked, `${q}.blocked`); integer(row.group_span, `${q}.group_span`, 0);
    nullable(number, row.prescribed, `${q}.prescribed`);
    const cells = array(row.cells, `${q}.cells`);
    if (cells.length !== columns.length) fail(q, "a row has one cell per column");
    cells.forEach((c, j) => {
      const cell = obj(c, `${q}.cells[${j}]`, ["value", "span"]);
      nullable(number, cell.value, `${q}.cells[${j}].value`); integer(cell.span, `${q}.cells[${j}].span`, 0);
    });
  });
  unique(rows.map((row) => (row as TableRow).heir), `${p}.rows`, "heir");
}
function tableReader(v: unknown, p: string): void {
  if (v !== null && typeof v === "object" && "layers" in v) {
    const r = obj(v, p, ["layers", "rows", "unallocated"]);
    boolean(r.unallocated, `${p}.unallocated`);
    array(r.rows, `${p}.rows`).forEach((row, i) => ident(obj(row, `${p}.rows[${i}]`, ["heir"]).heir, `${p}.rows[${i}].heir`));
    array(r.layers, `${p}.layers`).forEach((l, i) => {
      const q = `${p}.layers[${i}]`;
      const layer = obj(l, q, ["order", "heir", "table", "p", "base", "gcd", "old_multiplier", "new_multiplier",
        "relation", "jamia", "parts", "unallocated", "unallocated_cells"]);
      integer(layer.order, `${q}.order`, 1, 3); nullable(ident, layer.heir, `${q}.heir`); singleTable(layer.table, `${q}.table`);
      for (const key of ["p", "gcd"]) nullable(number, layer[key], `${q}.${key}`);
      for (const key of ["base", "old_multiplier", "new_multiplier", "jamia", "unallocated"]) number(layer[key], `${q}.${key}`);
      nullable((x, y) => code(x, y, ["no_share", "tamathul", "tawafuq", "tabayun"]), layer.relation, `${q}.relation`);
      array(layer.parts, `${q}.parts`).forEach((part, j) => {
        const r = obj(part, `${q}.parts[${j}]`, ["heir", "value"]);
        ident(r.heir, `${q}.parts[${j}].heir`); number(r.value, `${q}.parts[${j}].value`);
      });
      array(layer.unallocated_cells, `${q}.unallocated_cells`).forEach((cell, j) => number(cell, `${q}.unallocated_cells[${j}]`));
    });
  } else singleTable(v, p);
}
function money(v: unknown, p: string, signed = false): void {
  if (v === null) return;
  const r = obj(v, p, ["amount_minor", "currency", "text", "dir"]);
  integer(r.amount_minor, `${p}.amount_minor`, signed ? undefined : 0);
  pattern(r.currency, `${p}.currency`, CURRENCY_RE, "a currency code");
  string(r.text, `${p}.text`, true); code(r.dir, `${p}.dir`, ["auto"]);
}
function label(v: unknown, p: string, vocabulary: readonly string[]): void {
  const r = obj(v, p, ["code", "text"]);
  code(r.code, `${p}.code`, vocabulary); string(r.text, `${p}.text`, true);
}
function segment(v: unknown, p: string, arabic = false): void {
  const r = obj(v, p, ["text", "lang", "dir"]);
  string(r.text, `${p}.text`, true); pattern(r.lang, `${p}.lang`, LANG_RE, "a language tag");
  code(r.dir, `${p}.dir`, ["ltr", "rtl"]);
  if (arabic && (r.lang !== "ar" || r.dir !== "rtl")) fail(p, "the original relationship is Arabic and right-to-left");
}
function refusal(v: unknown, p: string, school = false): void {
  const r = obj(v, p, school ? ["school", "reason", "text"] : ["reason", "text"]);
  if (school) nullable((v, q) => code(v, q, CODES.schools), r.school, `${p}.school`);
  code(r.reason, `${p}.reason`, CODES.refusal_reasons); string(r.text, `${p}.text`, true);
}
const comparison: Reader = (v, p) => {
  const r = obj(v, p, ["schools", "differing_persons"]);
  const schools = array(r.schools, `${p}.schools`).map((s, i) => {
    const q = `${p}.schools[${i}]`;
    const row = obj(s, q, ["school", "label", "status", "refusal", "shares"]);
    code(row.school, `${q}.school`, CODES.sunni_schools); string(row.label, `${q}.label`, true);
    code(row.status, `${q}.status`, ["calculated", "refused"]);
    const shares = array(row.shares, `${q}.shares`).map((s, j) => {
      const t = `${q}.shares[${j}]`;
      const h = obj(s, t, ["person", "blocked", "share"]);
      ident(h.person, `${t}.person`); boolean(h.blocked, `${t}.blocked`); fractionText(h.share, `${t}.share`);
      return h;
    });
    unique(shares.map((s) => s.person as string), `${q}.shares`, "person");
    if (row.status === "refused") {
      if (row.refusal === null || shares.length) fail(q, "a refused School names its refusal and has no shares");
      refusal(row.refusal, `${q}.refusal`);
    } else if (row.refusal !== null) fail(q, "a calculated School has no refusal");
    return row;
  });
  if (schools.map((s) => s.school).join() !== CODES.sunni_schools.join()) fail(p, "comparison lists the four Sunni Schools in order");
  const differing = array(r.differing_persons, `${p}.differing_persons`).map((s) => ident(s, `${p}.differing_persons`));
  unique(differing, `${p}.differing_persons`, "person");
  const calculated = schools.filter((s) => s.status === "calculated");
  if (!calculated.length || (!differing.length && calculated.length === schools.length)) fail(p, "a comparison needs a difference or a partial refusal");
};
const group = (v: unknown, p: string, rule: string): void => {
  const g = obj(v, p, ["count", "fraction", "share", "text"]);
  const count = integer(g.count, `${p}.count`, 2);
  fractionText(g.fraction, `${p}.fraction`); fractionText(g.share, `${p}.share`); string(g.text, `${p}.text`, true);
  const whole = (g.fraction as FractionText).fraction, each = (g.share as FractionText).fraction;
  if (each.numerator * count * whole.denominator !== whole.numerator * each.denominator) fail(p, "the share times the count must equal the fraction");
  if (rule !== "fixed" && rule !== "fixed_and_residuary") fail(p, "only a fixed share can be shared in a group");
};
const sourceList = (v: unknown, p: string, empty = false): void => {
  const entries = array(v, p);
  if (!entries.length && !empty) fail(p, "a Country heir has at least one source");
  entries.forEach((e, i) => {
    const q = `${p}[${i}]`;
    const s = obj(e, q, ["key", "kind", "text", "context"]);
    const kind = code(s.kind, `${q}.kind`, ["statute", "gap"]);
    nullable((v, p) => code(v, p, CODES.citation_keys), s.key, `${q}.key`);
    if (s.key === null && kind !== "gap") fail(`${q}.key`, "only a gap source may have no rule key");
    string(s.text, `${q}.text`, true);
    nullable((v, p) => string(v, p, true), s.context, `${q}.context`);
    if (s.context !== null && kind !== "gap") fail(`${q}.context`, "only a gap source has context");
  });
};
const sources: Reader = (v, p) => sourceList(v, p);
const BEQUEST_STEPS = ["eligibility", "excluded_heirs", "already_inherited", "hypothetical_share", "cap", "offset", "split", "reduction", "remainder"] as const;
const BEQUEST_METHODS = ["two_pass", "two_phase"] as const;
const ZERO = BigInt(0), ONE = BigInt(1);
const gcd = (a: bigint, b: bigint): bigint => (b === ZERO ? a : gcd(b, a % b));
const bequestReader = (v: unknown, p: string, rows: Row[], evidenceCount: number): void => {
  if (!rows.length) fail(p, "a bequest block needs the rows it summarises");
  const b = obj(v, p, ["label", "share", "amount", "beneficiaries", "method", "sources", "remainder", "steps"], ["voluntary"]);
  string(b.label, `${p}.label`, true); fractionText(b.share, `${p}.share`); money(b.amount, `${p}.amount`);
  const beneficiaries = array(b.beneficiaries, `${p}.beneficiaries`).map((x, i) => ident(x, `${p}.beneficiaries[${i}]`));
  unique(beneficiaries, `${p}.beneficiaries`, "person");
  label(b.method, `${p}.method`, BEQUEST_METHODS);
  sourceList(b.sources, `${p}.sources`, true);
  const remainder = obj(b.remainder, `${p}.remainder`, ["share", "amount", "text"]);
  fractionText(remainder.share, `${p}.remainder.share`); money(remainder.amount, `${p}.remainder.amount`);
  string(remainder.text, `${p}.remainder.text`, true);
  const steps = array(b.steps, `${p}.steps`);
  if (!steps.length) fail(`${p}.steps`, "a bequest block explains its steps");
  steps.forEach((x, i) => {
    const q = `${p}.steps[${i}]`;
    const step = obj(x, q, ["key", "text", "persons", "sources"]);
    code(step.key, `${q}.key`, BEQUEST_STEPS); string(step.text, `${q}.text`, true);
    array(step.persons, `${q}.persons`).forEach((person, j) => ident(person, `${q}.persons[${j}]`));
    sourceList(step.sources, `${q}.sources`);
  });
  const share = (b.share as FractionText).fraction;
  let total: { n: bigint; d: bigint } = { n: BigInt(share.numerator), d: BigInt(share.denominator) };
  if ("voluntary" in b) {
    const extra = obj(b.voluntary, `${p}.voluntary`, ["label", "share", "amount"]);
    string(extra.label, `${p}.voluntary.label`, true); fractionText(extra.share, `${p}.voluntary.share`); money(extra.amount, `${p}.voluntary.amount`);
    const above = (extra.share as FractionText).fraction;
    if (above.numerator <= 0) fail(`${p}.voluntary.share`, "a voluntary part is listed only when it is positive");
    if ((extra.amount === null) !== (b.amount === null)) fail(`${p}.voluntary.amount`, "the voluntary amount is present exactly when the obligatory one is");
    total = { n: total.n * BigInt(above.denominator) + BigInt(above.numerator) * total.d, d: total.d * BigInt(above.denominator) };
  }
  const bequestRows = rows.filter((r) => r.kind === "bequest");
  if (beneficiaries.join("\u0000") !== bequestRows.map((r) => r.person).join("\u0000")) fail(`${p}.beneficiaries`, "the beneficiaries are exactly the bequest rows, in row order");
  if (evidenceCount === 1) {
    let n = ZERO, d = ONE;
    for (const r of bequestRows) {
      n = n * BigInt(r.share.fraction.denominator) + BigInt(r.share.fraction.numerator) * d;
      d *= BigInt(r.share.fraction.denominator);
      const g = gcd(n, d) || ONE; n /= g; d /= g;
    }
    if (total.n * d !== n * total.d) fail(`${p}.share`, "the bequest shares are the sum of the beneficiaries' shares");
  }
  const left = (remainder.share as FractionText).fraction;
  if (BigInt(left.numerator) * total.d !== (total.d - total.n) * BigInt(left.denominator)) {
    fail(`${p}.remainder.share`, "the remainder is one minus the bequest shares");
  }
  if ((b.amount === null) !== (remainder.amount === null) || (b.amount === null) !== (rows[0].amount === null)) {
    fail(`${p}.amount`, "the bequest and remainder amounts are both present exactly when the rows have amounts");
  }
  const listed: [string, Source[]][] = [[`${p}.sources`, b.sources as Source[]], ...(steps as { sources: Source[] }[]).map((st, i): [string, Source[]] => [`${p}.steps[${i}].sources`, st.sources])];
  for (const [where, list] of listed) {
    if (list.some((source) => source.kind !== "statute" || !String(source.key).startsWith("bequest_"))) fail(where, "a bequest source is a statute citation of a bequest rule");
  }
  if (share.numerator > 0 && !(b.sources as unknown[]).length) fail(`${p}.sources`, "a bequest cites its sources");
};
const evidence: Reader = (v, p) => {
  const r = obj(v, p, ["order", "deceased", "inherited", "heirs", "school_rules", "steps", "unallocated"]);
  integer(r.order, `${p}.order`, 1, 3); nullable(ident, r.deceased, `${p}.deceased`);
  nullable(fractionText, r.inherited, `${p}.inherited`); nullable(fractionText, r.unallocated, `${p}.unallocated`);
  const heirs = array(r.heirs, `${p}.heirs`).map((v, i) => {
    const q = `${p}.heirs[${i}]`;
    const h = obj(v, q, ["person", "stage", "rule", "condition", "blocked_by", "school_rule", "option", "verses", "group", "sources"]);
    ident(h.person, `${q}.person`);
    if (h.stage !== null) {
      const s = obj(h.stage, `${q}.stage`, ["step", "base"]);
      code(s.step, `${q}.stage.step`, CODES.proof_steps); integer(s.base, `${q}.stage.base`, 1);
    }
    label(h.rule, `${q}.rule`, CODES.proof_rules);
    for (const [key, vocabulary] of [["condition", CODES.proof_conditions], ["blocked_by", CODES.blocked_by],
      ["school_rule", CODES.school_rules], ["option", CODES.proof_options]] as const) {
      nullable((v, p) => label(v, p, vocabulary), h[key], `${q}.${key}`);
    }
    nullable((g, gp) => group(g, gp, (h.rule as Label).code), h.group, `${q}.group`);
    nullable(sources, h.sources, `${q}.sources`);
    array(h.verses, `${q}.verses`).forEach((v, i) => label(v, `${q}.verses[${i}]`, ["quran_4_11", "quran_4_12", "quran_4_176"]));
    return h;
  });
  unique(heirs.map((h) => h.person as string), `${p}.heirs`, "person");
  array(r.school_rules, `${p}.school_rules`).forEach((v, i) => label(v, `${p}.school_rules[${i}]`, CODES.school_rules));
  array(r.steps, `${p}.steps`).forEach((v, i) => {
    const q = `${p}.steps[${i}]`;
    const s = obj(v, q, ["step", "text", "params"]);
    code(s.step, `${q}.step`, CODES.proof_steps); string(s.text, `${q}.text`, true);
    for (const [name, v] of Object.entries(dict(s.params, `${q}.params`))) {
      snake(name, `${q}.params`);
      const param = obj(v, `${q}.params.${name}`, ["type", "value"]);
      const kind = code(param.type, `${q}.params.${name}.type`, CODES.param_types);
      const reader = kind === "int" ? integer : kind === "fraction" ? fraction : kind === "person" ? ident : snake;
      reader(param.value, `${q}.params.${name}.value`);
    }
  });
};

export function parsePresentedResult(data: unknown): PresentedResult {
  checkVersion(data, "version", "presented_result");
  const p = "presented_result";
  const r = obj(data, p, ["version", "locale", "direction", "basis", "state", "comparison_outcome", "school_line",
    "rows", "rounding", "unallocated", "comparison", "evidence", "refusals", "notices", "table", "bequest"]);
  pattern(r.locale, `${p}.locale`, LANG_RE, "a locale tag"); code(r.direction, `${p}.direction`, ["ltr", "rtl"]);
  const basis = parseBasis(r.basis);
  const state = code(r.state, `${p}.state`, ["answer", "selection_required", "refused"]);
  const outcome = nullable((v, p) => code(v, p, CODES.comparison_outcomes), r.comparison_outcome, `${p}.comparison_outcome`);
  nullable((v, p) => label(v, p, ["same_in_all_schools", "school", "country"]), r.school_line, `${p}.school_line`);
  const rows = array(r.rows, `${p}.rows`).map((v, i) => {
    const q = `${p}.rows[${i}]`;
    const h = obj(v, q, ["person", "name", "relationship", "kind", "blocked", "share", "percent", "kirat", "amount"]);
    ident(h.person, `${q}.person`);
    if (h.name !== null) {
      const n = obj(h.name, `${q}.name`, ["text", "dir"]);
      string(n.text, `${q}.name.text`); code(n.dir, `${q}.name.dir`, ["auto"]);
    }
    const rel = obj(h.relationship, `${q}.relationship`, ["translated", "original"]);
    segment(rel.translated, `${q}.relationship.translated`); segment(rel.original, `${q}.relationship.original`, true);
    code(h.kind, `${q}.kind`, CODES.allocation_kinds); boolean(h.blocked, `${q}.blocked`);
    fractionText(h.share, `${q}.share`);
    const share = h.share as FractionText;
    if (h.blocked !== (share.fraction.numerator === 0)) fail(q, "blocked means a zero final share");
    text(h.percent, `${q}.percent`); text(h.kirat, `${q}.kirat`); money(h.amount, `${q}.amount`);
    return h;
  });
  unique(rows.map((h) => h.person as string), `${p}.rows`, "person");
  money(r.rounding, `${p}.rounding`, true);
  if (r.rounding !== null && (r.rounding as Money).amount_minor === 0) fail(`${p}.rounding`, "rounding is emitted only when nonzero");
  if (r.unallocated !== null) {
    const u = obj(r.unallocated, `${p}.unallocated`, ["fraction", "text", "dir", "amount"]);
    fractionText({ fraction: u.fraction, text: u.text, dir: u.dir }, `${p}.unallocated`); money(u.amount, `${p}.unallocated.amount`);
  }
  nullable(comparison, r.comparison, `${p}.comparison`);
  const entries = array(r.evidence, `${p}.evidence`);
  entries.forEach((v, i) => evidence(v, `${p}.evidence[${i}]`));
  if (entries.some((v, i) => (v as Evidence).order !== i + 1)) fail(`${p}.evidence`, "estates must be in death order");
  entries.forEach((e, i) => (e as Evidence).heirs.forEach((h, j) => {
    if ((h.sources !== null) !== (basis.kind === "country")) fail(`${p}.evidence[${i}].heirs[${j}].sources`, "only a Country answer has sources, and it has them on every heir");
  }));
  const refusals = array(r.refusals, `${p}.refusals`);
  refusals.forEach((v, i) => refusal(v, `${p}.refusals[${i}]`, true));
  unique(refusals.map((v) => (v as Refusal).reason), `${p}.refusals`, "reason");
  const notices = array(r.notices, `${p}.notices`).map((v, i) => {
    const q = `${p}.notices[${i}]`;
    const n = obj(v, q, ["code", "text"]);
    code(n.code, `${q}.code`, ["disclaimer", "country_notice", "citation", "civil_law", "obligatory_bequest_prompt", "locale_beta", "country_beta"]);
    nullable((v, p) => string(v, p, true), n.text, `${q}.text`); return n;
  });
  unique(notices.map((n) => n.code as string), `${p}.notices`, "notice");
  nullable(tableReader, r.table, `${p}.table`);
  if (r.bequest === null && rows.some((row) => row.kind === "bequest")) fail(`${p}.bequest`, "bequest rows come with their bequest block");
  if (r.bequest !== null) {
    if (basis.kind !== "country" || state !== "answer") fail(`${p}.bequest`, "only a Country answer has a bequest block");
    bequestReader(r.bequest, `${p}.bequest`, rows as unknown as Row[], entries.length);
  }
  if (state !== "answer" && r.table !== null) fail(p, "only an answer has a table");
  if (state === "refused") {
    if (rows.length || r.comparison !== null || r.school_line !== null || entries.length) fail(p, "a refused answer has no rows, comparison, school line or evidence");
    if (!refusals.length || r.rounding !== null || r.unallocated !== null) fail(p, "a refused answer names its refusal and has no amounts");
  } else if (state === "selection_required") {
    if (outcome !== "difference" || rows.length || r.comparison === null || entries.length || r.school_line !== null) fail(p, "selection requires a comparison difference and no answer or evidence");
    if (r.rounding !== null || r.unallocated !== null) fail(p, "selection has no amounts");
  } else if (!rows.length || r.school_line === null || r.comparison !== null || refusals.length) fail(p, "an answer has rows and a school line, without comparison or refusals");
  if (basis.kind === "compare") {
    if (outcome !== { answer: "agreement", selection_required: "difference", refused: "all_refused" }[state]) fail(p, "compare state must match its outcome");
    if (state === "answer" && (r.school_line as Label).code !== "same_in_all_schools") fail(p, "agreement uses the shared School line");
  } else if (state === "selection_required") fail(p, "a School or Country answer has no comparison outcome");
  else if (basis.kind === "school" && CODES.sunni_schools.includes(basis.school) && state === "answer") {
    if (outcome !== "agreement" && outcome !== "difference") fail(p, "a Sunni School answer reports agreement or difference");
    if ((r.school_line as Label).code !== (outcome === "agreement" ? "same_in_all_schools" : "school")) fail(p, "the School line must match the comparison outcome");
  } else if (outcome !== null || (state === "answer" && (r.school_line as Label).code !== (basis.kind === "country" ? "country" : "school"))) fail(p, "a School or Country answer has no comparison outcome and its own line");
  return copy(data as PresentedResult);
}

export function dumpPresentedResult(presented: PresentedResult): PresentedResult {
  return copy(presented);
}
