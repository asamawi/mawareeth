import { fallbackLocale, locales, type Locale } from "./catalog.generated.ts";

/** Return to the current page after authentication. */
export function loginHref(pathname: string): string {
  const locale = pathname.split("/")[1];
  return `/${(locales as readonly string[]).includes(locale) ? locale : fallbackLocale}/login/?next=${encodeURIComponent(pathname)}`;
}

export type AuthLink = { kind: "login" | "signup"; href: string };

/** Signup and login stay available to everyone except a visitor known to be logged in. */
export function authLinks(authenticated: boolean, locale: Locale, pathname: string): AuthLink[] {
  if (authenticated) return [];
  return [
    { kind: "login", href: loginHref(pathname) },
    { kind: "signup", href: signupHref(locale, pathname) },
  ];
}

/** The same page in another language. `suffix` is the current `search + hash`: shared, received,
 * invite and deletion pages carry their key in the fragment, so dropping it breaks the page. */
export function pathForLocale(pathname: string, target: Locale, suffix = ""): string {
  const [, , ...rest] = pathname.split("/");
  const tail = rest.filter(Boolean).join("/");
  return `${tail ? `/${target}/${tail}/` : `/${target}/`}${suffix}`;
}

export function signupHref(locale: string, pathname: string): string {
  return `/${locale}/signup/?next=${encodeURIComponent(pathname)}`;
}

export function resultsResumePath(locale: string, action: "save" | "share" | "whatsapp"): string {
  return `/${locale}/results/?resume=${action}`;
}

/** The wa.me link that opens WhatsApp with the message prefilled. */
export function whatsappHref(message: string): string {
  return `https://wa.me/?text=${encodeURIComponent(message)}`;
}

/** The wa.me click-to-chat link with a specific support number and locale-specific greeting.
 * wa.me takes digits only, so a "+966 55..." style number is reduced to its digits. */
export function contactWhatsappHref(number: string, greeting: string): string {
  return `https://wa.me/${number.replace(/\D/g, "")}?text=${encodeURIComponent(greeting)}`;
}

export function casesPath(locale: string): string { return `/${locale}/cases/`; }

export function sharedPath(locale: string): string { return `/${locale}/shared/`; }

/** The link an owner hands out. The token sits in the fragment, so it never reaches a server log or Referer. */
export function shareUrl(origin: string, locale: string, token: string): string {
  return `${origin}${sharedPath(locale)}#${token}`;
}

export function interviewPath(locale: string): string { return `/${locale}/interview/`; }
export function invitePath(locale: string): string { return `/${locale}/invite/`; }
export function receivedPath(locale: string, id: number): string { return `/${locale}/received/#${id}`; }

/** The page that explains the public API, its free limit and its terms. */
export function apiPagePath(locale: string): string { return `/${locale}/api/`; }

/** The Contact topic an API key is asked for under (support/topics.py). */
export const API_TOPIC = "api_access";

/** Contact, with "API access" preselected. */
export function apiKeyRequestPath(locale: string): string { return `/${locale}/contact/?topic=${API_TOPIC}`; }
