import { test, before, after, afterEach } from "node:test";
import assert from "node:assert/strict";
import { createRoot } from "react-dom/client";
import { act } from "react";
import type { Window } from "happy-dom";
import { installDom, teardownDom } from "@/test/dom";
import { messages } from "@/i18n/messages";
import type { ProofText } from "@/interview/table";
import { ProofList } from "./inheritance-table";

let dom: Window;
let container: HTMLDivElement;
let root: ReturnType<typeof createRoot>;

before(() => {
  dom = installDom("http://localhost/en/results/");
});
after(() => teardownDom(dom));
afterEach(() => {
  act(() => root.unmount());
  container.remove();
});

const SENTENCE = "2 heirs share the prescribed 1/8 together: 1/16 each before any adjustment";

function render(group: string | null, sources: ProofText["labels"]["sources"] = null) {
  const proof: ProofText = {
    labels: { rule: "Fixed share", group, condition: null, blocked_by: null, school_rule: null, option: null, verse: null, sources },
    fraction: "1/8",
  };
  container = document.createElement("div");
  document.body.appendChild(container);
  root = createRoot(container);
  act(() => root.render(<ProofList text={messages.en.results} proof={proof} />));
}

test("ProofList shows the server's group sentence outside the definition list", () => {
  render(SENTENCE);
  const line = container.querySelector("[data-proof-group]");
  assert.equal(line?.textContent, SENTENCE);
  assert.equal(line?.closest("dl"), null);
  assert.equal(container.querySelectorAll("dl > div").length, 0);
});

test("ProofList has no group line when the proof has no group", () => {
  render(null);
  assert.equal(container.querySelector("[data-proof-group]"), null);
  assert.ok(container.textContent?.includes("Fixed share"));
});

test("ProofList shows each source and its context as its own lines under the Source term", () => {
  render(null, [
    { text: "Law, art. 227", context: null },
    { text: "Default School for gaps: Hanbali", context: "Law, art. 1 refers matters it does not address to the default School." },
  ]);
  const rows = [...container.querySelectorAll("[data-proof-source]")];
  assert.equal(rows.length, 2);
  for (const row of rows) assert.equal(row.querySelector("dt")?.textContent, messages.en.results.proofSource);
  assert.deepEqual([...rows[1].querySelectorAll("dd > span")].map((line) => line.textContent), [
    "Default School for gaps: Hanbali",
    "Law, art. 1 refers matters it does not address to the default School.",
  ]);
  assert.equal(rows[0].querySelectorAll("dd > span").length, 1);
});

test("ProofList shows no Source term under a School", () => {
  render(null, null);
  assert.equal(container.querySelector("[data-proof-source]"), null);
  assert.ok(!container.textContent?.includes(messages.en.results.proofSource));
});
