// The published Locales and their direction, with no text: client components import from here.
import { localeConfig, locales, type Locale } from "./catalog.generated.ts";
export { locales, type Locale };

export function isLocale(value: string): value is Locale {
  return (locales as readonly string[]).includes(value);
}

/** The reading direction of a Locale; a string that is no Locale reads left to right. */
export function directionOf(locale: string): "rtl" | "ltr" {
  return directionFrom({ locales: locales.map((code) => ({ code, direction: localeConfig[code].direction })) }, locale);
}

/** The direction a registry gives a code, so tests can prove it is derived from the registry and not a literal `ar`. */
export function directionFrom(registry: { locales: readonly { code: string; direction: "rtl" | "ltr" }[] }, code: string): "rtl" | "ltr" {
  return registry.locales.find((entry) => entry.code === code)?.direction ?? "ltr";
}
