"use client";

import Link from "next/link";
import { useCallback, useEffect, useId, useMemo, useRef, useState } from "react";

import { caseBasis, currencyFault, dismissBequestPrompt, downloadDraftReport, fetchCase, fetchPreview, setAnswer, setBasis, setMadhab, setOffset, type Basis, type Case, type CountryFact, type CountryOffsets, type CountryUpdate, type DraftReportResult, type PreviewResult, type SunniId, type Preview } from "@/api/case";
import type { Messages } from "@/i18n/messages";
import { bequestLabels } from "@/interview/bequest";
import { breadcrumb, layersOf, rowLabels } from "@/interview/layers";
import { previewForCase, previewReady } from "@/interview/preview";
import { evidenceNotes, relationsOf, tableOf, tableView } from "@/interview/table";
import {
  isLayeredPreview,
  presentationOf,
  resultEntries,
  resultsState,
  type AvailablePreview,
  type ChoosePreview,
  type ResultEntry,
} from "@/interview/results";

import { estateModel } from "@/interview/tree";
import { FamilyTree } from "../interview/family-tree";
import { crumbTextOf } from "../interview/death-breadcrumb";
import { LocaleBeta } from "../locale-beta";
import { useNoticeTexts } from "@/interview/notice-context";
import { noticeText, servedCivilLawNotice, servedLocaleBetaNotice, suppliedFactsText } from "@/interview/notices";
import { buttonClass } from "../interview/form-bits";
import { primaryButton } from "../ui";
import { RelationshipText } from "../interview/relationship-text";
import { useOnline } from "../interview/online";
import { CountryFacts, type FactAnswer } from "../interview/country-facts";
import type { OffsetFault, OffsetInput } from "@/interview/flow";
import { BequestPrompt, CountryLawHost, CountryRecalculate, type BasisFailure } from "../interview/country-law";
import { SchoolChoice } from "../interview/school-choice";
import { AuthGate } from "./auth-gate";
import { nextSeq } from "./auth-gate-state";
import { BeneficiaryNote, BequestGroup, BequestRemainder, BequestSteps } from "./bequest";
import { InheritanceTable, ProofList } from "./inheritance-table";

type Loaded =
  | { kind: "case"; kase: Case | null; outcome: PreviewResult | null }
  | { kind: "failed" };

const linkClass = "underline underline-offset-4";

/** Where focus goes after a reload: an answered fact's or offset's control, or (`link`) the country-law link. */
type Refocus = { question: string; person: string | null; kind?: string; link?: boolean; dismissConflict?: boolean };

/**
 * The full results of the session case: every heir's share with its derivation, the calculation
 * steps and the family tree. It loads once on mount and offers retry; it never polls. Numbers and
 * proof are the server's, shown only while the preview matches the loaded case.
 */
export function ResultsView({ messages, locale }: { messages: Messages; locale: string }) {
  const notices = useNoticeTexts();
  const [attempt, setAttempt] = useState(0);
  const [loaded, setLoaded] = useState<{ attempt: number; value: Loaded } | null>(null);
  const text = messages.results;

  useEffect(() => {
    const own = new AbortController();
    void (async () => {
      let value: Loaded;
      try {
        const kase = await fetchCase(own.signal);
        let outcome: PreviewResult | null = null;
        if (kase !== null && previewReady(kase)) {
          outcome = previewForCase(kase, await fetchPreview(own.signal, kase.id, { locale, view: "results" }));
        }
        value = { kind: "case", kase, outcome };
      } catch {
        value = { kind: "failed" };
      }
      if (!own.signal.aborted) setLoaded({ attempt, value });
    })();
    return () => own.abort();
  }, [attempt, locale]);

  const current = loaded && loaded.attempt === attempt ? loaded.value : null;
  const interview = messages.interview;
  // Stable, so the gate's save and share callbacks are not rebuilt on every render.
  // A dismissal that lost to a newer revision: the refreshed prompt keeps its alert (nothing was stored).
  const [dismissConflict, setDismissConflict] = useState(false);
  const reload = useCallback(() => {
    setDismissConflict(false);
    setAttempt((count) => count + 1);
  }, []);
  // The question just answered: after the reload, focus returns to its radio so a keyboard visitor keeps their place.
  const refocus = useRef<Refocus | null>(null);
  const reloadAfter = useCallback((focus?: Refocus) => {
    refocus.current = focus?.dismissConflict ? null : focus ?? null;
    setDismissConflict(focus?.dismissConflict === true);
    setAttempt((count) => count + 1);
  }, []);
  useEffect(() => {
    const target = refocus.current;
    if (current === null || !target) return;
    refocus.current = null;
    if (target.link) {
      document.querySelector<HTMLElement>("[data-country-law-link]")?.focus();
      return;
    }
    // An offset names its fact by kind and person; a fact question by question and estate.
    const group = target.kind
      ? document.querySelector(`[data-offset="${target.kind}"][data-offset-person="${target.person ?? ""}"]`)
      : document.querySelector(`[data-fact="${target.question}"][data-fact-person="${target.person ?? ""}"]`);
    group?.querySelector<HTMLInputElement>("input:checked, input")?.focus();
  }, [current]);
  const back = (
    <p>
      <Link href={`/${locale}/interview/`} prefetch={false} className={linkClass}>
        {text.backToInterview}
      </Link>
    </p>
  );

  if (current === null) {
    return (
      <div data-js-only className="mx-auto flex w-full max-w-xl flex-col gap-3">
        <p role="status">{text.loading}</p>
      </div>
    );
  }
  const render = (state: Parameters<typeof presentationOf>[0], extra?: React.ReactNode) => {
    const presentation = presentationOf(state);
    const reasons = interview.previewReasons as Record<string, string | undefined>;
    const lines = presentation.texts
      .map((ref) => (ref.from === "results" ? text[ref.key] : ref.from === "interview" ? interview[ref.key] : ref.from === "text" ? ref.text : reasons[ref.key]))
      .filter((line): line is string => line !== undefined);
    return (
      <div className="mx-auto flex w-full max-w-xl flex-col gap-3">
        {lines.map((line, index) => (
          <p key={index} role={presentation.alert && index === 0 ? "alert" : undefined}>
            {line}
          </p>
        ))}
        {presentation.retry && (
          <div>
            <button type="button" className={buttonClass} onClick={() => setAttempt((count) => count + 1)}>
              {state.kind === "load_failed" ? text.loadRetry : interview.previewRetry}
            </button>
          </div>
        )}
        {extra}
      </div>
    );
  };
  if (current.kind === "failed") return render({ kind: "load_failed" }, back);

  const { kase, outcome } = current;
  const state = resultsState(kase, outcome);
  const refused = outcome?.kind === "preview" && outcome.preview.status === "unavailable" ? outcome.preview : null;
  const refusedDisclaimer = refused && noticeText(refused.presented ?? undefined, "disclaimer", notices);
  // The link is offered in every state that has a case to change, except one with no live case behind it.
  const countryLaw =
    kase !== null && state.kind !== "empty" && state.kind !== "loading" && !(state.kind === "error" && state.error === "gone") ? (
      <ResultsCountryLaw key={kase.id} messages={messages} locale={locale} kase={kase} update={state.kind === "unavailable" ? state.update : undefined} facts={state.kind === "unavailable" ? state.facts : undefined} offsets={state.kind === "unavailable" ? state.offsets : undefined} onChanged={reloadAfter} />
    ) : null;

  if (state.kind === "available" && kase !== null) {
    return (
      <Available
        messages={messages}
        locale={locale}
        kase={kase}
        preview={state.preview}
        back={back}
        onSchoolRequired={reload}
        onReplaced={reload}
        onBasisChanged={reloadAfter}
        dismissConflict={dismissConflict}
      />
    );
  }
  if (state.kind === "available") return null;
  if (state.kind === "choose_school" && kase !== null) {
    return (
      <ChooseSchool
        key={kase.id}
        messages={messages}
        locale={locale}
        kase={kase}
        preview={state.preview}
        back={back}
        onChosen={reloadAfter}
        dismissConflict={dismissConflict}
        countryLaw={countryLaw}
      />
    );
  }
  if (state.kind === "choose_school") return null;
  return render(
    state,
    state.kind === "empty" ? (
      <p>
        <Link href={`/${locale}/interview/`} prefetch={false} className={linkClass}>
          {text.startInterview}
        </Link>
      </p>
    ) : state.kind === "unavailable" ? (
      <>
        {countryLaw}
        {refusedDisclaimer && <p data-notice="disclaimer" className="rounded-[6px] border border-current/60 p-3 font-semibold">{refusedDisclaimer}</p>}
        {state.countryNotice && <p data-notice="country_notice" className="rounded-[6px] border border-current/60 p-3">{state.countryNotice}</p>}
        {state.civilLaw && <p data-notice="civil_law" className="rounded-[6px] border border-current/60 p-3">{state.civilLaw}</p>}
        {state.localeBeta && <LocaleBeta locale={locale} text={state.localeBeta} className="rounded-[6px] border border-current/60 p-3" />}
        {back}
        <p>
          <Link href={`/${locale}/contact/`} prefetch={false} className={linkClass}>
            {text.contactHelp}
          </Link>
        </p>
      </>
    ) : (
      <>
        {countryLaw}
        {back}
      </>
    ),
  );
}

/**
 * The link to the Country list on Full results, with the one Basis write it makes. A refused, offline or
 * unavailable choice leaves the list open with its message; an accepted, replaced or expired one reloads the page.
 */
function ResultsCountryLaw({
  messages,
  locale,
  kase,
  update,
  facts,
  offsets,
  onChanged,
}: {
  messages: Messages;
  locale: string;
  kase: Case;
  /** The newer-version offer of a pinned case, when there is one. */
  update?: CountryUpdate | null;
  /** The questions the pinned Country law asks, for an owner: any status. */
  facts?: CountryFact[] | null;
  /** The gifts and voluntary bequests the pinned law asks, for an owner: any status. */
  offsets?: CountryOffsets | null;
  onChanged: (focus?: Refocus) => void;
}) {
  const [saving, setSaving] = useState(false);
  const [failed, setFailed] = useState<BasisFailure>(null);
  const [fault, setFault] = useState<OffsetFault | null>(null);
  const request = useRef<AbortController | null>(null);
  const mounted = useRef(true);
  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
      request.current?.abort();
    };
  }, []);
  async function write(send: (signal: AbortSignal) => Promise<{ kind: string }>, focus?: Refocus) {
    if (saving) return;
    if (!navigator.onLine) {
      setFailed("failed");
      return;
    }
    const own = new AbortController();
    request.current = own;
    setSaving(true);
    setFailed(null);
    const result = await send(own.signal);
    if (!mounted.current || own.signal.aborted) return;
    if (result.kind === "updated" || result.kind === "replaced" || result.kind === "gone") onChanged(focus);
    else if (result.kind !== "fault") setFailed(result.kind === "invalid" ? (currencyFault("errors" in result ? (result.errors as Record<string, string>) : undefined) ?? "failed") : (result.kind as BasisFailure));
    setSaving(false);
  }
  const choose = (basis: Basis) => write((signal) => setBasis(signal, basis, kase.id, kase.revision));
  // A stored answer reloads the case and its results, so no earlier shares stay on screen.
  const answer = (value: FactAnswer) => write((signal) => setAnswer(signal, value, kase.id, kase.revision), { question: value.question, person: value.person });
  // A refused amount keeps its field's code beside the field; nothing was written.
  const offset = (value: OffsetInput) => {
    setFault(null);
    return write(async (signal) => {
      const result = await setOffset(signal, value, kase.id, kase.revision);
      if (result.kind !== "invalid") return result;
      const code = result.errors.amount ?? (Object.keys(result.errors).length > 0 ? "generic" : undefined);
      if (!code) return result;
      setFault({ kind: value.kind, person: value.person, code });
      return { kind: "fault" };
    }, { question: "offset", person: value.person, kind: value.kind });
  };
  const pinned = caseBasis(kase);
  const labels = useMemo(
    () => bequestLabels(kase, rowLabels(kase, messages.interview.relationships, messages.interview.heirNumbered, messages.interview.previewOf), messages.interview.relationships, messages.interview.heirNumbered),
    [kase, messages.interview.relationships, messages.interview.heirNumbered, messages.interview.previewOf],
  );
  return (
    <>
      {((facts && facts.length > 0) || offsets) && (
        <CountryFacts
          messages={messages.interview}
          locale={locale}
          facts={{ items: facts ?? [], labels, ...(pinned?.kind === "country" ? { country: pinned.preset_id } : {}), ...(kase.currency && !(kase.currency.code === "SAR" && kase.currency.explicit) ? { currency: kase.currency.code } : {}), ...(offsets ? { offsets: { items: offsets.items, estateRequired: offsets.estate_required } } : {}) }}
          saving={saving}
          failed={failed}
          onAnswer={(value) => void answer(value)}
          onOffset={(value) => void offset(value)}
          offsetFault={fault}
        />
      )}
      {update?.newer && (
        <CountryRecalculate messages={messages.interview} locale={locale} update={update} saving={saving} failed={failed} onRecalculate={(basis) => void choose(basis)} />
      )}
      <CountryLawHost
        messages={messages.interview}
        locale={locale}
        basis={caseBasis(kase)}
        saving={saving}
        failed={failed}
        onChooseBasis={(basis) => void choose(basis)}
      />
    </>
  );
}

/**
 * The Obligatory-bequest prompt on Full results, with its two writes: a Basis change to the chosen law, and "Not now".
 * An accepted, replaced or expired write reloads the page; a refused, offline or unavailable one leaves the prompt up
 * with its message. After a stored dismissal the reload returns focus to the country-law link.
 */
function ResultsBequestPrompt({
  messages,
  locale,
  kase,
  preview,
  onChanged,
  conflict = false,
}: {
  messages: Messages;
  locale: string;
  kase: Case;
  preview: Preview;
  onChanged: (focus?: Refocus) => void;
  conflict?: boolean;
}) {
  const notices = useNoticeTexts();
  const [saving, setSaving] = useState(false);
  const [failed, setFailed] = useState<BasisFailure>(null);
  const request = useRef<AbortController | null>(null);
  const mounted = useRef(true);
  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
      request.current?.abort();
    };
  }, []);
  const prompt = preview.bequest_prompt;
  if (!prompt) return null;
  const presented = "presented" in preview ? preview.presented ?? undefined : undefined;
  async function choose(basis: Basis) {
    if (saving) return;
    if (!navigator.onLine) {
      setFailed("failed");
      return;
    }
    const own = new AbortController();
    request.current = own;
    setSaving(true);
    setFailed(null);
    const result = await setBasis(own.signal, basis, kase.id, kase.revision);
    if (!mounted.current || own.signal.aborted) return;
    if (result.kind === "updated" || result.kind === "replaced" || result.kind === "gone") onChanged();
    else setFailed(result.kind === "invalid" ? (currencyFault(result.errors) ?? "failed") : result.kind);
    setSaving(false);
  }
  async function dismiss(): Promise<boolean> {
    if (saving || !navigator.onLine) return false;
    const own = new AbortController();
    request.current = own;
    setSaving(true);
    const result = await dismissBequestPrompt(own.signal, kase.id, kase.revision);
    if (!mounted.current || own.signal.aborted) return false;
    setSaving(false);
    if (result.kind === "updated") {
      onChanged({ question: "", person: null, link: true });
      return true;
    }
    // A replaced or expired case reloads with whatever the server now says; nothing was stored for this one.
    if (result.kind === "replaced" || result.kind === "gone") onChanged({ question: "", person: null, dismissConflict: true });
    return false;
  }
  return (
    <BequestPrompt
      messages={messages.interview}
      text={noticeText(presented, "obligatory_bequest_prompt", notices)}
      choices={prompt.choices}
      saving={saving}
      failed={failed}
      onChoose={(basis) => void choose(basis)}
      onDismiss={dismiss}
      dismissFailedAtStart={conflict}
    />
  );
}

/** The schools differ for this family and none is chosen: the visitor chooses, and then sees the results. */
function ChooseSchool({
  messages,
  locale,
  kase,
  preview,
  back,
  onChosen,
  dismissConflict = false,
  countryLaw,
}: {
  messages: Messages;
  locale: string;
  kase: Case;
  preview: ChoosePreview;
  back: React.ReactNode;
  onChosen: (focus?: Refocus) => void;
  dismissConflict?: boolean;
  countryLaw?: React.ReactNode;
}) {
  const interview = messages.interview;
  const online = useOnline();
  const [saving, setSaving] = useState(false);
  const [failed, setFailed] = useState<Exclude<BasisFailure, "unavailable">>(null);
  const labels = useMemo(
    () => rowLabels(kase, interview.relationships, interview.heirNumbered, interview.previewOf),
    [kase, interview.relationships, interview.heirNumbered, interview.previewOf],
  );
  const request = useRef<AbortController | null>(null);
  const mounted = useRef(true);
  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
      request.current?.abort();
    };
  }, []);
  async function choose(madhab: SunniId) {
    if (saving || !navigator.onLine) return;
    const own = new AbortController();
    request.current = own;
    setSaving(true);
    setFailed(null);
    const result = await setMadhab(own.signal, madhab, kase.id, kase.revision);
    if (!mounted.current || own.signal.aborted) return;
    if (result.kind === "updated" || result.kind === "replaced" || result.kind === "gone") onChosen();
    else setFailed(result.kind === "invalid" ? (currencyFault(result.errors) ?? "failed") : result.kind);
    setSaving(false);
  }
  return (
    <div className="mx-auto flex w-full max-w-4xl flex-col gap-4">
      {!online && <p role="status" className="text-sm">{interview.offlineEditing}</p>}
      <SchoolChoice
        messages={interview}
        preview={preview}
        labels={labels}
        disabled={saving || !online}
        failed={failed}
        onChoose={(madhab) => void choose(madhab)}
      />
      {servedCivilLawNotice(preview.presented) && <p data-notice="civil_law" className="rounded-[6px] border border-current/60 p-3">{servedCivilLawNotice(preview.presented)}</p>}
      {servedLocaleBetaNotice(preview.presented) && <LocaleBeta locale={locale} text={servedLocaleBetaNotice(preview.presented)} className="rounded-[6px] border border-current/60 p-3" />}
      {preview.bequest_prompt && <ResultsBequestPrompt messages={messages} locale={locale} kase={kase} preview={preview} onChanged={onChosen} conflict={dismissConflict} />}
      {countryLaw}
      {back}
    </div>
  );
}

/** The results body. The shared page reuses it read-only: no save/share gate, and its own PDF download. */
export function Available({
  messages,
  locale,
  kase,
  preview,
  back,
  gate = true,
  download,
  onSchoolRequired,
  onReplaced,
  onBasisChanged,
  dismissConflict = false,
}: {
  messages: Messages;
  locale: string;
  kase: Case;
  preview: AvailablePreview;
  back: React.ReactNode;
  gate?: boolean;
  download?: (signal: AbortSignal) => Promise<DraftReportResult>;
  /** The server refused a save because no school is chosen and the schools differ: show the choice. */
  onSchoolRequired?: () => void;
  /** The working copy was replaced by the stored version: load it again. */
  onReplaced?: () => void;
  /** A Basis change was made from the Country list: load the case and its results again. Without it the link is not offered. */
  onBasisChanged?: (focus?: Refocus) => void;
  /** The last "Not now" lost to a newer revision: the prompt keeps its alert. */
  dismissConflict?: boolean;
}) {
  const notices = useNoticeTexts();
  const text = messages.results;
  const interview = messages.interview;
  const [pdf, setPdf] = useState<{ text: string | null; seq: number } | undefined>(undefined);
  const reportPdf = useCallback((line: string | null) => setPdf({ text: line, seq: nextSeq() }), []);
  const { entries, unallocated, rounding, bequest } = useMemo(() => resultEntries(preview), [preview]);
  const layered = isLayeredPreview(preview);
  const labels = useMemo(
    () => rowLabels(kase, interview.relationships, interview.heirNumbered, interview.previewOf),
    [kase, interview.relationships, interview.heirNumbered, interview.previewOf],
  );
  const bequestNames = useMemo(() => bequestLabels(kase, labels, interview.relationships, interview.heirNumbered), [kase, labels, interview.relationships, interview.heirNumbered]);
  const crumbs = useMemo(
    () => breadcrumb(kase, interview.relationships, interview.heirNumbered),
    [kase, interview.relationships, interview.heirNumbered],
  );
  const layers = layersOf(kase);
  const presented = preview.presented;
  const disclaimer = noticeText(presented, "disclaimer", notices);
  const countryNotice = presented?.notices.some((notice) => notice.code === "country_notice") ? noticeText(presented, "country_notice", notices) : null;
  const civilLaw = presented?.notices.some((notice) => notice.code === "civil_law") ? noticeText(presented, "civil_law", notices) : null;
  const countryBeta = presented?.notices.some((notice) => notice.code === "country_beta") ? noticeText(presented, "country_beta", notices) : null;
  const localeBeta = presented?.notices.some((notice) => notice.code === "locale_beta") ? noticeText(presented, "locale_beta", notices) : null;
  const supplied = suppliedFactsText(notices, kase.deceased?.estate != null);
  const schoolLine = presented?.school_line ?? null;
  // A single estate shows the calculation steps; the evidence lists one entry per death otherwise.
  const single = presented !== undefined && presented.evidence.length === 1 ? presented.evidence[0] : null;
  const data = tableOf(preview);
  const table = data ? tableView(data, preview) : null;
  const proofs = useMemo(() => Object.fromEntries(Object.entries(evidenceNotes(preview)).map(([id, notes]) => [id, notes[0].proof])), [preview]);
  const relations = useMemo(() => relationsOf(kase), [kase]);
  const segments = useMemo(() => Object.fromEntries(entries.map((entry) => [entry.row.heirId, entry.row.relationship])), [entries]);
  const stepTexts = useMemo(() => {
    const totals = new Map(data && !("layers" in data) ? data.columns.map((column) => [column.code, column.total.text] as const) : []);
    // A shortage with a spouse is stated as the union of its two calculations.
    return (step: string) => (step === "unallocated" ? presented?.unallocated?.text : totals.get(step === "radd" && totals.has("radd_union") ? "radd_union" : step)) ?? null;
  }, [data, presented]);

  const downloadButton = <DraftDownload key={`${kase.id}:${locale}`} caseId={kase.id} locale={locale} text={text} download={download} onStatus={gate ? reportPdf : undefined} />;

  return (
    <div className="mx-auto flex w-full flex-col gap-6">
      <p>{schoolLine?.code === "school" ? text.school.split("{school}").join(schoolLine.text) : schoolLine?.text}</p>
      {gate && onBasisChanged && <ResultsCountryLaw key={kase.id} messages={messages} locale={locale} kase={kase} update={preview.country_update} facts={preview.country_facts} offsets={preview.country_offsets} onChanged={onBasisChanged} />}
      {disclaimer && <p data-notice="disclaimer" className="rounded-[6px] border border-current/60 p-3 font-semibold">{disclaimer}</p>}
      {countryNotice && <p data-notice="country_notice" className="rounded-[6px] border border-current/60 p-3">{countryNotice}</p>}
      {civilLaw && <p data-notice="civil_law" className="rounded-[6px] border border-current/60 p-3">{civilLaw}</p>}
      {countryBeta && (
        <p data-notice="country_beta" className="flex flex-wrap items-baseline gap-2 rounded-[6px] border border-current/60 p-3">
          <span data-badge-beta className="rounded-full border border-accent bg-accent-soft px-2 text-badge font-semibold text-accent">
            {interview.countryLawBeta}
          </span>
          <span>{countryBeta}</span>
        </p>
      )}
      {localeBeta && <LocaleBeta locale={locale} text={localeBeta} className="rounded-[6px] border border-current/60 p-3" />}
      {gate && supplied && <p data-notice="supplied-facts" className="rounded-[6px] border border-current/60 p-3">{supplied}</p>}
      {gate ? <AuthGate key={`${kase.id}:${kase.madhab ?? ""}`} caseId={kase.id} linked={!!kase.saved} locale={locale} text={text} share={messages.share} invites={messages.invites} banner={messages.shared.banner} onSchoolRequired={onSchoolRequired} onReplaced={onReplaced} pdf={pdf} lead={downloadButton} /> : downloadButton}

      <section aria-labelledby="results-shares" className="flex flex-col gap-3">
        <h2 id="results-shares" className="text-xl font-semibold">
          {text.sharesHeading}
        </h2>
        {layered && <p>{text.layeredNote}</p>}
        {bequest && <BequestGroup bequest={bequest} labels={bequestNames} messages={interview} />}
        {table ? (
          <InheritanceTable
            text={text}
            locale={locale}
            relationships={interview.relationships}
            view={table}
            labels={labels}
            relations={relations}
            segments={segments}
            proofs={proofs}
            bequest={bequest ? { note: interview.bequest.beneficiaryNote, remainder: bequest.remainder.text, beneficiaries: new Set(bequest.beneficiaries) } : null}
          />
        ) : (
          <ul className="flex flex-col gap-3">
            {entries.map((entry) => (
              <HeirCard
                key={entry.row.heirId}
                messages={messages}
                locale={locale}
                entry={entry}
                label={labels[entry.row.heirId] ?? entry.row.heirId}
                bequestNote={bequest !== null && entry.row.bequest}
              />
            ))}
          </ul>
        )}
        {unallocated && (
          <p>
            {interview.previewUnallocated}: <bdi dir="ltr">{unallocated.fraction}</bdi>
            {unallocated.amount !== null && <>{" "}(<bdi dir="auto">{unallocated.amount}</bdi>)</>}
          </p>
        )}
        {rounding && (
          <p data-rounding>
            {interview.previewRounding}: <bdi dir="auto">{rounding}</bdi>
          </p>
        )}
        {bequest && <BequestRemainder bequest={bequest} />}
      </section>

      {gate && onBasisChanged && preview.bequest_prompt && (
        <ResultsBequestPrompt key={kase.id} messages={messages} locale={locale} kase={kase} preview={preview} onChanged={onBasisChanged} conflict={dismissConflict} />
      )}

      {bequest && <BequestSteps bequest={bequest} labels={bequestNames} messages={interview} />}

      {single && (
        <section aria-labelledby="results-steps" className="flex flex-col gap-3">
          <h2 id="results-steps" className="text-xl font-semibold">
            {text.stepsHeading}
          </h2>
          <ol className="flex list-decimal flex-col gap-1 ps-6">
            {single.steps.map((step) => (
              <li key={step.step}>
                {step.text}: {stepTexts(step.step) !== null && <bdi dir="ltr">{stepTexts(step.step)}</bdi>}
              </li>
            ))}
          </ol>
          {single.school_rules.length > 0 && (
            <>
              <h3 className="text-lg font-semibold">{text.schoolRulesHeading}</h3>
              <ul className="flex list-disc flex-col gap-1 ps-6">
                {single.school_rules.map((rule) => (
                  <li key={rule.code}>{rule.text}</li>
                ))}
              </ul>
            </>
          )}
        </section>
      )}

      <section aria-labelledby="results-family" className="flex flex-col gap-4">
        <h2 id="results-family" className="text-xl font-semibold">
          {text.familyHeading}
        </h2>
        {layers.map((layer, index) => {
          const crumb = crumbs[index];
          return (
            <FamilyTree
              key={layer.id ?? "first"}
              messages={interview}
              model={estateModel(kase, layer.id, presented ?? null)}
              locale={locale}
              onAnnounce={() => {}}
              rootText={crumb && crumb.id !== null ? crumbTextOf(interview, crumb) : undefined}
              editingId={null}
            />
          );
        })}
      </section>

      {back}
    </div>
  );
}

function HeirCard({
  messages,
  locale,
  entry,
  label,
  bequestNote = false,
}: {
  messages: Messages;
  locale: string;
  entry: ResultEntry;
  label: string;
  bequestNote?: boolean;
}) {
  const text = messages.results;
  const [open, setOpen] = useState(false);
  const panelId = useId();
  const { row, proof } = entry;
  const hasShare = !row.blocked && row.fraction !== null && row.percent !== null && row.kirat !== null;

  return (
    <li className="flex flex-col gap-2 rounded-md border border-current/60 p-3">
      <strong>
        <bdi>{label}</bdi>
        {" "}
        <small className="font-normal"><RelationshipText relationship={row.relationship} locale={locale} /></small>
      </strong>
      {bequestNote && hasShare && <BeneficiaryNote messages={messages.interview} />}
      {hasShare ? (
        <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1">
          <dt>{text.share}</dt>
          <dd>
            <bdi dir="ltr">{row.fraction}</bdi>
          </dd>
          <dt>{text.percent}</dt>
          <dd>
            <bdi dir="ltr">{row.percent}</bdi>
          </dd>
          <dt>{text.kirat}</dt>
          <dd>
            <bdi dir="ltr">{row.kirat}</bdi>
          </dd>
          {row.amount !== null && (
            <>
              <dt>{text.amount}</dt>
              <dd>
                <bdi dir="auto">{row.amount}</bdi>
              </dd>
            </>
          )}
        </dl>
      ) : (
        <>
          <p>{text.noShare}</p>
          {proof?.labels.blocked_by && <p>{proof.labels.blocked_by}</p>}
        </>
      )}
      {proof && (
        <>
          <div>
            <button
              type="button"
              className={buttonClass}
              aria-expanded={open}
              aria-controls={panelId}
              aria-label={text.proofToggleFor.split("{heir}").join(label)}
              onClick={() => setOpen((value) => !value)}
            >
              {text.proofToggle}
            </button>
          </div>
          <div id={panelId} hidden={!open}>
            <ProofList text={text} proof={proof} />
          </div>
        </>
      )}
    </li>
  );
}

function DraftDownload({ caseId, locale, text, download: inject, onStatus }: { caseId: string; locale: string; text: Messages["results"]; download?: (signal: AbortSignal) => Promise<DraftReportResult>; onStatus?: (line: string | null) => void }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const active = useRef(false);
  const mounted = useRef(false);
  const request = useRef<AbortController | null>(null);
  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
      request.current?.abort();
    };
  }, [caseId, locale]);
  async function download() {
    if (active.current || !mounted.current) return;
    active.current = true;
    setBusy(true);
    setError(null);
    onStatus?.(text.pdfBusy);
    try {
      const controller = new AbortController();
      request.current = controller;
      const result = inject ? await inject(controller.signal) : await downloadDraftReport(caseId, locale, { signal: controller.signal });
      if (!mounted.current || controller.signal.aborted) return;
      if (result.kind !== "download") {
        const failure = result.kind === "throttled" ? text.pdfThrottled
          : result.kind === "gone" || result.kind === "replaced" || result.kind === "unavailable" ? text.pdfUnavailable
          : result.kind === "timeout" ? text.pdfTimeout : text.pdfFailed;
        setError(failure);
        onStatus?.(failure);
        return;
      }
      const url = URL.createObjectURL(result.blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = `mawareeth-draft-${new Date().toISOString().slice(0, 10)}.pdf`;
      document.body.append(anchor);
      anchor.click();
      anchor.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      onStatus?.("");
    } catch {
      if (mounted.current) { setError(text.pdfFailed); onStatus?.(text.pdfFailed); }
    } finally {
      active.current = false;
      if (mounted.current) setBusy(false);
    }
  }
  return <div className="flex flex-col gap-2" aria-busy={busy}>
    <div><button type="button" disabled={busy} className={`${primaryButton} disabled:cursor-not-allowed disabled:opacity-60`} onClick={() => void download()}>
      {busy ? text.pdfBusy : error ? text.pdfRetry : text.pdfDownload}
    </button></div>
    {busy && !onStatus && <p role="status">{text.pdfBusy}</p>}
    {error && !onStatus && <p role="alert">{error}</p>}
  </div>;
}
