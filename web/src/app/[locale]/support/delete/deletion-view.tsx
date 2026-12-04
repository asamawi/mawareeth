"use client";
import { useEffect, useRef, useState } from "react";
import { confirmDeletion, type DeletionResult } from "@/api/support";
import type { Messages } from "@/i18n/messages";
import { buttonClass } from "../../interview/form-bits";

const KEY = "mawareeth.support-deletion-token";

/** The token comes from the fragment, which never reaches a server log. It moves to sessionStorage so a reload still works. */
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

export function DeletionView({ messages, locale }: { messages: Messages; locale: string }) {
  const text = messages.supportDeletion;
  const held = useRef<string | null>(null);
  const [token, setToken] = useState<string | null | undefined>(undefined);
  const [attempt, setAttempt] = useState(0);
  const [done, setDone] = useState<{ attempt: number; result: DeletionResult } | null>(null);

  useEffect(() => {
    // A development double-run finds the hash already removed, so the first read is kept.
    held.current = held.current ?? takeToken();
    const timer = window.setTimeout(() => setToken(held.current), 0);
    return () => window.clearTimeout(timer);
  }, []);

  useEffect(() => {
    if (!token || attempt === 0) return;
    const controller = new AbortController();
    void (async () => {
      const result = await confirmDeletion(controller.signal, {}, token);
      if (controller.signal.aborted) return;
      if (result.kind === "deleted" || result.kind === "invalid") forgetToken();
      setDone({ attempt, result });
    })();
    return () => controller.abort();
  }, [attempt, token]);

  const result = done?.attempt === attempt ? done.result : null;
  const contact = <a className="underline" href={`/${locale}/contact/`}>{text.contactLink}</a>;
  if (token === undefined) return null;
  if (token === null || result?.kind === "invalid") {
    return <div className="mx-auto flex w-full max-w-xl flex-col gap-3"><p role="alert">{text.invalid}</p><p>{contact}</p></div>;
  }
  if (result?.kind === "deleted") return <p role="status" className="mx-auto w-full max-w-xl">{text.deleted}</p>;
  if (attempt > 0 && !result) return <p role="status" className="mx-auto w-full max-w-xl">{text.working}</p>;
  return (
    <div className="mx-auto flex w-full max-w-xl flex-col gap-4">
      <p>{text.explanation}</p>
      {result?.kind === "retry" ? <p role="alert">{text.error}</p> : null}
      <button type="button" className={buttonClass} onClick={() => setAttempt((n) => n + 1)}>
        {result?.kind === "retry" ? text.retry : text.confirm}
      </button>
    </div>
  );
}
