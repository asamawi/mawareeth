import { test, before, after, afterEach } from "node:test";
import assert from "node:assert/strict";
import { createRoot } from "react-dom/client";
import { act } from "react";
import { installDom, teardownDom } from "@/test/dom";
import type { Window } from "happy-dom";
import type { Case } from "@/api/case";
import { messages } from "@/i18n/messages";

const text = messages["en"];
let dom: Window;
const posts: string[] = [];

before(() => {
  dom = installDom("http://localhost/en/interview/");
  document.cookie = "csrftoken=test-csrf-token";
  (globalThis as Record<string, unknown>).fetch = async (_url: unknown, init?: RequestInit) => {
    posts.push(String(init?.body ?? ""));
    return Response.json({ code: "pin_changed", detail: "The country law version changed. Save to keep it." }, { status: 409 });
  };
});
after(() => teardownDom(dom));
afterEach(() => { posts.length = 0; });

const { AutosaveLine } = await import("./autosave-line.tsx");
const { autosave, DEBOUNCE_MS } = await import("@/interview/autosave.ts");

const linked = (revision: number, saved: number): Case => ({ id: "c1", revision, saved: { id: 1, revision: saved } }) as unknown as Case;

test("a pin_changed refusal shows the save-to-keep line, is not retried, and an explicit Save clears it", async () => {
  const container = document.createElement("div");
  document.body.appendChild(container);
  const root = createRoot(container);
  await act(async () => {
    root.render(<AutosaveLine locale="en" messages={text.interview} text={text.results} caseId="c1" getWorking={() => ({ caseId: "c1", revision: 8 })} onReplaced={() => {}} onChanged={() => {}} />);
  });
  await act(async () => { autosave.attach(linked(7, 7)); });
  await act(async () => { autosave.notify("c1", 8); });
  await act(async () => { await new Promise((resolve) => setTimeout(resolve, DEBOUNCE_MS + 300)); });
  const line = container.querySelector("[data-autosave-state]");
  assert.equal(line?.getAttribute("data-autosave-state"), "pin-changed");
  assert.ok(container.textContent!.includes("Save to keep the new country law version in My cases."));
  assert.ok(!container.textContent!.includes(text.results.saveConflict), "never shown as a conflict");
  await act(async () => { await new Promise((resolve) => setTimeout(resolve, DEBOUNCE_MS + 300)); });
  assert.equal(posts.length, 1, "no retry loop");
  // An explicit Save moved the Saved case to the working revision: reading the Case again clears the state.
  await act(async () => { autosave.attach(linked(8, 8)); });
  assert.notEqual(container.querySelector("[data-autosave-state]")?.getAttribute("data-autosave-state"), "pin-changed");
  assert.ok(!container.textContent!.includes("Save to keep the new country law version"));
  await act(async () => { root.unmount(); });
  container.remove();
});
