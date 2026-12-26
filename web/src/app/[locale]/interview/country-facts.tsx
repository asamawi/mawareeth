"use client";

import { useState } from "react";

import type { CountryFact, CountryOffset, FactQuestion, FactValue } from "@/api/case";
import type { Messages } from "@/i18n/messages";
import type { OffsetFault, OffsetInput } from "@/interview/flow";

import { basisFailureText, fill, type BasisFailure } from "./country-law";

/** Stands for a person with no name or relationship to show: a raw id is never printed. */
const NO_NAME = "\u2014";

/** What the visitor chose: `value` is null only for clearing, which these controls never do. `date` is the one the question named. */
export type FactAnswer = { question: FactQuestion; person: string | null; value: FactValue | null; date?: string };

/** The offsets a view asks: each gift and voluntary bequest with its stored amount, and whether the estate amount is missing. */
export type OffsetsView = { items: CountryOffset[]; estateRequired: boolean };

/** The facts one view asks, with the names of the people whose estates they are about. `offsets` are the gifts and voluntary bequests of the first estate. */
export type FactsView = { items: CountryFact[]; labels: Record<string, string>; offsets?: OffsetsView;
  /** The case's currency code when it is not the legacy SAR: the amount label then names it (the stored text keeps no currency). */
  currency?: string;
  /** The pinned Country's preset id: some questions have that Country's own wording. */
  country?: string;
};

/** A question about a child who died before the deceased, whose own estate is never divided here. */
function isChildQuestion(question: FactQuestion): boolean {
  return question.startsWith("child_");
}

function optionLabel(messages: Messages["interview"]["countryFacts"], fact: CountryFact, option: FactValue): string {
  if (fact.question === "sect") return messages.sect[option as keyof typeof messages.sect];
  if (fact.question === "religion") return messages.religion[option as keyof typeof messages.religion];
  return option === true ? messages.yes : messages.no;
}

/** A YYYY-MM-DD day written out in the Locale: Gregorian, Western digits, and no time zone to move it. */
function longDate(locale: string, date: string): string {
  return new Intl.DateTimeFormat(locale, { day: "numeric", month: "long", year: "numeric", timeZone: "UTC", calendar: "gregory", numberingSystem: "latn" })
    .format(new Date(`${date}T00:00:00Z`));
}

function legendText(messages: Messages["interview"]["countryFacts"], locale: string, fact: CountryFact, name: string, country?: string): string {
  const text = (country === undefined ? undefined : messages.countryLegends[country]?.[fact.question]) ?? messages.legends[fact.question];
  if (fact.date !== undefined) return fill(text, { date: longDate(locale, fact.date) });
  // The fill isolates each value, so a fraction of digits reads left to right inside Arabic and Urdu.
  if (fact.share !== undefined) return fill(text, { name, share: `${fact.share.numerator}/${fact.share.denominator}` });
  return fact.person === null ? text : fill(text, { name });
}

/**
 * The questions the pinned Country's law needs answered, one radio group per question. A later estate's questions sit
 * under a heading naming that person, and so do the questions about a child who died before the deceased. Choosing an option asks the owner to store the answer (`onAnswer`); the radios
 * show what the server holds, so a refused or stale write never looks saved. Owners only: a shared or received view
 * never mounts this.
 */
export function CountryFacts({
  messages,
  locale,
  facts,
  saving,
  failed,
  onAnswer,
  onOffset,
  offsetFault = null,
}: {
  messages: Messages["interview"];
  /** The page's Locale: the date a question names is written its way. */
  locale: string;
  facts: FactsView;
  saving: boolean;
  failed: BasisFailure;
  onAnswer: (answer: FactAnswer) => void;
  /** Stores a gift or voluntary-bequest amount; without it the offsets are not drawn. */
  onOffset?: (offset: OffsetInput) => void;
  /** The server's refusal of the last offset: shown beside that fact, with the text kept. */
  offsetFault?: OffsetFault | null;
}) {
  const text = messages.countryFacts;
  const failure = basisFailureText(messages, failed);
  const nameOf = (person: string) => facts.labels[person] ?? NO_NAME;
  const groups: { person: string | null; items: CountryFact[] }[] = [];
  for (const fact of facts.items) {
    const group = groups.find((entry) => entry.person === fact.person);
    if (group) group.items.push(fact);
    else groups.push({ person: fact.person, items: [fact] });
  }
  return (
    <section data-country-facts aria-labelledby={facts.items.length > 0 ? "country-facts-heading" : undefined} aria-label={facts.items.length > 0 ? undefined : text.offsets.heading} className="flex flex-col gap-4">
      {facts.items.length > 0 && <h4 id="country-facts-heading" className="font-semibold">{text.heading}</h4>}
      {groups.map((group) => (
        <div key={group.person ?? "root"} data-country-facts-estate={group.person ?? "root"} className="flex flex-col gap-4">
          {group.person !== null && (
            <h5 className="font-semibold">{isChildQuestion(group.items[0].question) ? nameOf(group.person) : fill(text.estateHeading, { name: nameOf(group.person) })}</h5>
          )}
          {group.items.map((fact) => {
            const name = `fact-${fact.question}-${fact.person ?? "root"}`;
            return (
              <fieldset key={name} data-fact={fact.question} data-fact-person={fact.person ?? ""} aria-disabled={saving} className="m-0 flex min-w-0 flex-col gap-2 border-0 p-0">
                <legend className="mb-2 font-medium">{legendText(text, locale, fact, fact.person === null ? NO_NAME : nameOf(fact.person), facts.country)}</legend>
                <div className="flex flex-wrap gap-3">
                  {fact.options.map((option) => (
                    <label
                      key={String(option)}
                      className="flex min-h-11 min-w-11 cursor-pointer items-center gap-3 rounded-lg border-2 border-current/60 px-4 py-2 has-checked:border-current has-checked:bg-current/10 has-checked:shadow-[inset_0_0_0_1px_currentColor] has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-current"
                    >
                      <input
                        type="radio"
                        name={name}
                        value={String(option)}
                        checked={fact.value === option}
                        aria-disabled={saving}
                        onChange={() => {
                          if (!saving && fact.value !== option) onAnswer({ question: fact.question, person: fact.person, value: option, ...(fact.date !== undefined ? { date: fact.date } : {}) });
                        }}
                        className="size-5 shrink-0 accent-current"
                      />
                      <span>{optionLabel(text, fact, option)}</span>
                    </label>
                  ))}
                </div>
              </fieldset>
            );
          })}
        </div>
      ))}
      {facts.offsets && onOffset && (
        <CountryOffsets messages={messages} offsets={facts.offsets} labels={facts.labels} currency={facts.currency} saving={saving} fault={offsetFault} onOffset={onOffset} />
      )}
      {failure && <p role="alert">{failure}</p>}
    </section>
  );
}

const radioClass =
  "flex min-h-11 min-w-11 cursor-pointer items-center gap-3 rounded-lg border-2 border-current/60 px-4 py-2 has-checked:border-current has-checked:bg-current/10 has-checked:shadow-[inset_0_0_0_1px_currentColor] has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-current";

function isNonzero(amount: string | null): amount is string {
  return amount !== null && amount !== "0";
}

/**
 * The gifts and voluntary bequests the pinned law sets against a bequest, one group per person and one fieldset per
 * fact. "None" stores "0" (a confirmed none); "An amount" reveals a field and Save. A fact with no stored amount is
 * unknown: neither radio is checked. The radios show what the server holds; the typed text stays where it is when a
 * save is refused, and the refusal is read through the field's `aria-describedby`.
 */
function CountryOffsets({
  messages,
  offsets,
  labels,
  currency,
  saving,
  fault,
  onOffset,
}: {
  messages: Messages["interview"];
  offsets: OffsetsView;
  labels: Record<string, string>;
  currency?: string;
  saving: boolean;
  fault: OffsetFault | null;
  onOffset: (offset: OffsetInput) => void;
}) {
  const text = messages.countryFacts.offsets;
  // What the visitor typed, and which facts they opened for an amount, by fact; only the server's save changes the radios.
  const [typed, setTyped] = useState<Record<string, string>>({});
  const [opened, setOpened] = useState<Record<string, boolean>>({});
  const groups: { person: string; items: CountryOffset[] }[] = [];
  for (const item of offsets.items) {
    const group = groups.find((entry) => entry.person === item.person);
    if (group) group.items.push(item);
    else groups.push({ person: item.person, items: [item] });
  }
  const faultText = (code: string) => (code in text.errors ? text.errors[code as keyof typeof text.errors] : text.errors.generic);
  return (
    <div data-country-offsets className="flex flex-col gap-4">
      <h5 className="font-semibold">{text.heading}</h5>
      <p data-offsets-note>{text.estateNote}</p>
      {offsets.estateRequired && <p data-offsets-estate-required role="status">{text.estateRequired}</p>}
      {groups.map((group) => {
        const name = labels[group.person] ?? NO_NAME;
        return (
          <div key={group.person} data-offsets-person={group.person} className="flex flex-col gap-4">
            <h6 className="font-semibold">{name}</h6>
            {group.items.map((item) => {
              const key = `${item.kind}-${item.person}`;
              const own = fault !== null && fault.kind === item.kind && fault.person === item.person ? fault : null;
              const open = isNonzero(item.amount) || opened[key] === true || own !== null;
              // The radios follow the server; a pending choice shows only while nothing has been refused or stored.
              const amountChecked = isNonzero(item.amount) || (opened[key] === true && own === null && item.amount === null);
              const noneChecked = item.amount === "0";
              const value = typed[key] ?? (isNonzero(item.amount) ? item.amount : "");
              const radio = `offset-${key}`;
              const errorId = `${radio}-error`;
              const save = () => onOffset({ kind: item.kind, person: item.person, amount: value.trim() });
              return (
                <fieldset key={key} data-offset={item.kind} data-offset-person={item.person} aria-disabled={saving} className="m-0 flex min-w-0 flex-col gap-2 border-0 p-0">
                  <legend className="mb-2 font-medium">{fill(item.kind === "gift" ? text.legendGift : text.legendBequest, { name })}</legend>
                  <div className="flex flex-wrap gap-3">
                    <label className={radioClass}>
                      <input
                        type="radio"
                        name={radio}
                        value="none"
                        checked={noneChecked}
                        aria-disabled={saving}
                        onChange={() => {
                          if (saving || noneChecked) return;
                          setOpened((was) => ({ ...was, [key]: false }));
                          setTyped((was) => {
                            const { [key]: _gone, ...rest } = was;
                            return rest;
                          });
                          onOffset({ kind: item.kind, person: item.person, amount: "0" });
                        }}
                        className="size-5 shrink-0 accent-current"
                      />
                      <span>{text.none}</span>
                    </label>
                    <label className={radioClass}>
                      <input
                        type="radio"
                        name={radio}
                        value="amount"
                        checked={amountChecked}
                        aria-disabled={saving}
                        onChange={() => {
                          if (!saving) setOpened((was) => ({ ...was, [key]: true }));
                        }}
                        className="size-5 shrink-0 accent-current"
                      />
                      <span>{text.amount}</span>
                    </label>
                  </div>
                  {open && (
                    <div className="flex flex-wrap items-start gap-3">
                      <div className="flex min-w-0 flex-col gap-1">
                        <label htmlFor={`${radio}-amount`} className="font-medium">{currency ? fill(text.amountLabelCurrency, { currency }) : text.amountLabel}</label>
                        <input
                          id={`${radio}-amount`}
                          type="text"
                          inputMode="decimal"
                          autoComplete="off"
                          dir="ltr"
                          value={value}
                          readOnly={saving}
                          aria-invalid={own !== null ? true : undefined}
                          aria-describedby={own !== null ? errorId : undefined}
                          onChange={(event) => {
                            const next = event.target.value;
                            if (!saving) setTyped((was) => ({ ...was, [key]: next }));
                          }}
                          onKeyDown={(event) => {
                            if (event.key === "Enter" && !saving) {
                              event.preventDefault();
                              save();
                            }
                          }}
                          className="min-h-11 min-w-0 rounded-lg border-2 border-current/60 bg-transparent px-3 py-2 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-current"
                        />
                        {own !== null && <p id={errorId} data-offset-error>{faultText(own.code)}</p>}
                      </div>
                      <button
                        type="button"
                        aria-disabled={saving}
                        onClick={() => {
                          if (!saving) save();
                        }}
                        className="min-h-11 min-w-11 cursor-pointer self-end rounded-lg border-2 border-current px-4 py-2 font-medium focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-current"
                      >
                        {text.save}
                      </button>
                    </div>
                  )}
                </fieldset>
              );
            })}
          </div>
        );
      })}
    </div>
  );
}
