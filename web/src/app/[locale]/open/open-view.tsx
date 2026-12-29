"use client";
import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { startCase } from "@/api/case";
import { checkPrefill, redeemPrefill, type Agreed } from "@/api/prefill";
import type { Messages } from "@/i18n/messages";
import { interviewPath } from "@/i18n/paths";
import { writeOpenHandoff } from "@/interview/open-handoff";
import { buttonClass } from "../interview/form-bits";

const KEY = "mawareeth.prefill-token";

/** The token from the fragment, which is then dropped from the address; kept per tab for a reload. */
function takeToken(): string | null {
  const token = window.location.hash.slice(1);
  if (token) {
    try { sessionStorage.setItem(KEY, token); } catch { /* Still usable this load. */ }
    history.replaceState(history.state, "", location.pathname + location.search);
    return token;
  }
  try { return sessionStorage.getItem(KEY); } catch { return null; }
}

function forgetToken() {
  try { sessionStorage.removeItem(KEY); } catch { /* Nothing to remove. */ }
}

type Problem = "throttled" | "failed" | null;
type View =
  | { name: "checking"; problem: Problem }
  | { name: "ready"; problem: Problem }
  | { name: "replace"; agreed: Agreed; problem: Problem }
  | { name: "expired"; problem: Problem };

export function OpenView({ messages, locale }: { messages: Messages; locale: string }) {
  const router = useRouter();
  const [token, setToken] = useState<string | null | undefined>(undefined);
  const [view, setView] = useState<View>({ name: "checking", problem: null });
  const [busy, setBusy] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const running = useRef<AbortController | null>(null);
  const safeChoice = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    const read = () => {
      // What an earlier link in this tab was doing must not act on this one.
      running.current?.abort();
      setBusy(false);
      setToken(takeToken());
      setAttempt((n) => n + 1); // The same link again must be checked again.
      setView({ name: "checking", problem: null });
    };
    const timer = window.setTimeout(read, 0);
    // A second link pasted into this tab changes only the fragment: no reload happens.
    const changed = () => { if (window.location.hash.length > 1) read(); };
    window.addEventListener("hashchange", changed);
    return () => {
      window.clearTimeout(timer);
      window.removeEventListener("hashchange", changed);
      running.current?.abort();
    };
  }, []);

  useEffect(() => {
    if (!token) return;
    const controller = new AbortController();
    void (async () => {
      const result = await checkPrefill(controller.signal, token);
      if (controller.signal.aborted) return;
      if (result.kind === "unusable") forgetToken();
      setView(result.kind === "ready" ? { name: "ready", problem: null }
        : result.kind === "unusable" ? { name: "expired", problem: null }
        : { name: "checking", problem: result.kind });
    })();
    return () => controller.abort();
  }, [attempt, token]);

  useEffect(() => {
    if (view.name === "replace") safeChoice.current?.focus();
  }, [view]);

  async function open(agreed: Agreed | null) {
    if (!token || busy) return;
    const controller = new AbortController();
    running.current = controller;
    setBusy(true);
    const result = await redeemPrefill(controller.signal, token, agreed);
    if (controller.signal.aborted) return;
    if (result.kind === "opened") {
      forgetToken();
      writeOpenHandoff(result.case.id);
      // The Interview opens in the Locale of the calculation; another Locale needs a full load.
      if (result.locale === locale) router.replace(interviewPath(result.locale));
      else window.location.replace(interviewPath(result.locale));
      return;
    }
    setBusy(false);
    if (result.kind === "unusable") {
      forgetToken();
      setView({ name: "expired", problem: null });
    } else if (result.kind === "exists") {
      setView({ name: "replace", agreed: { caseId: result.caseId, revision: result.revision }, problem: null });
    } else {
      setView((current) => ({ ...current, problem: result.kind }));
    }
  }

  async function newCase() {
    if (busy) return;
    const controller = new AbortController();
    running.current = controller;
    setBusy(true);
    const result = await startCase(controller.signal);
    if (controller.signal.aborted) return;
    if (result.kind === "started") writeOpenHandoff(result.case.id);
    // With a live Case nothing is replaced: the Interview offers to resume it or start over.
    if (result.kind === "started" || result.kind === "exists") {
      router.push(interviewPath(locale));
      return;
    }
    setBusy(false);
    setView({ name: "expired", problem: result.kind });
  }

  const text = messages.prefill;
  const alert = view.problem && <p role="alert">{view.problem === "throttled" ? messages.shared.throttled : text.error}</p>;

  if (token === null || view.name === "expired") {
    return (
      <div className="flex flex-col items-start gap-3">
        <h2 className="text-xl font-semibold">{messages.interview.expiredTitle}</h2>
        <p>{text.expiredBody}</p>
        {alert}
        <button type="button" className={buttonClass} disabled={busy} onClick={() => void newCase()}>{messages.cases.newCase}</button>
      </div>
    );
  }
  if (view.name === "checking") {
    if (!view.problem) return <p role="status">{text.loading}</p>;
    return (
      <div className="flex flex-col items-start gap-3">
        {alert}
        <button type="button" className={buttonClass} onClick={() => { setView({ name: "checking", problem: null }); setAttempt((n) => n + 1); }}>{messages.shared.retry}</button>
      </div>
    );
  }
  return (
    <div className="flex flex-col items-start gap-3">
      <p>{text.intro}</p>
      {view.name === "replace" ? (
        <>
          <p role="alert">{text.replaceBody}</p>
          <div className="flex flex-wrap gap-3">
            <button type="button" className={buttonClass} disabled={busy} onClick={() => void open(view.agreed)}>{text.replaceYes}</button>
            <button type="button" ref={safeChoice} className={buttonClass} disabled={busy} onClick={() => setView({ name: "ready", problem: null })}>{messages.interview.startOverNo}</button>
          </div>
        </>
      ) : (
        <button type="button" className={buttonClass} disabled={busy} onClick={() => void open(null)}>{text.open}</button>
      )}
      {busy && <p role="status">{text.opening}</p>}
      {alert}
    </div>
  );
}
