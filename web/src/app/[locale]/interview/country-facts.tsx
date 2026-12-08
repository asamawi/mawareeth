"use client";

import type { CountryFact, FactQuestion, FactValue } from "@/api/case";
import type { Messages } from "@/i18n/messages";

import { basisFailureText, fill, type BasisFailure } from "./country-law";

/** What the visitor chose: `value` is null only for clearing, which these controls never do. */
export type FactAnswer = { question: FactQuestion; person: string | null; value: FactValue | null };

/** The facts one view asks, with the names of the people whose estates they are about. */
export type FactsView = { items: CountryFact[]; labels: Record<string, string> };

function optionLabel(messages: Messages["interview"]["countryFacts"], fact: CountryFact, option: FactValue): string {
  if (fact.question === "sect") return messages.sect[option as keyof typeof messages.sect];
  return option === true ? messages.yes : messages.no;
}

/**
 * The questions the pinned Country's law needs answered, one radio group per question. A later estate's questions sit
 * under a heading naming that person. Choosing an option asks the owner to store the answer (`onAnswer`); the radios
 * show what the server holds, so a refused or stale write never looks saved. Owners only: a shared or received view
 * never mounts this.
 */
export function CountryFacts({
  messages,
  facts,
  saving,
  failed,
  onAnswer,
}: {
  messages: Messages["interview"];
  facts: FactsView;
  saving: boolean;
  failed: BasisFailure;
  onAnswer: (answer: FactAnswer) => void;
}) {
  const text = messages.countryFacts;
  const failure = basisFailureText(messages, failed);
  const groups: { person: string | null; items: CountryFact[] }[] = [];
  for (const fact of facts.items) {
    const group = groups.find((entry) => entry.person === fact.person);
    if (group) group.items.push(fact);
    else groups.push({ person: fact.person, items: [fact] });
  }
  return (
    <section data-country-facts aria-labelledby="country-facts-heading" className="flex flex-col gap-4">
      <h4 id="country-facts-heading" className="font-semibold">{text.heading}</h4>
      {groups.map((group) => (
        <div key={group.person ?? "root"} data-country-facts-estate={group.person ?? "root"} className="flex flex-col gap-4">
          {group.person !== null && (
            <h5 className="font-semibold">{fill(text.estateHeading, { name: facts.labels[group.person] ?? group.person })}</h5>
          )}
          {group.items.map((fact) => {
            const name = `fact-${fact.question}-${fact.person ?? "root"}`;
            return (
              <fieldset key={name} data-fact={fact.question} data-fact-person={fact.person ?? ""} aria-disabled={saving} className="m-0 flex min-w-0 flex-col gap-2 border-0 p-0">
                <legend className="mb-2 font-medium">{text.legends[fact.question]}</legend>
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
                          if (!saving && fact.value !== option) onAnswer({ question: fact.question, person: fact.person, value: option });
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
      {failure && <p role="alert">{failure}</p>}
    </section>
  );
}
