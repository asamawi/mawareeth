import type { Metadata } from "next";

import { fallbackLocale, localeConfig } from "../i18n/catalog.generated.ts";
import { locales, type Locale } from "../i18n/locale.ts";

/** The canonical origin of the site. */
export const SITE_URL = "https://www.mawareeth.com";

/** The only pages search engines may index; "" is the landing page. */
export const publicPages = ["", "about", "terms", "privacy"] as const;
export type PublicPage = (typeof publicPages)[number];

export function pagePath(locale: string, page: PublicPage): string {
  return page ? `/${locale}/${page}/` : `/${locale}/`;
}

export function canonicalUrl(locale: string, page: PublicPage): string {
  return `${SITE_URL}${pagePath(locale, page)}`;
}

/** The published Locales a page set is built from: the generated registry by default, a fixture registry in tests. */
export type SeoRegistry = {
  locales: readonly string[];
  config: Record<string, { babelLocale: string; languageTag?: string }>;
  fallback: string;
};

const generated: SeoRegistry = { locales, config: localeConfig, fallback: fallbackLocale };

/** One entry per published language for hreflang, plus x-default: the landing page for the landing, else the fallback Locale's page. */
export function languageAlternates(page: PublicPage, registry: SeoRegistry = generated): Record<string, string> {
  return {
    ...Object.fromEntries(registry.locales.map((locale) => [registry.config[locale]?.languageTag ?? locale, canonicalUrl(locale, page)])),
    "x-default": page === "" ? `${SITE_URL}/` : canonicalUrl(registry.fallback, page),
  };
}

/** Every indexable page, in every published language. */
export function publicUrls(registry: SeoRegistry = generated): { locale: Locale; page: PublicPage; url: string }[] {
  return registry.locales.flatMap((locale) =>
    publicPages.map((page) => ({ locale: locale as Locale, page, url: canonicalUrl(locale, page) })),
  );
}

/** The Open Graph locale (`language_REGION`) of a Locale, from its registry Babel locale. */
export function openGraphLocale(registry: SeoRegistry, locale: string): string {
  const { language, region } = new Intl.Locale(registry.config[locale].babelLocale.replace(/_/g, "-")).maximize();
  return region ? `${language}_${region}` : language;
}

/** Metadata of an indexable page: canonical, hreflang alternates and robots index. */
export function pageMetadata(
  locale: string,
  page: PublicPage,
  text: { title: string; description: string },
  registry: SeoRegistry = generated,
): Metadata {
  const url = canonicalUrl(locale, page);
  const primary = openGraphLocale(registry, locale);
  return {
    title: text.title,
    description: text.description,
    robots: { index: true, follow: true },
    alternates: { canonical: url, languages: languageAlternates(page, registry) },
    openGraph: {
      type: "website",
      siteName: "Mawareeth",
      title: text.title,
      description: text.description,
      url,
      locale: primary,
      alternateLocale: [...new Set(registry.locales.filter((other) => other !== locale).map((other) => openGraphLocale(registry, other)))]
        .filter((value) => value !== primary),
    },
  };
}
