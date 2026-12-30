// Fails the build unless the static export has the shape Django serves from the site root.
import { existsSync, readdirSync, readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

import { flatten } from "../src/i18n/validate.ts";
import { messages } from "../src/i18n/messages.ts";
import { publicText } from "../src/i18n/public-pages.ts";
import { terms } from "../src/i18n/terms.generated.ts";
import { checkPages, createScanner, scriptsOf } from "./locale-scan.mjs";

import { appVersion, versionMarkup } from "./app-version.mjs";

const out = join(dirname(fileURLToPath(import.meta.url)), "..", "out");
// The published Locales and their directions come from the registry, the only list of Locales.
const registry = JSON.parse(readFileSync(join(dirname(fileURLToPath(import.meta.url)), "..", "..", "i18n", "locales.json"), "utf8"));
const expected = Object.fromEntries(registry.locales.filter((entry) => entry.published).map((entry) => [entry.code, entry.direction]));
// The `lang` a Locale's pages carry: its language tag, else its code.
const languageTags = Object.fromEntries(registry.locales.map((entry) => [entry.code, entry.language_tag ?? entry.code]));
// Every page under a locale that Django links to; each must exist in every locale.
const pages = ["", "interview", "results", "about", "terms", "privacy", "api"];
// Crawler files that must sit at the root of the export.
// Only these pages are indexable; every other page must carry a robots noindex.
const publicPages = ["", "about", "terms", "privacy"];
// Text that belongs to the public pages and must not ship to the private pages' client chunks.
const publicOnlyText = ["Cloudflare Web Analytics", "Cases you start without an account", "الأسئلة الشائعة", "Questions fréquentes"];
const rootFiles = ["robots.txt", "sitemap.xml", "llms.txt"];
const problems = [];

// A root index.html would be served at / and shadow Django's language redirect.
if (existsSync(join(out, "index.html"))) {
  problems.push("out/index.html exists; it would shadow the / language redirect");
}

for (const file of rootFiles) {
  if (!existsSync(join(out, file))) {
    problems.push(`out/${file} is missing`);
  } else if (readFileSync(join(out, file), "utf8").trim() === "") {
    problems.push(`out/${file} is empty`);
  }
}

// WhiteNoise serves every file it finds, so these would answer 200 with no lang or dir.
for (const leftover of ["404", "404.html", "_not-found"]) {
  if (existsSync(join(out, leftover))) {
    problems.push(`out/${leftover} exists; it would be served as a normal page`);
  }
}

function attribute(tag, name) {
  return tag.match(new RegExp(`\\s${name}="([^"]*)"`))?.[1];
}

for (const [locale, dir] of Object.entries(expected)) {
  for (const route of pages) {
    const name = [locale, route, "index.html"].filter(Boolean).join("/");
    const page = join(out, ...name.split("/"));
    if (!existsSync(page)) {
      problems.push(`out/${name} is missing`);
      continue;
    }
    const tag = readFileSync(page, "utf8").match(/<html\b[^>]*>/)?.[0] ?? "";
    if (attribute(tag, "lang") !== languageTags[locale]) {
      problems.push(`out/${name} does not have lang="${languageTags[locale]}"`);
    }
    if (attribute(tag, "dir") !== dir) {
      problems.push(`out/${name} does not have dir="${dir}"`);
    }
  }
}

// Every page's footer carries the release number this build was given (APP_VERSION in a release).
const footerVersion = versionMarkup(appVersion());
for (const locale of Object.keys(expected)) {
  for (const route of pages) {
    const name = [locale, route, "index.html"].filter(Boolean).join("/");
    const page = join(out, ...name.split("/"));
    if (existsSync(page) && !readFileSync(page, "utf8").includes(footerVersion)) {
      problems.push(`out/${name} does not show ${footerVersion} in its footer`);
    }
  }
}

function html(locale, route) {
  const file = join(out, locale, ...(route ? [route] : []), "index.html");
  return existsSync(file) ? readFileSync(file, "utf8") : "";
}

function robotsMeta(markup) {
  return markup.split("<meta ").find((tag) => tag.startsWith("name=\"robots\"") || tag.slice(0, tag.indexOf(">")).includes("name=\"robots\"")) ?? "";
}

for (const locale of Object.keys(expected)) {
  for (const route of publicPages) {
    const markup = html(locale, route);
    const name = `out/${locale}/${route ? `${route}/` : ""}index.html`;
    if (!markup.includes("rel=\"canonical\"")) problems.push(`${name} has no canonical link`);
    if (/noindex/.test(robotsMeta(markup))) problems.push(`${name} has a noindex robots meta`);
  }
  if (!/noindex/.test(robotsMeta(html(locale, "api")))) problems.push(`out/${locale}/api/index.html has no noindex robots meta`);
  const interview = html(locale, "interview");
  if (!/noindex/.test(robotsMeta(interview))) problems.push(`out/${locale}/interview/index.html has no noindex robots meta`);
  // The private pages' scripts must not carry the public pages' text.
  for (const script of new Set(scriptsOf(interview))) {
    const file = join(out, ...script.slice(1).split("/"));
    if (!existsSync(file)) continue;
    const code = readFileSync(file, "utf8");
    for (const marker of publicOnlyText) {
      if (code.includes(marker)) problems.push(`out${script} is loaded by /${locale}/interview/ and contains public-page text "${marker}"`);
    }
  }
}

// No page or script of a Locale carries another Locale's text. The exceptions, the error page's text and
// the switcher's own names, are left out of the markers.
const locales = Object.keys(expected);
const textsOf = (tree) => [...new Set(flatten(tree).values())];
const scanner = createScanner(
  Object.fromEntries(locales.map((locale) => [locale, { messages: textsOf(messages[locale]), terms: textsOf(terms[locale]), public: textsOf(publicText[locale]) }])),
  [...locales.flatMap((locale) => Object.values(messages[locale].pageError)), ...registry.locales.map((entry) => entry.own_name)],
);
const exported = locales.flatMap((locale) =>
  readdirSync(join(out, locale), { recursive: true })
    .filter((file) => file.endsWith(".html"))
    .map((file) => ({ name: `out/${locale}/${file.replaceAll("\\", "/")}`, locale, html: readFileSync(join(out, locale, file), "utf8") })),
);
problems.push(
  ...checkPages(exported, scanner, (script) => {
    const file = join(out, ...script.slice(1).split("/"));
    return existsSync(file) ? readFileSync(file, "utf8") : null;
  }),
);

for (const problem of problems) {
  console.error(`check-export: ${problem}`);
}
if (problems.length > 0) {
  process.exit(1);
}
console.log("check-export: ok");
