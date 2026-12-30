// Finds text of a foreign Locale in exported pages and their scripts. check-export.mjs reads the files;
// src/i18n/locale-scan.test.ts proves what is rejected.

// Long enough to be no chance match, and free of characters that HTML or a bundler may write another way.
const isDistinctive = (text) => text.length >= (/^[\x20-\x7e]*$/.test(text) ? 24 : 8) && !/["'`\\\n\r]/.test(text);
// The shortest marker, so markers can be looked up by how they start.
const PREFIX = 8;
const ENTITIES = { amp: "&", lt: "<", gt: ">" };

const unescaped = (source) =>
  source
    .replace(/\\u([0-9a-fA-F]{4})|\\x([0-9a-fA-F]{2})/g, (_match, u, x) => String.fromCharCode(parseInt(u ?? x, 16)))
    .replace(/&(amp|lt|gt);/g, (_match, name) => ENTITIES[name]);

/**
 * `texts` holds each Locale's strings by kind (`messages`, `terms`, `public`). `allowed` are the strings
 * any page may carry in every Locale. A marker is a string that no other Locale has, so a page's own
 * text never matches another Locale.
 */
export function createScanner(texts, allowed) {
  const problems = [];
  const locales = Object.keys(texts);
  const corpus = Object.fromEntries(locales.map((locale) => [locale, Object.values(texts[locale]).flat().join("\n")]));
  const exempt = allowed.join("\n");
  const index = new Map();
  for (const locale of locales) {
    for (const [kind, strings] of Object.entries(texts[locale])) {
      const markers = strings.filter(
        (text) => isDistinctive(text) && !exempt.includes(text) && locales.every((other) => other === locale || !corpus[other].includes(text)),
      );
      if (markers.length === 0) problems.push(`no distinctive string of the ${locale} ${kind} to look for`);
      for (const text of markers) {
        const start = text.slice(0, PREFIX);
        if (!index.has(start)) index.set(start, []);
        index.get(start).push({ locale, text });
      }
    }
  }

  /** The first marker of each Locale found in `source`, by Locale. */
  function find(source) {
    const text = unescaped(source);
    const found = new Map();
    for (let at = 0; at + PREFIX <= text.length; at += 1) {
      for (const marker of index.get(text.slice(at, at + PREFIX)) ?? []) {
        if (!found.has(marker.locale) && text.startsWith(marker.text, at)) found.set(marker.locale, marker.text);
      }
    }
    return found;
  }

  return { problems, find };
}

export function scriptsOf(markup) {
  return markup.split('"').filter((token) => token.startsWith("/_next/static/") && token.endsWith(".js"));
}

/**
 * Checks each page's HTML and every script it references. `pages` are `{ name, locale, html }`;
 * `readScript(src)` gives a script's source, or null when it does not exist, and is asked once per script.
 */
export function checkPages(pages, scanner, readScript) {
  const problems = [...scanner.problems];
  const scripts = new Map();
  const report = (what, locale, found) => {
    for (const [other, marker] of found) {
      if (other !== locale) problems.push(`${what} contains ${other} text "${marker}"`);
    }
  };
  for (const { name, locale, html } of pages) {
    report(name, locale, scanner.find(html));
    for (const script of new Set(scriptsOf(html))) {
      if (!scripts.has(script)) {
        const source = readScript(script);
        scripts.set(script, source === null ? null : scanner.find(source));
      }
      const found = scripts.get(script);
      if (found === null) problems.push(`${name} references ${script}, which is missing`);
      else report(`${name} loads ${script}, which`, locale, found);
    }
  }
  return problems;
}
