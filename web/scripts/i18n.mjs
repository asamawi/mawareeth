// Validates the Locale registry, the fiqh term catalogs, the per-Locale text in src/i18n/locales/ and the
// .po files, and keeps the generated Next.js modules in step. Run with the test loader so it can import .ts files:
//   node --import ./src/test/loader.mjs scripts/i18n.mjs [--write]
import { existsSync, mkdirSync, readFileSync, readdirSync, unlinkSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

import {
  COPY_REVIEW_FILE,
  COPY_REVIEW_VIEW_FILE,
  GENERATED_FILE,
  LOCALES_DIR,
  PAGE_ERRORS_FILE,
  catalogFile,
  copyReviewDriftErrors,
  driftErrors,
  flatten,
  generateLocaleFiles,
  generateModule,
  generatePageErrors,
  messagesFile,
  publicPagesFile,
  poFile,
  poTexts,
  renderCopyReview,
  validateCatalogs,
  validateCopyReview,
  validatePo,
  validateRegistry,
  validateTrees,
} from "../src/i18n/validate.ts";

const web = join(dirname(fileURLToPath(import.meta.url)), "..");
const root = join(web, "..");
const write = process.argv.includes("--write");
const read = (...parts) => readFileSync(join(root, ...parts), "utf8").replace(/\r\n/g, "\n");
const fail = (errors) => {
  for (const error of errors) console.error(error);
  console.error(`${errors.length} i18n problem${errors.length === 1 ? "" : "s"}`);
  process.exit(1);
};

let registry;
try {
  registry = JSON.parse(read("i18n", "locales.json"));
} catch (error) {
  fail([`i18n/locales.json: -: cannot read the registry (${error.message})`]);
}
const termsDir = join(root, "i18n", "terms");
const present = existsSync(termsDir) ? readdirSync(termsDir).filter((f) => f.endsWith(".json")).map((f) => f.slice(0, -5)) : [];
const errors = validateRegistry(registry, present);
if (errors.length) fail(errors);

const codes = JSON.parse(read("contracts", "codes.json"));
const catalogs = {};
for (const { code } of registry.locales) {
  try {
    catalogs[code] = JSON.parse(read("i18n", "terms", `${code}.json`));
  } catch (error) {
    errors.push(`${catalogFile(code)}: ${code}: cannot read the catalog (${error.message})`);
  }
}
errors.push(...validateCatalogs(catalogs, registry, codes));
if (errors.length) fail(errors);

/** Writes a generated module, or fails on drift. */
function keep(file, generated) {
  const path = join(root, file);
  if (write) {
    writeFileSync(path, generated, "utf8");
    return [];
  }
  return driftErrors(existsSync(path) ? readFileSync(path, "utf8") : null, generated, file);
}

// The hand-written text of each published Locale. The generated indexes import it, so a missing file is named here.
const missing = registry.locales
  .filter((entry) => entry.published)
  .flatMap(({ code }) => [messagesFile(code), publicPagesFile(code)].map((file) => ({ code, file })))
  .filter(({ file }) => !existsSync(join(root, file)))
  .map(({ code, file }) => `${file}: ${code}: the file is missing`);
if (missing.length) fail(missing);

// The generated modules come next: the text files and their indexes import each other.
mkdirSync(join(root, LOCALES_DIR), { recursive: true });
const files = { [GENERATED_FILE]: generateModule(registry, catalogs), ...generateLocaleFiles(registry, catalogs) };
const drift = Object.entries(files).flatMap(([file, generated]) => keep(file, generated));
// The terms of a Locale that is no longer published must not stay behind.
for (const name of readdirSync(join(root, LOCALES_DIR))) {
  const file = `${LOCALES_DIR}/${name}`;
  if (!name.endsWith(".terms.generated.ts") || file in files) continue;
  if (write) unlinkSync(join(root, file));
  else drift.push(`${file}: -: generated output drift: run npm run i18n:write`);
}
if (drift.length) fail(drift);

const href = (path) => pathToFileURL(join(web, "src", "i18n", path)).href;
const { messages } = await import(href("messages.ts"));
const { publicText } = await import(href("public-pages.ts"));
errors.push(...validateTrees(messagesFile, messages, registry));
errors.push(...validateTrees(publicPagesFile, publicText, registry));
const po = {};
for (const { code, published } of registry.locales) {
  if (!published) continue;
  try {
    po[code] = read("locale", code, "LC_MESSAGES", "django.po");
  } catch (error) {
    errors.push(`${poFile(code)}: ${code}: cannot read the gettext catalog (${error.message})`);
  }
}
errors.push(...validatePo(po, registry));
if (errors.length) fail(errors);
const pageErrorDrift = keep(PAGE_ERRORS_FILE, generatePageErrors(registry, messages));
if (pageErrorDrift.length) fail(pageErrorDrift);

// The keyed checklist of general-copy review outcomes, and the owner's markdown view of it.
let copyReview;
try {
  copyReview = JSON.parse(read("i18n", "copy-review.json"));
} catch (error) {
  fail([`${COPY_REVIEW_FILE}: -: cannot read the checklist (${error.message})`]);
}
const sources = { messages: {}, public: {}, po: {}, catalogs: {} };
for (const { code, published } of registry.locales) {
  if (!published) continue;
  sources.messages[code] = flatten(messages[code]);
  sources.public[code] = flatten(publicText[code]);
  sources.po[code] = poTexts(po[code]);
  sources.catalogs[code] = catalogs[code].terms;
}
errors.push(...validateCopyReview(copyReview, sources));
if (errors.length) fail(errors);
const view = renderCopyReview(copyReview, sources);
const viewPath = join(root, COPY_REVIEW_VIEW_FILE);
if (write) {
  writeFileSync(viewPath, view, "utf8");
} else {
  const drift = copyReviewDriftErrors(existsSync(viewPath) ? readFileSync(viewPath, "utf8") : null, view);
  if (drift.length) fail(drift);
}
console.log(`i18n ok: ${registry.locales.filter((l) => l.published).map((l) => l.code).join(", ")}`);
