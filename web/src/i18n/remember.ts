import type { Locale } from "./catalog.generated.ts";

/** Django's LANGUAGE_COOKIE_NAME: `/` redirects to the language this cookie holds. */
const LANGUAGE_COOKIE = "django_language";
const ONE_YEAR = 60 * 60 * 24 * 365;

/** Keep the language the visitor picked, so the next visit to `/` opens in it. */
export function rememberLanguage(locale: Locale): void {
  const secure = window.location.protocol === "https:" ? "; Secure" : "";
  document.cookie = `${LANGUAGE_COOKIE}=${locale}; Path=/; Max-Age=${ONE_YEAR}; SameSite=Lax${secure}`;
}
