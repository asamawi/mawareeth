import { test } from "node:test";
import assert from "node:assert/strict";
import { createRoot } from "react-dom/client";
import { act } from "react";
import { installDom, teardownDom } from "@/test/dom";

async function settle() {
  await act(async () => {
    await new Promise<void>((resolve) => { setTimeout(resolve, 20); });
  });
}

const { DeletionView } = await import("./deletion-view.tsx");

async function run(url: string, respond: (init?: RequestInit) => Response, steps: (node: HTMLElement, posts: string[]) => Promise<void>, seed?: () => void) {
  const dom = installDom(url);
  seed?.();
  document.cookie = "csrftoken=test-csrf-token";
  const posts: string[] = [];
  globalThis.fetch = async (input: RequestInfo | URL, init?: RequestInit) => {
    if (init?.method === "POST") {
      assert.equal(String(input), "/api/v1/support/deletion/confirm/");
      posts.push(String(init.body ?? ""));
    }
    return respond(init);
  };
  const replaced: string[] = [];
  const original = window.history.replaceState.bind(window.history);
  window.history.replaceState = (state: unknown, title: string, target?: string | URL | null) => {
    if (target) replaced.push(String(target));
    return original(state, title, target);
  };
  const node = document.createElement("div");
  document.body.append(node);
  const root = createRoot(node);
  try {
    const text = (await import("@/i18n/messages")).messages.en;
    await act(async () => root.render(<DeletionView text={text.supportDeletion} locale="en" />));
    await settle();
    assert.ok(replaced.every((u) => !u.includes("#")), "the hash is stripped");
    await steps(node, posts);
  } finally {
    await act(async () => root.unmount());
    await teardownDom(dom);
  }
}

const press = async (node: HTMLElement) => {
  await act(async () => node.querySelector("button")!.click());
  await settle();
};

test("opening the link never deletes: it only offers the button and strips the hash", async () => {
  await run("http://localhost/en/support/delete/#tok123", () => Response.json({ deleted: true }), async (node, posts) => {
    assert.equal(posts.length, 0);
    assert.ok(node.querySelector("button"));
    assert.equal(window.location.hash, "");
  });
});

test("pressing the button posts the token and shows the deleted state", async () => {
  await run("http://localhost/en/support/delete/#tok123", () => Response.json({ deleted: true }), async (node, posts) => {
    await press(node);
    assert.equal(posts.length, 1);
    assert.deepEqual(JSON.parse(posts[0]), { token: "tok123" });
    assert.match(node.textContent ?? "", /have been deleted/);
    assert.equal(node.querySelector("button"), null);
  });
});

test("an unknown or expired token shows the invalid state with a Contact link", async () => {
  await run("http://localhost/en/support/delete/#bad", () => Response.json({ error: "invalid" }, { status: 404 }), async (node) => {
    await press(node);
    assert.match(node.textContent ?? "", /invalid, has expired or was already used/);
    assert.ok(node.querySelector('a[href="/en/contact/"]'));
  });
});

test("a missing token shows the invalid state without calling the server", async () => {
  await run("http://localhost/en/support/delete/", () => Response.json({}), async (node, posts) => {
    assert.match(node.textContent ?? "", /invalid, has expired or was already used/);
    assert.ok(node.querySelector('a[href="/en/contact/"]'));
    assert.equal(posts.length, 0);
  });
});

test("a server error is retryable with the same token", async () => {
  let fail = true;
  await run("http://localhost/en/support/delete/#tok9", () => (fail ? Response.json({ error: "unavailable" }, { status: 503 }) : Response.json({ deleted: true })), async (node, posts) => {
    await press(node);
    assert.match(node.textContent ?? "", /could not delete/);
    fail = false;
    await press(node);
    assert.equal(posts.length, 2);
    assert.deepEqual(JSON.parse(posts[1]), { token: "tok9" });
    assert.match(node.textContent ?? "", /have been deleted/);
  });
});

test("a reload before pressing the button still offers it (token kept in sessionStorage)", async () => {
  await run("http://localhost/en/support/delete/", () => Response.json({ deleted: true }), async (node, posts) => {
    assert.ok(node.querySelector("button"), "the button is offered without a hash");
    await press(node);
    assert.deepEqual(JSON.parse(posts[0]), { token: "tokreload" });
    assert.equal(sessionStorage.getItem("mawareeth.support-deletion-token"), null);
  }, () => sessionStorage.setItem("mawareeth.support-deletion-token", "tokreload"));
});

test("a 200 that is not the endpoint's JSON is not reported as deleted", async () => {
  await run("http://localhost/en/support/delete/#tokhtml", () => new Response("<html></html>", { status: 200 }), async (node) => {
    await press(node);
    assert.doesNotMatch(node.textContent ?? "", /have been deleted/);
    assert.match(node.textContent ?? "", /could not delete/);
  });
});
