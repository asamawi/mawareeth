"use client";

import { useId, useState } from "react";

import type { Messages } from "@/i18n/messages";
import { namesOf } from "@/interview/bequest";
import { buttonClass } from "../interview/form-bits";
import type { BequestView } from "@/interview/preview";

/** Person names, each isolated for its own direction and set apart by a comma. */
export function Names({ ids, labels }: { ids: readonly string[]; labels: Record<string, string> }) {
  const names = namesOf(ids, labels);
  return (
    <>
      {names.map((name, index) => (
        <span key={`${index}:${name}`}>
          {index > 0 && ", "}
          <bdi>{name}</bdi>
        </span>
      ))}
    </>
  );
}

/**
 * The group row of the Obligatory bequest: the label, its fraction and amount, its sources and who receives it. It
 * summarises the beneficiaries' own rows and is never added into a total. Shown only for a positive bequest.
 */
export function BequestGroup({
  bequest,
  labels,
  messages,
}: {
  bequest: BequestView;
  labels: Record<string, string>;
  messages: Messages["interview"];
}) {
  if (!bequest.positive) return null;
  return (
    <div data-bequest-group className="flex flex-col gap-1 rounded-md border border-current/60 p-3">
      <span className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
        <strong>{bequest.label}</strong>
        <span className="flex flex-wrap items-baseline gap-x-3 font-semibold">
          <bdi dir="ltr">{bequest.fraction}</bdi>
          {bequest.amount !== null && <bdi dir="auto">{bequest.amount}</bdi>}
        </span>
      </span>
      {bequest.voluntary !== null && (
        <span data-bequest-voluntary className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
          <span>{bequest.voluntary.label}</span>
          <span className="flex flex-wrap items-baseline gap-x-3">
            <bdi dir="ltr">{bequest.voluntary.fraction}</bdi>
            {bequest.voluntary.amount !== null && <bdi dir="auto">{bequest.voluntary.amount}</bdi>}
          </span>
        </span>
      )}
      <small className="text-muted">
        {bequest.sources.map((source, index) => (
          <span key={index} data-bequest-source className="block">{source}</span>
        ))}
      </small>
      <span>
        {messages.bequest.beneficiaries}: <Names ids={bequest.beneficiaries} labels={labels} />
      </span>
    </div>
  );
}

/** What a beneficiary's row says in words: this is a bequest, not an inheritance. */
export function BeneficiaryNote({ messages }: { messages: Messages["interview"] }) {
  return <small data-bequest-beneficiary className="text-muted">{messages.bequest.beneficiaryNote}</small>;
}

/** The line after the rows: the server's remainder text and its amount. */
export function BequestRemainder({ bequest }: { bequest: BequestView }) {
  return (
    <p data-bequest-remainder>
      {bequest.remainder.text}
      {bequest.remainder.amount !== null && <>{" "}(<bdi dir="auto">{bequest.remainder.amount}</bdi>)</>}
    </p>
  );
}

/** The calculation steps of the Obligatory bequest, each with its persons and its cited sources, behind one keyboard toggle. */
export function BequestSteps({
  bequest,
  labels,
  messages,
}: {
  bequest: BequestView;
  labels: Record<string, string>;
  messages: Messages["interview"];
}) {
  const [open, setOpen] = useState(false);
  const panel = useId();
  return (
    <section aria-labelledby={`${panel}-heading`} data-bequest-steps className="flex flex-col gap-3">
      <h2 id={`${panel}-heading`} className="text-xl font-semibold">{messages.bequest.stepsHeading}</h2>
      <p>{bequest.method}</p>
      <div>
        <button type="button" className={buttonClass} aria-expanded={open} aria-controls={panel} onClick={() => setOpen((value) => !value)}>
          {messages.bequest.stepsToggle}
        </button>
      </div>
      <ol id={panel} hidden={!open} className="flex list-decimal flex-col gap-3 ps-6">
        {bequest.steps.map((step, index) => (
          <li key={`${index}:${step.key}`} data-bequest-step={step.key} className="flex flex-col gap-1">
            <span>{step.text}</span>
            {step.persons.length > 0 && namesOf(step.persons, labels).length > 0 && (
              <span><Names ids={step.persons} labels={labels} /></span>
            )}
            <small className="text-muted">
              {step.sources.map((source, at) => (
                <span key={at} className="block">{messages.bequest.source}: {source}</span>
              ))}
            </small>
          </li>
        ))}
      </ol>
    </section>
  );
}
