// Local translation review UI: `npm run i18n:review-ui`.
//
// A localhost-only page where the owner reads the copy-review checklist with en/ar/fr side by side, edits the
// Arabic and French text in place, and records review outcomes. It is a developer tool, not part of the app:
// it is not built, exported or deployed, and it has no dependencies beyond Node and the repo's own devDependencies.
//
//   node --import ./src/test/loader.mjs scripts/review-ui.mjs [--port 4317]
//
// Every API request must carry the per-run token (embedded in the served page) and a local Host and Origin.
import { spawn } from "node:child_process";
import { randomBytes, timingSafeEqual } from "node:crypto";
import { existsSync, readFileSync, renameSync, unlinkSync, writeFileSync } from "node:fs";
import { createServer } from "node:http";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

import {
  NATIVE_OUTCOMES,
  OWNER_OUTCOMES,
  checkEdit,
  dumpReview,
  locateTsLiteral,
  parseReview,
  parseTs,
  recordOutcome,
  replacePoMsgstr,
  replaceTsLiteral,
  resetOnEdit,
  resetStale,
  setCatalogReview,
  setCatalogText,
} from "../src/i18n/review-edit.ts";
import { COPY_REVIEW_FILE, catalogFile, copySha, messagesFile, parsePo, poFile, publicPagesFile, resolveCopy, splitCopyKey, validateCopyReview } from "../src/i18n/validate.ts";

const web = join(dirname(fileURLToPath(import.meta.url)), "..");
const repoRoot = join(web, "..");
const EDITABLE_LOCALES = ["ar", "fr"];
const KINDS = ["messages", "public", "po", "catalog"];
// The hand-written source of each editable tree, one file per Locale, and the object it exports.
const TREES = { messages: { file: messagesFile, root: "messages" }, public: { file: publicPagesFile, root: "publicText" } };
const MAX_BODY = 1_000_000;
const RUN_TIMEOUT_MS = 180_000;

class HttpError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

/** Runs a command and collects its output. */
function run(command, args, cwd) {
  return new Promise((done) => {
    let out = "";
    let child;
    try {
      child = spawn(command, args, { cwd, windowsHide: true });
    } catch (error) {
      done({ code: -1, out: String(error.message), err: String(error.message) });
      return;
    }
    const chunks = [];
    let err = "";
    child.stdout.on("data", (chunk) => chunks.push(chunk));
    child.stderr.on("data", (chunk) => (err += chunk));
    let timedOut = false;
    const timer = setTimeout(() => {
      timedOut = true;
      child.kill();
    }, RUN_TIMEOUT_MS);
    child.on("error", (error) => {
      clearTimeout(timer);
      done({ code: -1, out: "", err: String(error.message) });
    });
    child.on("close", (code) => {
      clearTimeout(timer);
      out = Buffer.concat(chunks).toString("utf8");
      done(timedOut ? { code: -1, out, err: `${err}
timed out after ${RUN_TIMEOUT_MS / 1000} s`.trim() } : { code, out, err });
    });
  });
}

/** Today's date for a review record: the local date, but never after the UTC date (the validator rejects "future" dates). */
function today() {
  const now = new Date();
  const pad = (n) => String(n).padStart(2, "0");
  const local = `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
  const utc = now.toISOString().slice(0, 10);
  return local > utc ? utc : local;
}

function writeAtomic(path, text) {
  const temporary = `${path}.tmp-${process.pid}`;
  try {
    writeFileSync(temporary, text, "utf8");
    renameSync(temporary, path);
  } catch (error) {
    try {
      unlinkSync(temporary);
    } catch {
      // nothing to clean up
    }
    throw error;
  }
}

/**
 * Starts the review server. `root` is the repo root, `compile` the command that rebuilds the .mo files
 * (run from `root`), and `port` 0 picks a free port.
 */
export async function startReviewServer({ root = repoRoot, port = 4317, compile = ["uv", "run", "python", "manage.py", "compile_catalog"], token = randomBytes(24).toString("hex") } = {}) {
  const rootWeb = join(root, "web");
  const page = readFileSync(join(web, "scripts", "review-ui.html"), "utf8");
  const node = process.execPath;
  const nodeArgs = ["--no-warnings", "--import", "./src/test/loader.mjs"];
  const path = (...parts) => join(root, ...parts);
  const readRaw = (...parts) => readFileSync(path(...parts), "utf8");
  let allowed = new Set();

  async function sources() {
    const result = await run(node, [...nodeArgs, "scripts/i18n-sources.mjs"], rootWeb);
    if (result.code !== 0) throw new HttpError(500, `cannot read the sources:\n${result.err || result.out}`);
    let data;
    try {
      data = JSON.parse(result.out);
    } catch {
      throw new HttpError(500, `the source reader printed something that is not JSON:
${(result.err || result.out).slice(0, 2000)}`);
    }
    const maps = (group) => Object.fromEntries(Object.entries(group).map(([code, list]) => [code, new Map(list)]));
    return { registry: data.registry, sources: { messages: maps(data.messages), public: maps(data.public), po: maps(data.po), catalogs: data.catalogs } };
  }

  async function checks() {
    const result = await run(node, [...nodeArgs, "scripts/i18n.mjs", "--write"], rootWeb);
    return { ok: result.code === 0, output: `${result.err}${result.out}`.trim() };
  }

  const reviewPath = () => path(...COPY_REVIEW_FILE.split("/"));
  const readReview = () => parseReview(readFileSync(reviewPath(), "utf8"));

  function pluralIds(code) {
    const ids = new Set();
    for (const entry of parsePo(readRaw("locale", code, "LC_MESSAGES", "django.po")).entries) {
      if (entry.msgidPlural !== undefined) ids.add(entry.ctxt === undefined ? entry.msgid : `${entry.ctxt}\u0004${entry.msgid}`);
    }
    return ids;
  }

  async function state() {
    const { registry, sources: live } = await sources();
    const review = readReview();
    const codes = registry.locales.filter((l) => l.published).map((l) => l.code);
    const tree = Object.fromEntries(Object.entries(TREES).map(([kind, { file }]) => [
      kind,
      Object.fromEntries(EDITABLE_LOCALES.map((code) => [code, parseTs(readRaw(...file(code).split("/")))])),
    ]));
    const plural = Object.fromEntries(EDITABLE_LOCALES.map((code) => [code, pluralIds(code)]));
    const byText = (code, text) =>
      Object.entries(live.catalogs[code] ?? {})
        .filter(([, term]) => term.text === text)
        .map(([key]) => key)
        .slice(0, 3);

    const leafInfo = (kind, locale, leafPath, text) => {
      if (!EDITABLE_LOCALES.includes(locale)) return { path: leafPath, text, editable: false };
      if (kind === "po") {
        return plural[locale].has(leafPath) ? { path: leafPath, text, editable: false, why: "a plural entry: edit it in the .po file" } : { path: leafPath, text, editable: true };
      }
      if (kind === "catalog") return { path: leafPath, text, editable: true };
      const found = locateTsLiteral(tree[kind][locale], TREES[kind].root, leafPath);
      if (found.ok) return { path: leafPath, text, editable: true };
      const hints = byText(locale, text);
      return { path: leafPath, text, editable: false, why: hints.length > 0 ? `edit in catalog: ${hints.join(", ")}` : `read-only: ${found.reason}` };
    };

    const proofSha = (s, kind) => (kind === "owner" ? s.sha : (s.native_sha ?? s.sha));
    const entries = review.entries.map((entry) => {
      if (entry.status !== undefined) return entry;
      const parts = splitCopyKey(entry.key);
      const locales = {};
      const shas = {};
      const stale = {};
      for (const code of codes) {
        const resolved = resolveCopy(entry.key, code, live);
        if (!resolved) continue;
        locales[code] = { exact: resolved.exact, leaves: resolved.leaves.map(([leafPath, text]) => leafInfo(parts.kind, code, leafPath, text)) };
        shas[code] = copySha(resolved);
        const s = entry.review?.[code];
        stale[code] = {
          owner: s?.owner === "owner-reviewed" && proofSha(s, "owner") !== shas[code],
          native: s?.native === "native-reviewed" && proofSha(s, "native") !== shas[code],
        };
      }
      return { ...entry, locales, shas, stale };
    });
    return { entries, problems: validateCopyReview(review, live), today: today(), codes, ownerOutcomes: OWNER_OUTCOMES, nativeOutcomes: NATIVE_OUTCOMES };
  }

  async function edit(body) {
    const { kind, path: leafPath, locale, text } = body;
    if (!KINDS.includes(kind) || typeof leafPath !== "string" || leafPath === "" || typeof text !== "string") throw new HttpError(400, "kind, path and text are required");
    if (!EDITABLE_LOCALES.includes(locale)) throw new HttpError(400, "only ar and fr text can be edited");
    const { sources: live } = await sources();
    const lookup = kind === "catalog" ? new Map(Object.entries(live.catalogs[locale]).map(([key, term]) => [key, term.text])) : live[kind][locale];
    const current = lookup.get(leafPath);
    if (current === undefined) throw new HttpError(400, `${kind}:${leafPath} does not exist in ${locale}`);
    const english = kind === "po" ? leafPath.slice(leafPath.indexOf("\u0004") + 1) : kind === "catalog" ? live.catalogs.en[leafPath]?.text : live[kind].en.get(leafPath);
    if (english === undefined) throw new HttpError(400, `${kind}:${leafPath} has no English text to compare with`);
    const reason = checkEdit(english, text, kind);
    if (reason) throw new HttpError(400, reason);
    if (text === current) return { ok: true, unchanged: true, reset: [] };

    const { review, reset } = resetOnEdit(readReview(), kind, leafPath, locale);
    let compile = null;
    if (kind === "messages" || kind === "public") {
      const file = TREES[kind].file(locale).split("/");
      const result = replaceTsLiteral(readRaw(...file), TREES[kind].root, leafPath, text);
      if (!result.ok) throw new HttpError(400, result.reason);
      writeAtomic(path(...file), result.source);
    } else if (kind === "po") {
      const file = poFile(locale).split("/");
      const result = replacePoMsgstr(readRaw(...file), leafPath, text);
      if (!result.ok) throw new HttpError(400, result.reason);
      writeAtomic(path(...file), result.po);
    } else {
      const file = catalogFile(locale).split("/");
      const result = setCatalogText(readRaw(...file), leafPath, text);
      if (!result.ok) throw new HttpError(400, result.reason);
      writeAtomic(path(...file), setCatalogReview(result.json, review, locale));
    }
    // A text edit can also stale entries of another kind (a messages string built from an edited catalog term).
    // The messages files import the generated term modules, so regenerate those before reading the sources again.
    if (kind === "catalog") await checks();
    const fresh = (await sources()).sources;
    const stale = resetStale(review, (key, code) => {
      const resolved = resolveCopy(key, code, fresh);
      return resolved ? copySha(resolved) : null;
    });
    for (const key of stale.reset) if (!reset.includes(key)) reset.push(key);
    if (reset.length > 0) writeAtomic(reviewPath(), dumpReview(stale.review));
    if (kind === "catalog" || stale.reset.some((key) => key.startsWith("catalog:"))) {
      const file = catalogFile(locale).split("/");
      const synced = setCatalogReview(readRaw(...file), stale.review, locale);
      if (synced !== readRaw(...file)) writeAtomic(path(...file), synced);
    }
    if (kind === "po") {
      const [command, ...args] = compile_;
      const result = await run(command, args, root);
      compile = { ok: result.code === 0, output: `${result.err}${result.out}`.trim() };
    }
    return { ok: true, reset, compile, check: await checks() };
  }

  async function outcome(body) {
    const { key, locale, outcome: chosen, nativeBy, expectedSha } = body;
    if (typeof key !== "string" || typeof chosen !== "string" || !EDITABLE_LOCALES.includes(locale)) throw new HttpError(400, "key, locale (ar or fr) and outcome are required");
    const { sources: live } = await sources();
    const resolved = resolveCopy(key, locale, live);
    if (!resolved) throw new HttpError(400, `${key} does not resolve in ${locale}`);
    if (typeof expectedSha !== "string" || expectedSha === "") throw new HttpError(400, "expectedSha is required");
    if (expectedSha !== copySha(resolved)) throw new HttpError(409, "text changed since the page loaded, reload");
    const result = recordOutcome(readReview(), key, locale, chosen, { date: today(), sha: copySha(resolved), nativeBy: typeof nativeBy === "string" ? nativeBy : undefined });
    if (!result.ok) throw new HttpError(400, result.reason);
    if (key.startsWith("catalog:")) {
      const file = catalogFile(locale).split("/");
      writeAtomic(path(...file), setCatalogReview(readRaw(...file), result.review, locale));
    }
    writeAtomic(reviewPath(), dumpReview(result.review));
    return { ok: true, check: await checks() };
  }

  const compile_ = compile;
  let queue = Promise.resolve();
  const serial = (job) => {
    const next = queue.then(job, job);
    queue = next.catch(() => undefined);
    return next;
  };

  function guard(req, needToken) {
    if (!allowed.has(req.headers.host ?? "")) throw new HttpError(403, "bad Host");
    const origin = req.headers.origin;
    if (origin !== undefined && !allowed.has(origin.replace(/^http:\/\//, ""))) throw new HttpError(403, "bad Origin");
    if (!needToken) return;
    const sent = Buffer.from(String(req.headers["x-review-token"] ?? ""));
    const want = Buffer.from(token);
    if (sent.length !== want.length || !timingSafeEqual(sent, want)) throw new HttpError(403, "bad token");
  }

  const readBody = (req) =>
    new Promise((done, fail) => {
      const chunks = [];
      let size = 0;
      req.on("data", (chunk) => {
        size += chunk.length;
        if (size > MAX_BODY) {
          fail(new HttpError(413, "body too large"));
          req.destroy();
        } else chunks.push(chunk);
      });
      req.on("end", () => {
        try {
          done(JSON.parse(Buffer.concat(chunks).toString("utf8") || "{}"));
        } catch {
          fail(new HttpError(400, "body is not JSON"));
        }
      });
      req.on("error", fail);
    });

  const server = createServer(async (req, res) => {
    const send = (status, body, type = "application/json; charset=utf-8") => {
      res.writeHead(status, { "content-type": type, "cache-control": "no-store", "x-content-type-options": "nosniff" });
      res.end(typeof body === "string" ? body : JSON.stringify(body));
    };
    try {
      const url = new URL(req.url ?? "/", "http://localhost");
      if (req.method === "GET" && url.pathname === "/") {
        guard(req, false);
        send(200, page.replace("__REVIEW_TOKEN__", token), "text/html; charset=utf-8");
      } else if (req.method === "GET" && url.pathname === "/api/state") {
        guard(req, true);
        send(200, await serial(state));
      } else if (req.method === "POST" && (url.pathname === "/api/edit" || url.pathname === "/api/outcome")) {
        guard(req, true);
        const body = await readBody(req);
        send(200, await serial(() => (url.pathname === "/api/edit" ? edit(body) : outcome(body))));
      } else {
        throw new HttpError(404, "not found");
      }
    } catch (error) {
      const status = error instanceof HttpError ? error.status : 500;
      send(status, { ok: false, error: error instanceof Error ? error.message : String(error) });
    }
  });

  await new Promise((done, fail) => {
    server.once("error", fail);
    server.listen(port, "127.0.0.1", done);
  });
  const actual = server.address().port;
  allowed = new Set([`127.0.0.1:${actual}`, `localhost:${actual}`]);
  return { server, port: actual, token, url: `http://127.0.0.1:${actual}/`, close: () => new Promise((done) => server.close(() => done())) };
}

const isMain = process.argv[1] !== undefined && pathToFileURL(resolve(process.argv[1])).href === import.meta.url;
if (isMain) {
  const at = process.argv.findIndex((arg) => arg === "--port" || arg.startsWith("--port="));
  const raw = at < 0 ? "4317" : process.argv[at].includes("=") ? process.argv[at].slice("--port=".length) : (process.argv[at + 1] ?? "");
  const port = /^\d+$/.test(raw) ? Number(raw) : NaN;
  if (!Number.isInteger(port) || port < 0 || port > 65535) {
    console.error("--port needs a number between 0 and 65535");
    process.exit(1);
  }
  if (!existsSync(join(repoRoot, "i18n", "copy-review.json"))) {
    console.error("run this from the repo checkout: i18n/copy-review.json not found");
    process.exit(1);
  }
  try {
    const { url } = await startReviewServer({ port });
    console.log(`Translation review UI: ${url}`);
    console.log("Local only. Press Ctrl+C to stop.");
  } catch (error) {
    console.error(`cannot start: ${error.message}`);
    process.exit(1);
  }
}
