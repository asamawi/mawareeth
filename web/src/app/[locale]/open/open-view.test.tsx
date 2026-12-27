import { test } from "node:test";
import assert from "node:assert/strict";
import { createRoot } from "react-dom/client";
import { act } from "react";
import { installDom, teardownDom } from "@/test/dom";
import { messages } from "@/i18n/messages";

const { OpenView } = await import("./open-view.tsx");
const text = messages.en;
const CASE = { id: "abc123", revision: 2, started_at: "2026-12-27T00:00:00Z" };

type Reply = [number, unknown];

async function settle() {
  await act(async () => { await new Promise<void>((resolve) => { setTimeout(resolve, 20); }); });
}

/** Renders the page at `url`; `reply` answers each POST by its path. */
async function withPage(url: string, reply: (path: string, sent: unknown) => Reply | Promise<Reply>, run: (page: {
  container: HTMLElement; posts: { path: string; body: unknown }[]; routes: string[];
  button: (name: string) => HTMLButtonElement | undefined; click: (name: string) => Promise<void>;
}) => Promise<void> | void) {
  const dom = installDom(url);
  const routes: string[] = [];
  const go = (to: string) => { routes.push(to); };
  (globalThis as Record<string, unknown>).__mockRouter = { push: go, replace: go, prefetch() {} };
  document.cookie = "csrftoken=test-csrf-token";
  const posts: { path: string; body: unknown }[] = [];
  (globalThis as Record<string, unknown>).fetch = async (input: string, init?: RequestInit) => {
    const body = JSON.parse(String(init?.body ?? "null"));
    posts.push({ path: String(input), body });
    const [status, answer] = await reply(String(input), body);
    return new Response(JSON.stringify(answer), { status, headers: { "Content-Type": "application/json" } });
  };
  const container = document.createElement("div");
  document.body.appendChild(container);
  const root = createRoot(container);
  const button = (name: string) => [...container.querySelectorAll("button")].find((b) => b.textContent === name);
  try {
    await act(() => { root.render(<OpenView messages={text} locale="en" />); });
    await settle();
    await run({ container, posts, routes, button, click: async (name) => {
      await act(async () => { button(name)!.click(); });
      await settle();
    } });
  } finally {
    await act(async () => { root.unmount(); });
    container.remove();
    await teardownDom(dom);
  }
}

const ready: Reply = [200, { status: "ready", locale: "en", expires_at: "2027-01-03T00:00:00Z" }];

test("loading the page only checks the token, and drops it from the address", async () => {
  await withPage("http://localhost/en/open/#tok123", () => ready, ({ posts, button }) => {
    assert.deepEqual(posts, [{ path: "/api/v1/case/prefill/", body: { token: "tok123" } }]);
    assert.equal(window.location.hash, "");
    assert.equal(sessionStorage.getItem("mawareeth.prefill-token"), "tok123");
    assert.ok(button(text.prefill.open));
  });
});

test("an unsaved case is replaced only after the visitor agrees, with the safe choice focused", async () => {
  const reply = (path: string, sent: unknown): Reply => {
    if (!path.endsWith("redeem/")) return ready;
    return (sent as { replace?: boolean }).replace
      ? [200, { case: CASE, locale: "en" }]
      : [409, { error: "case_exists", case_id: "old", revision: 4 }];
  };
  await withPage("http://localhost/en/open/#tok123", reply, async ({ posts, routes, button, click }) => {
    await click(text.prefill.open);
    assert.equal(document.activeElement, button(text.interview.startOverNo));
    await click(text.interview.startOverNo);
    assert.equal(posts.length, 2, "declining sends nothing");
    await click(text.prefill.open);
    await click(text.prefill.replaceYes);
    assert.deepEqual(posts.at(-1)!.body, { token: "tok123", replace: true, case_id: "old", revision: 4 });
    assert.deepEqual(routes, ["/en/interview/"]);
    assert.equal(sessionStorage.getItem("mawareeth.open-handoff"), "abc123");
    assert.equal(sessionStorage.getItem("mawareeth.prefill-token"), null);
  });
});

test("an unusable token shows the expired state with one new-case action", async () => {
  for (const [url, status, error] of [["http://localhost/en/open/#tok", 410, "used"], ["http://localhost/en/open/#tok", 404, "unknown"], ["http://localhost/en/open/", 0, ""]] as const) {
    await withPage(url, (path) => (path === "/api/v1/case/" ? [201, { case: CASE }] : [status, { error }]), async ({ container, routes, click }) => {
      assert.equal(container.querySelector("h2")!.textContent, text.interview.expiredTitle);
      assert.ok(container.textContent!.includes(text.prefill.expiredBody));
      assert.equal(container.querySelectorAll("button, a").length, 1);
      await click(text.cases.newCase);
      assert.deepEqual(routes, ["/en/interview/"]);
    });
  }
});

test("the new-case action on an expired link keeps a live case, and stays when the case cannot be read", async () => {
  for (const [status, body, expected] of [
    [409, { detail: "A case already exists.", case: CASE }, ["/en/interview/"]], [422, { detail: "Unsupported.", code: "snapshot_version_unsupported" }, []],
  ] as const) {
    await withPage("http://localhost/en/open/#tok", (path) => (path === "/api/v1/case/" ? [status, body] : [410, { error: "used" }]), async ({ container, posts, routes, button, click }) => {
      await click(text.cases.newCase);
      assert.deepEqual(routes, expected);
      assert.equal((posts.at(-1)!.body as { replace?: boolean }).replace ?? false, false);
      if (status === 409) return;
      assert.equal(container.querySelector("[role=alert]")!.textContent, text.prefill.error);
      assert.equal(button(text.cases.newCase)!.disabled, false);
    });
  }
});

test("a fault is not an expired link and can be retried", async () => {
  let fail = true;
  await withPage("http://localhost/en/open/#tok", () => (fail ? [503, { error: "busy" }] : ready), async ({ container, button, click }) => {
    assert.equal(container.querySelector("h2"), null);
    fail = false;
    await click(text.shared.retry);
    assert.ok(button(text.prefill.open));
  });
});

/** Pastes a link into the open tab, where only the fragment changes. */
async function paste(token: string) {
  await act(async () => {
    window.location.hash = token;
    window.dispatchEvent(new window.Event("hashchange"));
  });
  await settle();
}

test("a reload keeps the link, and the same link pasted again is checked again", async () => {
  await withPage("http://localhost/en/open/#tok123", () => ready, async ({ posts, button }) => {
    await paste("tok123");
    assert.ok(button(text.prefill.open));
    assert.ok(posts.length > 1);
    assert.ok(posts.every(({ path, body }) => path === "/api/v1/case/prefill/" && (body as { token: string }).token === "tok123"));
    // What a reload finds: no fragment, and the token of this tab.
    const container = document.createElement("div");
    const root = createRoot(container);
    await act(() => { root.render(<OpenView messages={text} locale="en" />); });
    await settle();
    assert.ok(container.textContent!.includes(text.prefill.open));
    await act(async () => { root.unmount(); });
  });
});

test("a second link takes over from a first one that is still opening", async () => {
  let finish: (answer: Reply) => void = () => {};
  const reply = (path: string) => (path.endsWith("redeem/") ? new Promise<Reply>((resolve) => { finish = resolve; }) : ready);
  await withPage("http://localhost/en/open/#first", reply, async ({ routes, posts, button, click }) => {
    await click(text.prefill.open);
    await paste("second");
    finish([200, { case: CASE, locale: "en" }]);
    await settle();
    assert.deepEqual(routes, []);
    assert.equal(sessionStorage.getItem("mawareeth.prefill-token"), "second");
    assert.deepEqual(posts.at(-1)!.body, { token: "second" });
    assert.equal(button(text.prefill.open)!.disabled, false);
  });
});

test("a case that changed again, or that cannot be read, is asked about again with the safe choice focused", async () => {
  const found = [{ case_id: "old", revision: 4 }, { case_id: "old", revision: 5 }, { case_id: null, revision: null }];
  let asked = 0;
  const reply = (path: string): Reply => {
    if (!path.endsWith("redeem/")) return ready;
    return asked < found.length ? [409, { error: "case_exists", ...found[asked++] }] : [200, { case: CASE, locale: "en" }];
  };
  await withPage("http://localhost/en/open/#tok", reply, async ({ posts, routes, button, click }) => {
    await click(text.prefill.open);
    for (const identity of found) {
      assert.equal(document.activeElement, button(text.interview.startOverNo));
      button(text.prefill.replaceYes)!.focus();
      await click(text.prefill.replaceYes);
      assert.deepEqual(posts.at(-1)!.body, { token: "tok", replace: true, ...identity });
    }
    assert.deepEqual(routes, ["/en/interview/"]);
  });
});

test("a link that fails at its check or after it: used up is expired, a fault keeps the link and the button", async () => {
  for (const [status, body, problem] of [
    [404, { error: "unknown" }, null], [410, { error: "expired" }, null], [410, { error: "used" }, null],
    [429, { detail: "Request was throttled." }, text.shared.throttled],
    [503, { error: "busy", detail: "The case is busy. Try again.", retryable: true }, text.prefill.error],
    [503, { error: "unavailable" }, text.prefill.error], [403, { detail: "CSRF Failed" }, text.prefill.error],
  ] as const) {
    await withPage("http://localhost/en/open/#tok", () => [status, body], ({ container, button }) => {
      assert.equal(sessionStorage.getItem("mawareeth.prefill-token"), problem ? "tok" : null, "at the check");
      if (problem) {
        assert.equal(container.querySelector("[role=alert]")!.textContent, problem);
        assert.ok(button(text.shared.retry));
      } else assert.equal(container.querySelector("h2")!.textContent, text.interview.expiredTitle);
    });
    await withPage("http://localhost/en/open/#tok", (path) => (path.endsWith("redeem/") ? [status, body] : ready), async ({ container, routes, button, click }) => {
      await click(text.prefill.open);
      assert.deepEqual(routes, []);
      assert.equal(sessionStorage.getItem("mawareeth.prefill-token"), problem ? "tok" : null);
      if (problem) {
        assert.equal(container.querySelector("[role=alert]")!.textContent, problem);
        assert.equal(button(text.prefill.open)!.disabled, false);
      } else assert.equal(container.querySelector("h2")!.textContent, text.interview.expiredTitle);
    });
  }
});
