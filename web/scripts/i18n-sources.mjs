// Prints the live text of every source as JSON for the local review UI (scripts/review-ui.mjs).
// It reads the files as they are on disk, so a fresh child process always sees the latest edit:
//   node --import ./src/test/loader.mjs scripts/i18n-sources.mjs
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

import { flatten, poTexts } from "../src/i18n/validate.ts";

const web = join(dirname(fileURLToPath(import.meta.url)), "..");
const root = join(web, "..");
const read = (...parts) => readFileSync(join(root, ...parts), "utf8").replace(/\r\n/g, "\n");
const href = (path) => pathToFileURL(join(web, "src", "i18n", path)).href;

const registry = JSON.parse(read("i18n", "locales.json"));
const { messages } = await import(href("messages.ts"));
const { publicText } = await import(href("public-pages.ts"));

const out = { registry, messages: {}, public: {}, po: {}, catalogs: {} };
for (const { code, published } of registry.locales) {
  if (!published) continue;
  out.messages[code] = [...flatten(messages[code])];
  out.public[code] = [...flatten(publicText[code])];
  out.po[code] = [...poTexts(read("locale", code, "LC_MESSAGES", "django.po"))];
  out.catalogs[code] = JSON.parse(read("i18n", "terms", `${code}.json`)).terms;
}
process.stdout.write(JSON.stringify(out));
