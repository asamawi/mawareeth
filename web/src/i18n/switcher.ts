import { localeConfig, locales } from "./catalog.generated.ts";

export type SwitcherEntry = { code: string; ownName: string; lang: string; dir: "rtl" | "ltr" };

type SwitcherRegistry = { locales: readonly { code: string; own_name: string; direction: "rtl" | "ltr"; published: boolean; language_tag?: string }[] };

/** The language switcher's items: every published Locale once, in its own script, with its own lang and dir. */
export function switcherEntries(registry: SwitcherRegistry = generatedRegistry()): SwitcherEntry[] {
  return registry.locales
    .filter((entry) => entry.published)
    .map((entry) => ({ code: entry.code, ownName: entry.own_name, lang: entry.language_tag ?? entry.code, dir: entry.direction }));
}

function generatedRegistry(): SwitcherRegistry {
  return {
    locales: locales.map((code) => ({
      code, own_name: localeConfig[code].ownName, language_tag: localeConfig[code].languageTag, direction: localeConfig[code].direction, published: true,
    })),
  };
}
