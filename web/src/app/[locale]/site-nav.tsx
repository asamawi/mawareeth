"use client";

import { useEffect, useRef, useState } from "react";
import { submitAuth } from "@/api/auth";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import type { Locale, Messages } from "@/i18n/messages";
import { rememberLanguage } from "@/i18n/remember";
import { switcherEntries } from "@/i18n/switcher";
import { authLinks, pathForLocale, casesPath } from "@/i18n/paths";
import { autosave } from "@/interview/autosave";

import { BrandLogo } from "./brand-logo";
import { useAuthState } from "./use-session";
import { buttonClass } from "./interview/form-bits";

const linkClass =
  "rounded px-1 underline-offset-4 hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-current";

/** The sign-out strings outside `nav`: its errors and the discard question. */
export type SignOutText = Pick<Messages["auth"], "logout" | "pending" | "error" | "throttled"> &
  Pick<Messages["cases"], "discardTitle" | "discardBody" | "discardNo">;

export function SiteNav({ locale, nav, signOut }: { locale: Locale; nav: Messages["nav"]; signOut: SignOutText }) {
  const pathname = usePathname() ?? `/${locale}/`;
  const authenticated = useAuthState() === "authenticated";
  const router = useRouter();
  // The language links keep the query and fragment: shared, received, invite and deletion pages
  // carry their key in the fragment. Static export renders without them, so read them after mount.
  const [suffix, setSuffix] = useState("");
  useEffect(() => {
    const sync = () => setSuffix(window.location.search + window.location.hash);
    sync();
    window.addEventListener("hashchange", sync);
    window.addEventListener("popstate", sync);
    return () => { window.removeEventListener("hashchange", sync); window.removeEventListener("popstate", sync); };
  }, [pathname]);

  // The language menu is a native disclosure; it also closes on Escape and on a press or focus outside it.
  const languageMenu = useRef<HTMLDetailsElement>(null);
  useEffect(() => {
    const closeOutside = (event: Event) => {
      const menu = languageMenu.current;
      if (menu?.open && !menu.contains(event.target as Node)) menu.open = false;
    };
    document.addEventListener("pointerdown", closeOutside);
    document.addEventListener("focusin", closeOutside);
    return () => { document.removeEventListener("pointerdown", closeOutside); document.removeEventListener("focusin", closeOutside); };
  }, []);
  const languages = switcherEntries();
  const currentLanguage = languages.find((entry) => entry.code === locale);

  const [loggingOut, setLoggingOut] = useState(false);
  const [logoutError, setLogoutError] = useState("");
  // The discard question of a sign-out whose pending save did not succeed.
  const [discarding, setDiscarding] = useState(false);
  const dialog = useRef<HTMLDialogElement>(null);
  const safe = useRef<HTMLButtonElement>(null);
  const pressed = useRef<HTMLElement | null>(null);
  useEffect(() => {
    if (!discarding || !dialog.current || dialog.current.open) return;
    dialog.current.showModal?.();
    safe.current?.focus();
  }, [discarding]);
  async function requestLogout(button: HTMLElement) {
    pressed.current = button;
    setLoggingOut(true);
    setLogoutError("");
    const outcome = await autosave.flush();
    if (outcome === "unsaved") { setLoggingOut(false); setDiscarding(true); return; }
    await logout();
  }
  function closeDiscard() {
    if (dialog.current?.open) dialog.current.close();
    setDiscarding(false);
    pressed.current?.focus();
  }
  async function logout() {
    setLoggingOut(true);
    const result = await submitAuth("logout", locale, {});
    if (result && result.status === 200) window.location.assign(`/${locale}/`);
    else { setLoggingOut(false); setLogoutError(result?.status === 429 ? signOut.throttled : signOut.error); }
  }

  return (
    <nav
      aria-label={nav.label}
      className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 border-b border-current/20 px-6 py-3"
    >
      <div className="flex flex-wrap items-center gap-4">
        {/* prefetch is off on every Link: the static export lays its prefetch files out in
            nested folders, so each prefetch would be a wasted request ending in a Django 404. */}
        <Link href={`/${locale}/`} prefetch={false} className={`${linkClass} inline-flex items-center`}>
          <BrandLogo script={locale === "ar" ? "arabic" : "latin"} className="h-10 w-auto" />
          <span className="sr-only">{nav.home}</span>
        </Link>
        <Link href={`/${locale}/interview/`} prefetch={false} className={linkClass}>
          {nav.interview}
        </Link>
      </div>
      <div className="ms-auto flex flex-wrap items-center gap-4">
        {authenticated && <Link href={casesPath(locale)} prefetch={false} className={linkClass}>{nav.cases}</Link>}
        {authenticated && <a href={`/${locale}/account/`} className={linkClass}>{nav.account}</a>}
        {authenticated && <button className={linkClass} disabled={loggingOut} onClick={(event) => void requestLogout(event.currentTarget)}>{loggingOut ? signOut.pending : signOut.logout}</button>}
        {logoutError && <p role="alert">{logoutError}</p>}
        {discarding && (
          <dialog ref={dialog} aria-labelledby="signout-discard-title" aria-describedby="signout-discard-body" className="m-auto max-w-md rounded border bg-white p-6 text-black backdrop:bg-black/50" onCancel={(event) => { event.preventDefault(); closeDiscard(); }}>
            <h2 id="signout-discard-title" className="text-xl font-semibold">{signOut.discardTitle}</h2>
            <p id="signout-discard-body" className="my-4">{signOut.discardBody}</p>
            <div className="flex flex-wrap gap-3">
              <button type="button" ref={safe} className={buttonClass} onClick={closeDiscard}>{signOut.discardNo}</button>
              <button type="button" className={buttonClass} onClick={() => { if (dialog.current?.open) dialog.current.close(); setDiscarding(false); void logout(); }}>{nav.discardAndSignOut}</button>
            </div>
          </dialog>
        )}
        {authLinks(authenticated, locale, pathname).map((link) => (
          <a key={link.kind} href={link.href} className={linkClass}>
            {nav[link.kind]}
          </a>
        ))}
        <details
          ref={languageMenu}
          className="group relative ms-auto"
          onKeyDown={(event) => {
            if (event.key !== "Escape" || !event.currentTarget.open) return;
            event.currentTarget.open = false;
            event.currentTarget.querySelector("summary")?.focus();
          }}
        >
          <summary className="flex min-h-11 cursor-pointer list-none items-center gap-2 rounded-md border border-line px-3 hover:bg-surface focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-current [&::-webkit-details-marker]:hidden">
            <span className="sr-only">{nav.language}: </span>
            <span lang={currentLanguage?.lang} dir={currentLanguage?.dir}>{currentLanguage?.ownName}</span>
            <svg aria-hidden="true" viewBox="0 0 12 12" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" className="h-3 w-3 group-open:rotate-180"><path d="m2.5 4.5 3.5 3.5 3.5-3.5" /></svg>
          </summary>
          <ul aria-label={nav.language} className="absolute end-0 top-full z-50 mt-1 w-max min-w-full rounded-lg border border-line bg-background py-1 text-foreground shadow-lg">
            {languages.map((entry) => { const target = entry.code as Locale; return (
              <li key={target}>
                {target === locale ? (
                  <span aria-current="true" lang={entry.lang} dir={entry.dir} className="flex min-h-11 items-center px-4 font-semibold">
                    {entry.ownName}
                  </span>
                ) : (
                  <Link
                    href={pathForLocale(pathname, target, suffix)}
                    prefetch={false}
                    onClick={(event) => {
                      rememberLanguage(target);
                      // Pages may rewrite the URL with replaceState, which fires no event: use the live one.
                      if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
                      event.preventDefault();
                      if (languageMenu.current) languageMenu.current.open = false;
                      router.push(pathForLocale(pathname, target, window.location.search + window.location.hash));
                    }}
                    lang={entry.lang}
                    dir={entry.dir}
                    hrefLang={entry.lang}
                    className={"flex min-h-11 items-center px-4 hover:bg-surface focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-current"}
                  >
                    {entry.ownName}
                  </Link>
                )}
              </li>
            ); })}
          </ul>
        </details>
      </div>
    </nav>
  );
}
