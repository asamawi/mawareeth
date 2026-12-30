// Story 19.4: the two optional registry fields, `language_tag` and `term_parentheses`.
import assert from "node:assert/strict";
import { test } from "node:test";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";

import { RelationshipText } from "../app/[locale]/interview/relationship-text.tsx";
import { languageAlternates, type SeoRegistry } from "../seo/site.ts";
import { languageTag, localeOfTag } from "./locale.ts";
import { switcherEntries } from "./switcher.ts";
import { generateModule, validateRegistry, type Catalog, type Registry } from "./validate.ts";

const entry = (code: string, extra: Partial<Registry["locales"][number]> = {}): Registry["locales"][number] => ({
  code, direction: "ltr", babel_locale: "en", numbering_system: "latn", default_currency: "USD", own_name: code,
  pdf_font_stack: ["Noto Sans"], published: true, review: "pending", ...extra,
});
const registry = (extra: Partial<Registry["locales"][number]> = {}): Registry =>
  ({ schema_version: 1, default_locale: "en", fallback_locale: "en", locales: [entry("en"), entry("qaa", extra)] });
const catalog: Catalog = { schema_version: 1, locale: "en", terms: {} };

test("the fields are optional, and a bad value is named", () => {
  assert.deepEqual(validateRegistry(registry(), ["en", "qaa"]), []);
  assert.deepEqual(validateRegistry(registry({ language_tag: "qaa-Hans", term_parentheses: ["（", "）"] }), ["en", "qaa"]), []);
  for (const language_tag of ["", "qab-Hans", "qaa Hans", "qaa-123456789"]) {
    assert.deepEqual(validateRegistry(registry({ language_tag }), ["en", "qaa"]), ["i18n/locales.json: qaa: field language_tag must be a language tag of the code's language"], language_tag);
  }
  for (const term_parentheses of [["("], ["(", ""], ["(", ")", ")"]]) {
    assert.deepEqual(validateRegistry(registry({ term_parentheses }), ["en", "qaa"]), ["i18n/locales.json: qaa: field term_parentheses must be an array of two non-empty strings"]);
  }
});

test("two Locales cannot share a language tag, whether it is set or is the code", () => {
  const shared = registry();
  shared.locales.push(entry("qaa-Hans"));
  assert.deepEqual(validateRegistry(shared, ["en", "qaa", "qaa-Hans"]), []);
  shared.locales[1].language_tag = "qaa-hans";
  assert.deepEqual(validateRegistry(shared, ["en", "qaa", "qaa-Hans"]), ["i18n/locales.json: qaa-Hans: the language tag qaa-hans is already used by qaa"]);
});

test("the generated module fills the defaults in", () => {
  const plain = generateModule(registry(), { en: catalog });
  assert.ok(plain.includes('languageTag: "qaa",') && plain.includes('termParentheses: ["(", ")"],'));
  const set = generateModule(registry({ language_tag: "qaa-Hans", term_parentheses: ["（", "）"] }), { en: catalog });
  assert.ok(set.includes('languageTag: "qaa-Hans",') && set.includes('termParentheses: ["（", "）"],'));
});

test("a tag maps to its Locale code and back, and anything else is kept", () => {
  assert.deepEqual([languageTag("zh"), localeOfTag("zh-Hans")], ["zh-Hans", "zh"]);
  assert.deepEqual([languageTag("de"), localeOfTag("de")], ["de", "de"]);
  assert.deepEqual([languageTag("qaa"), localeOfTag(""), localeOfTag("fr-CA")], ["qaa", "", "fr-CA"]);
});

test("hreflang and the switcher carry the language tag, with and without one", () => {
  const seo: SeoRegistry = { locales: ["en", "zh"], config: { en: { babelLocale: "en" }, zh: { babelLocale: "zh", languageTag: "zh-Hans" } }, fallback: "en" };
  assert.deepEqual(Object.keys(languageAlternates("about", seo)), ["en", "zh-Hans", "x-default"]);
  assert.ok(languageAlternates("about", seo)["zh-Hans"].endsWith("/zh/about/"));
  const entries = switcherEntries({ locales: [
    { code: "en", own_name: "English", direction: "ltr", published: true },
    { code: "zh", own_name: "简体中文", direction: "ltr", published: true, language_tag: "zh-Hans" },
  ] });
  assert.deepEqual(entries.map(({ code, lang }) => [code, lang]), [["en", "en"], ["zh", "zh-Hans"]]);
});

test("a Locale with its own parentheses writes them outside the Arabic bdi; the others keep their markup", () => {
  const relationship = { translated: { text: "T", lang: "x", dir: "ltr" }, original: { text: "ابن", lang: "ar", dir: "rtl" } };
  const markup = (locale: string) => renderToStaticMarkup(createElement(RelationshipText, { relationship, locale }));
  assert.equal(markup("zh"), '<bdi lang="x" dir="ltr">T</bdi>（<bdi lang="ar" dir="rtl">ابن</bdi>）');
  assert.equal(markup("de"), '<bdi lang="x" dir="ltr">T</bdi> <bdi lang="ar" dir="rtl">(ابن)</bdi>');
});
