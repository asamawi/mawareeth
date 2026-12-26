import { parseBasis as parseBasisContract, type Basis } from "../contracts/basis.ts";
import { CODES } from "../contracts/codes.ts";
import { parsePresentedResult, type PresentedResult } from "../contracts/presented.ts";
import { fraction as parseFraction, isoDate } from "../contracts/values.ts";
import { fetchSession } from "./session.ts";

/** In display order. The server accepts exactly these. */
export const MADHAB_IDS = ["hanafi", "maliki", "shafii", "hanbali", "jafari"] as const;

export type MadhabId = (typeof MADHAB_IDS)[number];

export function isMadhabId(value: unknown): value is MadhabId {
  return typeof value === "string" && (MADHAB_IDS as readonly string[]).includes(value);
}

/** In display order. The server accepts exactly these, for every school. */
export const RELATIONSHIP_IDS = [
  "father",
  "mother",
  "husband",
  "wife",
  "son",
  "daughter",
  "son_of_son",
  "daughter_of_son",
  "grandfather",
  "paternal_grandmother",
  "maternal_grandmother",
  "brother",
  "sister",
  "paternal_brother",
  "paternal_sister",
  "maternal_brother",
  "maternal_sister",
  "son_of_brother",
  "son_of_paternal_brother",
  "uncle",
  "paternal_uncle",
  "son_of_uncle",
  "son_of_paternal_uncle",
  "maternal_grandfather",
  "son_of_daughter",
  "daughter_of_daughter",
  "son_of_son_of_son",
  "daughter_of_son_of_son",
  "paternal_aunt",
  "maternal_uncle",
  "maternal_aunt",
] as const;

export type RelationshipId = (typeof RELATIONSHIP_IDS)[number];

export function isRelationshipId(value: unknown): value is RelationshipId {
  return typeof value === "string" && (RELATIONSHIP_IDS as readonly string[]).includes(value);
}

export type Gender = "male" | "female";

export function isGender(value: unknown): value is Gender {
  return value === "male" || value === "female";
}

/** At most this many heirs per case; the server enforces it too. */
export const MAX_HEIRS = 50;

export type Deceased = {
  gender: Gender;
  /** The whole estate as a decimal string with no currency, or null when left out. */
  estate: string | null;
};

export type Heir = {
  id: string;
  relationship: RelationshipId;
  /** Derived from the relationship by the server. */
  gender: Gender;
  name: string | null;
  /** The server's stable number among this layer's heirs of the same relationship (shared with died-before people in the first layer). */
  number?: number;
  /** In a later layer: the id of the person's earliest row. The server resolves `name` from it. */
  same_as?: string;
  /** In a later layer: the people this row could be linked to, decided by the server. */
  link_candidates?: string[];
  /**
   * What adding a relative would meet if this heir were removed — computed server-side without
   * this heir in the family. Used for the blur check in the edit form.
   */
  edit_options: HeirOptions;
};

/** The first death plus up to two later ones; the server enforces it too. */
export const MAX_LATER_DEATHS = 2;

/** One later death: its own layer of heirs. The first deceased is `Case.deceased` and `Case.heirs`. */
export type Death = {
  /** The id of the person's earliest row. */
  heir_id: string;
  /** 2 or 3: the place in the order of death, the first deceased being 1. */
  order: 2 | 3;
  gender: Gender;
  heir_options: HeirOptions;
  heirs: Heir[];
  /** Where each person of this estate can have a relative added, from the engine. `parseCase` sets `{}` when absent. */
  placement?: Placement;
};

/**
 * What adding a relative to the whole family would meet, decided by the server. The client
 * holds no fiqh rules: it only reads this.
 */
export type HeirOptions = {
  /** Relationships that would inherit nothing (hajb): labelled in the add form, never refused. */
  blocked: RelationshipId[];
  /** A relationship to the code of the kinship rule it would break (such as a second father). */
  invalid: Partial<Record<RelationshipId, string>>;
  /** How many more of a count-limited relationship the family can hold (at least 1); absent means no kinship limit. */
  room: Partial<Record<RelationshipId, number>>;
};

/** The kinship codes the server can send in `invalid`; anything else reads as no options. */
export const KINSHIP_CODES: readonly string[] = [
  "second_father",
  "second_mother",
  "second_husband",
  "second_grandfather",
  "second_paternal_grandmother",
  "second_maternal_grandmother",
  "second_maternal_grandfather",
  "fifth_wife",
  "husband_of_male",
  "wife_of_female",
];

/** A fresh empty value each time, so no caller can change what another reads. */
export const noHeirOptions = (): HeirOptions => ({ blocked: [], invalid: {}, room: {} });

/** A Country version a case is pinned to: what the server stores and `PATCH` sends back as the Basis. */
export type CountryPin = { preset_id: string; preset_version: string };

export type { Basis };

export type Case = {
  id: string;
  /** The server's revision of the case; null for a shared or received body, which has none. */
  revision: number | null;
  started_at: string;
  /** Null until the visitor continues from the selector. */
  madhab: MadhabId | null;
  /** What the numbers are for: compare, one School or a pinned Country version. Derived by the server; `madhab` is null under a Country. */
  basis?: Basis;
  deceased: Deceased | null;
  heirs: Heir[];
  /** Nothing labelled and nothing invalid when the server sent none or sent it malformed. */
  heir_options: HeirOptions;
  /** The later deaths in order; empty for a case without any. */
  deaths: Death[];
  /** Every person once, with the status the server holds. `parseCase` always sets it: `[]` when the server sent none. */
  persons?: Person[];
  /** Lineage links between persons (and the deceased, `root`); empty for a case with none. */
  edges?: Edge[];
  /** The answers to the Country's fact questions, sorted by estate and question; absent for a case with none. */
  answers?: CaseAnswer[];
  /** The stored gifts and voluntary bequests, sorted by person and kind; absent for a case with none. */
  offsets?: CaseOffset[];
  /** Where each person of the first estate can have a relative added; `root` is the deceased. */
  placement?: Placement;
  /** The estate currency the server resolved (the chosen one, else the Law's or Locale's default). Absent from an older server. */
  currency?: CaseCurrency;
  /** True when the server offers the currency chooser (the feature is on). */
  currencyChoice?: boolean;
  /** The one shared list of offered currencies, as the server labels them in the page Locale. Empty from an older server. */
  currencyOptions?: CurrencyOption[];
  /** The estate as the server formats it in the page Locale with its currency; absent without an estate. */
  estateText?: string;
  /** The server's own export of this case, kept opaque: it is what a restore sends back. Absent when not sent. */
  snapshot?: Record<string, unknown>;
  /**
   * The Case revision the linked Saved case holds: null when there is no link, `{ revision: null }` for an old link
   * with no recorded revision, absent when the server did not say (older server or malformed): unknown.
   */
  saved?: SavedState | null;
};

export type SavedState = { revision: number | null };

export type CaseCurrency = { code: string; explicit: boolean };
export type CurrencyOption = { code: string; label: string; minor_digits: number };

const CURRENCY_CODE = /^[A-Z]{3}$/;

function parseCurrency(value: unknown): CaseCurrency | undefined {
  if (!isPlainObject(value) || typeof value.code !== "string" || !CURRENCY_CODE.test(value.code) || typeof value.explicit !== "boolean") {
    return undefined;
  }
  return { code: value.code, explicit: value.explicit };
}

/** The offered currencies; one malformed entry reads as no list at all, so the chooser never offers a wrong digit count. */
function parseCurrencyOptions(value: unknown): CurrencyOption[] {
  if (!Array.isArray(value)) return [];
  const options: CurrencyOption[] = [];
  for (const item of value as unknown[]) {
    if (!isPlainObject(item)) return [];
    const { code, label, minor_digits } = item;
    if (typeof code !== "string" || !CURRENCY_CODE.test(code) || typeof label !== "string" || label === "") return [];
    if (typeof minor_digits !== "number" || !Number.isInteger(minor_digits) || minor_digits < 0 || minor_digits > 3) return [];
    options.push({ code, label, minor_digits });
  }
  return options;
}

/** The decimals of a currency in the options list; 2 when the list does not hold it. */
export function minorDigitsOf(options: readonly CurrencyOption[] | undefined, code: string | undefined): number {
  return options?.find((option) => option.code === code)?.minor_digits ?? 2;
}

/** The notice's test: a linked Saved case that does not hold this Case revision. */
export function savedBehind(value: Case | null): boolean {
  return !!value && !!value.saved && value.saved.revision !== value.revision;
}

/** Whether starting over would discard anything: a Madhab, the deceased, an heir, a later death or a Saved link. */
export function hasEntries(value: Case | null): boolean {
  if (!value) return false;
  return value.madhab !== null || value.deceased !== null || value.heirs.length > 0 || value.deaths.length > 0 || !!value.saved;
}

/** Whether leaving this working copy could lose changes; true when the state cannot be read. */
export function hasUnsavedChanges(value: Case | null): boolean {
  if (!value) return false;
  if (value.saved === undefined) return true;
  if (value.saved === null) return value.deceased !== null || value.heirs.length > 0;
  return value.saved.revision !== value.revision;
}

function parseSaved(value: unknown): SavedState | null | undefined {
  if (value === null) return null;
  if (!isPlainObject(value) || !("revision" in value)) return undefined;
  if (value.revision === null) return { revision: null };
  const revision = parseRevision(value.revision);
  return revision === null ? undefined : { revision };
}

export type PersonStatus = "alive" | "died_before_or_with" | "died_later";

const PERSON_STATUSES: readonly string[] = ["alive", "died_before_or_with", "died_later"];

/** One person of the family, as the server's Family contract holds them. */
export type Person = {
  id: string;
  gender: Gender;
  name: string | null;
  /** To the first deceased; null for a person who only appears in a later estate. */
  relationship: RelationshipId | null;
  status: PersonStatus;
  /** 2 or 3 for a person who died later, otherwise null. */
  death_order: 2 | 3 | null;
  /** A died-before person's stable number among the heirs of the same relationship; absent otherwise. */
  number?: number;
};

export type EdgeKind = "parent_of" | "spouse_of";

/** `parent_of` runs from parent to child. The first deceased is "root". */
export type Edge = { kind: EdgeKind; from: string; to: string };

/** The new person's role relative to the anchor. */
export type PlacementLink = "parent" | "child" | "spouse";

export type PlacementOption = {
  relationship: RelationshipId;
  link: PlacementLink;
  /** Valid but inherits nothing: labelled, never refused. */
  blocked: boolean;
  /** The new person's gender, from the engine; absent when the server did not send a valid one. */
  gender?: Gender;
};

/** Anchor id (`root` for the estate's deceased) to the relationships the engine allows there. */
export type Placement = Record<string, PlacementOption[]>;

/** A field name to the code of its broken rule. */
export type FieldErrorCodes = Record<string, string>;

export type RelativeQuestion = {
  id: string;
  kind: "relative" | "shared_father";
  person: string;
  options: string[];
  suggested: string;
};
export type RelativeAnswers = { relatives?: Record<string, string>; shared_father?: string };

export function parseQuestions(value: unknown): RelativeQuestion[] | null {
  if (!Array.isArray(value)) return null;
  const result: RelativeQuestion[] = [];
  const seen = new Set<string>();
  for (const item of value) {
    if (typeof item !== "object" || item === null || !hasExactKeys(item, ["id", "kind", "person", "options", "suggested"])) return null;
    const { id, kind, person, options, suggested } = item as Record<string, unknown>;
    if (!isCode(id) || seen.has(id) || !isCode(person) ||
        (kind !== "relative" && kind !== "shared_father") || !Array.isArray(options) ||
        options.length < 2 || (kind === "relative" && !options.includes("none")) || !options.every((v) => kind === "shared_father"
          ? v === "yes" || v === "no" : v === "none" || isRelationshipId(v)) ||
        new Set(options).size !== options.length || typeof suggested !== "string" || !options.includes(suggested)) return null;
    seen.add(id);
    result.push({ id, kind, person, options, suggested });
  }
  return result;
}

export type RemoveImpact = { persons: string[]; estates: number[] };

export type AnswerResult =
  | { kind: "cascade"; impact: RemoveImpact; case: Case }
  | { kind: "saved"; case: Case }
  /** The server refused the input; nothing was stored. */
  | { kind: "invalid"; errors: FieldErrorCodes; questions?: RelativeQuestion[] }
  /** There is no live case any more. */
  | { kind: "gone" }
  /** The case this tab meant was replaced; `case` is the live one. */
  | { kind: "replaced"; case: Case }
  /** The heir no longer exists; `case` is the live case. */
  | { kind: "missing"; case: Case }
  | { kind: "throttled" }
  | { kind: "failed" };

/** The Basis a case holds: the server's derived one, else (an older server) its School, else compare. */
export function caseBasis(kase: { basis?: Basis; madhab: MadhabId | null }): Basis {
  return kase.basis ?? (kase.madhab === null ? { kind: "compare" } : { kind: "school", school: kase.madhab });
}

/** The Country version a case is pinned to, or null for compare and a School. */
export function countryPin(value: { basis?: Basis } | null | undefined): CountryPin | null {
  const basis = value?.basis;
  return basis?.kind === "country" ? { preset_id: basis.preset_id, preset_version: basis.preset_version } : null;
}

/** One answer to a Country fact question. `person` is null for the first estate, else the later estate's deceased, or the dead child a `child_` question is about. */
export type FactQuestion = "died_before_law" | "sect" | "religion" | "other_law" | "pregnancy" | "killing" | "mixed_religion" | "unknown_death_order"
  | "child_spouse_alive" | "child_other_parent" | "child_parent_alive" | "child_half_siblings" | "child_already_inherited";
export type FactValue = boolean | string;
export type CaseAnswer = { question: FactQuestion; person: string | null; value: FactValue };

/** A lifetime gift or a voluntary bequest to one person; `amount` is a canonical SAR decimal string ("0" is none). */
export type OffsetKind = "gift" | "bequest";
export type CaseOffset = { kind: OffsetKind; person: string; amount: string };

export type MadhabResult =
  | { kind: "updated"; case: Case }
  /** There is no live case any more. */
  | { kind: "gone" }
  /** The case this tab meant was replaced; `case` is the live one. */
  | { kind: "replaced"; case: Case }
  | { kind: "throttled" }
  | { kind: "failed" };

/**
 * A Basis or School change the server refused with field errors (400): the new law's currency cannot hold the estate
 * or an offset as it is (`estate: currency_precision` or `too_large`, `currency: offsets_precision`). Nothing was written.
 */
export type BasisInvalid = { kind: "invalid"; errors: Record<string, string> };

/** Which currency-fit field the refusal names: the estate first, else the offsets; null for any other refusal. */
export function currencyFault(errors: Record<string, string> | undefined): "currency_estate" | "estate_too_large" | "currency_offsets" | null {
  if (errors?.estate === "currency_precision") return "currency_estate";
  if (errors?.estate === "too_large") return "estate_too_large";
  if (errors?.currency === "offsets_precision") return "currency_offsets";
  return null;
}

/** The `errors` body of a 400, or null when it has none the page can name. */
function fieldErrorsOf(body: unknown): BasisInvalid | null {
  if (!isPlainObject(body) || !isPlainObject(body.errors)) return null;
  const errors: Record<string, string> = {};
  for (const [field, code] of Object.entries(body.errors)) if (typeof code === "string") errors[field] = code;
  return Object.keys(errors).length === 0 ? null : { kind: "invalid", errors };
}

export type StartResult =
  | { kind: "started"; case: Case }
  /** A case already exists and the visitor has not chosen to replace it. */
  | { kind: "exists"; case: Case }
  | { kind: "throttled" }
  | { kind: "failed" };

export const CASE_TIMEOUT_MS = 10_000;

const CASE_URL = "/api/v1/case/";

type CaseBody = {
  id: string;
  started_at: string;
  revision?: unknown;
  madhab?: unknown;
  basis?: unknown;
  deceased?: unknown;
  heirs?: unknown;
  heir_options?: unknown;
  deaths?: unknown;
  persons?: unknown;
  edges?: unknown;
  placement?: unknown;
  answers?: unknown;
  offsets?: unknown;
  currency?: unknown;
  currency_choice?: unknown;
  currency_options?: unknown;
  estate_text?: unknown;
  snapshot?: unknown;
  saved?: unknown;
};

function isCaseBody(value: unknown): value is CaseBody {
  return (
    typeof value === "object" &&
    value !== null &&
    typeof (value as CaseBody).id === "string" &&
    typeof (value as CaseBody).started_at === "string"
  );
}

const STORED_ESTATE = /^(0|[1-9][0-9]{0,14})(\.[0-9]{1,3})?$/;

function parseDeceased(value: unknown): Deceased | null {
  if (typeof value !== "object" || value === null) return null;
  const { gender, estate } = value as { gender?: unknown; estate?: unknown };
  if (!isGender(gender)) return null;
  // An estate that is not a stored amount (which the server writes without leading zeros)
  // reads as none, so it can never reach the display as "NaN".
  return { gender, estate: typeof estate === "string" && STORED_ESTATE.test(estate) ? estate : null };
}

function parseHeirs(value: unknown): Heir[] {
  if (!Array.isArray(value)) return [];
  const heirs: Heir[] = [];
  for (const item of value as unknown[]) {
    if (typeof item !== "object" || item === null) continue;
    const { id, relationship, gender, name, number, edit_options } = item as Record<string, unknown>;
    if (typeof id !== "string" || !isRelationshipId(relationship) || !isGender(gender)) continue;
    const heir: Heir = { id, relationship, gender, name: typeof name === "string" ? name : null, edit_options: parseHeirOptions(edit_options) };
    if (isHeirNumber(number)) heir.number = number;
    heirs.push(heir);
  }
  return heirs;
}

const DEATH_KEYS = ["heir_id", "order", "gender", "heir_options", "heirs", "placement"];
const DEATH_REQUIRED_KEYS = ["heir_id", "order", "gender", "heir_options", "heirs"];
const ROW_KEYS = ["id", "relationship", "gender", "name", "number", "same_as", "edit_options", "link_candidates"];

function isHeirNumber(value: unknown): value is number {
  return typeof value === "number" && Number.isSafeInteger(value) && value >= 1;
}

function onlyKeys(value: object, allowed: readonly string[]): boolean {
  return Object.keys(value).every((key) => allowed.includes(key));
}

/**
 * Strict: a death, or a row inside it, that is malformed, has unknown keys or points at a row
 * that does not come earlier is dropped, and the rest still parses. Never throws.
 */
function parseDeaths(value: unknown, first: readonly Heir[]): Death[] {
  if (!Array.isArray(value)) return [];
  const deaths: Death[] = [];
  const ids = new Set<string>(first.map((heir) => heir.id));
  // Earliest rows only: the people a death or a link may point at.
  const people = new Set<string>(first.map((heir) => heir.id));
  for (const item of value as unknown[]) {
    if (deaths.length >= MAX_LATER_DEATHS) break;
    if (typeof item !== "object" || item === null || Array.isArray(item)) continue;
    if (!onlyKeys(item, DEATH_KEYS) || !DEATH_REQUIRED_KEYS.every((key) => Object.hasOwn(item, key))) continue;
    const { heir_id, order, gender, heir_options, heirs, placement } = item as Record<string, unknown>;
    if (order !== deaths.length + 2 || typeof heir_id !== "string" || !people.has(heir_id)) continue;
    if (deaths.some((death) => death.heir_id === heir_id) || !isGender(gender) || !Array.isArray(heirs)) continue;
    const rows: Heir[] = [];
    const linked = new Set<string>();
    const earliest: string[] = [];
    for (const raw of heirs as unknown[]) {
      if (typeof raw !== "object" || raw === null || Array.isArray(raw) || !onlyKeys(raw, ROW_KEYS)) continue;
      const { id, relationship, gender: rowGender, name, number, same_as, edit_options: rowEditOptions, link_candidates } = raw as Record<string, unknown>;
      if (typeof id !== "string" || ids.has(id) || !isRelationshipId(relationship) || !isGender(rowGender)) continue;
      if (name !== undefined && name !== null && typeof name !== "string") continue;
      const row: Heir = { id, relationship, gender: rowGender, name: typeof name === "string" ? name : null, edit_options: parseHeirOptions(rowEditOptions) };
      if (isHeirNumber(number)) row.number = number;
      // Only people from earlier estates can be offered; anything else reads as no candidates.
      if (Array.isArray(link_candidates)) {
        row.link_candidates = link_candidates.filter((candidate): candidate is string => typeof candidate === "string" && people.has(candidate));
      }
      if (same_as !== undefined) {
        if (typeof same_as !== "string" || !people.has(same_as) || same_as === heir_id || linked.has(same_as)) continue;
        if (deaths.some((death) => death.heir_id === same_as)) continue;
        linked.add(same_as);
        row.same_as = same_as;
      } else {
        earliest.push(id);
      }
      ids.add(id);
      rows.push(row);
    }
    for (const id of earliest) people.add(id);
    deaths.push({
      heir_id,
      order: order as 2 | 3,
      gender,
      heir_options: parseHeirOptions(heir_options),
      heirs: rows,
      placement: parsePlacement(placement),
    });
  }
  return deaths;
}

/**
 * `blocked` and `invalid` are strict: anything malformed or unknown reads as no options, so nothing is ever
 * flagged by a guess. `room` is lenient: missing or malformed reads as `{}` and bad entries are dropped.
 */
export function parseHeirOptions(value: unknown): HeirOptions {
  if (typeof value !== "object" || value === null || Array.isArray(value)) return noHeirOptions();
  const { blocked, invalid } = value as { blocked?: unknown; invalid?: unknown };
  if (!Array.isArray(blocked) || !blocked.every(isRelationshipId)) return noHeirOptions();
  if (typeof invalid !== "object" || invalid === null || Array.isArray(invalid)) return noHeirOptions();
  const codes: Partial<Record<RelationshipId, string>> = {};
  for (const [relationship, code] of Object.entries(invalid)) {
    if (!isRelationshipId(relationship) || !(KINSHIP_CODES.includes(code as string) || code === "gender_locked")) return noHeirOptions();
    codes[relationship] = code;
  }
  // A relationship cannot be both labelled and invalid: the server never sends that.
  if (blocked.some((relationship) => relationship in codes)) return noHeirOptions();
  return { blocked: [...new Set(blocked)], invalid: codes, room: parseRoom((value as { room?: unknown }).room) };
}

/** Lenient: a missing or malformed `room` (an older server) reads as `{}`, and bad entries are dropped. */
function parseRoom(value: unknown): Partial<Record<RelationshipId, number>> {
  const room: Partial<Record<RelationshipId, number>> = {};
  if (typeof value !== "object" || value === null || Array.isArray(value)) return room;
  for (const [relationship, n] of Object.entries(value)) {
    if (isRelationshipId(relationship) && Number.isInteger(n) && (n as number) >= 1) room[relationship] = n as number;
  }
  return room;
}

const PLACEMENT_LINKS: readonly string[] = ["parent", "child", "spouse"];

/** Strict: a malformed anchor reads as offering nothing, and a malformed object as no anchors. */
export function parsePlacement(value: unknown): Placement {
  const result: Placement = {};
  if (typeof value !== "object" || value === null || Array.isArray(value)) return result;
  for (const [anchor, entries] of Object.entries(value)) {
    const options: PlacementOption[] = [];
    let valid = Array.isArray(entries);
    if (Array.isArray(entries)) {
      for (const entry of entries as unknown[]) {
        const found = typeof entry === "object" && entry !== null && !Array.isArray(entry) &&
          (hasExactKeys(entry, ["relationship", "link", "blocked"]) ||
            hasExactKeys(entry, ["relationship", "link", "blocked", "gender"]))
          ? (entry as Record<string, unknown>) : null;
        if (!found || !isRelationshipId(found.relationship) || typeof found.link !== "string" ||
            !PLACEMENT_LINKS.includes(found.link) || typeof found.blocked !== "boolean") {
          valid = false;
          break;
        }
        options.push({
          relationship: found.relationship,
          link: found.link as PlacementLink,
          blocked: found.blocked,
          ...(found.gender === "male" || found.gender === "female" ? { gender: found.gender } : {}),
        });
      }
    }
    // defineProperty: an anchor named `__proto__` must become an own entry, not set the prototype.
    Object.defineProperty(result, anchor, { value: valid ? options : [], enumerable: true, writable: true, configurable: true });
  }
  return result;
}

/** Strict: a person that is malformed or repeats an id is dropped; the rest still parse. */
export function parsePersons(value: unknown): Person[] {
  if (!Array.isArray(value)) return [];
  const people: Person[] = [];
  const seen = new Set<string>();
  for (const item of value as unknown[]) {
    if (typeof item !== "object" || item === null || Array.isArray(item)) continue;
    const keys = Object.keys(item);
    const required = ["id", "gender", "name", "relationship", "status", "death_order"];
    if (!required.every((key) => keys.includes(key)) || !keys.every((key) => required.includes(key) || key === "number")) continue;
    const { id, gender, name, relationship, status, death_order, number } = item as Record<string, unknown>;
    if (typeof id !== "string" || id === "" || id === "root" || seen.has(id) || !isGender(gender)) continue;
    if (name !== null && typeof name !== "string") continue;
    if (relationship !== null && !isRelationshipId(relationship)) continue;
    if (typeof status !== "string" || !PERSON_STATUSES.includes(status)) continue;
    // Only a person who died later has an order, and it is 2 or 3.
    if (status === "died_later" ? death_order !== 2 && death_order !== 3 : death_order !== null) continue;
    // A number belongs to a died-before person only; an invalid one is left out and the group falls back to position.
    seen.add(id);
    people.push({
      id, gender, name, relationship, status: status as PersonStatus,
      death_order: death_order as 2 | 3 | null,
      ...(status === "died_before_or_with" && isHeirNumber(number) ? { number } : {}),
    });
  }
  return people;
}

/** Strict: an edge that is malformed, joins a person to themselves or points at an unknown person is dropped. */
export function parseEdges(value: unknown, persons: readonly Person[]): Edge[] {
  if (!Array.isArray(value)) return [];
  const known = new Set<string>(["root", ...persons.map((person) => person.id)]);
  const edges: Edge[] = [];
  for (const item of value as unknown[]) {
    if (typeof item !== "object" || item === null || Array.isArray(item) || !hasExactKeys(item, ["kind", "from", "to"])) continue;
    const { kind, from, to } = item as Record<string, unknown>;
    if ((kind !== "parent_of" && kind !== "spouse_of") || typeof from !== "string" || typeof to !== "string") continue;
    if (from === to || !known.has(from) || !known.has(to)) continue;
    edges.push({ kind, from, to });
  }
  return edges;
}

/** The vocabulary of a fact question's answers, mirrored from the engine's codes. No fiqh table lives here. */
export function factOptions(question: string): readonly FactValue[] | null {
  if (!(CODES.fact_questions as readonly string[]).includes(question)) return null;
  if (question === "religion") return CODES.religion_answers;
  return question === "sect" ? CODES.sect_answers : [true, false];
}

function isFactQuestion(value: unknown): value is FactQuestion {
  return typeof value === "string" && (CODES.fact_questions as readonly string[]).includes(value);
}

function isFactValue(question: FactQuestion, value: unknown): value is FactValue {
  return factOptions(question)?.some((option) => option === value) ?? false;
}

/** Lenient: an answer that is malformed, or outside the question's options, is dropped. */
export function parseAnswers(value: unknown): CaseAnswer[] {
  if (!Array.isArray(value)) return [];
  const answers: CaseAnswer[] = [];
  for (const item of value as unknown[]) {
    if (typeof item !== "object" || item === null || Array.isArray(item) || !hasExactKeys(item, ["question", "person", "value"])) continue;
    const { question, person, value: answer } = item as Record<string, unknown>;
    if (!isFactQuestion(question) || !(person === null || typeof person === "string") || !isFactValue(question, answer)) continue;
    answers.push({ question, person, value: answer });
  }
  return answers;
}

const OFFSET_KINDS: readonly string[] = ["gift", "bequest"];
// The server's canonical form: no leading zeros, at most 13 whole digits, and no trailing fractional zero.
const OFFSET_AMOUNT = /^(0|[1-9][0-9]{0,12})(\.[0-9]{0,2}[1-9])?$/;

function isOffsetKind(value: unknown): value is OffsetKind {
  return typeof value === "string" && OFFSET_KINDS.includes(value);
}

/** Lenient: an offset that is malformed is dropped. */
export function parseOffsets(value: unknown): CaseOffset[] {
  if (!Array.isArray(value)) return [];
  const offsets: CaseOffset[] = [];
  for (const item of value as unknown[]) {
    if (typeof item !== "object" || item === null || Array.isArray(item) || !hasExactKeys(item, ["kind", "person", "amount"])) continue;
    const { kind, person, amount } = item as Record<string, unknown>;
    if (!isOffsetKind(kind) || typeof person !== "string" || person === "" || typeof amount !== "string" || !OFFSET_AMOUNT.test(amount)) continue;
    offsets.push({ kind, person, amount });
  }
  return offsets;
}

/** A revision is an integer of at least 1; anything else reads as none. */
export function parseRevision(value: unknown): number | null {
  return typeof value === "number" && Number.isInteger(value) && value >= 1 ? value : null;
}

export function parseCase(body: unknown): Case | null {
  const value =
    typeof body === "object" && body !== null ? (body as { case?: unknown }).case : undefined;
  if (value === null) return null;
  if (!isCaseBody(value)) throw new Error("Case endpoint returned an unexpected body");
  // A missing or unknown madhab, deceased or heirs (an older shape) reads as none.
  const heirs = parseHeirs(value.heirs);
  // Lineage is new: a body without it (an older server) reads as no persons, edges or placement.
  const persons = parsePersons(value.persons);
  return {
    id: value.id,
    revision: parseRevision(value.revision),
    started_at: value.started_at,
    madhab: isMadhabId(value.madhab) ? value.madhab : null,
    ...(value.basis === undefined ? {} : { basis: parseCaseBasis(value.basis, isMadhabId(value.madhab) ? value.madhab : null) }),
    deceased: parseDeceased(value.deceased),
    heirs,
    heir_options: parseHeirOptions(value.heir_options),
    deaths: parseDeaths(value.deaths, heirs),
    persons,
    edges: parseEdges(value.edges, persons),
    placement: parsePlacement(value.placement),
    ...(parseAnswers(value.answers).length === 0 ? {} : { answers: parseAnswers(value.answers) }),
    ...(parseOffsets(value.offsets).length === 0 ? {} : { offsets: parseOffsets(value.offsets) }),
    ...(parseCurrency(value.currency) === undefined ? {} : { currency: parseCurrency(value.currency) }),
    ...(value.currency_choice === true ? { currencyChoice: true } : {}),
    ...(parseCurrencyOptions(value.currency_options).length === 0 ? {} : { currencyOptions: parseCurrencyOptions(value.currency_options) }),
    ...(typeof value.estate_text === "string" && value.estate_text !== "" ? { estateText: value.estate_text } : {}),
    ...(isPlainObject(value.snapshot) ? { snapshot: value.snapshot } : {}),
    ...(parseSaved(value.saved) === undefined ? {} : { saved: parseSaved(value.saved) }),
  };
}

/** The server's derived Basis (an older server sends none); one that is malformed or disagrees with the madhab reads as the School the case holds, else compare. */
function parseCaseBasis(value: unknown, madhab: MadhabId | null): Basis {
  try {
    const basis = parseBasisContract(value);
    if (basis.kind === "country" || (basis.kind === "school" && basis.school === madhab) || (basis.kind === "compare" && madhab === null)) return basis;
  } catch {
    // an older or malformed body reads from the madhab alone
  }
  return madhab === null ? { kind: "compare" } : { kind: "school", school: madhab };
}

function isPlainObject(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

/** The page's Locale as the request's, so the server resolves a Locale-dependent default (the estate currency) for what is on screen. */
function pageLanguage(): Record<string, string> {
  const lang = typeof document === "undefined" ? "" : document.documentElement.lang;
  return lang ? { "Accept-Language": lang } : {};
}

export function readCsrfToken(cookie: string = document.cookie): string | undefined {
  for (const part of cookie.split(";")) {
    const [name, ...rest] = part.trim().split("=");
    if (name === "csrftoken") return decodeURIComponent(rest.join("="));
  }
  return undefined;
}

/** Rejects when the API cannot be reached, is too slow, or does not answer with a case. */
export async function fetchCase(
  signal: AbortSignal,
  options: { timeoutMs?: number } = {},
): Promise<Case | null> {
  const found = await fetchCaseOrExpired(signal, options);
  return found === EXPIRED ? null : found;
}

/** The server answered that the guest Case has expired (`code: "expired"`). */
export const EXPIRED = "expired";

/** Like `fetchCase`, but tells an expired guest Case from no Case at all. */
export async function fetchCaseOrExpired(
  signal: AbortSignal,
  options: { timeoutMs?: number } = {},
): Promise<Case | null | typeof EXPIRED> {
  const controller = new AbortController();
  const abort = () => controller.abort();
  const timeout = setTimeout(abort, options.timeoutMs ?? CASE_TIMEOUT_MS);
  signal.addEventListener("abort", abort, { once: true });
  try {
    const response = await fetch(CASE_URL, {
      credentials: "same-origin",
      headers: { Accept: "application/json", ...pageLanguage() },
      signal: controller.signal,
    });
    if (!response.ok) {
      throw new Error(`Case read failed with status ${response.status}`);
    }
    const body: unknown = await response.json();
    if (isPlainObject(body) && body.case === null && body.code === "expired") return EXPIRED;
    return parseCase(body);
  } finally {
    clearTimeout(timeout);
    signal.removeEventListener("abort", abort);
  }
}

export type WriteOptions = { timeoutMs?: number; cookie?: () => string };

/**
 * Makes exactly one write attempt and never throws; `null` means it failed. The session
 * probe issues the CSRF cookie, so it runs first when the browser has none. `handle`
 * turns the response into a result, and may throw to report a failure.
 */
export async function write<T>(
  signal: AbortSignal,
  options: WriteOptions,
  init: { method: string; body?: string; url?: string; headers?: Record<string, string> },
  handle: (response: Response) => Promise<T | null>,
): Promise<T | null> {
  const controller = new AbortController();
  const abort = () => controller.abort();
  const timeout = setTimeout(abort, options.timeoutMs ?? CASE_TIMEOUT_MS);
  signal.addEventListener("abort", abort, { once: true });
  if (signal.aborted) controller.abort();
  const cookie = options.cookie ?? (() => document.cookie);
  try {
    let token = readCsrfToken(cookie());
    if (!token) {
      await fetchSession(controller.signal);
      token = readCsrfToken(cookie());
    }
    if (!token) return null;

    const response = await fetch(init.url ?? CASE_URL, {
      method: init.method,
      credentials: "same-origin",
      headers: {
        Accept: "application/json",
        "Content-Type": "application/json",
        "X-CSRFToken": token,
        ...pageLanguage(),
        ...init.headers,
      },
      body: init.body,
      signal: controller.signal,
    });
    return await handle(response);
  } catch {
    return null;
  } finally {
    clearTimeout(timeout);
    signal.removeEventListener("abort", abort);
  }
}

export async function startCase(
  signal: AbortSignal,
  /**
   * `caseId` is the case the visitor is replacing: the server refuses when another is live.
   * `revision` is the revision of that case this tab shows.
   */
  options: WriteOptions & { replace?: boolean; caseId?: string; revision?: number | null } = {},
): Promise<StartResult> {
  const result = await write<StartResult>(
    signal,
    options,
    { method: "POST", body: JSON.stringify(
        options.replace
          ? {
              replace: true,
              ...(options.caseId ? { case_id: options.caseId } : {}),
              ...(options.caseId && options.revision != null ? { expected_revision: options.revision } : {}),
            }
          : {},
      ),
    },
    async (response) => {
      if (response.status === 429) return { kind: "throttled" };
      if (response.status === 409) {
        const existing = parseCase(await response.json());
        return existing ? { kind: "exists", case: existing } : null;
      }
      if (!response.ok) return null;
      const started = parseCase(await response.json());
      return started ? { kind: "started", case: started } : null;
    },
  );
  return result ?? { kind: "failed" };
}

/** Stores the madhab on the case this tab is showing. One attempt; never throws. */
export async function setMadhab(
  signal: AbortSignal,
  madhab: MadhabId,
  /** Required: it is what lets the server refuse a write from a tab on a replaced case. */
  caseId: string,
  /** The revision of that case this tab shows: the server refuses a write made on an older one. */
  revision: number | null,
  options: WriteOptions = {},
): Promise<MadhabResult | BasisInvalid> {
  const result = await write<MadhabResult | BasisInvalid>(
    signal,
    options,
    { method: "PATCH", body: JSON.stringify({ madhab, case_id: caseId, expected_revision: revision }) },
    async (response) => {
      if (response.status === 429) return { kind: "throttled" };
      if (response.status === 404) return { kind: "gone" };
      if (response.status === 409) {
        const live = parseCase(await response.json());
        return live ? { kind: "replaced", case: live } : null;
      }
      if (response.status === 400) return fieldErrorsOf(await response.json().catch(() => null));
      if (!response.ok) return null;
      const updated = parseCase(await response.json());
      return updated ? { kind: "updated", case: updated } : null;
    },
  );
  return result ?? { kind: "failed" };
}

export type BasisResult =
  | MadhabResult
  | BasisInvalid
  /** The Country version is no longer available (400 `preset_unavailable`): nothing was written. */
  | { kind: "unavailable" };

/**
 * Changes the Basis of the case this tab is showing: compare, one School or a Country version. One attempt;
 * never throws. It is the revision-aware `set_basis` command, so a stale tab gets `replaced` and nothing is written.
 */
export async function setBasis(
  signal: AbortSignal,
  basis: Basis,
  caseId: string,
  revision: number | null,
  options: WriteOptions = {},
): Promise<BasisResult> {
  const result = await write<BasisResult>(
    signal,
    options,
    { method: "PATCH", body: JSON.stringify({ basis, case_id: caseId, expected_revision: revision }) },
    async (response) => {
      if (response.status === 429) return { kind: "throttled" };
      if (response.status === 404) return { kind: "gone" };
      if (response.status === 409) {
        const live = parseCase(await response.json());
        return live ? { kind: "replaced", case: live } : null;
      }
      if (response.status === 400) {
        const body: unknown = await response.json().catch(() => null);
        if (isPlainObject(body) && body.code === "preset_unavailable") return { kind: "unavailable" };
        return fieldErrorsOf(body);
      }
      if (!response.ok) return null;
      const updated = parseCase(await response.json());
      return updated ? { kind: "updated", case: updated } : null;
    },
  );
  return result ?? { kind: "failed" };
}

export type AnswerWriteResult = MadhabResult | { kind: "invalid" };

/**
 * Stores, replaces or (value null) clears one answer to a Country fact question. One attempt; never throws. It is the
 * revision-aware `set_answer` command, so a stale tab gets `replaced` and nothing is written. `date` is sent only for
 * `died_before_law`: the date its question named, which the server checks. The value and date are never logged.
 */
export async function setAnswer(
  signal: AbortSignal,
  answer: { question: FactQuestion; person: string | null; value: FactValue | null; date?: string },
  caseId: string,
  revision: number | null,
  options: WriteOptions = {},
): Promise<AnswerWriteResult> {
  const result = await write<AnswerWriteResult>(
    signal,
    options,
    {
      method: "PATCH",
      body: JSON.stringify({
        answer: { question: answer.question, person: answer.person, value: answer.value, ...(answer.date !== undefined ? { date: answer.date } : {}) },
        case_id: caseId,
        expected_revision: revision,
      }),
    },
    async (response) => {
      if (response.status === 429) return { kind: "throttled" };
      if (response.status === 404) return { kind: "gone" };
      if (response.status === 409) {
        const live = parseCase(await response.json());
        return live ? { kind: "replaced", case: live } : null;
      }
      if (response.status === 400) return { kind: "invalid" };
      if (!response.ok) return null;
      const updated = parseCase(await response.json());
      return updated ? { kind: "updated", case: updated } : null;
    },
  );
  return result ?? { kind: "failed" };
}

/** A refused offset (400): the field codes the server sent, or none it can name. `errors` keys are `kind`, `person` or `amount`. */
export type OffsetWriteResult = MadhabResult | { kind: "invalid"; errors: Record<string, string> };

/**
 * Stores, replaces or (amount null) clears one gift or voluntary-bequest amount. One attempt; never throws. It is the
 * revision-aware `set_offset` command, so a stale tab gets `replaced` and nothing is written. A refusal carries the
 * server's field codes so the control can show them. The amount is never logged.
 */
export async function setOffset(
  signal: AbortSignal,
  offset: { kind: OffsetKind; person: string; amount: string | null },
  caseId: string,
  revision: number | null,
  options: WriteOptions = {},
): Promise<OffsetWriteResult> {
  const result = await write<OffsetWriteResult>(
    signal,
    options,
    {
      method: "PATCH",
      body: JSON.stringify({
        offset: { kind: offset.kind, person: offset.person, amount: offset.amount },
        case_id: caseId,
        expected_revision: revision,
      }),
    },
    async (response) => {
      if (response.status === 429) return { kind: "throttled" };
      if (response.status === 404) return { kind: "gone" };
      if (response.status === 409) {
        const live = parseCase(await response.json());
        return live ? { kind: "replaced", case: live } : null;
      }
      if (response.status === 400) {
        const body: unknown = await response.json().catch(() => null);
        const errors = isPlainObject(body) && isPlainObject(body.errors) ? body.errors : {};
        return { kind: "invalid", errors: Object.fromEntries(Object.entries(errors).filter((entry): entry is [string, string] => typeof entry[1] === "string")) };
      }
      if (!response.ok) return null;
      const updated = parseCase(await response.json());
      return updated ? { kind: "updated", case: updated } : null;
    },
  );
  return result ?? { kind: "failed" };
}

/** A refused dismissal (400) is `invalid`: nothing was written. */
export type DismissResult = MadhabResult | { kind: "invalid" };

/**
 * The revision-aware `dismiss_bequest_prompt` command: stores the set of laws the prompt lists now. One attempt; never
 * throws. A stale tab gets `replaced` and nothing is written; `invalid` is the server's `prompt_not_shown` (or any 400).
 */
export async function dismissBequestPrompt(
  signal: AbortSignal,
  caseId: string,
  revision: number | null,
  options: WriteOptions = {},
): Promise<DismissResult> {
  const result = await write<DismissResult>(
    signal,
    options,
    { method: "PATCH", body: JSON.stringify({ dismiss_bequest_prompt: true, case_id: caseId, expected_revision: revision }) },
    async (response) => {
      if (response.status === 429) return { kind: "throttled" };
      if (response.status === 404) return { kind: "gone" };
      if (response.status === 409) {
        const live = parseCase(await response.json());
        return live ? { kind: "replaced", case: live } : null;
      }
      if (response.status === 400) return { kind: "invalid" };
      if (!response.ok) return null;
      const updated = parseCase(await response.json());
      return updated ? { kind: "updated", case: updated } : null;
    },
  );
  return result ?? { kind: "failed" };
}

/** One live Country choice, as the server lists it: nothing here comes from the browser. */
export type CountryChoice = { preset_id: string; preset_version: string; name: string; version_label: string; beta: boolean };

/** Strict: one exact `{preset_id, preset_version, name, version_label, beta}` whose pin the Basis contract accepts. */
function parseCountryChoice(item: unknown): CountryChoice | null {
  if (!exact(item, ["preset_id", "preset_version", "name", "version_label", "beta"])) return null;
  const { preset_id, preset_version, name, version_label, beta } = item;
  if (typeof preset_id !== "string" || typeof preset_version !== "string" || !isCode(name) || !isCode(version_label) || typeof beta !== "boolean") return null;
  try {
    parseBasisContract({ kind: "country", preset_id, preset_version });
  } catch {
    return null;
  }
  return { preset_id, preset_version, name: name as string, version_label: version_label as string, beta };
}

export type CountryChoicesResult = { kind: "choices"; choices: CountryChoice[] } | { kind: "failed" };

const PRESETS_URL = "/api/v1/presets/";

/** The live Country choices in the page's Locale. A read: one attempt, never throws, no invented choices on failure. */
export async function fetchCountryChoices(
  signal: AbortSignal,
  options: { locale?: string; timeoutMs?: number } = {},
): Promise<CountryChoicesResult> {
  const controller = new AbortController();
  const abort = () => controller.abort();
  const timeout = setTimeout(abort, options.timeoutMs ?? PREVIEW_TIMEOUT_MS);
  signal.addEventListener("abort", abort, { once: true });
  if (signal.aborted) controller.abort();
  try {
    const response = await fetch(PRESETS_URL, {
      credentials: "same-origin",
      headers: { Accept: "application/json", ...(options.locale ? { "Accept-Language": options.locale } : {}) },
      signal: controller.signal,
    });
    if (!response.ok) return { kind: "failed" };
    const body: unknown = await response.json();
    const list = isPlainObject(body) ? body.choices : undefined;
    if (!Array.isArray(list)) return { kind: "failed" };
    const choices: CountryChoice[] = [];
    for (const item of list as unknown[]) {
      const choice = parseCountryChoice(item);
      if (!choice) return { kind: "failed" };
      choices.push(choice);
    }
    return { kind: "choices", choices };
  } catch {
    return { kind: "failed" };
  } finally {
    clearTimeout(timeout);
    signal.removeEventListener("abort", abort);
  }
}

function parseErrors(body: unknown): FieldErrorCodes | null {
  const errors =
    typeof body === "object" && body !== null ? (body as { errors?: unknown }).errors : undefined;
  if (typeof errors !== "object" || errors === null || Array.isArray(errors)) return null;
  const codes: FieldErrorCodes = {};
  for (const [field, code] of Object.entries(errors)) {
    if (typeof code === "string") codes[field] = code;
  }
  return Object.keys(codes).length > 0 ? codes : null;
}

function bulkErrors(body: unknown): FieldErrorCodes | null {
  if (!body || typeof body !== "object" || !("error" in body)) return null;
  if (body.error === "over_capacity") return { heirs: "limit" };
  if (body.error !== "invalid_input" || !("errors" in body)) return null;
  const indexed = body.errors;
  if (!indexed || typeof indexed !== "object" || Array.isArray(indexed)) return null;

  let first = Infinity;
  let errors: FieldErrorCodes | null = null;
  for (const [index, fields] of Object.entries(indexed)) {
    if (!/^(0|[1-9]\d*)$/.test(index) || !fields || typeof fields !== "object" || Array.isArray(fields)) return null;
    const codes = Object.values(fields);
    if (!codes.length || !codes.every(code => typeof code === "string" && code.length > 0)) return null;
    if (Number(index) < first) {
      first = Number(index);
      errors = fields as FieldErrorCodes;
    }
  }
  return errors;
}

/** One write to the interview answers; every one needs the case id it was made for. */
async function answer(
  signal: AbortSignal,
  options: WriteOptions,
  method: string,
  url: string,
  caseId: string,
  revision: number | null,
  /** Null for a write with no body: a DELETE carries the case id in the URL instead. */
  fields: Record<string, unknown> | null,
): Promise<AnswerResult> {
  const result = await write<AnswerResult>(
    signal,
    options,
    { method, url, body: fields ? JSON.stringify({ ...fields, case_id: caseId, expected_revision: revision }) : undefined },
    async (response) => {
      if (response.status === 429) return { kind: "throttled" };
      if (response.status === 400) {
        const body = await response.json();
        if (url === BULK_HEIRS_URL) {
          const errors = bulkErrors(body);
          return errors ? { kind: "invalid", errors } : null;
        }
        const errors = parseErrors(body);
        const raw =
          typeof body === "object" && body !== null && !Array.isArray(body)
            ? (body as { questions?: unknown }).questions
            : undefined;
        // Malformed questions must not hide the error codes: they are just left out.
        const questions = raw === undefined ? undefined : parseQuestions(raw);
        return errors ? { kind: "invalid", errors, ...(questions ? { questions } : {}) } : null;
      }
      if (response.status === 404) {
        const live = parseCase(await response.json());
        return live ? { kind: "missing", case: live } : { kind: "gone" };
      }
      if (response.status === 409) {
        const body = await response.json();
        const live = parseCase(body);
        if (!live) return null;
        if (body.error !== "cascade_unconfirmed") return { kind: "replaced", case: live };
        const impact = body.impact;
        if (!Array.isArray(impact?.persons) || !impact.persons.every((id: unknown) => typeof id === "string" && id.length > 0)
          || !Array.isArray(impact.estates) || !impact.estates.every((order: unknown) => typeof order === "number" && Number.isSafeInteger(order) && order > 0)) return null;
        return { kind: "cascade", impact: { persons: impact.persons, estates: impact.estates }, case: live };
      }
      if (!response.ok || (url === BULK_HEIRS_URL && response.status !== 201)) return null;
      const saved = parseCase(await response.json());
      return saved ? { kind: "saved", case: saved } : null;
    },
  );
  return result ?? { kind: "failed" };
}

/** `currency` is sent only when the visitor chose one: choosing (even the shown default) makes it explicit. */
export type DeceasedFields = { gender: Gender; estate: string | null; currency?: string };
export type HeirFields = {
  status?: "alive" | "died_before_or_with";
  relationship: RelationshipId;
  name: string | null;
  /** The death (a person's heir id) whose heirs this row joins; left out for the first deceased. */
  layer?: string;
  /** Joins an earlier person instead of entering a new one. On an edit, `null` clears the link. */
  same_as?: string | null;
  /** The person (or `root`) this relative is added at; sent only when set. */
  anchor?: string;
};

const DECEASED_URL = "/api/v1/case/deceased/";
const HEIRS_URL = "/api/v1/case/heirs/";
const BULK_HEIRS_URL = `${HEIRS_URL}bulk/`;
const DEATHS_URL = "/api/v1/case/deaths/";
const RESTORE_URL = "/api/v1/case/restore/";

/** The query of a DELETE: the case, its revision and the cascade confirmation, which each call opts into. */
function deleteQuery(caseId: string, revision: number | null, confirm: boolean): string {
  const revisionPart = revision === null ? "" : `&expected_revision=${revision}`;
  return `case_id=${encodeURIComponent(caseId)}${revisionPart}${confirm ? "&confirm_cascade=true" : ""}`;
}

/** Stores the deceased, replacing the earlier one. One attempt; never throws. */
export function saveDeceased(
  signal: AbortSignal,
  caseId: string,
  revision: number | null,
  fields: DeceasedFields,
  options: WriteOptions = {},
): Promise<AnswerResult> {
  return answer(signal, options, "PUT", DECEASED_URL, caseId, revision, fields);
}

export function addHeir(
  signal: AbortSignal,
  caseId: string,
  revision: number | null,
  fields: HeirFields,
  options: WriteOptions = {},
): Promise<AnswerResult> {
  return answer(signal, options, "POST", HEIRS_URL, caseId, revision, fields);
}

/** gzip + base64 of a string, so a large Undo snapshot uploads smaller. Uses the platform
 * CompressionStream (browser and the Node test runtime both provide it). */
async function gzipBase64(text: string): Promise<string> {
  const stream = new Blob([text]).stream().pipeThrough(new CompressionStream("gzip"));
  const bytes = new Uint8Array(await new Response(stream).arrayBuffer());
  let binary = "";
  for (let i = 0; i < bytes.length; i += 0x8000) binary += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  return btoa(binary);
}

/** Replaces the case's inputs with a snapshot the server exported. One attempt; never throws.
 * The snapshot is sent gzipped+base64 (`snapshot_gz`): an Undo uploads the whole snapshot, and
 * compression cuts that request to about a quarter of its raw size. When the runtime cannot
 * compress (no `CompressionStream`, or it rejects), the plain `snapshot` is sent instead. */
export async function restoreCase(
  signal: AbortSignal,
  caseId: string,
  revision: number | null,
  snapshot: Record<string, unknown>,
  options: WriteOptions = {},
): Promise<AnswerResult> {
  let fields: Record<string, unknown>;
  try {
    fields = { snapshot_gz: await gzipBase64(JSON.stringify(snapshot)) };
  } catch {
    fields = { snapshot };
  }
  return answer(signal, options, "POST", RESTORE_URL, caseId, revision, fields);
}

export function addHeirs(
  signal: AbortSignal,
  caseId: string,
  revision: number | null,
  relationship: RelationshipId,
  count: number,
  layer?: string,
  options: WriteOptions = {},
): Promise<AnswerResult> {
  const heirs = Array.from({ length: count }, () => ({ relationship, name: null }));
  return answer(signal, options, "POST", BULK_HEIRS_URL, caseId, revision, { heirs, layer });
}

export function updateHeir(
  signal: AbortSignal,
  caseId: string,
  revision: number | null,
  heirId: string,
  fields: HeirFields,
  options: WriteOptions = {},
): Promise<AnswerResult> {
  return answer(signal, options, "PUT", `${HEIRS_URL}${encodeURIComponent(heirId)}/`, caseId, revision, fields);
}

export function removeHeir(
  signal: AbortSignal,
  caseId: string,
  revision: number | null,
  heirId: string,
  confirm: boolean,
  options: WriteOptions = {},
): Promise<AnswerResult> {
  const url = `${HEIRS_URL}${encodeURIComponent(heirId)}/?${deleteQuery(caseId, revision, confirm)}`;
  return answer(signal, options, "DELETE", url, caseId, revision, null);
}

/**
 * Marks a person as also deceased. `first` answers the order question: the heir id of the
 * person who died first, or `simultaneous` / `unknown`, which the server refuses.
 */
export function markDeceased(
  signal: AbortSignal,
  caseId: string,
  revision: number | null,
  heirId: string,
  first?: string,
  options: WriteOptions = {},
  answers: RelativeAnswers = {},
  empty = false,
): Promise<AnswerResult> {
  return answer(
    signal,
    options,
    "POST",
    DEATHS_URL,
    caseId,
    revision,
    { heir_id: heirId, ...(first === undefined ? {} : { first }), ...answers, ...(empty ? { empty: true } : {}) },
  );
}

/** Removes a death with its layer of heirs. */
export function unmarkDeceased(
  signal: AbortSignal,
  caseId: string,
  revision: number | null,
  heirId: string,
  options: WriteOptions = {},
): Promise<AnswerResult> {
  const url = `${DEATHS_URL}${encodeURIComponent(heirId)}/?${deleteQuery(caseId, revision, true)}`;
  return answer(signal, options, "DELETE", url, caseId, revision, null);
}

/** The reasons the engine refuses a case, which the dictionary has a sentence for. */
export const PREVIEW_REASONS = [
  "school_not_supported",
  "malikiyya_disputed",
  "invalid_family",
  "manasikhat_unsupported",
  "distant_kin_unsupported",
  "facts_required",
  "sect_shia_unsupported",
  "sect_other_religion",
  "sect_unknown",
  "pregnancy_unsupported",
  "killing_unsupported",
  "mixed_religion_unsupported",
  "unknown_death_order_unsupported",
  "no_heirs_unsupported",
  "heir_without_share_unsupported",
  "bequest_family_unsupported",
  "bequest_above_part_unsupported",
  "death_before_law_unsupported",
  "religion_shia_unsupported",
  "religion_not_muslim",
  "religion_unknown",
  "other_law_unsupported",
  "grandfather_siblings_unsupported",
] as const;

export type PreviewReason = (typeof PREVIEW_REASONS)[number];

export function isPreviewReason(value: unknown): value is PreviewReason {
  return typeof value === "string" && (PREVIEW_REASONS as readonly string[]).includes(value);
}

export type FractionBody = { numerator: number; denominator: number };

/** What a preview was made for, with no names; compared with the case on screen. */
export type PreviewBasis = {
  /** Null while the case has no school: the preview then compares the four Sunni schools. */
  madhab: MadhabId | null;
  /** The Country version the numbers are for; present only under a Country Basis, and then `madhab` is null. */
  country?: CountryPin;
  /** The estate currency's code; present only for a case whose currency is not the legacy SAR, explicit. */
  currency?: string;
  gender: Gender;
  estate: string | null;
  heirs: { id: string; relationship: RelationshipId }[];
  deaths?: {
    heir_id: string;
    order: number;
    heirs: { id: string; relationship: RelationshipId; same_as?: string }[];
  }[];
};

/** The four schools a case with no school is compared under, in display order. */
export const SUNNI_IDS = ["hanafi", "maliki", "shafii", "hanbali"] as const;
export type SunniId = (typeof SUNNI_IDS)[number];

/** One school's answer inside a `choose_school` body. */
export type SchoolPreview = Extract<Preview, { status: "available" | "unavailable" }>;

/** One Country version as the server names it for a reader: the id and ISO date, and the date in the page's Locale. */
export type CountryVersion = { preset_id: string; preset_version: string; version_label: string };
/** Beside a pinned case's preview: the pinned version and the newer current version of the same preset, if any. Registry state of the day, never stored. */
export type CountryUpdate = { pinned: CountryVersion; newer: CountryVersion | null };

/** One question the pinned Country law asks about one estate, with the stored valid answer or null. `person` is null for the first estate. */
/** `date` is carried by `died_before_law` alone: the YYYY-MM-DD the pinned law took effect, which the question names.
 * `share` is carried by `child_already_inherited` alone: the fraction of the estate its question compares with. */
export type CountryFact = { question: FactQuestion; person: string | null; options: readonly FactValue[]; value: FactValue | null; date?: string; share?: FractionBody };

/** One gift or voluntary bequest the pinned Country law asks about, with the stored amount (a canonical string) or null when unknown. */
export type CountryOffset = { kind: OffsetKind; person: string; amount: string | null };
/** The offsets a pinned version asks, in the engine's order; `estate_required` when a stored amount is more than zero and no estate amount is set. */
export type CountryOffsets = { items: CountryOffset[]; estate_required: boolean };

/** A preview body, with the `country_update`, `country_facts` and `country_offsets` a pinned case carries (absent for compare and a School). */
export type Preview = PreviewBody & {
  country_update?: CountryUpdate;
  country_facts?: CountryFact[];
  country_offsets?: CountryOffsets;
  /** Live Country laws that would award the omitted descendants an Obligatory bequest; only a School or compare answer carries it, and always with the `obligatory_bequest_prompt` notice. */
  bequest_prompt?: BequestPrompt;
};

export type BequestPrompt = { choices: CountryChoice[] };

type PreviewBody =
  | { status: "not_ready" }
  /** `reason` is any code the server sends; one with no sentence shows the generic text only. `madhab` is null when no school was chosen and every school refuses alike. */
  | { status: "unavailable"; madhab: MadhabId | null; reason: string; basis: PreviewBasis; presented: PresentedResult }
  /** The pinned Country version is no longer available: no numbers, and no other version or School is substituted. */
  | { status: "unavailable"; madhab: null; reason: "preset_unavailable" | "citation_missing"; basis: PreviewBasis; presented: null }
  /** No school was chosen and the schools differ: the rules or refusals behind it; the schools' numbers are in `presented.comparison`. */
  | {
      status: "choose_school";
      basis: PreviewBasis;
      rules: { code: string; label: string }[];
      /** The server's PresentedResult (v4); every number and comparison text on screen is its own. */
      presented: PresentedResult;
    }
  | {
      status: "available";
      /** The server's PresentedResult (v4); every number, School line and evidence text on screen is its own. */
      presented: PresentedResult;
      /** Null with `agreement: "all"`: the case has no school and all four Sunni schools agree. */
      madhab: MadhabId | null;
      agreement?: "all";
      basis: PreviewBasis;
    };

export type PreviewResult =
  /** `revision` is the revision of the case the server computed it from, when it said. */
  | { kind: "preview"; preview: Preview; revision?: number }
  /** The case this tab meant was replaced (409): no numbers for it. */
  | { kind: "replaced" }
  /** There is no live case any more (404, such as an expired session). */
  | { kind: "gone" }
  | { kind: "throttled" }
  | { kind: "failed" };

/** The preview is a luxury: it gives up sooner than the interview's own requests. */
export const PREVIEW_TIMEOUT_MS = 5_000;

const PREVIEW_URL = "/api/v1/case/preview/";

function parseBasis(value: unknown): PreviewBasis | null {
  if (typeof value !== "object" || value === null) return null;
  const { madhab, gender, estate, heirs } = value as Record<string, unknown>;
  if ((madhab !== null && !isMadhabId(madhab)) || !isGender(gender) || !Array.isArray(heirs)) return null;
  if (estate !== null && !(typeof estate === "string" && STORED_ESTATE.test(estate))) return null;
  const list: PreviewBasis["heirs"] = [];
  for (const item of heirs as unknown[]) {
    if (typeof item !== "object" || item === null) return null;
    const { id, relationship } = item as Record<string, unknown>;
    if (typeof id !== "string" || !isRelationshipId(relationship)) return null;
    list.push({ id, relationship });
  }
  const result: PreviewBasis = { madhab: madhab as MadhabId | null, gender, estate, heirs: list };
  if (Object.hasOwn(value, "currency")) {
    const currency = (value as Record<string, unknown>).currency;
    if (typeof currency !== "string" || !CURRENCY_CODE.test(currency)) return null;
    result.currency = currency;
  }
  if (Object.hasOwn(value, "country")) {
    const country = (value as Record<string, unknown>).country;
    if (madhab !== null || !exact(country, ["preset_id", "preset_version"])) return null;
    try {
      parseBasisContract({ kind: "country", preset_id: country.preset_id, preset_version: country.preset_version });
    } catch {
      return null;
    }
    result.country = { preset_id: country.preset_id as string, preset_version: country.preset_version as string };
  }
  if (Object.hasOwn(value, "deaths")) {
    const deaths = (value as Record<string, unknown>).deaths;
    if (!Array.isArray(deaths) || deaths.length === 0 || deaths.length > 2) return null;
    const parsed: NonNullable<PreviewBasis["deaths"]> = [];
    for (const item of deaths as unknown[]) {
      if (typeof item !== "object" || item === null || !hasExactKeys(item, ["heir_id", "order", "heirs"])) return null;
      const { heir_id, order, heirs } = item as Record<string, unknown>;
      if (!isCode(heir_id) || order !== parsed.length + 2 || !Array.isArray(heirs)) return null;
      const rows: NonNullable<PreviewBasis["deaths"]>[number]["heirs"] = [];
      for (const row of heirs as unknown[]) {
        if (typeof row !== "object" || row === null) return null;
        const linked = Object.hasOwn(row, "same_as");
        if (!hasExactKeys(row, linked ? ["id", "relationship", "same_as"] : ["id", "relationship"])) return null;
        const { id, relationship, same_as } = row as Record<string, unknown>;
        if (!isCode(id) || !isRelationshipId(relationship) || (linked && !isCode(same_as))) return null;
        rows.push(linked ? { id, relationship, same_as: same_as as string } : { id, relationship });
      }
      parsed.push({ heir_id, order: order as number, heirs: rows });
    }
    result.deaths = parsed;
  }
  return result;
}

function isCode(value: unknown): value is string {
  return typeof value === "string" && value !== "";
}

/** True when the object has exactly these keys, no more and no fewer. */
function hasExactKeys(value: object, keys: readonly string[]): boolean {
  const own = Object.keys(value);
  return own.length === keys.length && keys.every((key) => own.includes(key));
}

function exact(value: unknown, keys: string[]): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && hasExactKeys(value, keys);
}
const STATE_OF_STATUS = { available: "answer", unavailable: "refused", choose_school: "selection_required" } as const;

/**
 * The body's PresentedResult: null when it is missing or not a valid one for this status. Its rows
 * must be exactly the people of the Basis who are left a share.
 */
function parsePresented(value: Record<string, unknown>, status: keyof typeof STATE_OF_STATUS, people?: Set<string>): PresentedResult | null {
  if (!Object.hasOwn(value, "presented")) return null;
  try {
    const presented = parsePresentedResult(value.presented);
    if (presented.state !== STATE_OF_STATUS[status]) return null;
    if (people && (presented.rows.length !== people.size || presented.rows.some((row) => !people.has(row.person)))) return null;
    return presented;
  } catch {
    return null;
  }
}

/** The people a basis leaves a share to: each distinct person (a repeated row is the person it repeats), less anyone who dies later. */
function basisPeople(basis: PreviewBasis): Set<string> {
  const identity = new Map<string, string>();
  const people = new Set<string>();
  for (const row of [...basis.heirs, ...(basis.deaths ?? []).flatMap((death) => death.heirs)]) {
    const link = "same_as" in row && typeof row.same_as === "string" ? row.same_as : undefined;
    const person = (link && identity.get(link)) || row.id;
    identity.set(row.id, person);
    people.add(person);
  }
  for (const death of basis.deaths ?? []) people.delete(identity.get(death.heir_id) ?? death.heir_id);
  return people;
}

/** A body the server just served. Every answer carries its PresentedResult, so nothing is shown without one. */
export function parseServedPreview(body: unknown): Preview | null {
  return parsePreview(body);
}

const BEQUEST_NOTICE = "obligatory_bequest_prompt";

/** Strict: anything that is not exactly the documented shape is rejected, never repaired. */
export function parsePreview(body: unknown): Preview | null {
  if (typeof body !== "object" || body === null) return null;
  if (!Object.hasOwn(body, "bequest_prompt")) {
    const plain = parsePreviewFacts(body);
    // The notice and `bequest_prompt` appear together or not at all.
    return plain && !hasBequestNotice(plain) ? plain : null;
  }
  const { bequest_prompt: prompt, ...rest } = body as Record<string, unknown>;
  const parsedPrompt = parseBequestPrompt(prompt);
  const result = parsedPrompt ? parsePreviewFacts(rest) : null;
  // Only a School or compare answer with shares offers it, and its notice must be there.
  if (!parsedPrompt || !result || (result.status !== "available" && result.status !== "choose_school") || !hasBequestNotice(result)) return null;
  if (result.status === "available" && result.basis.country) return null;
  return { ...result, bequest_prompt: parsedPrompt };
}

function hasBequestNotice(preview: Preview): boolean {
  const presented = "presented" in preview ? preview.presented : null;
  return presented !== null && presented.notices.some((notice) => notice.code === BEQUEST_NOTICE);
}

/** Strict: exactly `{choices}`, a non-empty list parsed like the presets list, with no repeat. */
function parseBequestPrompt(value: unknown): BequestPrompt | null {
  if (!exact(value, ["choices"]) || !Array.isArray(value.choices) || value.choices.length === 0) return null;
  const choices: CountryChoice[] = [];
  const seen = new Set<string>();
  for (const item of value.choices as unknown[]) {
    const choice = parseCountryChoice(item);
    const key = choice ? `${choice.preset_id}@${choice.preset_version}` : "";
    if (!choice || seen.has(key)) return null;
    seen.add(key);
    choices.push(choice);
  }
  return { choices };
}

function parsePreviewFacts(body: unknown): Preview | null {
  if (typeof body !== "object" || body === null) return null;
  if (!Object.hasOwn(body, "country_update") && !Object.hasOwn(body, "country_facts") && !Object.hasOwn(body, "country_offsets")) return parsePreviewBody(body);
  const { country_update: update, country_facts: facts, country_offsets: offsets, ...rest } = body as Record<string, unknown>;
  const hasUpdate = Object.hasOwn(body, "country_update");
  const hasFacts = Object.hasOwn(body, "country_facts");
  const hasOffsets = Object.hasOwn(body, "country_offsets");
  const parsedUpdate = hasUpdate ? parseCountryUpdate(update) : null;
  const parsedFacts = hasFacts ? parseCountryFacts(facts) : null;
  const parsedOffsets = hasOffsets ? parseCountryOffsets(offsets) : null;
  if ((hasUpdate && !parsedUpdate) || (hasFacts && !parsedFacts) || (hasOffsets && !parsedOffsets)) return null;
  const result = parsePreviewBody(rest);
  if (!result) return null;
  return {
    ...result,
    ...(parsedUpdate ? { country_update: parsedUpdate } : {}),
    ...(parsedFacts ? { country_facts: parsedFacts } : {}),
    ...(parsedOffsets ? { country_offsets: parsedOffsets } : {}),
  };
}

/** Strict: a non-empty list of exact `{kind, person, amount}` entries (a canonical amount string or null), no repeat, and a boolean `estate_required`. */
function parseCountryOffsets(value: unknown): CountryOffsets | null {
  if (typeof value !== "object" || value === null || Array.isArray(value) || !hasExactKeys(value, ["items", "estate_required"])) return null;
  const { items, estate_required: required } = value as Record<string, unknown>;
  if (!Array.isArray(items) || items.length === 0 || typeof required !== "boolean") return null;
  const seen = new Set<string>();
  const parsed: CountryOffset[] = [];
  for (const item of items as unknown[]) {
    if (typeof item !== "object" || item === null || Array.isArray(item) || !hasExactKeys(item, ["kind", "person", "amount"])) return null;
    const { kind, person, amount } = item as Record<string, unknown>;
    if (!isOffsetKind(kind) || typeof person !== "string" || person === "") return null;
    if (!(amount === null || (typeof amount === "string" && OFFSET_AMOUNT.test(amount)))) return null;
    const key = `${kind}:${person}`;
    if (seen.has(key)) return null;
    seen.add(key);
    parsed.push({ kind, person, amount });
  }
  return { items: parsed, estate_required: required };
}

/** A part of the estate: a reduced fraction above zero and at most one. */
function parseShare(value: unknown): FractionBody | null {
  try {
    const share = parseFraction(value, "share");
    return share.numerator > 0 && share.numerator <= share.denominator ? share : null;
  } catch {
    return null;
  }
}

/** A real calendar day, as the preset contract reads it. */
function isCalendarDate(value: unknown): boolean {
  try {
    isoDate(value, "date");
    return true;
  } catch {
    return false;
  }
}

/** Strict: each entry names a known question, a person or null, the question's own options and a value among them or null.
 * `died_before_law` alone also has a real `date`, and is only ever about the first estate.
 * `child_already_inherited` alone also has a `share`: a reduced fraction above zero and at most one, about a dead child. */
function parseCountryFacts(value: unknown): CountryFact[] | null {
  if (!Array.isArray(value) || value.length === 0) return null;
  const facts: CountryFact[] = [];
  for (const item of value as unknown[]) {
    if (typeof item !== "object" || item === null || Array.isArray(item)) return null;
    const dated = (item as Record<string, unknown>).question === "died_before_law";
    const shared = (item as Record<string, unknown>).question === "child_already_inherited";
    if (!hasExactKeys(item, ["question", "person", "options", "value", ...(dated ? ["date"] : []), ...(shared ? ["share"] : [])])) return null;
    const { question, person, options, value: answer, date, share } = item as Record<string, unknown>;
    if (!isFactQuestion(question) || !(person === null || typeof person === "string")) return null;
    const expected = factOptions(question);
    if (!expected || !Array.isArray(options) || options.length !== expected.length || options.some((option, index) => option !== expected[index])) return null;
    if (answer !== null && !isFactValue(question, answer)) return null;
    if (dated && (person !== null || !isCalendarDate(date))) return null;
    const compared = shared ? parseShare(share) : null;
    if (shared && (person === null || !compared)) return null;
    facts.push({ question, person, options: expected, value: answer as FactValue | null, ...(dated ? { date: date as string } : {}), ...(compared ? { share: compared } : {}) });
  }
  return facts;
}

function parseCountryVersion(value: unknown): CountryVersion | null {
  if (typeof value !== "object" || value === null || !hasExactKeys(value, ["preset_id", "preset_version", "version_label"])) return null;
  const { preset_id, preset_version, version_label } = value as Record<string, unknown>;
  if (typeof version_label !== "string" || version_label === "") return null;
  try {
    parseBasisContract({ kind: "country", preset_id, preset_version });
  } catch {
    return null;
  }
  return { preset_id: preset_id as string, preset_version: preset_version as string, version_label };
}

function parseCountryUpdate(value: unknown): CountryUpdate | null {
  if (typeof value !== "object" || value === null || !hasExactKeys(value, ["pinned", "newer"])) return null;
  const { pinned, newer } = value as Record<string, unknown>;
  const parsedPinned = parseCountryVersion(pinned);
  const parsedNewer = newer === null ? null : parseCountryVersion(newer);
  if (!parsedPinned || (newer !== null && !parsedNewer)) return null;
  return { pinned: parsedPinned, newer: parsedNewer };
}

function parsePreviewBody(body: unknown): PreviewBody | null {
  if (typeof body !== "object" || body === null) return null;
  const value = body as Record<string, unknown>;
  if (value.status === "not_ready") return { status: "not_ready" };
  if (value.status === "choose_school") return parseChoice(value);
  const madhab = value.madhab === null ? null : isMadhabId(value.madhab) ? value.madhab : undefined;
  if (madhab === undefined) return null;
  const basis = parseBasis(value.basis);
  if (!basis || ((basis.deaths || madhab === null) && basis.madhab !== madhab)) return null;
  if (value.status === "unavailable") {
    if (!hasExactKeys(value, ["status", "madhab", "reason", "basis", "presented"])) return null;
    if (typeof value.reason !== "string" || value.reason === "") return null;
    if (value.presented === null) {
      // Only a Country pin the server cannot resolve, or whose law cannot cite a rule the family needs, has no presented result.
      return (value.reason === "preset_unavailable" || value.reason === "citation_missing") && madhab === null && basis.country
        ? { status: "unavailable", madhab: null, reason: value.reason, basis, presented: null }
        : null;
    }
    const presented = parsePresented(value, "unavailable");
    if (!presented) return null;
    // A Country refusal (the law cannot calculate this family) must be for the same pin.
    if (basis.country) {
      const pinned = presented.basis;
      if (madhab !== null || pinned.kind !== "country" || pinned.preset_id !== basis.country.preset_id || pinned.preset_version !== basis.country.preset_version) return null;
    } else if (presented.basis.kind === "country") return null;
    return { status: "unavailable", madhab, reason: value.reason, basis, presented };
  }
  if (value.status !== "available") return null;
  if (basis.country) {
    // A Country answer is a single result with no agreement flag; its PresentedResult must be for the same pin.
    if (madhab !== null || !hasExactKeys(value, ["status", "madhab", "basis", "presented"])) return null;
    const answer = parsePresented(value, "available", basisPeople(basis));
    const pinned = answer?.basis;
    if (!answer || pinned?.kind !== "country" || pinned.preset_id !== basis.country.preset_id || pinned.preset_version !== basis.country.preset_version) return null;
    return { status: "available", madhab: null, basis, presented: answer };
  }
  // Agreement is exactly the answer to a case with no school.
  if ((madhab === null) !== (value.agreement === "all")) return null;
  if (!hasExactKeys(value, madhab === null ? ["status", "madhab", "basis", "agreement", "presented"] : ["status", "madhab", "basis", "presented"])) return null;
  const presented = parsePresented(value, "available", basisPeople(basis));
  if (!presented) return null;
  return madhab === null
    ? { status: "available", madhab, agreement: "all", basis, presented }
    : { status: "available", madhab, basis, presented };
}

/** A `choose_school` body: the rules behind the difference; each school's numbers are in `presented.comparison`. */
function parseChoice(value: Record<string, unknown>): PreviewBody | null {
  if (!hasExactKeys(value, ["status", "basis", "rules", "presented"])) return null;
  const presented = parsePresented(value, "choose_school");
  if (!presented) return null;
  const basis = parseBasis(value.basis);
  if (!basis || basis.madhab !== null) return null;
  const { rules } = value;
  // The list can be empty: the schools may differ in fractions alone, with the same rule tags.
  if (!Array.isArray(rules)) return null;
  const parsedRules: { code: string; label: string }[] = [];
  for (const rule of rules as unknown[]) {
    if (!exact(rule, ["code", "label"]) || !isCode(rule.code) || !isCode(rule.label)) return null;
    parsedRules.push({ code: rule.code, label: rule.label });
  }
  return { status: "choose_school", basis, rules: parsedRules, presented };
}

/**
 * Asks for the shares of the saved case. One attempt, and it never throws: a hung, failed or
 * malformed answer is `failed`. A read, so it needs no token and does not touch the session.
 */
export async function fetchPreview(
  signal: AbortSignal,
  caseId: string,
  options: { timeoutMs?: number; locale?: string; view?: "results" } = {},
): Promise<PreviewResult> {
  const controller = new AbortController();
  // the server labels the proof and the table in the language it is asked for: the page's, not the browser's
  const headers: Record<string, string> = { Accept: "application/json" };
  if (options.locale) headers["Accept-Language"] = options.locale;
  const abort = () => controller.abort();
  const timeout = setTimeout(abort, options.timeoutMs ?? PREVIEW_TIMEOUT_MS);
  signal.addEventListener("abort", abort, { once: true });
  try {
    const response = await fetch(`${PREVIEW_URL}?case_id=${encodeURIComponent(caseId)}${options.view ? `&view=${options.view}` : ""}`, {
      credentials: "same-origin",
      headers,
      signal: controller.signal,
    });
    if (response.status === 429) return { kind: "throttled" };
    if (response.status === 404) return { kind: "gone" };
    if (response.status === 409) return { kind: "replaced" };
    if (!response.ok) return { kind: "failed" };
    const body: unknown = await response.json();
    // `revision` belongs to the response, not to the preview: the strict parsers never see it.
    const { revision: served, ...rest } = typeof body === "object" && body !== null ? (body as Record<string, unknown>) : {};
    const preview = parseServedPreview(typeof body === "object" && body !== null ? rest : body);
    if (!preview) return { kind: "failed" };
    const revision = parseRevision(served);
    return { kind: "preview", preview, ...(revision === null ? {} : { revision }) };
  } catch {
    return { kind: "failed" };
  } finally {
    clearTimeout(timeout);
    signal.removeEventListener("abort", abort);
  }
}

export type DraftReportResult =
  | { kind: "download"; blob: Blob }
  | { kind: "gone" | "replaced" | "unavailable" | "throttled" | "failed" | "timeout" };

/** One bounded, ephemeral server PDF request. Failure leaves the preview untouched. */
export async function downloadDraftReport(
  caseId: string,
  locale: string,
  options: { timeoutMs?: number; signal?: AbortSignal } = {},
): Promise<DraftReportResult> {
  const controller = new AbortController();
  const abort = () => controller.abort();
  options.signal?.addEventListener("abort", abort, { once: true });
  if (options.signal?.aborted) controller.abort();
  let timedOut = false;
  const timeout = setTimeout(() => { timedOut = true; controller.abort(); }, options.timeoutMs ?? 30_000);
  try {
    if (controller.signal.aborted) return { kind: "failed" };
    const response = await fetch(`/api/v1/reports/draft/?case_id=${encodeURIComponent(caseId)}`, {
      credentials: "same-origin",
      cache: "no-store",
      headers: { Accept: "application/pdf", "Accept-Language": locale },
      signal: controller.signal,
    });
    if (response.status === 404) return { kind: "gone" };
    if (response.status === 429) return { kind: "throttled" };
    if (response.status === 503) return { kind: "failed" };
    if (response.status === 409) {
      const body: unknown = await response.json();
      return { kind: typeof body === "object" && body !== null && "status" in body && (body.status === "not_ready" || body.status === "unavailable") ? "unavailable" : "replaced" };
    }
    if (!response.ok || response.headers.get("Content-Type")?.split(";")[0].trim() !== "application/pdf") return { kind: "failed" };
    const blob = await response.blob();
    return blob.size && !controller.signal.aborted ? { kind: "download", blob } : { kind: "failed" };
  } catch {
    return { kind: timedOut ? "timeout" : "failed" };
  } finally {
    clearTimeout(timeout);
    options.signal?.removeEventListener("abort", abort);
  }
}
