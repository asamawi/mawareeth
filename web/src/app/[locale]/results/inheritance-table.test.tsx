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

function render(group: string | null) {
  const proof: ProofText = {
    labels: { rule: "Fixed share", group, condition: null, blocked_by: null, school_rule: null, option: null, verse: null },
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
