"use client";

import { useCallback, useEffect, useRef, useState, type RefObject } from "react";

import { fetchCountryChoices, type Basis, type CountryChoice, type CountryUpdate } from "@/api/case";
import type { Messages } from "@/i18n/messages";
import { directionOf } from "@/i18n/messages";

import { secondaryButton } from "../ui";
import { buttonClass } from "./form-bits";

/** Why a Basis change did not apply; the list stays open and says so. */
export type BasisFailure = "failed" | "throttled" | "unavailable" | "currency_estate" | "estate_too_large" | "currency_offsets" | null;

const COMPARE: Basis = { kind: "compare" };

/** The Basis a case holds: its own, else compare. */
export function heldBasis(basis: Basis | undefined | null): Basis {
  return basis ?? COMPARE;
}

/** Two Bases are the same choice: the same kind, School, or Country version. */
export function sameBasis(a: Basis, b: Basis): boolean {
  if (a.kind !== b.kind) return false;
  if (a.kind === "school" && b.kind === "school") return a.school === b.school;
  if (a.kind === "country" && b.kind === "country") return a.preset_id === b.preset_id && a.preset_version === b.preset_version;
  return true;
}

/**
 * Runs `choose` for a Basis the visitor picked and calls `done` once the case holds it, never before: a refused,
 * offline, unavailable or obsolete answer leaves the list open. A pick the case already holds closes at once.
 */
function useChooseThenClose(held: Basis, failed: BasisFailure, onChoose: (basis: Basis) => void, done: () => void) {
  const awaiting = useRef<Basis | null>(null);
  const finish = useRef(done);
  useEffect(() => { finish.current = done; });
  useEffect(() => {
    if (awaiting.current !== null && sameBasis(awaiting.current, held)) {
      awaiting.current = null;
      finish.current();
    }
  }, [held]);
  useEffect(() => {
    if (failed) awaiting.current = null;
  }, [failed]);
  return useCallback((basis: Basis) => {
    if (sameBasis(basis, held)) {
      awaiting.current = null;
      finish.current();
      return;
    }
    awaiting.current = basis;
    onChoose(basis);
  }, [held, onChoose]);
}

const textButton =
  "inline-flex min-h-11 min-w-11 items-center text-start text-accent underline underline-offset-4 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent";

/** A country's name in the page's Locale (the id's region), else the id: the server sends dates only. */
export function countryName(locale: string, presetId: string): string {
  try {
    return new Intl.DisplayNames([locale], { type: "region" }).of(presetId.toUpperCase()) ?? presetId.toUpperCase();
  } catch {
    return presetId.toUpperCase();
  }
}

const isolate = (value: string) => `⁨${value}⁩`;

/** Fills `{name}` holes with bidi-isolated values. */
export function fill(template: string, values: Record<string, string>): string {
  return template.replace(/\{(\w+)\}/g, (hole, name: string) => (name in values ? isolate(values[name]) : hole));
}

/** The text of a refused or failed Basis change. */
export function basisFailureText(messages: Messages["interview"], failed: BasisFailure): string | null {
  if (failed === "currency_estate") return `${messages.fieldErrors.estate.currency_precision} ${messages.currencyFit}`;
  if (failed === "estate_too_large") return `${messages.fieldErrors.estate.too_large} ${messages.currencyFit}`;
  if (failed === "currency_offsets") return `${messages.fieldErrors.currency.offsets_precision} ${messages.currencyFit}`;
  return failed === "throttled" ? messages.throttled : failed === "unavailable" ? messages.countryLawGone : failed ? messages.failed : null;
}

/**
 * The owner's offer when a newer version of the pinned Country law exists. Declining is doing nothing: there is no
 * dismiss. Accepting asks for the one Basis change to the newer version; a refusal leaves the pin and says so.
 */
export function CountryRecalculate({
  messages,
  locale,
  update,
  saving,
  failed,
  onRecalculate,
}: {
  messages: Messages["interview"];
  locale: string;
  update: CountryUpdate;
  saving: boolean;
  failed: BasisFailure;
  onRecalculate: (basis: Basis) => void;
}) {
  const { pinned, newer } = update;
  if (!newer) return null;
  const failure = basisFailureText(messages, failed);
  return (
    <div data-country-recalculate className="flex flex-col gap-2 rounded-[6px] border border-current/60 p-3">
      <p className="m-0">
        {fill(messages.countryRecalcNotice, { country: countryName(locale, pinned.preset_id), newer: newer.version_label, pinned: pinned.version_label })}
      </p>
      <div>
        <button
          type="button"
          data-country-recalculate-button
          className={buttonClass}
          aria-disabled={saving}
          onClick={() => {
            if (!saving) onRecalculate({ kind: "country", preset_id: newer.preset_id, preset_version: newer.preset_version });
          }}
        >
          {messages.countryRecalculate}
        </button>
      </div>
      {failure && <p role="alert" className="m-0">{failure}</p>}
    </div>
  );
}

/** The quiet "Calculate under a country's law" action. It opens the Country list and holds no state of its own. */
export function CountryLawLink({
  messages,
  onOpen,
  buttonRef,
}: {
  messages: Messages["interview"];
  onOpen: () => void;
  buttonRef?: RefObject<HTMLButtonElement | null>;
}) {
  return (
    <p data-country-law className="m-0">
      <button ref={buttonRef} type="button" data-country-law-link className={textButton} onClick={onOpen}>
        {messages.countryLawLink}
      </button>
    </p>
  );
}

/**
 * The smart-prompt after the shares of a School or compare result: one 44px choice per live Country law that would
 * award an Obligatory bequest, and "Not now". It never takes focus when it appears. Choosing asks the owner to change
 * the Basis; "Not now" asks the owner to store the dismissal and resolves true only once it is stored, and then focus
 * moves to the country-law link that stays. A failed dismissal keeps the prompt with an alert.
 */
export function BequestPrompt({
  messages,
  text,
  choices,
  saving,
  failed,
  onChoose,
  onDismiss,
  dismissFailedAtStart = false,
}: {
  messages: Messages["interview"];
  /** The server's own notice text. */
  text: string | null;
  choices: CountryChoice[];
  saving: boolean;
  failed: BasisFailure;
  onChoose: (basis: Basis) => void;
  onDismiss: () => Promise<boolean>;
  /** Show the dismiss-failure alert from the first render (a refused dismissal that reloaded the page). */
  dismissFailedAtStart?: boolean;
}) {
  const root = useRef<HTMLElement>(null);
  const mounted = useRef(true);
  useEffect(() => {
    mounted.current = true;
    return () => { mounted.current = false; };
  }, []);
  const [picked, setPicked] = useState(false);
  const [busy, setBusy] = useState(false);
  const [dismissFailed, setDismissFailed] = useState(dismissFailedAtStart);
  // The set of laws a stored dismissal hid. A newly qualifying set is a new prompt: an earlier dismissal does not hide it.
  const pins = choices.map((choice) => `${choice.preset_id}@${choice.preset_version}`).join(",");
  const [goneFor, setGoneFor] = useState<string | null>(null);
  if (goneFor === pins) return null;
  const failure = picked ? basisFailureText(messages, failed) : null;
  const dismiss = async () => {
    if (busy || saving) return;
    const scope = root.current?.closest("dialog") ?? document;
    setBusy(true);
    setDismissFailed(false);
    setPicked(false);
    const stored = await onDismiss();
    if (!mounted.current) return;
    setBusy(false);
    if (!stored) {
      setDismissFailed(true);
      return;
    }
    setGoneFor(pins);
    scope.querySelector<HTMLElement>("[data-country-law-link]")?.focus();
  };
  return (
    <section
      ref={root}
      data-bequest-prompt
      aria-label={messages.bequestPromptLabel}
      className="flex flex-col gap-3 rounded-node border border-accent border-s-[5px] bg-accent-soft p-4"
    >
      {text && <p data-notice="obligatory_bequest_prompt" className="m-0">{text}</p>}
      <ul className="m-0 flex list-none flex-col gap-2 p-0">
        {choices.map((choice) => (
          <li key={`${choice.preset_id}@${choice.preset_version}`}>
            <button
              type="button"
              data-bequest-choice
              aria-disabled={saving || busy}
              onClick={() => {
                if (saving || busy) return;
                setPicked(true);
                onChoose({ kind: "country", preset_id: choice.preset_id, preset_version: choice.preset_version });
              }}
              className="flex min-h-11 w-full cursor-pointer flex-wrap items-center gap-2 rounded-lg border border-accent bg-transparent px-3 py-2 text-start text-accent focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent aria-disabled:opacity-60"
            >
              <bdi className="font-semibold">{choice.name}</bdi>
              <small><bdi>{choice.version_label}</bdi></small>
              {choice.beta && (
                <span data-badge-beta className="rounded-full border border-accent bg-accent-soft px-2 text-badge font-semibold text-accent">
                  {messages.countryLawBeta}
                </span>
              )}
            </button>
          </li>
        ))}
      </ul>
      <div>
        <button type="button" data-bequest-dismiss aria-disabled={saving || busy} className={textButton} onClick={() => void dismiss()}>
          {messages.bequestPromptNotNow}
        </button>
      </div>
      {failure && <p role="alert" className="m-0">{failure}</p>}
      {dismissFailed && <p role="alert" className="m-0">{messages.bequestPromptDismissFailed}</p>}
    </section>
  );
}

type Loaded = { kind: "loading" } | { kind: "failed" } | { kind: "choices"; choices: CountryChoice[] };

/**
 * The live Country choices as choice-cards, from the server only. A card is checked when the case is pinned to
 * it; choosing one, or Back, asks the owner to change the Basis. It closes nothing itself.
 */
export function CountryLawList({
  messages,
  locale,
  basis,
  saving,
  failed,
  onChoose,
  headingRef,
}: {
  messages: Messages["interview"];
  locale: string;
  /** The Basis the case holds now: a pinned card is checked. */
  basis: Basis;
  saving: boolean;
  failed: BasisFailure;
  onChoose: (basis: Basis) => void;
  headingRef?: RefObject<HTMLHeadingElement | null>;
}) {
  const [attempt, setAttempt] = useState(0);
  const [loaded, setLoaded] = useState<{ attempt: number; value: Loaded } | null>(null);
  useEffect(() => {
    const own = new AbortController();
    void fetchCountryChoices(own.signal, { locale }).then((result) => {
      if (!own.signal.aborted) setLoaded({ attempt, value: result });
    });
    return () => own.abort();
  }, [attempt, locale]);
  const current: Loaded = loaded && loaded.attempt === attempt ? loaded.value : { kind: "loading" };
  const choices = current.kind === "choices" ? current.choices : [];
  const failure = basisFailureText(messages, failed);

  return (
    <div data-country-law-list className="flex flex-col gap-3">
      <h3 ref={headingRef} tabIndex={-1} className="text-lg font-semibold outline-none">
        {messages.countryLawHeading}
      </h3>
      {current.kind === "loading" && <p role="status">{messages.countryLawLoading}</p>}
      {current.kind === "failed" && (
        <>
          <p role="alert">{messages.countryLawLoadFailed}</p>
          <div>
            <button type="button" className={buttonClass} onClick={() => setAttempt((count) => count + 1)}>
              {messages.retry}
            </button>
          </div>
        </>
      )}
      {current.kind === "choices" && choices.length === 0 && <p>{messages.countryLawNone}</p>}
      {choices.length > 0 && (
        <ul className="flex flex-col gap-3">
          {choices.map((choice) => {
            const checked = basis.kind === "country" && basis.preset_id === choice.preset_id && basis.preset_version === choice.preset_version;
            return (
              <li key={`${choice.preset_id}@${choice.preset_version}`}>
                <button
                  type="button"
                  data-country-choice
                  aria-pressed={checked}
                  aria-disabled={saving}
                  onClick={() => {
                    if (!saving) onChoose({ kind: "country", preset_id: choice.preset_id, preset_version: choice.preset_version });
                  }}
                  className={`flex min-h-11 w-full cursor-pointer flex-col items-start gap-1 rounded-lg border-2 p-3 text-start focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent aria-disabled:opacity-60 ${checked ? "border-accent bg-accent-soft" : "border-line"}`}
                >
                  <span className="flex flex-wrap items-center gap-2">
                    <bdi className="font-semibold">{choice.name}</bdi>
                    {choice.beta && (
                      <span data-badge-beta className="rounded-full border border-accent bg-accent-soft px-2 text-badge font-semibold text-accent">
                        {messages.countryLawBeta}
                      </span>
                    )}
                  </span>
                  <small className="text-muted"><bdi>{choice.version_label}</bdi></small>
                </button>
              </li>
            );
          })}
        </ul>
      )}
      {choices.some((choice) => choice.beta) && (
        <p data-notice="country_beta" className="rounded-[6px] border border-current/60 p-3">{messages.countryLawBetaNote}</p>
      )}
      {failure && <p role="alert">{failure}</p>}
      <div>
        <button type="button" data-country-law-back className={secondaryButton} aria-disabled={saving} onClick={() => { if (!saving) onChoose(COMPARE); }}>
          {messages.countryLawBack}
        </button>
      </div>
    </div>
  );
}

/**
 * The link and its list for a place with no sheet of its own (the in-flow preview and Full results): the link
 * opens one `<dialog>` that holds the list. Escape or Close returns focus to the link; the list closes when the
 * case holds the chosen Basis.
 */
export function CountryLawHost({
  messages,
  locale,
  basis,
  saving = false,
  failed = null,
  onChooseBasis,
}: {
  messages: Messages["interview"];
  locale: string;
  basis: Basis | undefined | null;
  saving?: boolean;
  failed?: BasisFailure;
  onChooseBasis: (basis: Basis) => void;
}) {
  const [open, setOpen] = useState(false);
  const link = useRef<HTMLButtonElement>(null);
  const dialog = useRef<HTMLDialogElement>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  const wasOpen = useRef(false);
  const close = useCallback(() => setOpen(false), []);
  const held = heldBasis(basis);
  const choose = useChooseThenClose(held, failed, onChooseBasis, close);

  useEffect(() => {
    const modal = dialog.current;
    if (open) {
      if (modal && !modal.open) modal.showModal();
      heading.current?.focus();
      wasOpen.current = true;
    } else {
      if (modal?.open) modal.close();
      if (wasOpen.current) {
        wasOpen.current = false;
        link.current?.focus();
      }
    }
  }, [open]);

  return (
    <>
      <CountryLawLink messages={messages} onOpen={() => setOpen(true)} buttonRef={link} />
      <dialog
        ref={dialog}
        aria-labelledby="country-law-heading"
        data-country-law-dialog
        dir={directionOf(locale)}
        // Escape and the native close both end here; the effect above restores focus to the link.
        onClose={() => setOpen(false)}
        onClick={(event) => { if (event.target === event.currentTarget) setOpen(false); }}
        className="m-auto max-h-[85dvh] w-full max-w-md flex-col overflow-y-auto rounded-lg border border-muted bg-background p-6 text-foreground backdrop:bg-scrim open:flex"
      >
        {open && (
          <div className="flex flex-col gap-3">
            <div className="flex items-center justify-between gap-3">
              <h2 id="country-law-heading" className="text-lg font-semibold">{messages.countryLawLink}</h2>
              <button type="button" className={buttonClass} onClick={() => setOpen(false)}>{messages.editClose}</button>
            </div>
            <CountryLawList messages={messages} locale={locale} basis={held} saving={saving} failed={failed} onChoose={choose} headingRef={heading} />
          </div>
        )}
      </dialog>
    </>
  );
}

/** The sheet's own use of the list: the same list and close rule, with the opener's `onClose` supplied by the sheet. */
export function useSheetCountryChoice(
  basis: Basis | undefined | null,
  failed: BasisFailure,
  onChooseBasis: ((basis: Basis) => void) | undefined,
  close: () => void,
) {
  const noop = useCallback(() => {}, []);
  return useChooseThenClose(heldBasis(basis), failed, onChooseBasis ?? noop, close);
}
