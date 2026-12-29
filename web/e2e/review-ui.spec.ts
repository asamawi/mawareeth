import { type ChildProcess, spawn } from "node:child_process";
import { cpSync, mkdirSync, mkdtempSync, readFileSync, rmSync, symlinkSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

import { expect, test } from "@playwright/test";

// Drives the local translation review page (scripts/review-ui.html) against a temporary copy of the
// repository. The real i18n/ and locale/ files are never written: the server's root is the copy and its
// compile command is a no-op.
const web = process.cwd();
const repo = join(web, "..");
const KEY = "messages:interview.previewFailed";
const SOURCE = ["web", "src", "i18n", "locales", "fr.messages.ts"];
const CHECKLIST = ["i18n", "copy-review.json"];

let root = "";
let child: ChildProcess | undefined;
let url = "";

const read = (...parts: string[]) => readFileSync(join(root, ...parts), "utf8");

test.describe.configure({ mode: "serial" });

test.beforeAll(async () => {
  root = mkdtempSync(join(tmpdir(), "review-ui-e2e-"));
  mkdirSync(join(root, "web"));
  for (const dir of ["src", "scripts"]) cpSync(join(web, dir), join(root, "web", dir), { recursive: true });
  cpSync(join(web, "package.json"), join(root, "web", "package.json"));
  symlinkSync(join(web, "node_modules"), join(root, "web", "node_modules"), "junction");
  for (const dir of ["i18n", "contracts", "locale"]) cpSync(join(repo, dir), join(root, dir), { recursive: true });
  mkdirSync(join(root, "_bmad-output", "implementation-artifacts"), { recursive: true });

  child = spawn(process.execPath, ["--import", "./src/test/loader.mjs", "e2e/review-ui-server.mjs", root], { cwd: web, stdio: ["pipe", "pipe", "inherit"], windowsHide: true });
  const line = await new Promise<string>((done, fail) => {
    let buffer = "";
    child!.stdout!.on("data", (chunk) => {
      buffer += chunk;
      const end = buffer.indexOf("\n");
      if (end >= 0) done(buffer.slice(0, end));
    });
    child!.on("error", fail);
    child!.on("exit", (code) => fail(new Error(`review server exited with ${code}`)));
  });
  const { port } = JSON.parse(line) as { port: number; token: string };
  url = `http://127.0.0.1:${port}/`;
});

test.afterAll(async () => {
  if (child) {
    child.removeAllListeners("exit");
    child.stdin?.end();
    child.kill();
  }
  await new Promise((done) => setTimeout(done, 300));
  if (root) rmSync(root, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 });
});

const articleFor = (page: import("@playwright/test").Page, key: string) =>
  page.locator("article").filter({ has: page.getByRole("heading", { name: key, exact: true }) });

async function total(page: import("@playwright/test").Page): Promise<number> {
  const text = (await page.locator("#count").textContent()) ?? "";
  const match = /^(\d+) of (\d+) entries$/.exec(text.trim());
  expect(match, text).not.toBeNull();
  return Number(match![1]);
}

test("the page loads and lists entries", async ({ page }) => {
  await page.goto(url);
  await expect(page.locator("#count")).toContainText("entries");
  expect(await total(page)).toBeGreaterThan(0);
  await expect(page.locator("#list article").first()).toBeVisible();
  await expect(page.locator("#status.bad")).toHaveCount(0);
});

test("Arabic text areas are right-to-left", async ({ page }) => {
  await page.goto(url);
  await page.locator("#fSearch").fill("interview.previewFailed");
  const article = articleFor(page, KEY);
  await article.getByRole("button", { name: "Edit Arabic text" }).click();
  const area = article.locator("textarea[lang='ar']");
  await expect(area).toHaveAttribute("dir", "rtl");
  await expect(area).toHaveAttribute("lang", "ar");
});

test("search narrows the list", async ({ page }) => {
  await page.goto(url);
  await expect(page.locator("#count")).toContainText("entries");
  const all = await total(page);
  await page.locator("#fSearch").fill("interview.previewFailed");
  await expect(articleFor(page, KEY)).toHaveCount(1);
  const narrowed = await total(page);
  expect(narrowed).toBeGreaterThan(0);
  expect(narrowed).toBeLessThan(all);
  const article = articleFor(page, KEY);
  await article.getByRole("button", { name: "Edit French text" }).click();
  const french = await article.locator("textarea[lang='fr']").inputValue();
  await page.locator("#fSearch").fill(french.slice(0, 20));
  await expect(articleFor(page, KEY)).toHaveCount(1);
});

test("a French edit is saved to the source and restored byte for byte", async ({ page }) => {
  test.setTimeout(300_000);
  const original = read(...SOURCE);
  await page.goto(url);
  await page.locator("#fSearch").fill("interview.previewFailed");
  const article = articleFor(page, KEY);
  await article.getByRole("button", { name: "Edit French text" }).click();
  const area = article.locator("textarea[lang='fr']");
  const before = await area.inputValue();
  await area.fill(`${before} (relu)`);
  await article.getByRole("button", { name: "Save" }).click();
  await expect(page.locator("#status")).toContainText("npm run i18n", { timeout: 240_000 });
  expect(read(...SOURCE)).not.toBe(original);
  expect(read(...SOURCE)).toContain(`${before} (relu)`);
  await expect(page.locator("#status.bad")).toHaveCount(0);

  await page.locator("#fSearch").fill("interview.previewFailed");
  const again = articleFor(page, KEY);
  await again.getByRole("button", { name: "Edit French text" }).click();
  await again.locator("textarea[lang='fr']").fill(before);
  await again.getByRole("button", { name: "Save" }).click();
  await expect.poll(() => read(...SOURCE) === original, { timeout: 240_000 }).toBe(true);
  await expect(page.locator("#status")).toContainText("npm run i18n", { timeout: 240_000 });
  await expect(page.locator("#status.bad")).toHaveCount(0);
});

test("recording an owner outcome writes the checklist of the copy", async ({ page }) => {
  test.setTimeout(300_000);
  await page.goto(url);
  await page.locator("#fSearch").fill("interview.previewFailed");
  const article = articleFor(page, KEY);
  await page.getByLabel(`Owner outcome for ${KEY} fr`).selectOption("owner-reviewed");
  await page.getByLabel(`Owner outcome for ${KEY} fr`).locator("xpath=..").getByRole("button", { name: "Record owner outcome" }).click();
  await expect(page.locator("#status")).toContainText("npm run i18n", { timeout: 240_000 });
  await expect(page.locator("#status")).toContainText("npm run i18n: ok");
  await expect(page.locator("#status.bad")).toHaveCount(0);
  const entry = JSON.parse(read(...CHECKLIST)).entries.find((e: { key: string }) => e.key === KEY);
  expect(entry.review.fr.owner).toBe("owner-reviewed");
  expect(entry.review.ar.owner).not.toBe("owner-reviewed");
  await page.locator("#fSearch").fill("interview.previewFailed");
  await expect(articleFor(page, KEY).getByText("owner: owner-reviewed")).toBeVisible();
});
