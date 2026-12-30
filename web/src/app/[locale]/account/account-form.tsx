"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { accountStatus, saveAccount } from "@/api/auth";
import { loginHref } from "@/i18n/paths";
import { directionOf, type Locale } from "@/i18n/locale";
import type { Messages } from "@/i18n/messages";

type Phase = "loading" | "ready" | "saving" | "saved" | "error";

export function AccountForm({ locale, auth: t, text: a }: { locale: Locale; auth: Messages["auth"]; text: Messages["account"] }) {
  const formRef = useRef<HTMLFormElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const [phase, setPhase] = useState<Phase>("loading");
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [hasPassword, setHasPassword] = useState(false);
  const [errors, setErrors] = useState<Record<string, string[]>>({});
  const [notice, setNotice] = useState("");
  const accountPath = `/${locale}/account/`;

  useEffect(() => {
    const controller = new AbortController();
    accountStatus(locale, controller.signal).then((result) => {
      if (controller.signal.aborted) return;
      if (result.status === 403) window.location.assign(loginHref(accountPath));
      else if (result.status === 200 && typeof result.username === "string") {
        setUsername(result.username); setEmail(result.email ?? ""); setHasPassword(result.has_password === true); setPhase("ready");
      } else { setNotice(result.status === 429 ? t.throttled : t.error); setPhase("error"); }
    }).catch(() => { if (!controller.signal.aborted) { setNotice(t.error); setPhase("error"); } });
    return () => controller.abort();
  }, [locale, accountPath, t]);

  useEffect(() => {
    if (Object.keys(errors).length) formRef.current?.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus();
  }, [errors]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (phase === "loading" || phase === "saving" || phase === "error") return;
    const typed = (event.currentTarget.elements.namedItem("username") as HTMLInputElement).value;
    setPhase("saving"); setErrors({}); setNotice("");
    const result = await saveAccount(locale, { username: typed });
    if (!result) { setNotice(t.error); setPhase("ready"); return; }
    if (result.status === 403) { window.location.assign(loginHref(accountPath)); return; }
    if (result.status === 429) { setNotice(t.throttled); setPhase("ready"); return; }
    if (result.errors) { setErrors(result.errors); setPhase("ready"); return; }
    if (result.status !== 200 || typeof result.username !== "string") { setNotice(t.error); setPhase("ready"); return; }
    if (inputRef.current) inputRef.current.value = result.username;
    setUsername(result.username); setEmail(result.email ?? email); setHasPassword(result.has_password === true);
    setNotice(a.saved); setPhase("saved");
  }

  const usernameErrors = errors.username;
  return <main className="mx-auto max-w-lg space-y-5 p-6" dir={directionOf(locale)}>
    <h1 className="text-2xl font-semibold">{a.heading}</h1>
    {phase === "loading" && <p role="status">{t.pending}</p>}
    {notice && <p role="status">{notice}</p>}
    {(phase === "ready" || phase === "saving" || phase === "saved") && <>
      <form ref={formRef} method="post" onSubmit={submit} className="space-y-4">
        {errors.__all__?.map((error) => <p role="alert" key={error}>{error}</p>)}
        <div>
          <label htmlFor="username" className="block">{t.username}</label>
          <input className="w-full rounded border p-2" id="username" name="username" ref={inputRef} required autoComplete="username" readOnly={phase === "saving"}
            defaultValue={username} onChange={() => { if (phase === "saved") { setPhase("ready"); setNotice(""); } }}
            aria-invalid={!!usernameErrors} aria-describedby={usernameErrors ? "username-errors" : undefined} />
          {usernameErrors && <div id="username-errors">{usernameErrors.map((error) => <p role="alert" key={error}>{error}</p>)}</div>}
        </div>
        <div>
          <span className="block">{t.email}</span>
          <p id="account-email" dir="ltr" className="p-2">{email}</p>
          <p>{a.emailNote} <a className="underline" href={`/${locale}/contact/`}>{a.contactLink}</a></p>
        </div>
        <button className="rounded border px-4 py-2" disabled={phase === "saving"}>{phase === "saving" ? t.pending : a.save}</button>
      </form>
      {hasPassword && <p><a className="underline" href={`/${locale}/password-change/`}>{a.passwordLink}</a></p>}
    </>}
  </main>;
}
