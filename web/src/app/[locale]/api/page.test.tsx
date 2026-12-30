import { after, afterEach, before, beforeEach, test } from "node:test";
import assert from "node:assert/strict";
import { act } from "react";
import { createRoot } from "react-dom/client";
import { renderToStaticMarkup } from "react-dom/server";
import type { Window } from "happy-dom";

import { locales, messages } from "@/i18n/messages";
import { publicText } from "@/i18n/public-pages";
import { installDom, teardownDom } from "@/test/dom";

const { default: ApiPage, generateMetadata } = await import("./page.tsx");
const { CodeBlock } = await import("./code-block.tsx");
const { FreeLimit } = await import("./free-limit.tsx");
const { RetryNotice, retryDate } = await import("./retry-notice.tsx");
const { default: examples } = await import("./examples.json", { with: { type: "json" } });

let dom: Window;
let container: HTMLDivElement;
let root: ReturnType<typeof createRoot>;
const originalFetch = globalThis.fetch;

before(() => { dom = installDom("http://localhost/en/api/"); });
after(() => teardownDom(dom));
beforeEach(() => {
  container = document.createElement("div");
  document.body.appendChild(container);
  root = createRoot(container);
});
afterEach(async () => {
  await act(async () => { root.unmount(); });
  container.remove();
  globalThis.fetch = originalFetch;
  dom.happyDOM.setURL("http://localhost/en/api/");
});

const settle = () => act(async () => { await new Promise<void>((resolve) => { setTimeout(resolve, 20); }); });
const escaped = (text: string) => renderToStaticMarkup(<>{text}</>);

test("the page is complete in every Locale before anything is loaded, and is not made indexable", async () => {
  for (const locale of locales) {
    const params = Promise.resolve({ locale });
    const markup = renderToStaticMarkup(await ApiPage({ params }));
    const text = publicText[locale].api;
    assert.equal(markup.match(/<h1\b/g)?.length, 1, locale);
    for (const shown of [text.heading, text.openapiLink, text.limitUnknown, ...text.terms]) {
      assert.ok(markup.includes(escaped(shown)), `${locale}: ${shown}`);
    }
    assert.ok(markup.includes('href="/api/public/v1/openapi.json"'));
    assert.ok(markup.includes("https://www.mawareeth.com/api/public/v1/mcp/"));
    assert.ok(markup.includes(`href="/${locale}/contact/?topic=api_access"`));
    for (const tool of ["calculate_inheritance", "list_relationships", "list_bases"]) assert.ok(markup.includes(tool));
    for (const shown of ["Authorization: Bearer &lt;key&gt;</code></span>", "401</bdi>", escaped(text.limitValue.replace("{limit}", "…"))]) {
      assert.ok(markup.includes(shown), `${locale}: ${shown}`);
    }
    container.innerHTML = markup;
    const revisions = examples.mcp.revisions;
    const protocol = [...container.querySelectorAll("p")].find((paragraph) => paragraph.textContent!.includes(revisions[0]) && !paragraph.closest("pre"))!;
    assert.equal(protocol.textContent, text.mcpProtocol.replace("{revisions}", new Intl.ListFormat(locale).format(revisions)), locale);
    assert.deepEqual([...protocol.querySelectorAll('bdi[dir="ltr"]')].map((part) => part.textContent), revisions, locale);
    assert.ok(!/\{\w+\}/.test(markup.replace(/<pre[\s\S]*?<\/pre>/g, "")), `${locale}: an unfilled placeholder`);
    assert.equal(markup.match(/<pre dir="ltr" translate="no"/g)?.length, 5);
    const metadata = await generateMetadata({ params });
    assert.deepEqual(metadata, { title: text.metaTitle, description: text.metaDescription });
  }
});

/** The words of a shell command that uses only plain, 'single' and "double" quoted words and line continuations. */
function words(command: string): string[] {
  const found = [...command.replace(/ \\\n/g, " ").matchAll(/\s*(?:'([^']*)'|"([^"$`\\]*)"|([^\s'"\\]+))(?=\s|$)/gy)];
  assert.equal(found.map((match) => match[0]).join(""), command.replace(/ \\\n/g, " "), "the whole command is read");
  return found.map((match) => match[1] ?? match[2] ?? match[3]);
}

test("the commands shown send the shared examples, which the server's test posts", async () => {
  container.innerHTML = renderToStaticMarkup(await ApiPage({ params: Promise.resolve({ locale: "en" }) }));
  const commands = [...container.querySelectorAll("pre")].map((block) => block.textContent!).filter((code) => code.startsWith("curl")).map(words);
  const base = "https://www.mawareeth.com/api/public/v1/";
  const post = (path: string, headers: object, body: unknown) =>
    ["curl", base + path, ...Object.entries(headers).flatMap(([name, value]) => ["-H", `${name}: ${value}`]), "--data", body];
  assert.deepEqual(commands.map((command) => command.map((word) => (word.startsWith("{") ? JSON.parse(word) : word))), [
    post(examples.calculate.path, { "Content-Type": "application/json" }, examples.calculate.body),
    ["curl", base + examples.relationships.path],
    post(examples.mcp.path, examples.mcp.headers, examples.mcp.body),
  ]);
});

test("the free limit is shown as the server answers it, else that it could not be loaded", async () => {
  const text = publicText.en.api;
  for (const [body, expected] of [
    [{ free_per_ip_per_hour: 60 }, text.limitValue.replace("{limit}", "60")],
    [{ free_per_ip_per_hour: 2500 }, text.limitValue.replace("{limit}", "2,500")],
    [{}, text.limitValue.replace("{limit}", "…")],
  ] as const) {
    globalThis.fetch = (async () => Response.json(body)) as typeof fetch;
    const own = createRoot(container.appendChild(document.createElement("div")));
    await act(() => { own.render(<FreeLimit locale="en" value={text.limitValue} unknown={text.limitUnknown} />); });
    await settle();
    assert.equal(container.querySelector("[data-free-limit]")?.textContent, expected);
    assert.equal(container.querySelector("[data-limit-unknown]")?.textContent, "free_per_ip_per_hour" in body ? undefined : text.limitUnknown);
    await act(async () => { own.unmount(); });
    container.innerHTML = "";
  }
});

test("only a real UTC time in the next two hours is a retry time", () => {
  const now = Date.parse("2026-12-27T10:00:00Z");
  assert.ok(retryDate("2026-12-27T10:00:01Z", now));
  assert.ok(retryDate("2026-12-27T12:00:00Z", now));
  for (const value of [null, "", "soon", "2026-12-27T09:59:59Z", "2026-12-27T10:00:00Z", "2026-12-27T12:00:01Z",
    "2026-12-27T11:00:00", "2026-12-27T11:00:00+01:00", "2026-13-27T11:00:00Z", "<b>2026-12-27T11:00:00Z"]) {
    assert.equal(retryDate(value, now), null, String(value));
  }
  assert.equal(retryDate("2026-02-30T00:30:00Z", Date.parse("2026-03-02T00:00:00Z")), null);
});

test("the rate-limited state shows the local retry time and the key request", async () => {
  const retryAt = new Date(Date.now() + 600_000).toISOString().slice(0, 19) + "Z";
  dom.happyDOM.setURL(`http://localhost/en/api/?retry_at=${retryAt}`);
  const { retryAt: template, requestApiKey } = messages.en.contact;
  await act(() => { root.render(<RetryNotice locale="en" retryAt={template} requestKey={requestApiKey} />); });
  assert.equal(container.querySelector("[role=status]")?.textContent, template.replace("{time}", new Date(retryAt).toLocaleTimeString("en")));
  assert.equal(container.querySelector("a")?.getAttribute("href"), "/en/contact/?topic=api_access");
});

test("the rate-limited state ends at the retry time", async () => {
  const at = (ahead: number) => new Date(Date.now() + ahead).toISOString();
  dom.happyDOM.setURL(`http://localhost/en/api/?retry_at=${at(150)}`);
  await act(() => { root.render(<RetryNotice locale="en" retryAt="after {time}" requestKey="key" />); });
  assert.ok(container.querySelector("a"));
  await act(async () => { await new Promise<void>((resolve) => { setTimeout(resolve, 250); }); });
  assert.equal(container.querySelector("[role=status]")?.textContent, "");
  assert.equal(container.querySelector("a"), null);
});

test("without a usable retry_at the region is there and empty", async () => {
  dom.happyDOM.setURL("http://localhost/en/api/?retry_at=yesterday");
  await act(() => { root.render(<RetryNotice locale="en" retryAt="after {time}" requestKey="key" />); });
  assert.equal(container.querySelector("[role=status]")?.textContent, "");
  assert.equal(container.querySelector("a"), null);
});

test("the copy button copies the code and says whether it did", async () => {
  const text = publicText.en.api;
  const written: string[] = [];
  let refuse = false;
  const clipboard = { writeText: async (value: string) => { if (refuse) throw new Error("denied"); written.push(value); } };
  Object.defineProperty(globalThis.navigator, "clipboard", { value: clipboard, configurable: true });
  await act(() => { root.render(<CodeBlock title="Calculate a family" code="curl x" text={text} />); });
  const button = container.querySelector("button")!;
  assert.equal(button.getAttribute("aria-label"), "Copy: Calculate a family");
  await act(async () => { button.click(); });
  assert.deepEqual(written, ["curl x"]);
  assert.equal(container.querySelector("[role=status]")?.textContent, text.copied);
  refuse = true;
  await act(async () => { button.click(); });
  assert.equal(container.querySelector("[role=status]")?.textContent, text.copyFailed);
});
