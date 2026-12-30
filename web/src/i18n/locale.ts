// The published Locales and their direction, with no text: client components import from here.
import { localeConfig, locales, type Locale } from "./catalog.generated.ts";
export { locales, type Locale };

export function isLocale(value: string): value is Locale {
  return (locales as readonly string[]).includes(value);
}

/** The tag a reader-facing `lang` or `hreflang` carries for a Locale; a string that is no Locale is kept. */
export function languageTag(locale: string): string {
  return isLocale(locale) ? localeConfig[locale].languageTag : locale;
}

/** The Locale code behind a language tag a page carries, for URLs and requests; an unknown tag is kept. */
export function localeOfTag(tag: string): string {
  return locales.find((code) => localeConfig[code].languageTag === tag) ?? tag;
}

/** The page's Locale code, from its `lang` attribute; "" where there is no document. */
export function documentLocale(): string {
  return typeof document === "undefined" ? "" : localeOfTag(document.documentElement.lang);
}

/** The reading direction of a Locale; a string that is no Locale reads left to right. */
export function directionOf(locale: string): "rtl" | "ltr" {
  return directionFrom({ locales: locales.map((code) => ({ code, direction: localeConfig[code].direction })) }, locale);
}

/** The direction a registry gives a code, so tests can prove it is derived from the registry and not a literal `ar`. */
export function directionFrom(registry: { locales: readonly { code: string; direction: "rtl" | "ltr" }[] }, code: string): "rtl" | "ltr" {
  return registry.locales.find((entry) => entry.code === code)?.direction ?? "ltr";
}
