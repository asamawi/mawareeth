import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

import { languageAlternates, pageMetadata, publicPages, publicUrls, openGraphLocale, SITE_URL, type SeoRegistry } from "../seo/site.ts";
import { switcherEntries } from "./switcher.ts";
import { generateModule, requiredKeys, validateCatalogs, validateRegistry, type Catalog, type Registry } from "./validate.ts";

// The publish pipeline end to end over a test-only registry: en and ar reviewed, qaa (Latin, ltr) and qab (rtl) pending.
const here = dirname(fileURLToPath(import.meta.url));
const root = join(here, "..", "..", "..");
const json = (...parts: string[]) => JSON.parse(readFileSync(join(...parts), "utf8"));
const codes = json(root, "contracts", "codes.json");
const fixtureRegistry = (): Registry => json(here, "fixtures", "test-locales.json");
const catalogs = (): Record<string, Catalog> => ({
  ar: json(root, "i18n", "terms", "ar.json"),
  en: json(root, "i18n", "terms", "en.json"),
  qaa: json(here, "fixtures", "terms", "qaa.json"),
  qab: json(here, "fixtures", "terms", "qab.json"),
});
const publish = (registry: Registry, ...publishedCodes: string[]) => {
  for (const entry of registry.locales) if (publishedCodes.includes(entry.code)) entry.published = true;
  return registry;
};
const seoOf = (registry: Registry): SeoRegistry => ({
  locales: registry.locales.filter((entry) => entry.published).map((entry) => entry.code),
  config: Object.fromEntries(registry.locales.map((entry) => [entry.code, { babelLocale: entry.babel_locale }])),
  fallback: registry.fallback_locale,
});
const allCodes = ["ar", "en", "qaa", "qab"];

test("the fixture registry validates whether or not the fixtures are published", () => {
  assert.deepEqual(validateRegistry(fixtureRegistry(), allCodes), []);
  assert.deepEqual(validateCatalogs(catalogs(), fixtureRegistry(), codes), []);
  assert.deepEqual(validateRegistry(publish(fixtureRegistry(), "qaa", "qab"), allCodes), []);
  assert.deepEqual(validateCatalogs(catalogs(), publish(fixtureRegistry(), "qaa", "qab"), codes), []);
});

test("an incomplete registry entry names the file, the Locale and the field", () => {
  const cases: [string, (entry: Record<string, unknown>) => void, string][] = [
    ["babel_locale", (entry) => { delete entry.babel_locale; }, "field babel_locale"],
    ["babel_locale id", (entry) => { entry.babel_locale = "fr_CA.UTF-8"; }, "field babel_locale must be a locale identifier"],
    ["direction", (entry) => { entry.direction = "sideways"; }, "field direction"],
    ["pdf_font_stack", (entry) => { entry.pdf_font_stack = []; }, "field pdf_font_stack"],
    ["default_currency", (entry) => { entry.default_currency = "dollars"; }, "field default_currency"],
  ];
  for (const [field, break_, fragment] of cases) {
    const registry = publish(fixtureRegistry(), "qaa");
    break_(registry.locales.find((entry) => entry.code === "qaa") as unknown as Record<string, unknown>);
    const errors = validateRegistry(registry, allCodes);
    assert.equal(errors.length, 1, field);
    assert.ok(errors[0].startsWith("i18n/locales.json: qaa: ") && errors[0].includes(fragment), errors[0]);
  }
});

test("a published Locale missing a required notice key fails and names the file, Locale and key", () => {
  for (const key of ["notice.locale_beta", "notice.civil_law", "preset.sa.notice"]) {
    assert.ok(requiredKeys(codes).includes(key), `${key} is required`);
    const all = catalogs();
    delete all.qaa.terms[key];
    assert.deepEqual(validateCatalogs(all, publish(fixtureRegistry(), "qaa"), codes), [`i18n/terms/qaa.json: qaa: missing key ${key}`]);
    // Unpublished, the same gap blocks nothing.
    assert.deepEqual(validateCatalogs(all, fixtureRegistry(), codes), []);
  }
});

test("the generated module carries a Locale only when it is published, with its review and direction", () => {
  const before = generateModule(fixtureRegistry(), catalogs());
  assert.ok(before.includes('export const locales = ["ar", "en"] as const;'));
  assert.ok(!before.includes("qaa") && !before.includes("qab"));
  const after = generateModule(publish(fixtureRegistry(), "qaa", "qab"), catalogs());
  assert.ok(after.includes('export const locales = ["ar", "en", "qaa", "qab"] as const;'));
  const block = (code: string) => after.slice(after.indexOf(`  "${code}": {`), after.indexOf("  },", after.indexOf(`  "${code}": {`)));
  assert.ok(block("qaa").includes('direction: "ltr"') && block("qaa").includes('review: "pending"') && block("qaa").includes('ownName: "Testish"'));
  assert.ok(block("qab").includes('direction: "rtl"') && block("qab").includes('review: "pending"'));
  assert.ok(block("en").includes('review: "reviewed"'));
});

test("hreflang, the sitemap URLs, Open Graph and the switcher follow the published set", () => {
  const unpublished = fixtureRegistry();
  const published = publish(fixtureRegistry(), "qaa", "qab");
  for (const page of publicPages) {
    assert.deepEqual(Object.keys(languageAlternates(page, seoOf(unpublished))).sort(), ["ar", "en", "x-default"]);
    const languages = languageAlternates(page, seoOf(published));
    assert.deepEqual(Object.keys(languages).sort(), ["ar", "en", "qaa", "qab", "x-default"]);
    assert.equal(languages["x-default"], page === "" ? `${SITE_URL}/` : `${SITE_URL}/en/${page}/`);
    assert.equal(languages.qaa, `${SITE_URL}/qaa/${page ? `${page}/` : ""}`);
  }
  assert.equal(publicUrls(seoOf(unpublished)).length, 8);
  const urls = publicUrls(seoOf(published));
  assert.equal(urls.length, 16);
  assert.equal(new Set(urls.map((entry) => entry.url)).size, 16);
  const metadata = pageMetadata("qaa", "about", { title: "T", description: "D" }, seoOf(published));
  assert.equal(metadata.alternates?.canonical, `${SITE_URL}/qaa/about/`);
  assert.equal(metadata.openGraph?.locale, "en_US");
  assert.deepEqual(metadata.openGraph?.alternateLocale, ["ar_EG"]);
  assert.equal(openGraphLocale(seoOf(published), "qab"), "ar_EG");
  // An underscore Babel id is accepted, and a tag with no likely region falls back to the bare language.
  const babel = (id: string): SeoRegistry => ({ locales: ["x"], config: { x: { babelLocale: id } }, fallback: "x" });
  assert.equal(openGraphLocale(babel("fr_CA"), "x"), "fr_CA");
  assert.equal(openGraphLocale(babel("ur_PK"), "x"), "ur_PK");
  assert.equal(openGraphLocale(babel("tlh"), "x"), "tlh");
  assert.deepEqual(switcherEntries(unpublished).map((entry) => entry.code), ["ar", "en"]);
  assert.deepEqual(switcherEntries(published).map((entry) => [entry.code, entry.ownName, entry.lang, entry.dir]), [
    ["ar", "العربية", "ar", "rtl"], ["en", "English", "en", "ltr"], ["qaa", "Testish", "qaa", "ltr"], ["qab", "اختبار", "qab", "rtl"],
  ]);
});
