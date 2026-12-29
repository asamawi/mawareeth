import assert from "node:assert/strict";
import { cpSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, rmSync, symlinkSync } from "node:fs";
import { request } from "node:http";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { after, before, test } from "node:test";
import { fileURLToPath } from "node:url";

import { startReviewServer } from "../../scripts/review-ui.mjs";

const web = join(dirname(fileURLToPath(import.meta.url)), "..", "..");
const repo = join(web, "..");
let root = "";
let server: { port: number; token: string; close: () => Promise<void> };

type Body = {
  error: string;
  reset: string[];
  problems: string[];
  entries: StateEntry[];
  check: { ok: boolean; output: string };
  compile: { ok: boolean };
};
type Reply = { status: number; body: Body };

function call(method: string, path: string, options: { token?: string | null; origin?: string; host?: string; body?: unknown } = {}): Promise<Reply> {
  return new Promise((done, fail) => {
    const headers: Record<string, string> = { "content-type": "application/json" };
    if (options.token !== null) headers["x-review-token"] = options.token ?? server.token;
    if (options.origin) headers.origin = options.origin;
    if (options.host) headers.host = options.host;
    const req = request({ host: "127.0.0.1", port: server.port, method, path, headers }, (res) => {
      const chunks: Buffer[] = [];
      res.on("data", (c) => chunks.push(c));
      res.on("end", () => {
        const text = Buffer.concat(chunks).toString("utf8");
        done({ status: res.statusCode ?? 0, body: res.headers["content-type"]?.includes("json") ? JSON.parse(text) : (text as unknown as Body) });
      });
    });
    req.on("error", fail);
    req.end(options.body === undefined ? undefined : JSON.stringify(options.body));
  });
}

const read = (...parts: string[]) => readFileSync(join(root, ...parts), "utf8");
const lines = (text: string) => text.split(/\r?\n/);
/** Every handwritten Locale file but `edited`, as bytes. */
const otherLocaleFiles = (edited: string) =>
  readdirSync(join(root, "web", "src", "i18n", "locales"))
    .filter((name) => !name.endsWith(".generated.ts") && name !== edited)
    .sort()
    .map((name) => [name, readFileSync(join(root, "web", "src", "i18n", "locales", name)).toString("base64")]);
const changedLines = (before: string, after: string) => lines(after).filter((line, i) => line !== lines(before)[i]).length;

before(async () => {
  root = mkdtempSync(join(tmpdir(), "review-ui-"));
  mkdirSync(join(root, "web"));
  for (const dir of ["src", "scripts"]) cpSync(join(web, dir), join(root, "web", dir), { recursive: true });
  cpSync(join(web, "package.json"), join(root, "web", "package.json"));
  symlinkSync(join(web, "node_modules"), join(root, "web", "node_modules"), "junction");
  for (const dir of ["i18n", "contracts", "locale"]) cpSync(join(repo, dir), join(root, dir), { recursive: true });
  mkdirSync(join(root, "_bmad-output", "implementation-artifacts"), { recursive: true });
  server = await startReviewServer({ root, port: 0, compile: [process.execPath, "-e", ""] });
});

after(async () => {
  await server?.close();
  if (root) rmSync(root, { recursive: true, force: true });
});

test("the server listens on 127.0.0.1 only", () => {
  const address = (server as unknown as { server: { address(): { address: string } } }).server.address();
  assert.equal(address.address, "127.0.0.1");
});

test("a request without the token, with a wrong token or with a foreign Origin or Host is refused and writes nothing", async () => {
  const before = read("i18n", "copy-review.json");
  const body = { kind: "catalog", path: "notice.disclaimer", locale: "fr", text: "x" };
  assert.equal((await call("GET", "/api/state", { token: null })).status, 403);
  assert.equal((await call("GET", "/api/state", { token: "wrong" })).status, 403);
  assert.equal((await call("POST", "/api/edit", { token: null, body })).status, 403);
  assert.equal((await call("POST", "/api/edit", { origin: "http://evil.example", body })).status, 403);
  assert.equal((await call("POST", "/api/outcome", { origin: "http://127.0.0.1:1", body })).status, 403);
  assert.equal((await call("GET", "/", { host: "evil.example" })).status, 403);
  assert.equal(read("i18n", "copy-review.json"), before);
  assert.equal(JSON.parse(read("i18n", "terms", "fr.json")).terms["notice.disclaimer"].text !== "x", true);
  const page = await call("GET", "/");
  assert.equal(page.status, 200);
  assert.ok(String(page.body).includes(server.token));
});

type Leaf = { path: string; text: string; editable: boolean };
type StateEntry = { key: string; shas?: Record<string, string>; status?: string; locales?: Record<string, { exact: boolean; leaves: Leaf[] }>; review?: Record<string, Record<string, string>> };

async function shaOf(key: string, locale: string): Promise<string> {
  const state = await call("GET", "/api/state");
  return state.body.entries.find((e) => e.key === key)!.shas![locale];
}

async function outcome(key: string, locale: string, chosen: string, extra: Record<string, unknown> = {}): Promise<Reply> {
  return call("POST", "/api/outcome", { body: { key, locale, outcome: chosen, expectedSha: await shaOf(key, locale), ...extra } });
}

test("an edit and an outcome round-trip through the real files, and npm run i18n passes", { timeout: 240_000 }, async () => {
  const first = await call("GET", "/api/state");
  assert.equal(first.status, 200);
  const entries: StateEntry[] = first.body.entries;
  assert.ok(entries.length > 100);
  assert.deepEqual(first.body.problems, []);

  // Owner review of an active messages entry, then an edit of its French text resets it.
  const key = "messages:interview.previewFailed";
  const recorded = await outcome(key, "fr", "owner-reviewed");
  assert.equal(recorded.status, 200, JSON.stringify(recorded.body));
  assert.equal(recorded.body.check.ok, true, recorded.body.check.output);
  const checklist = JSON.parse(read("i18n", "copy-review.json"));
  const stateOf = () => JSON.parse(read("i18n", "copy-review.json")).entries.find((e: StateEntry) => e.key === key).review.fr;
  assert.equal(stateOf().owner, "owner-reviewed");
  assert.equal(stateOf().by, "owner");
  assert.match(stateOf().on, /^\d{4}-\d{2}-\d{2}$/);
  assert.match(stateOf().sha, /^[0-9a-f]{64}$/);
  assert.equal(checklist.entries.length, entries.length);

  const messagesBefore = read("web", "src", "i18n", "locales", "fr.messages.ts");
  const current = entries.find((e) => e.key === key)!.locales!.fr.leaves[0].text;
  const beforeMessagesEdit = otherLocaleFiles("fr.messages.ts");
  assert.ok(beforeMessagesEdit.length > 1);
  const edited = await call("POST", "/api/edit", { body: { kind: "messages", path: "interview.previewFailed", locale: "fr", text: `${current} (relu)` } });
  assert.equal(edited.status, 200, JSON.stringify(edited.body));
  assert.deepEqual(edited.body.reset, [key]);
  assert.equal(edited.body.check.ok, true, edited.body.check.output);
  const messagesAfter = read("web", "src", "i18n", "locales", "fr.messages.ts");
  assert.equal(changedLines(messagesBefore, messagesAfter), 1);
  assert.deepEqual(otherLocaleFiles("fr.messages.ts"), beforeMessagesEdit);
  assert.ok(messagesAfter.includes(`${current} (relu)`));
  assert.deepEqual(stateOf(), { owner: "pending", native: "pending" });

  // Empty text and a lost placeholder write nothing.
  const filesBefore = read("web", "src", "i18n", "locales", "fr.messages.ts");
  const empty = await call("POST", "/api/edit", { body: { kind: "messages", path: "interview.previewFailed", locale: "fr", text: "  " } });
  assert.equal(empty.status, 400);
  assert.match(empty.body.error, /empty/);
  const withPlaceholder = entries
    .filter((e) => e.key.startsWith("messages:") && e.locales?.en?.exact && e.locales?.fr?.leaves[0].editable && /\{\w+\}/.test(e.locales.en.leaves[0].text))
    .at(0);
  assert.ok(withPlaceholder, "a messages entry with a placeholder");
  const lost = await call("POST", "/api/edit", { body: { kind: "messages", path: withPlaceholder!.key.slice("messages:".length), locale: "fr", text: "Sans paramètre" } });
  assert.equal(lost.status, 400);
  assert.match(lost.body.error, /placeholders/);
  assert.equal(read("web", "src", "i18n", "locales", "fr.messages.ts"), filesBefore);

  // A leaf that is not a plain string literal is read-only and refused.
  const derived = entries.flatMap((e) => (e.key.startsWith("messages:") ? (e.locales?.fr?.leaves ?? []) : [])).find((l) => !l.editable);
  assert.ok(derived, "a read-only messages leaf");
  const refused = await call("POST", "/api/edit", { body: { kind: "messages", path: derived.path, locale: "fr", text: derived.text + "!" } });
  assert.equal(refused.status, 400);

  // A stale expectedSha is refused with 409 and records nothing.
  const reviewBefore = read("i18n", "copy-review.json");
  const conflict = await call("POST", "/api/outcome", { body: { key, locale: "fr", outcome: "owner-reviewed", expectedSha: "0".repeat(64) } });
  assert.equal(conflict.status, 409);
  assert.match(conflict.body.error, /reload/);
  assert.equal(read("i18n", "copy-review.json"), reviewBefore);

  // A malformed JSON body is a 400 and writes nothing.
  const bad = await new Promise<number>((done, fail) => {
    const req = request({ host: "127.0.0.1", port: server.port, method: "POST", path: "/api/edit", headers: { "x-review-token": server.token } }, (res) => {
      res.resume();
      res.on("end", () => done(res.statusCode ?? 0));
    });
    req.on("error", fail);
    req.end("{not json");
  });
  assert.equal(bad, 400);
  assert.equal(read("i18n", "copy-review.json"), reviewBefore);

  // A public-pages edit changes exactly one literal.
  const publicLeaf = entries
    .filter((e) => e.key.startsWith("public:"))
    .flatMap((e) => e.locales?.fr?.leaves ?? [])
    .find((l) => l.editable && l.text.length < 200 && !l.text.includes("{"))!;
  assert.ok(publicLeaf, "an editable public leaf");
  const publicBefore = read("web", "src", "i18n", "locales", "fr.public.ts");
  const beforePublicEdit = otherLocaleFiles("fr.public.ts");
  const publicEdit = await call("POST", "/api/edit", { body: { kind: "public", path: publicLeaf.path, locale: "fr", text: `${publicLeaf.text} (relu)` } });
  assert.equal(publicEdit.status, 200, JSON.stringify(publicEdit.body));
  assert.equal(changedLines(publicBefore, read("web", "src", "i18n", "locales", "fr.public.ts")), 1);
  assert.deepEqual(otherLocaleFiles("fr.public.ts"), beforePublicEdit);

  // Editing a catalog term also resets a messages entry that shows that term.
  const viaCatalog = entries.find((e) => e.key.startsWith("messages:") && e.locales?.fr?.leaves.some((l) => !l.editable))!;
  assert.equal((await outcome(viaCatalog.key, "fr", "pending")).status, 200);
  assert.equal((await outcome(viaCatalog.key, "fr", "owner-reviewed")).status, 200);
  const shown = viaCatalog.locales!.fr.leaves.find((l) => !l.editable)!;
  const termKey = Object.entries(JSON.parse(read("i18n", "terms", "fr.json")).terms as Record<string, { text: string }>).find(([, t]) => t.text === shown.text)![0];
  const derivedEdit = await call("POST", "/api/edit", { body: { kind: "catalog", path: termKey, locale: "fr", text: `${shown.text} (relu)` } });
  assert.equal(derivedEdit.status, 200, JSON.stringify(derivedEdit.body));
  assert.ok(derivedEdit.body.reset.includes(viaCatalog.key), JSON.stringify(derivedEdit.body.reset));
  assert.equal(derivedEdit.body.check.ok, true, derivedEdit.body.check.output);

  // Native review needs a name.
  assert.equal((await outcome(key, "fr", "native-reviewed")).status, 400);
  const native = await outcome(key, "fr", "native-reviewed", { nativeBy: "Amina" });
  assert.equal(native.status, 200, JSON.stringify(native.body));
  assert.equal(stateOf().native, "native-reviewed");
  assert.equal(stateOf().native_by, "Amina");
  assert.match(stateOf().native_sha, /^[0-9a-f]{64}$/);

  // A catalog outcome keeps the catalog term's review in step; an edit sends it back to pending.
  const catalogKey = entries.find((e) => e.key.startsWith("catalog:") && e.review?.fr.owner === "pending" && e.locales?.fr?.exact)!.key;
  const term = catalogKey.slice("catalog:".length);
  const termReview = () => JSON.parse(read("i18n", "terms", "fr.json")).terms[term].review;
  assert.equal((await outcome(catalogKey, "fr", "owner-reviewed")).body.check.ok, true);
  assert.equal(termReview(), "reviewed");
  const termText = JSON.parse(read("i18n", "terms", "fr.json")).terms[term].text;
  const catalogEdit = await call("POST", "/api/edit", { body: { kind: "catalog", path: term, locale: "fr", text: `${termText} ` + "(relu)" } });
  assert.equal(catalogEdit.status, 200, JSON.stringify(catalogEdit.body));
  assert.equal(catalogEdit.body.check.ok, true, catalogEdit.body.check.output);
  assert.equal(termReview(), "pending");
  assert.deepEqual(JSON.parse(read("i18n", "copy-review.json")).entries.find((e: StateEntry) => e.key === catalogKey).review.fr, { owner: "pending", native: "pending" });

  // A changed gettext conversion is refused before either file is written.
  const stringForm = (key: string) => key.slice(3).split("\u0004").pop()!.match(/%\([A-Za-z_][A-Za-z0-9_]*\)s/)?.[0];
  const conversionEntry = entries.find((e) => {
    if (!e.key.startsWith("po:") || !e.locales?.fr?.exact) return false;
    const form = stringForm(e.key);
    const leaf = e.locales.fr.leaves[0];
    return form && leaf?.editable && leaf.text.includes(form);
  });
  assert.ok(conversionEntry);
  const form = stringForm(conversionEntry.key)!;
  const frPo = join(root, "locale", "fr", "LC_MESSAGES", "django.po");
  const reviewFile = join(root, "i18n", "copy-review.json");
  const frBefore = readFileSync(frPo);
  const reviewBeforeConversion = readFileSync(reviewFile);
  const rejectedConversion = await call("POST", "/api/edit", { body: {
    kind: "po", path: conversionEntry.key.slice(3), locale: "fr",
    text: conversionEntry.locales!.fr.leaves[0].text.replace(form, form.slice(0, -1) + "d"),
  } });
  assert.equal(rejectedConversion.status, 400);
  assert.match(rejectedConversion.body.error, /conversion/);
  assert.deepEqual(readFileSync(frPo), frBefore);
  assert.deepEqual(readFileSync(reviewFile), reviewBeforeConversion);

  // A gettext edit changes one msgstr and runs the compile command.
  const poEntry = entries.find((e) => e.key.startsWith("po:") && e.locales?.ar?.exact && e.locales.ar.leaves[0].editable && !/[%{]/.test(e.locales.ar.leaves[0].text))!;
  const poBefore = read("locale", "ar", "LC_MESSAGES", "django.po");
  const poEdit = await call("POST", "/api/edit", { body: { kind: "po", path: poEntry.key.slice(3), locale: "ar", text: `${poEntry.locales!.ar.leaves[0].text} ٠` } });
  assert.equal(poEdit.status, 200, JSON.stringify(poEdit.body));
  assert.equal(poEdit.body.compile.ok, true);
  assert.equal(poEdit.body.check.ok, true, poEdit.body.check.output);
  const poAfter = read("locale", "ar", "LC_MESSAGES", "django.po");
  assert.ok(poAfter !== poBefore && poAfter.includes(" ٠"));
  assert.ok(readdirSync(join(root, "i18n")).every((f) => !f.includes(".tmp-")));

  const last = await call("GET", "/api/state");
  assert.deepEqual(last.body.problems, []);
});

test("a failed .mo compile is reported and the .po edit is kept", { timeout: 240_000 }, async () => {
  const failing = await startReviewServer({ root, port: 0, compile: [process.execPath, "-e", "process.exit(3)"] });
  const saved = server;
  server = failing;
  try {
    const { entries } = (await call("GET", "/api/state")).body;
    const poEntry = entries.find((e) => e.key.startsWith("po:") && e.locales?.fr?.exact && e.locales.fr.leaves[0].editable && !/[%{]/.test(e.locales.fr.leaves[0].text))!;
    const text = `${poEntry.locales!.fr.leaves[0].text} (essai)`;
    const reply = await call("POST", "/api/edit", { body: { kind: "po", path: poEntry.key.slice(3), locale: "fr", text } });
    assert.equal(reply.status, 200, JSON.stringify(reply.body));
    assert.equal(reply.body.compile.ok, false);
    assert.ok(read("locale", "fr", "LC_MESSAGES", "django.po").includes("(essai)"));
  } finally {
    server = saved;
    await failing.close();
  }
});
