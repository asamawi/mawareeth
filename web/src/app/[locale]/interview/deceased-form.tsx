"use client";

import { useState, type FormEvent } from "react";

import type { CurrencyOption } from "@/api/case";
import type { Messages } from "@/i18n/messages";
import type { DeceasedValues, Errors } from "@/interview/answers";
import type { Notice } from "@/interview/flow";

import { buttonClass, errorText, FieldError, FormError, inputClass, SaveNotice } from "./form-bits";

type Props = {
  messages: Messages["interview"];
  /** What the form starts with: the stored deceased, or what the visitor had typed. */
  initial: DeceasedValues;
  errors: Errors | null;
  notice: Notice | null;
  saving: boolean;
  /** An existing deceased is being corrected, so cancelling is possible. */
  editing: boolean;
  onChange: (values: DeceasedValues, field: string) => void;
  onBlur: (field: string, values: DeceasedValues) => void;
  onSubmit: (values: DeceasedValues) => void;
  onCancel: () => void;
  /** The pinned law asks offsets: say that the estate amount is not reduced by the bequests it sets aside itself. */
  offsetsNote?: boolean;
  /** The server's list of offered currencies, present only when it offers the chooser (the feature is on). */
  currencyOptions?: CurrencyOption[];
  /** The currency the server resolved for the case: shown selected until the visitor picks one. */
  currentCurrency?: string;
  /** True once a currency was chosen: there is then no automatic option. While false, the shown one is the default. */
  currentExplicit?: boolean;
};

export function DeceasedForm({
  messages,
  initial,
  errors,
  notice,
  saving,
  editing,
  onChange,
  onBlur,
  onSubmit,
  onCancel,
  offsetsNote = false,
  currencyOptions,
  currentCurrency,
  currentExplicit = false,
}: Props) {
  const [values, setValues] = useState(initial);
  const genderError = errorText(messages, "gender", errors);
  const estateError = errorText(messages, "estate", errors);
  const currencyError = errorText(messages, "currency", errors);
  const chooser = currencyOptions !== undefined && currencyOptions.length > 0;
  // While the currency is implicit, a first "Automatic" option stands for the default, so that choosing the very
  // code the default shows is still a change (a native select emits none for the option already selected).
  const automatic = chooser && !currentExplicit;
  const automaticLabel = currencyOptions?.find((option) => option.code === currentCurrency)?.label ?? currentCurrency ?? "";

  function change(field: keyof DeceasedValues, value: string) {
    // Read-only while saving: what is typed now would be wiped when the save finishes.
    if (saving) return;
    const next = { ...values, [field]: value };
    setValues(next);
    onChange(next, field);
    // A currency with other decimals can make the estate typed so far invalid (or valid again).
    if (field === "currency") onBlur("estate", next);
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!saving) onSubmit(values);
  }

  return (
    <form onSubmit={submit} noValidate className="mx-auto flex w-full max-w-xl flex-col gap-4">
      <h3 className="text-lg font-semibold">{messages.deceasedHeading}</h3>

      <fieldset
        role="radiogroup"
        aria-required="true"
        aria-invalid={genderError !== null}
        aria-describedby="deceased-gender-error"
        // Validation on leaving the group, not on moving between its radios.
        onBlur={(event) => {
          if (!event.currentTarget.contains(event.relatedTarget)) onBlur("gender", values);
        }}
        className="flex flex-col gap-2"
      >
        <legend className="mb-2 font-medium">{messages.genderLegend}</legend>
        <div className="flex flex-wrap gap-3">
          {(["male", "female"] as const).map((gender) => (
            <label
              key={gender}
              className="flex cursor-pointer items-center gap-3 rounded-lg border-2 border-current/60 px-4 py-3 has-checked:border-current has-checked:bg-current/10 has-checked:shadow-[inset_0_0_0_1px_currentColor] has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-current"
            >
              <input
                type="radio"
                name="gender"
                value={gender}
                checked={values.gender === gender}
                data-focus={gender === "male" ? "gender" : undefined}
                onChange={() => change("gender", gender)}
                className="size-5 shrink-0 accent-current"
              />
              <span>{gender === "male" ? messages.genderMale : messages.genderFemale}</span>
            </label>
          ))}
        </div>
        <FieldError id="deceased-gender-error" text={genderError} />
      </fieldset>

      <div className="flex flex-wrap items-start gap-4">
        <div className="flex min-w-48 flex-1 flex-col gap-1">
          <label htmlFor="deceased-estate" className="font-medium">
            {messages.estateLabel}
          </label>
          <input
            id="deceased-estate"
            name="estate"
            type="text"
            inputMode="decimal"
            autoComplete="off"
            dir="auto"
            value={values.estate}
            readOnly={saving}
            data-focus="estate"
            aria-invalid={estateError !== null}
            aria-describedby={`deceased-estate-hint${offsetsNote ? " deceased-estate-offsets-note" : ""} deceased-estate-error`}
            onChange={(event) => change("estate", event.target.value)}
            onBlur={() => onBlur("estate", values)}
            className={inputClass}
          />
          <p id="deceased-estate-hint" className="text-sm">
            {messages.estateHint}
          </p>
          {offsetsNote && <p id="deceased-estate-offsets-note" data-offsets-note className="text-sm">{messages.countryFacts.offsets.estateNote}</p>}
          <FieldError id="deceased-estate-error" text={estateError} />
        </div>

        {chooser && (
          <div className="flex min-w-48 flex-col gap-1">
            <label htmlFor="deceased-currency" className="font-medium">
              {messages.currencyLabel}
            </label>
            <select
              id="deceased-currency"
              name="currency"
              value={values.currency ?? (automatic ? "" : (currentCurrency ?? ""))}
              disabled={saving}
              data-focus="currency"
              aria-invalid={currencyError !== null}
              aria-describedby="deceased-currency-hint deceased-currency-error"
              onChange={(event) => change("currency", event.target.value)}
              className={inputClass}
            >
              {automatic && <option value="">{messages.currencyAutomatic.replace("{label}", automaticLabel)}</option>}
              {currencyOptions.map((option) => (
                <option key={option.code} value={option.code}>
                  {option.label}
                </option>
              ))}
            </select>
            <p id="deceased-currency-hint" className="text-sm">
              {messages.currencyHint}
            </p>
            <FieldError id="deceased-currency-error" text={currencyError} />
          </div>
        )}
      </div>

      <FormError messages={messages} errors={errors} fields={["gender", "estate", "currency"]} />
      <SaveNotice messages={messages} notice={notice} saving={saving} />

      <div className="flex flex-wrap gap-3">
        <button type="submit" className={buttonClass} aria-disabled={saving}>
          {messages.deceasedSave}
        </button>
        {editing && (
          <button
            type="button"
            className={buttonClass}
            aria-disabled={saving}
            onClick={() => {
              if (!saving) onCancel();
            }}
          >
            {messages.deceasedCancel}
          </button>
        )}
      </div>
    </form>
  );
}
