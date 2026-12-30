import assert from "node:assert/strict";
import { test } from "node:test";
import { act } from "react";
import { createRoot } from "react-dom/client";
import { installDom, teardownDom } from "@/test/dom";
import { AccountForm } from "./account-form";
import { messages, type Locale } from "@/i18n/messages";

const nativeFetch = globalThis.fetch;
type Read = { status: number; body: object } | "offline";

async function mount(locale: Locale = "en", read: Read = { status: 200, body: { username: "sam", email: "sam@example.com", has_password: true } }) {
  const dom = installDom(`https://localhost/${locale}/account/`);
  document.cookie = "csrftoken=test-token";
  const reads: { url: string; init?: RequestInit }[] = [];
  const posts: { url: string; init: RequestInit }[] = [];
  const redirects: string[] = [];
  window.location.assign = (target: string | URL) => { redirects.push(String(target)); };
  let reply: { status: number; body: object } | "offline" = { status: 200, body: {} };
  globalThis.fetch = async (input, init) => {
    const url = String(input);
    if (init?.method === "POST") {
      posts.push({ url, init });
      if (reply === "offline") throw new Error("offline");
      return new Response(JSON.stringify(reply.body), { status: reply.status });
    }
    if (url.includes("/session/")) return new Response(JSON.stringify({ authenticated: true }));
    reads.push({ url, init });
    if (read === "offline") throw new Error("offline");
    return new Response(JSON.stringify(read.body), { status: read.status });
  };
  const node = document.createElement("div"); document.body.append(node);
  const root = createRoot(node);
  await act(async () => { root.render(<AccountForm locale={locale} auth={messages[locale].auth} text={messages[locale].account} />); });
  return { node, posts, redirects, reads,
    respond(value: { status: number; body: object } | "offline") { reply = value; },
    async submit(name?: string) {
      const input = node.querySelector<HTMLInputElement>("#username")!;
      if (name !== undefined) {
        await act(async () => {
          input.value = name;
          (input as unknown as { _valueTracker?: { setValue(value: string): void } })._valueTracker?.setValue("\u0000");
          input.dispatchEvent(new Event("input", { bubbles: true }));
        });
      }
      await act(async () => { node.querySelector("form")!.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true })); });
    },
    async close() { await act(async () => root.unmount()); await teardownDom(dom); globalThis.fetch = nativeFetch; },
  };
}

test("a guest is sent to sign in with next set to Account", async () => {
  const ui = await mount("fr", { status: 403, body: {} });
  try {
    assert.deepEqual(ui.redirects, ["/fr/login/?next=%2Ffr%2Faccount%2F"]);
    assert.equal(ui.node.querySelector("form"), null);
  } finally { await ui.close(); }
});

for (const locale of ["ar", "en", "fr", "ur", "hi", "id", "ms", "tr", "de", "es", "it", "zh"] as const) {
  test(`${locale} renders the username field, read-only email, Contact and password links`, async () => {
    const ui = await mount(locale);
    try {
      assert.equal(ui.node.querySelector("main")?.dir, locale === "ar" || locale === "ur" ? "rtl" : "ltr");
      assert.equal(ui.node.querySelector("h1")?.textContent, messages[locale].account.heading);
      assert.equal(ui.node.querySelector<HTMLInputElement>("#username")!.value, "sam");
      assert.equal(ui.node.querySelector("#email"), null);
      assert.equal(ui.reads.length, 1);
      assert.equal(ui.reads[0].url, "/api/v1/account/");
      assert.equal((ui.reads[0].init?.headers as Record<string, string>)["Accept-Language"], locale);
      assert.equal(ui.node.querySelector("#account-email")?.textContent, "sam@example.com");
      assert.equal(ui.node.querySelector(`a[href="/${locale}/contact/"]`)?.textContent, messages[locale].account.contactLink);
      assert.equal(ui.node.querySelector(`a[href="/${locale}/password-change/"]`)?.textContent, messages[locale].account.passwordLink);
    } finally { await ui.close(); }
  });
}

test("a social-only account has no password link", async () => {
  const ui = await mount("en", { status: 200, body: { username: "sam", email: "s@example.com", has_password: false } });
  try {
    assert.ok(ui.node.querySelector("form"));
    assert.equal(ui.node.querySelector('a[href="/en/password-change/"]'), null);
  } finally { await ui.close(); }
});

test("rename posts only the username with CSRF and language, then shows the saved notice", async () => {
  const ui = await mount("fr");
  try {
    ui.respond({ status: 200, body: { username: "new-name", email: "sam@example.com", has_password: true } });
    await ui.submit(" new-name ");
    assert.equal(ui.posts.length, 1);
    assert.equal(ui.posts[0].url, "/api/v1/account/");
    assert.deepEqual(JSON.parse(String(ui.posts[0].init.body)), { username: " new-name " });
    const headers = ui.posts[0].init.headers as Record<string, string>;
    assert.equal(headers["X-CSRFToken"], "test-token"); assert.equal(headers["Accept-Language"], "fr");
    assert.ok(ui.node.textContent?.includes(messages.fr.account.saved));
    assert.equal(ui.node.querySelector<HTMLInputElement>("#username")!.value, "new-name");
  } finally { await ui.close(); }
});

test("a field error is shown, focused and keeps the typed text", async () => {
  const ui = await mount("en");
  try {
    ui.respond({ status: 400, body: { errors: { username: ["Taken"] } } });
    await ui.submit("typed-name");
    assert.ok(ui.node.querySelector("#username-errors")?.textContent?.includes("Taken"));
    assert.equal(document.activeElement, ui.node.querySelector("#username"));
    assert.equal(ui.node.querySelector<HTMLInputElement>("#username")!.value, "typed-name");
    assert.ok(!ui.node.textContent?.includes(messages.en.account.saved));
  } finally { await ui.close(); }
});

test("throttling, server failure and network failure keep the form usable", async () => {
  const ui = await mount("en");
  try {
    ui.respond({ status: 429, body: {} }); await ui.submit("n1");
    assert.ok(ui.node.textContent?.includes(messages.en.auth.throttled));
    ui.respond({ status: 500, body: {} }); await ui.submit("n2");
    assert.ok(ui.node.textContent?.includes(messages.en.auth.error));
    ui.respond("offline"); await ui.submit("n3");
    assert.ok(ui.node.textContent?.includes(messages.en.auth.error));
    assert.equal(ui.node.querySelector<HTMLInputElement>("#username")!.value, "n3");
    assert.equal(ui.node.querySelector("button")!.disabled, false);
  } finally { await ui.close(); }
});

test("a 403 on save sends the user to sign in", async () => {
  const ui = await mount("en");
  try {
    ui.respond({ status: 403, body: {} }); await ui.submit("x");
    assert.deepEqual(ui.redirects, ["/en/login/?next=%2Fen%2Faccount%2F"]);
  } finally { await ui.close(); }
});

test("a throttled or failed read shows a message and no form", async () => {
  for (const [read, text] of [[{ status: 429, body: {} }, messages.en.auth.throttled], ["offline", messages.en.auth.error]] as const) {
    const ui = await mount("en", read);
    try {
      assert.equal(ui.node.querySelector("form"), null);
      assert.ok(ui.node.textContent?.includes(text));
    } finally { await ui.close(); }
  }
});
