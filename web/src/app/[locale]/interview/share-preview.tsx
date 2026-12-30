"use client";

import type { PresentedResult } from "@/contracts/presented";
import Link from "next/link";
import { useCallback, useEffect, useMemo, useRef, useState, useSyncExternalStore, type RefObject } from "react";

import { caseBasis, fetchPreview, type Basis, type Case, type CountryFact, type CountryOffsets, type CountryUpdate, type Preview, type PreviewResult, type SunniId } from "@/api/case";
import type { Messages } from "@/i18n/messages";
import type { AnnounceKind } from "@/interview/announce";
import { useNoticeTexts } from "@/interview/notice-context";
import { noticeText, servedCivilLawNotice, servedCountryNotice, servedLocaleBetaNotice } from "@/interview/notices";
import { bequestLabels } from "@/interview/bequest";
import { rowLabels } from "@/interview/layers";
import { barFits, useObstruction, useObstructionHeight } from "@/interview/obstruction";
import {
  acceptRevision,
  isPending,
  previewKey,
  previewReady,
  previewRows,
  reconcile,
  shown,
  type Settled,
} from "@/interview/preview";

import { primaryButton } from "../ui";
import { buttonClass } from "./form-bits";
import { useOnline } from "./online";
import { CountryFacts, type FactAnswer, type FactsView } from "./country-facts";
import type { OffsetFault, OffsetInput } from "@/interview/flow";
import { BequestPrompt, CountryLawHost, CountryLawLink, CountryRecalculate, CountryLawList, heldBasis, useSheetCountryChoice, type BasisFailure } from "./country-law";
import { RelationshipText } from "./relationship-text";
import { LocaleBeta } from "../locale-beta";
import { BeneficiaryNote, BequestGroup, BequestRemainder } from "../results/bequest";
import { SchoolChoice } from "./school-choice";

type Available = Extract<Preview, { status: "available" }>;

/** The settled signal the Interview root exposes as `data-preview-state`. */
export type PreviewState = "idle" | "pending" | "ready" | "choose-school" | "refused" | "error";

/** What the body draws, already decided by the lifecycle. */
export type PreviewContent =
  | { kind: "prompt"; layered: boolean }
  | { kind: "waiting" }
  | { kind: "none" }
  | { kind: "available"; preview: Available; labels: Record<string, string> }
  | { kind: "choose"; preview: Extract<Preview, { status: "choose_school" }>; labels: Record<string, string> }
  | { kind: "refused"; reason: string | null; refusals?: string[]; update?: CountryUpdate; countryNotice?: string; civilLaw?: string; localeBeta?: string }
  | { kind: "error"; text: string; retry: boolean };

/** Everything `SharePreviewBody` needs from the lifecycle; 11.3 renders `<SharePreviewBody {...view} />`. */
export type SharePreviewView = {
  state: PreviewState;
  /** The revision of the accepted calculation, or null while none is accepted. */
  revision: number | null;
  pending: boolean;
  /** Whether the content is the last available answer, kept (muted) while the next is awaited. */
  kept: boolean;
  slowLevel: 0 | 1 | 2;
  /** The heirs of the active estate, for the summary bar. */
  heirCount: number;
  content: PreviewContent;
  /** The Basis the case holds (compare when none): it decides which Country choice is checked. */
  basis?: Basis;
  /** The questions the pinned Country law asks, for any status. Kept (with the radios mounted) while the next answer is awaited. */
  facts?: FactsView;
  /** Height held while an answer is awaited, so the swap does not move the page. */
  reserve: number;
  bodyRef: RefObject<HTMLDivElement | null>;
  retry: () => void;
};

/** Whether two Bases are the same one: the same kind and, for a Country, the same preset and version; a School the same School. */
function sameBasisOf(a: Basis | undefined, b: Basis | undefined): boolean {
  const x = a ?? { kind: "compare" }, y = b ?? { kind: "compare" };
  if (x.kind !== y.kind) return false;
  if (x.kind === "country" && y.kind === "country") return x.preset_id === y.preset_id && x.preset_version === y.preset_version;
  if (x.kind === "school" && y.kind === "school") return x.school === y.school;
  return true;
}

/**
 * The refused content: each distinct served refusal text, with the catalog sentence for the reason as the
 * fallback when the answer carries none. A code with no sentence shows the generic text alone.
 */
export function refusedContent(
  preview: { reason: string; presented?: { refusals: { text: string }[]; notices?: { code: string; text?: string | null }[] } | null; country_update?: CountryUpdate },
  reasons: Messages["interview"]["previewReasons"],
  gone?: string,
  uncited?: string,
): Extract<PreviewContent, { kind: "refused" }> {
  // A pinned Country version the server no longer resolves: no numbers, and the way to choose again stays.
  const update = preview.country_update ? { update: preview.country_update } : {};
  if (preview.reason === "preset_unavailable" && gone) return { kind: "refused", reason: gone, ...update };
  // A Country law that cannot cite a rule the family needs: no numbers, and the Country link stays.
  if (preview.reason === "citation_missing" && uncited) return { kind: "refused", reason: uncited, ...update };
  const refusals = [...new Set((preview.presented?.refusals ?? []).map((refusal) => refusal.text))];
  const countryNotice = servedCountryNotice(preview.presented);
  const civilLaw = servedCivilLawNotice(preview.presented);
  const localeBeta = servedLocaleBetaNotice(preview.presented);
  return {
    kind: "refused",
    reason: (reasons as Record<string, string | undefined>)[preview.reason] ?? null,
    ...(refusals.length > 0 ? { refusals } : {}),
    ...(countryNotice ? { countryNotice } : {}),
    ...(civilLaw ? { civilLaw } : {}),
    ...(localeBeta ? { localeBeta } : {}),
    ...update,
  };
}

/**
 * The lifecycle of the shares of the saved case under its school, as the engine gives them. It asks
 * once after each saved change that matters to a share, and yields a result only while it matches the
 * current case; until then it is waiting. It never moves focus and blocks nothing.
 */
export function useSharePreview({
  messages,
  locale,
  kase,
  onPresented,
  post,
  drop,
  heirCount = 0,
}: {
  messages: Messages["interview"];
  locale: string;
  /** The saved case: it changes only when a save succeeds, so a save in flight changes nothing. */
  kase: Case;
  /** Receives the shown PresentedResult of an available preview for the current case, or null. */
  onPresented?: (p: PresentedResult | null) => void;
  /** Posts to the Interview's one polite status; the preview speaks only through it. */
  post?: (kind: AnnounceKind, text: string) => void;
  /** Drops pending messages of these kinds: a request that is over must not speak late. */
  drop?: (...kinds: AnnounceKind[]) => void;
  /** The heirs of the active estate, for the "shares ready" sentence. */
  heirCount?: number;
}): SharePreviewView {
  const key = previewKey(kase);
  const ready = previewReady(kase);
  const [attempt, setAttempt] = useState(0);
  const [settled, setSettled] = useState<Settled<PreviewResult> | null>(null);
  // The last answer with shares, kept on screen (muted) while the next one is awaited.
  const [last, setLast] = useState<Last | null>(null);
  // The Country questions last asked, kept while the next answer is awaited so the radios (and focus) stay put.
  // Only under the Basis they were asked for: another law's question must never stay on screen.
  const [lastFacts, setLastFacts] = useState<{ caseId: string; basis: Basis; items: CountryFact[]; offsets?: CountryOffsets } | null>(null);
  // Which request the slow status belongs to, and how far along it is.
  const [slow, setSlow] = useState<{ id: string; level: 1 | 2 } | null>(null);
  const [reserve, setReserve] = useState(0);
  const bodyRef = useRef<HTMLDivElement>(null);
  const loaded = useRef(false);
  const names = useRef<{ labels: Record<string, string> }>({ labels: {} });
  const online = useOnline();
  const caseId = kase.id;
  const revision = kase.revision;
  const requestId = `${key}|${attempt}|${revision}`;
  const basisNow = caseBasis(kase);
  const latest = useRef({ messages, heirCount, post, drop, basis: basisNow });
  useEffect(() => { latest.current = { messages, heirCount, post, drop, basis: basisNow }; });
  // A request that failed while offline: its rows stay, and one more request goes out on reconnect.
  const failedOffline = useRef(false);
  useEffect(() => {
    const back = () => {
      if (!failedOffline.current) return;
      failedOffline.current = false;
      setAttempt((count) => count + 1);
    };
    window.addEventListener("online", back);
    return () => window.removeEventListener("online", back);
  }, []);

  useEffect(() => {
    const basis = latest.current.basis;
    // Questions of another Basis are gone for good: switching back must not bring them, or their answers, back.
    // Nor do the shares that rested on a date of death answer: the switch may have dropped it.
    setLastFacts((was) => (was && !sameBasisOf(was.basis, basis) ? null : was));
    setLast((was) => (was && restsOnAnotherDate(was, basis) ? null : was));
    // Only a preview of a case that was already ready on arrival is quiet; the first add from an empty estate is not.
    if (!ready) { loaded.current = true; return; }
    failedOffline.current = false;
    // What the last request left unspoken is about an older family.
    latest.current.drop?.("preview", "progress");
    const own = new AbortController();
    const say = (text: string) => latest.current.post?.("progress", text);
    // The slow status is a quiet line after three seconds, and a firmer one after ten.
    setReserve(bodyRef.current?.offsetHeight ?? 0);
    const slower = setTimeout(() => {
      setSlow({ id: requestId, level: 1 });
      if (navigator.onLine) say(latest.current.messages.previewWaiting);
    }, SLOW_AFTER);
    const slowest = setTimeout(() => {
      setSlow({ id: requestId, level: 2 });
      if (navigator.onLine) say(latest.current.messages.previewStillWorking);
    }, STILL_AFTER);
    void fetchPreview(own.signal, caseId, { locale }).then((fetched) => {
      if (own.signal.aborted) return;
      // A preview computed for an older revision is never shown. It is the only answer this request
      // will get, so it settles as a failure with Retry, as on Full results (`previewForCase`), rather
      // than leaving the Interview pending until the next edit.
      const outcome: PreviewResult = acceptRevision(revision, fetched) ?? { kind: "failed" };
      clearTimeout(slower);
      clearTimeout(slowest);
      latest.current.drop?.("progress");
      const reconciled = reconcile(key, caseId, outcome);
      setSettled({ key, attempt, revision, outcome: reconciled });
      if (reconciled.kind === "preview" && reconciled.preview.status === "available") {
        setLast({ caseId, basis, preview: reconciled.preview, ...names.current });
      } else if (reconciled.kind === "preview") {
        // A refusal or a question is never shown over the shares of an earlier answer.
        setLast(null);
      }
      if (reconciled.kind === "preview") {
        const items = "country_facts" in reconciled.preview ? reconciled.preview.country_facts : undefined;
        const offsets = "country_offsets" in reconciled.preview ? reconciled.preview.country_offsets : undefined;
        setLastFacts(items || offsets ? { caseId, basis, items: items ?? [], ...(offsets ? { offsets } : {}) } : null);
      }
      const { messages: text, heirCount: count, post: speak } = latest.current;
      if (reconciled.kind === "failed" && !navigator.onLine) {
        // Offline: the last shares stay, and nothing is said about a failure the visitor already knows of.
        failedOffline.current = true;
        loaded.current = true;
        return;
      }
      // The first shares of a page load are not a change the visitor made, so they are not spoken;
      // every later settle, and any failure, is.
      const quiet = loaded.current === false && reconciled.kind === "preview" && reconciled.preview.status === "available";
      loaded.current = true;
      if (!quiet) speak?.("preview", settledText(reconciled, text, count ?? 0));
    });
    // A change or leaving drops the request in flight.
    return () => {
      latest.current.drop?.("progress");
      own.abort();
      clearTimeout(slower);
      clearTimeout(slowest);
    };
  }, [key, attempt, ready, caseId, locale, revision, requestId]);

  const asked = { key, attempt, revision };
  const outcome = ready ? shown(asked, settled) : null;
  const pending = isPending(ready, asked, settled);
  const preview = outcome?.kind === "preview" ? outcome.preview : null;
  const presented = preview?.status === "available" ? preview.presented ?? null : null;
  useEffect(() => { onPresented?.(presented); }, [onPresented, presented]);
  // Every layer's rows are labelled, so a share never reads as a raw id.
  const labels = useMemo(
    () => rowLabels(kase, messages.relationships, messages.heirNumbered, messages.previewOf),
    [kase, messages.relationships, messages.heirNumbered, messages.previewOf],
  );

  // The gifts panel also asks about the child who died before, who has no row.
  const factLabels = useMemo(() => bequestLabels(kase, labels, messages.relationships, messages.heirNumbered), [kase, labels, messages.relationships, messages.heirNumbered]);

  useEffect(() => { names.current = { labels }; });
  const askedNow = preview !== null && "country_facts" in preview ? preview.country_facts : undefined;
  const askedOffsets = preview !== null && "country_offsets" in preview ? preview.country_offsets : undefined;
  const keptFacts = basisNow.kind === "country" && lastFacts !== null && lastFacts.caseId === caseId && sameBasisOf(lastFacts.basis, basisNow) && outcome?.kind !== "preview" ? lastFacts : null;
  const factItems = askedNow ?? keptFacts?.items;
  const offsetItems = askedOffsets ?? keptFacts?.offsets;
  const facts: FactsView | undefined = factItems?.length || offsetItems
    ? { items: factItems ?? [], labels: factLabels, ...(basisNow.kind === "country" ? { country: basisNow.preset_id } : {}), ...(kase.currency && !(kase.currency.code === "SAR" && kase.currency.explicit) ? { currency: kase.currency.code } : {}), ...(offsetItems ? { offsets: { items: offsetItems.items, estateRequired: offsetItems.estate_required } } : {}) }
    : undefined;
  const kept = (pending || (!online && outcome?.kind === "failed")) && last !== null && last.caseId === caseId && !restsOnAnotherDate(last, basisNow) ? last : null;

  const slowLevel: 0 | 1 | 2 = pending && online && slow?.id === requestId ? slow.level : 0;
  let content: PreviewContent;
  if (!ready) {
    content = { kind: "prompt", layered: kase.deaths.length > 0 && kase.heirs.length > 0 };
  } else if (kept) {
    content = { kind: "available", preview: kept.preview, labels: kept.labels };
  } else if (outcome === null) {
    content = slowLevel === 0 ? { kind: "waiting" } : { kind: "none" };
  } else if (outcome.kind === "preview" && preview?.status === "available") {
    content = { kind: "available", preview, labels };
  } else if (outcome.kind === "preview" && preview?.status === "choose_school") {
    content = { kind: "choose", preview, labels };
  } else if (outcome.kind === "preview" && preview?.status === "unavailable") {
    content = refusedContent(preview, messages.previewReasons, messages.countryLawGone, messages.countryLawUncited);
  } else if (outcome.kind === "preview") {
    // Not reachable: a "not ready" answer is reconciled into "replaced" before it is stored.
    content = { kind: "prompt", layered: false };
  } else {
    content = {
      kind: "error",
      text:
        outcome.kind === "throttled"
          ? messages.previewThrottled
          : outcome.kind === "replaced"
            ? messages.previewGone
            : outcome.kind === "gone"
              ? messages.previewExpired
              : messages.previewFailed,
      retry: outcome.kind !== "throttled" && outcome.kind !== "gone",
    };
  }

  let state: PreviewState = "idle";
  if (ready) {
    if (pending || outcome === null) state = "pending";
    else if (outcome.kind !== "preview") state = "error";
    else if (preview?.status === "available") state = "ready";
    else if (preview?.status === "choose_school") state = "choose-school";
    else if (preview?.status === "unavailable") state = "refused";
  }

  return {
    state,
    revision: ready && outcome !== null && settled ? settled.revision ?? null : null,
    pending,
    kept: kept !== null,
    slowLevel,
    heirCount,
    content,
    basis: basisNow,
    facts,
    reserve,
    bodyRef,
    retry: () => setAttempt((count) => count + 1),
  };
}

/**
 * The shares as the server presented them, with no request of its own: it draws the view the
 * lifecycle hands it, so it can sit in any container. It is silent (no live region).
 */
export function SharePreviewBody({
  messages,
  locale,
  content,
  pending,
  kept,
  slowLevel,
  reserve,
  bodyRef,
  saving = false,
  failed = null,
  onRetry,
  onChooseSchool,
  onChooseBasis,
  onOpenCountryLaw,
  onDismissBequestPrompt,
  onAnswerFact,
  onOffset,
  offsetFault,
  basis,
  facts,
  retry,
  state,
  hideHeading = false,
}: SharePreviewView & {
  messages: Messages["interview"];
  locale: string;
  /** The hosting sheet supplies the heading (`#preview-heading`), so the body omits its own. */
  hideHeading?: boolean;
  saving?: boolean;
  failed?: BasisFailure;
  /** Defaults to the view's own `retry`. */
  onRetry?: () => void;
  onChooseSchool?: (madhab: SunniId) => void;
  /** Chooses a Basis from the Country list; with no sheet around the body, the link opens its own dialog. */
  onChooseBasis?: (basis: Basis) => void;
  /** The hosting sheet shows the Country list in place of this body: the link only asks it to. */
  onOpenCountryLaw?: () => void;
  /** Stores the dismissal of the Obligatory-bequest prompt and resolves true once it is stored; without it (a recipient's view) no prompt is drawn. */
  onDismissBequestPrompt?: () => Promise<boolean>;
  /** Stores an answer to a Country fact question; without it (a recipient's view) no controls are drawn. */
  onAnswerFact?: (answer: FactAnswer) => void;
  /** Stores a gift or voluntary-bequest amount; without it (a recipient's view) no offset controls are drawn. */
  onOffset?: (offset: OffsetInput) => void;
  /** The server's refusal of the last offset, shown beside its field. */
  offsetFault?: OffsetFault | null;
}) {
  const notices = useNoticeTexts();
  let body: React.ReactNode = null;
  if (content.kind === "prompt") {
    body = <p>{content.layered ? messages.previewLayerPrompt : messages.previewPrompt}</p>;
  } else if (content.kind === "waiting") {
    body = <p>{messages.previewWaiting}</p>;
  } else if (content.kind === "available") {
    body = <AvailableShares messages={messages} locale={locale} preview={content.preview} labels={content.labels} />;
  } else if (content.kind === "choose") {
    body = (
      <SchoolChoice
        messages={messages}
        preview={content.preview}
        labels={content.labels}
        disabled={saving || !onChooseSchool}
        failed={failed === "unavailable" ? "failed" : failed}
        onChoose={(madhab) => onChooseSchool?.(madhab)}
      />
    );
  } else if (content.kind === "refused") {
    body = (
      <>
        <p>{messages.previewUnavailable}</p>
        {content.refusals
          ? content.refusals.map((line) => <p key={line}>{line}</p>)
          : content.reason && <p>{content.reason}</p>}
        <p>
          <Link href={`/${locale}/contact/`} prefetch={false} className="underline underline-offset-4">
            {messages.contactHelp}
          </Link>
        </p>
      </>
    );
  } else if (content.kind === "error") {
    body = (
      <>
        <p>{content.text}</p>
        {content.retry && (
          <div>
            <button type="button" className={buttonClass} onClick={onRetry ?? retry}>
              {messages.previewRetry}
            </button>
          </div>
        )}
      </>
    );
  }

  // Kept rows stay on screen through an offline failure: the error and Retry come with them.
  if (state === "error" && kept && content.kind === "available") {
    body = (
      <>
        {body}
        <p data-kept-error>{messages.previewFailed}</p>
        <div>
          <button type="button" className={buttonClass} onClick={onRetry ?? retry}>
            {messages.previewRetry}
          </button>
        </div>
      </>
    );
  }

  const slowText = slowLevel === 2 ? messages.previewStillWorking : messages.previewWaiting;
  // The disclaimer is always present; a supplied Beta notice comes with its explanation.
  const presented = content.kind === "available" || content.kind === "choose" ? content.preview.presented : undefined;
  const disclaimer = noticeText(presented, "disclaimer", notices);
  const beta = content.kind === "refused" ? content.localeBeta ?? null : presented?.notices.some((notice) => notice.code === "locale_beta") ? noticeText(presented, "locale_beta", notices) : null;
  // The Country law's notice is the served one only, so a failed or stale request cannot change it.
  // Kept content answers the previous Basis: its notice shows only while the current Basis is the same one.
  const sameBasis = !kept || sameBasisOf(presented?.basis as Basis | undefined, basis);
  const countryNotice = content.kind === "refused" ? content.countryNotice ?? null : sameBasis && presented?.notices.some((notice) => notice.code === "country_notice") ? noticeText(presented, "country_notice", notices) : null;
  const civilLaw = content.kind === "refused" ? content.civilLaw ?? null : sameBasis && presented?.notices.some((notice) => notice.code === "civil_law") ? noticeText(presented, "civil_law", notices) : null;
  // A Country result's Beta notice and badge are shown together, and neither can be dismissed.
  const countryBeta = presented?.notices.some((notice) => notice.code === "country_beta") ? noticeText(presented, "country_beta", notices) : null;
  // The offer shows beside an available result and beside any refusal of a pinned version, never otherwise.
  const offerSource = content.kind === "available" ? content.preview.country_update : content.kind === "refused" ? content.update : undefined;
  const offer = offerSource?.newer ? offerSource : null;
  const box = "rounded-[6px] border border-current/60 p-3";
  const offerCountryLaw = content.kind !== "waiting" && content.kind !== "none";
  // Only a School or compare answer with shares carries it, and only an owner (who can choose a Basis) is offered it.
  const bequestPrompt = content.kind === "available" || content.kind === "choose" ? content.preview.bequest_prompt : undefined;
  return (
    <section data-wide aria-labelledby="preview-heading" aria-busy={pending} className="flex w-full flex-col gap-3 bg-surface p-6">
      {!hideHeading && (
        <h3 id="preview-heading" className="text-lg font-semibold">
          {messages.previewHeading}
        </h3>
      )}
      {/* Held at its height while an answer is awaited, so the swap does not move the page. The shares
          are the last good ones, in the muted pair (no opacity). It is silent: the Interview's one
          status region speaks for it. */}
      <div
        ref={bodyRef}
        data-preview-body
        data-pending={kept ? "" : undefined}
        style={pending && reserve > 0 ? { minHeight: reserve } : undefined}
        className={`flex flex-col gap-3 ${kept ? "text-muted" : ""}`}
      >
        {body}
      </div>
      {bequestPrompt && onChooseBasis && onDismissBequestPrompt && (
        <BequestPrompt
          messages={messages}
          text={noticeText(presented, "obligatory_bequest_prompt", notices)}
          choices={bequestPrompt.choices}
          saving={saving}
          failed={failed}
          onChoose={onChooseBasis}
          onDismiss={onDismissBequestPrompt}
        />
      )}
      {disclaimer && <p data-notice="disclaimer" className={`${box} font-semibold`}>{disclaimer}</p>}
      {countryNotice && <p data-notice="country_notice" className="rounded-[6px] border border-current/60 p-3">{countryNotice}</p>}
      {civilLaw && <p data-notice="civil_law" className="rounded-[6px] border border-current/60 p-3">{civilLaw}</p>}
      {countryBeta && (
        <p data-notice="country_beta" className={`${box} flex flex-wrap items-baseline gap-2`}>
          <span data-badge-beta className="rounded-full border border-accent bg-accent-soft px-2 text-badge font-semibold text-accent">
            {messages.countryLawBeta}
          </span>
          <span>{countryBeta}</span>
        </p>
      )}
      {beta && <LocaleBeta locale={locale} text={beta} className={box} />}
      {facts && onAnswerFact && (
        <CountryFacts messages={messages} locale={locale} facts={facts} saving={saving} failed={failed} onAnswer={onAnswerFact} onOffset={onOffset} offsetFault={offsetFault} />
      )}
      {offer && onChooseBasis && (
        <CountryRecalculate messages={messages} locale={locale} update={offer} saving={saving} failed={failed} onRecalculate={onChooseBasis} />
      )}
      {offerCountryLaw && (onOpenCountryLaw
        ? <CountryLawLink messages={messages} onOpen={onOpenCountryLaw} />
        : onChooseBasis && <CountryLawHost messages={messages} locale={locale} basis={basis} saving={saving} failed={failed} onChooseBasis={onChooseBasis} />)}
      {slowLevel > 0 && (
        <p data-slow className="rounded-md border border-line bg-surface px-3 py-2 text-sm text-muted">
          {slowText}
        </p>
      )}
    </section>
  );
}

function AvailableShares({
  messages,
  locale,
  preview,
  labels,
}: {
  messages: Messages["interview"];
  locale: string;
  preview: Available;
  labels: Record<string, string>;
}) {
  const { rows, unallocated, rounding, bequest } = previewRows(preview);
  const presented = preview.presented;
  return (
    <>
      {presented?.school_line?.code === "same_in_all_schools" && (
        <p data-school-agreement className="font-semibold text-accent">{presented.school_line.text}</p>
      )}
      {bequest && <BequestGroup bequest={bequest} labels={labels} messages={messages} />}
      <ul aria-label={messages.previewHeading} className="flex flex-col">
        {rows.map((row) => {
          const blocked = row.blocked || row.fraction === null || row.percent === null;
          return (
            <li
              key={row.heirId}
              data-blocked={blocked ? "" : undefined}
              className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1 border-b border-line py-3 last:border-b-0"
            >
              <span className={`flex min-w-0 flex-col ${blocked ? "text-muted" : ""}`}>
                <bdi>{labels[row.heirId] ?? row.heirId}</bdi>
                <small className="text-muted"><RelationshipText relationship={row.relationship} locale={locale} /></small>
                {row.bequest && !blocked && <BeneficiaryNote messages={messages} />}
              </span>
              {blocked ? (
                <span className="text-sm text-muted">{messages.treeNoShare}</span>
              ) : (
                <span className="ms-auto flex flex-wrap items-baseline justify-end gap-x-3 font-semibold">
                  <bdi dir="ltr">{row.fraction}</bdi>
                  <bdi dir="ltr">{row.percent}</bdi>
                  {row.amount !== null && <bdi dir="auto">{row.amount}</bdi>}
                </span>
              )}
            </li>
          );
        })}
      </ul>
      {unallocated && (
        <p>
          {messages.previewUnallocated}: <bdi dir="ltr">{unallocated.fraction}</bdi>
          {unallocated.amount !== null && <>{" "}(<bdi dir="auto">{unallocated.amount}</bdi>)</>}
        </p>
      )}
      {rounding && (
        <p data-rounding>
          {messages.previewRounding}: <bdi dir="auto">{rounding}</bdi>
        </p>
      )}
      {bequest && <BequestRemainder bequest={bequest} />}
      {presented?.school_line?.code === "country" && (
        <p data-school-line="country" className="font-semibold text-accent">{presented.school_line.text}</p>
      )}
      {presented?.school_line?.code === "school" && (
        <p className="text-sm">{messages.previewSchool.split("{school}").join(presented.school_line.text)}</p>
      )}
      <p>
        <Link href={`/${locale}/results/`} prefetch={false} className={primaryButton}>
          {messages.previewResultsLink}
        </Link>
      </p>
    </>
  );
}

const SLOW_AFTER = 3000;
const STILL_AFTER = 10000;

/** The shares last shown, with the names and relationships they were shown under. */
type Last = {
  caseId: string;
  basis: Basis;
  preview: Available;
  labels: Record<string, string>;
};

/** Whether kept shares rest on a date of death answer given under another Basis than `basis`. */
function restsOnAnotherDate(last: Last, basis: Basis): boolean {
  return !sameBasisOf(last.basis, basis) && (last.preview.country_facts?.some((fact) => fact.date !== undefined) ?? false);
}

/** The one sentence a settled preview adds to the status. */
function settledText(outcome: PreviewResult, messages: Messages["interview"], count: number): string {
  if (outcome.kind === "preview") {
    const preview = outcome.preview;
    if (preview.status === "available") return messages.previewReadyCount.split("{count}").join(String(count));
    if (preview.status === "choose_school") return messages.schoolsDiffer;
    if (preview.status === "unavailable") {
      const reason = preview.reason === "citation_missing" ? messages.countryLawUncited
        : preview.reason === "preset_unavailable" ? messages.countryLawGone
        : (messages.previewReasons as Record<string, string | undefined>)[preview.reason] ?? null;
      return reason ? `${messages.previewUnavailable} ${reason}` : messages.previewUnavailable;
    }
    return "";
  }
  return outcome.kind === "throttled"
    ? messages.previewThrottled
    : outcome.kind === "replaced"
      ? messages.previewGone
      : outcome.kind === "gone"
        ? messages.previewExpired
        : messages.previewFailed;
}

/** The settled signal the Interview root carries, so tests can wait for an accepted calculation. */
export type PreviewSignal = { state: PreviewState; revision: number | null };

/** The bar's one sentence, from existing messages only; it never says "ready" unless shares are settled. */
function barText(view: SharePreviewView, messages: Messages["interview"]): string {
  if (view.state === "pending") return messages.previewWaiting;
  if (view.state === "error") return view.content.kind === "error" ? view.content.text : messages.previewFailed;
  if (view.state === "refused") return messages.previewUnavailable;
  if (view.state === "idle") return messages.previewPrompt;
  return messages.previewReadyCount.split("{count}").join(String(view.heirCount));
}

/** Phone landscape and 400% zoom: the fixed bar would cover too much, so an in-flow button replaces it. */
export const COMPACT_LANDSCAPE_QUERY = "(orientation: landscape) and (max-height: 479.98px)";

/** The in-flow opener shown in place of the bar in compact landscape. */
function SummaryOpenButton({
  messages,
  open,
  onOpen,
  buttonRef,
}: {
  messages: Messages["interview"];
  open: boolean;
  onOpen: () => void;
  buttonRef: RefObject<HTMLButtonElement | null>;
}) {
  return (
    <div data-summary-inflow>
      <button
        ref={buttonRef}
        type="button"
        data-summary-open
        aria-haspopup="dialog"
        aria-expanded={open}
        onClick={onOpen}
        className={`${primaryButton} min-h-11 w-full`}
      >
        {messages.previewHeading}
      </button>
    </div>
  );
}

/**
 * The fixed bottom bar: heir count, readiness, Full results and a separate expand control. It adds no
 * live region; the Interview's one status speaks.
 */
function SummaryBar({
  view,
  messages,
  locale,
  inert,
  open,
  onOpen,
  chevronRef,
}: {
  view: SharePreviewView;
  messages: Messages["interview"];
  locale: string;
  inert: boolean;
  open: boolean;
  onOpen: () => void;
  chevronRef: RefObject<HTMLButtonElement | null>;
}) {
  const [box, setBox] = useState<HTMLDivElement | null>(null);
  useObstruction("bar", box);
  const { content } = view;
  // A failure offers Retry where Full results would be (the results page would fail the same way); a
  // refusal keeps Full results, which lists the refusal reasons.
  const retry = content.kind === "error" && content.retry;
  const results = content.kind === "available" || content.kind === "choose" || content.kind === "refused";
  return (
    <div
      ref={setBox}
      data-summary-bar
      inert={inert}
      className="fixed inset-x-0 bottom-0 z-30 flex min-h-11 flex-wrap items-center justify-between gap-x-3 gap-y-2 max-[359.98px]:flex-col max-[359.98px]:items-stretch border-t-2 border-foreground bg-background px-4 py-2 shadow-summary-bar"
    >
      <span data-summary-text className="flex min-h-11 min-w-0 flex-1 cursor-pointer items-center max-[359.98px]:w-full max-[359.98px]:flex-none" onClick={onOpen}>
        {barText(view, messages)}
      </span>
      <div className="flex items-center gap-2 max-[359.98px]:justify-between">
        {retry && (
          <button
            type="button"
            data-summary-retry
            className={primaryButton}
            // The button goes once the new request starts, so focus is kept in the bar on the chevron.
            onClick={() => { chevronRef.current?.focus(); view.retry(); }}
          >
            {messages.previewRetry}
          </button>
        )}
        {results && (
          <Link href={`/${locale}/results/`} prefetch={false} className={primaryButton}>
            {messages.previewResultsLink}
          </Link>
        )}
        <button
          ref={chevronRef}
          type="button"
          data-summary-expand
          aria-label={messages.previewHeading}
          aria-haspopup="dialog"
          aria-expanded={open}
          onClick={onOpen}
          className={`${buttonClass} inline-flex min-w-11 items-center justify-center px-2`}
        >
          <svg aria-hidden="true" width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <path d="M5 12l5-5 5 5" />
          </svg>
        </button>
      </div>
    </div>
  );
}

/**
 * The summary bar and modal sheet of one lifecycle view. The bar shows only for the root estate
 * (`showBar`), once there are shares, a refusal or a failure to show; the sheet hosts
 * `SharePreviewBody` and keeps no request of its own.
 */
export function SharePreviewSummary({
  view,
  messages,
  locale,
  showBar,
  onChooseSchool,
  onChooseBasis,
  onDismissBequestPrompt,
  onAnswerFact,
  onOffset,
  offsetFault,
  saving = false,
  failed = null,
  focusRoot,
  onStatusSlot,
}: {
  view: SharePreviewView;
  messages: Messages["interview"];
  locale: string;
  /** The root estate is open. */
  showBar: boolean;
  onChooseSchool?: (madhab: SunniId) => void;
  /** Chooses a Basis from the Country list inside the sheet. */
  onChooseBasis?: (basis: Basis) => void;
  /** Stores the dismissal of the Obligatory-bequest prompt; true once it is stored. */
  onDismissBequestPrompt?: () => Promise<boolean>;
  /** Stores an answer to a Country fact question. */
  onAnswerFact?: (answer: FactAnswer) => void;
  /** Stores a gift or voluntary-bequest amount. */
  onOffset?: (offset: OffsetInput) => void;
  offsetFault?: OffsetFault | null;
  saving?: boolean;
  failed?: BasisFailure;
  /** Where focus goes when the chevron is gone at close. */
  focusRoot?: () => void;
  /** Receives the slot inside the open dialog that hosts the Interview's one status node, or null. */
  onStatusSlot?: (slot: HTMLElement | null) => void;
}) {
  const { content } = view;
  // Shares, a refusal and a failure are each something to see: a refusal or failure is never left to
  // the screen-reader-only status (Epic 11 retro F2, owner decision 2026-11-28).
  const settled = content.kind === "available" || content.kind === "choose" || content.kind === "refused" || content.kind === "error";
  const [open, setOpen] = useState(false);
  // An open sheet keeps itself and the bar through every later state of the root estate, and ends only
  // on Close, Escape, a scrim click or when the root estate is left.
  if (open && !showBar) setOpen(false);
  // A bar already shown stays through the next request (a Retry or an edit), so it does not flicker away
  // and take keyboard focus with it.
  const [shown, setShown] = useState(false);
  const visible = showBar && (settled || open || (shown && view.pending));
  if (visible !== shown) setShown(visible);
  const [slot, setSlot] = useState<HTMLElement | null>(null);
  const dialog = useRef<HTMLDialogElement>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  const chevron = useRef<HTMLButtonElement>(null);
  const inflow = useRef<HTMLButtonElement>(null);
  const wasOpen = useRef(false);
  const carryFocus = useRef(false);
  // Whether focus is in the bar or on the opener, which are about to be swapped; focus follows to the new one.
  const rememberFocus = useCallback(() => {
    const active = document.activeElement;
    carryFocus.current = active !== null && (active === inflow.current || active.closest("[data-summary-bar]") !== null);
  }, []);
  const subscribeCompact = useCallback((notify: () => void) => {
    if (typeof window === "undefined" || typeof window.matchMedia !== "function") return () => {};
    const mql = window.matchMedia(COMPACT_LANDSCAPE_QUERY);
    const onChange = () => {
      // The opener in focus is about to be swapped out; remember it so focus can follow to the new one.
      rememberFocus();
      notify();
    };
    mql.addEventListener("change", onChange);
    return () => mql.removeEventListener("change", onChange);
  }, [rememberFocus]);
  const compact = useSyncExternalStore(
    subscribeCompact,
    () => typeof window !== "undefined" && typeof window.matchMedia === "function" && window.matchMedia(COMPACT_LANDSCAPE_QUERY).matches,
    () => false,
  );
  // The bar's last measured height (it is unmounted while the opener shows) against the viewport: a bar
  // taller than a quarter of it would cover what focus scrolls to, so the opener replaces it, as in compact.
  const measured = useObstructionHeight("bar");
  const [lastBar, setLastBar] = useState(0);
  // The viewport height is read on subscribe and on resize only, never on render (a read would force a layout).
  const viewportHeight = useRef(0);
  const subscribeViewport = useCallback((notify: () => void) => {
    const read = () => { viewportHeight.current = window.innerHeight; };
    const onResize = () => {
      rememberFocus();
      read();
      notify();
    };
    read();
    window.addEventListener("resize", onResize);
    return () => window.removeEventListener("resize", onResize);
  }, [rememberFocus]);
  const viewport = useSyncExternalStore(subscribeViewport, () => viewportHeight.current, () => 0);
  // Each new preview state tries the bar again: a tall failure bar must not keep the opener up for the
  // next, shorter one. The bar mounts and is measured; if still too tall the measured-flip below swaps back.
  // One reset per state change, since the previous state is recorded in the same render.
  const [lastState, setLastState] = useState(view.state);
  if (view.state !== lastState) {
    setLastState(view.state);
    if (lastBar !== 0) {
      // Only when height alone (not compact) is showing the opener, so the swap would move focus.
      // eslint-disable-next-line react-hooks/refs -- a read of the focused element, before the swap removes it
      if (!compact && !barFits(lastBar, viewport)) rememberFocus();
      setLastBar(0);
    }
  } else if (measured !== null && measured !== lastBar) {
    // The bar may be measured tall only after it mounted, with focus already in it.
    // eslint-disable-next-line react-hooks/refs -- a read of the focused element, before the swap removes it
    if (barFits(measured, viewport) !== barFits(lastBar, viewport)) rememberFocus();
    setLastBar(measured);
  }
  const swapped = compact || !barFits(lastBar, viewport);
  const sheetOpen = open && showBar;
  const openSheet = useCallback(() => setOpen(true), []);
  // The Country list replaces the sheet body: one dialog, never stacked. It always starts closed.
  const [mode, setMode] = useState<"preview" | "countries">("preview");
  if (!sheetOpen && mode !== "preview") setMode("preview");
  const countriesOpen = sheetOpen && mode === "countries";
  const listHeading = useRef<HTMLHeadingElement>(null);
  const toPreview = useCallback(() => setMode("preview"), []);
  const chooseBasis = useSheetCountryChoice(view.basis, failed, onChooseBasis, toPreview);
  const wasCountries = useRef(false);
  useEffect(() => {
    if (countriesOpen) {
      wasCountries.current = true;
      listHeading.current?.focus();
    } else if (wasCountries.current) {
      wasCountries.current = false;
      // Back to the preview: focus returns to the link that opened the list.
      // The link is absent while the next preview is awaited: the sheet's heading holds focus instead.
      (dialog.current?.querySelector<HTMLElement>("[data-country-law-link]") ?? heading.current)?.focus();
    }
  }, [countriesOpen]);

  useEffect(() => {
    onStatusSlot?.(slot);
    return () => onStatusSlot?.(null);
  }, [slot, onStatusSlot]);

  useEffect(() => {
    const modal = dialog.current;
    if (sheetOpen) {
      if (modal && !modal.open) modal.showModal();
      heading.current?.focus();
      wasOpen.current = true;
    } else {
      if (modal?.open) modal.close();
      if (wasOpen.current) {
        wasOpen.current = false;
        const opener = chevron.current ?? inflow.current;
        if (opener) opener.focus();
        else focusRoot?.();
      }
    }
  }, [sheetOpen, focusRoot]);

  useEffect(() => {
    if (!carryFocus.current) return;
    carryFocus.current = false;
    (swapped ? inflow.current : chevron.current)?.focus();
  }, [swapped]);

  if (!visible) return null;
  return (
    <>
      {swapped ? (
        <SummaryOpenButton messages={messages} open={sheetOpen} onOpen={openSheet} buttonRef={inflow} />
      ) : (
        <SummaryBar view={view} messages={messages} locale={locale} inert={sheetOpen} open={sheetOpen} onOpen={openSheet} chevronRef={chevron} />
      )}
      <dialog
        ref={dialog}
        aria-labelledby="preview-heading"
        data-summary-sheet
        // Escape and the native close both end here; the effect above restores focus.
        onClose={() => setOpen(false)}
        // Escape inside the Country list returns to the preview; the sheet itself stays open.
        onCancel={(event) => {
          if (mode === "countries") {
            event.preventDefault();
            setMode("preview");
          }
        }}
        // A click on the dialog itself (not its content) is a click on the scrim.
        onClick={(event) => { if (event.target === event.currentTarget) setOpen(false); }}
        className="fixed inset-x-0 top-auto bottom-0 m-0 max-h-[78dvh] w-full max-w-none flex-col overflow-hidden rounded-t-sheet border-0 border-t-2 border-foreground bg-background p-0 text-foreground shadow-summary-sheet backdrop:bg-scrim open:flex summary-sheet"
      >
        {/* Nothing is rendered while the sheet is closed: no heading, rows or body outside it. */}
        {sheetOpen && (
          <>
            <div className="flex items-center justify-between gap-3 border-b border-line px-6 py-3">
              <h2 id="preview-heading" ref={heading} tabIndex={-1} className="text-lg font-semibold outline-none">
                {messages.previewHeading}
              </h2>
              <button type="button" className={buttonClass} onClick={() => (countriesOpen ? setMode("preview") : setOpen(false))}>
                {messages.editClose}
              </button>
            </div>
            <div className="min-h-0 flex-1 overflow-y-auto">
              {/* The Interview's one status node is moved here while the sheet is open. */}
              <div ref={setSlot} data-status-slot />
              {countriesOpen ? (
                <section className="flex w-full flex-col gap-3 bg-surface p-6">
                  <CountryLawList
                    messages={messages}
                    locale={locale}
                    basis={heldBasis(view.basis)}
                    saving={saving}
                    failed={failed}
                    onChoose={chooseBasis}
                    headingRef={listHeading}
                  />
                </section>
              ) : (
                <SharePreviewBody
                  {...view}
                  messages={messages}
                  locale={locale}
                  hideHeading
                  saving={saving}
                  failed={failed}
                  onChooseSchool={onChooseSchool}
                  onChooseBasis={onChooseBasis}
                  onDismissBequestPrompt={onDismissBequestPrompt}
                  onAnswerFact={onAnswerFact}
                  onOffset={onOffset}
                  offsetFault={offsetFault}
                  onOpenCountryLaw={() => setMode("countries")}
                />
              )}
            </div>
          </>
        )}
      </dialog>
    </>
  );
}

/**
 * Runs the lifecycle on the Interview and reports the settled signal for the root's `data-preview-*`
 * attributes. It is the one owner of the hook; the summary bar and sheet draw from its one view.
 */
export function SharePreviewController({
  onSignal,
  showBar,
  onChooseSchool,
  onChooseBasis,
  onDismissBequestPrompt,
  onAnswerFact,
  onOffset,
  offsetFault,
  onOffsetsAsked,
  saving,
  failed,
  focusRoot,
  onStatusSlot,
  ...options
}: Parameters<typeof useSharePreview>[0] & {
  onSignal: (signal: PreviewSignal) => void;
  showBar: boolean;
  onChooseSchool?: (madhab: SunniId) => void;
  onChooseBasis?: (basis: Basis) => void;
  onDismissBequestPrompt?: () => Promise<boolean>;
  onAnswerFact?: (answer: FactAnswer) => void;
  onOffset?: (offset: OffsetInput) => void;
  offsetFault?: OffsetFault | null;
  /** Reports whether the pinned law asks offsets for this case, so the deceased form can explain the estate amount. */
  onOffsetsAsked?: (asked: boolean) => void;
  saving?: boolean;
  failed?: BasisFailure;
  focusRoot?: () => void;
  onStatusSlot?: (slot: HTMLElement | null) => void;
}) {
  const view = useSharePreview(options);
  const offsetsAsked = Boolean(view.facts?.offsets);
  useEffect(() => { onOffsetsAsked?.(offsetsAsked); }, [onOffsetsAsked, offsetsAsked]);
  const { state, revision } = view;
  useEffect(() => { onSignal({ state, revision }); }, [onSignal, state, revision]);
  useEffect(() => () => onSignal({ state: "idle", revision: null }), [onSignal]);
  return (
    <SharePreviewSummary
      view={view}
      messages={options.messages}
      locale={options.locale}
      showBar={showBar}
      onChooseSchool={onChooseSchool}
      onChooseBasis={onChooseBasis}
      onDismissBequestPrompt={onDismissBequestPrompt}
      onAnswerFact={onAnswerFact}
      onOffset={onOffset}
      offsetFault={offsetFault}
      saving={saving}
      failed={failed}
      focusRoot={focusRoot}
      onStatusSlot={onStatusSlot}
    />
  );
}
