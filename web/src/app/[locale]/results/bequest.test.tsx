import { test, before, after, afterEach, beforeEach } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createRoot } from "react-dom/client";
import { act } from "react";
import type { Window } from "happy-dom";

import { installDom, teardownDom } from "@/test/dom";
import { messages } from "@/i18n/messages";
import { previewFixture } from "@/test/preview-fixtures";

const en = messages["en"];
const bequestFixture = JSON.parse(
  readFileSync(new URL("../../../../../contracts/fixtures/presented_result/country-bequest.json", import.meta.url), "utf8"),
);
const zeroFixture = JSON.parse(
  readFileSync(new URL("../../../../../contracts/fixtures/presented_result/country-bequest-zero.json", import.meta.url), "utf8"),
);
const base = previewFixture("Hanbali wife and son with an estate");

let dom: Window;
let container: HTMLDivElement;
let root: ReturnType<typeof createRoot>;

before(() => { dom = installDom("http://localhost/en/results/"); });
after(() => teardownDom(dom));
beforeEach(() => {
  container = document.createElement("div");
  document.body.appendChild(container);
  root = createRoot(container);
});
afterEach(async () => {
  await act(async () => { root.unmount(); });
  container.remove();
});

const { Available } = await import("./results-view.tsx");
const { parseServedPreview, parseCase } = await import("@/api/case");

const { parsePresentedResult } = await import("@/contracts/presented");
const { bequestLabels } = await import("@/interview/bequest");
const { rowLabels } = await import("@/interview/layers");
const { estateModel, treeDescription } = await import("@/interview/tree");
const voluntaryFixture = JSON.parse(
  readFileSync(new URL("../../../../../contracts/fixtures/presented_result/country-bequest-voluntary.json", import.meta.url), "utf8"),
);

const NAMES = { W: "Wafa", X: "Xavier", G: "Ghada", H: "Hamza" };
function kase() {
  const heirs = [["W", "wife", "female"], ["X", "son", "male"], ["G", "son_of_son", "male"], ["H", "daughter_of_son", "female"]]
    .map(([id, relationship, gender]) => ({ id, relationship, gender, name: NAMES[id as keyof typeof NAMES] }));
  return parseCase({ case: { ...base.case, madhab: null, heirs, deceased: { gender: "male", estate: "900" } } })!;
}
function preview(mutate?: (presented: Record<string, any>) => void, source = bequestFixture) { // eslint-disable-line @typescript-eslint/no-explicit-any
  const presented = structuredClone(source);
  mutate?.(presented);
  const body = base.response as Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any
  const heirs = ["W", "X", "G", "H"].map((id) => ({ id, relationship: id === "W" ? "wife" : id === "X" ? "son" : id === "G" ? "son_of_son" : "daughter_of_son" }));
  const { agreement: _agreement, ...rest } = body; // eslint-disable-line @typescript-eslint/no-unused-vars
  return parseServedPreview({
    ...rest, madhab: null,
    basis: { ...body.basis, madhab: null, heirs, country: { preset_id: "zy", preset_version: "2026-01-01" } },
    presented,
  }) as Parameters<typeof Available>[0]["preview"];
}

async function render(value: ReturnType<typeof preview>) {
  await act(async () => {
    root.render(<Available messages={en} locale="en" kase={kase()} preview={value} back={null} gate={false} />);
  });
  await act(async () => { await new Promise<void>((resolve) => { setTimeout(resolve, 20); }); });
}

test("Full results: the group row, beneficiary notes, remainder line and table note come from the served block", async () => {
  await render(preview());
  const group = container.querySelector("[data-bequest-group]")!;
  assert.ok(group, "the group row");
  assert.ok(group.textContent!.includes(bequestFixture.bequest.label));
  assert.ok(group.textContent!.includes(bequestFixture.bequest.share.text));
  assert.ok(group.textContent!.includes(bequestFixture.bequest.amount.text));
  assert.ok(group.textContent!.includes(bequestFixture.bequest.sources[0].text));
  assert.deepEqual([...group.querySelectorAll("bdi")].map((b) => b.textContent).filter((t) => t === "Ghada" || t === "Hamza"), ["Ghada", "Hamza"]);
  // the group row comes before the table and is not a table row
  assert.equal(group.closest("table"), null);
  assert.ok(group.compareDocumentPosition(container.querySelector("table")!) & 4, "group before the person rows");
  // beneficiary rows say bequest, not inheritance; the others do not
  const notes = [...container.querySelectorAll("tbody [data-bequest-beneficiary]")];
  assert.equal(notes.length, 2);
  assert.ok(notes.every((n) => n.textContent === en.interview.bequest.beneficiaryNote));
  assert.equal(notes.every((n) => /Ghada|Hamza/.test(n.closest("tr")!.textContent!)), true);
  // the remainder line and the table note are the server's sentence
  const remainder = container.querySelector("[data-bequest-remainder]")!;
  assert.ok(remainder.textContent!.startsWith(bequestFixture.bequest.remainder.text));
  assert.ok(remainder.textContent!.includes(bequestFixture.bequest.remainder.amount.text));
  assert.equal(container.querySelector("[data-bequest-table-note]")!.textContent, bequestFixture.bequest.remainder.text);
});

test("Full results: the proof lists every step in order with its names and sources, reachable by keyboard", async () => {
  await render(preview());
  const section = container.querySelector("[data-bequest-steps]")!;
  const toggle = section.querySelector<HTMLButtonElement>("button")!;
  assert.equal(toggle.getAttribute("aria-expanded"), "false");
  await act(async () => { toggle.click(); });
  assert.equal(toggle.getAttribute("aria-expanded"), "true");
  const steps = [...section.querySelectorAll("[data-bequest-step]")];
  assert.deepEqual(steps.map((s) => s.getAttribute("data-bequest-step")), bequestFixture.bequest.steps.map((s: { key: string }) => s.key));
  steps.forEach((step, i) => {
    const served = bequestFixture.bequest.steps[i];
    assert.ok(step.textContent!.includes(served.text));
    assert.ok(step.textContent!.includes(served.sources[0].text));
  });
  assert.ok(steps[0].textContent!.includes("Ghada") && steps[0].textContent!.includes("Hamza"));
  assert.ok([...steps[0].querySelectorAll("bdi")].length >= 2);
});

test("a produced zero bequest shows no group row and no beneficiary note, and still explains its steps", async () => {
  await render(preview(undefined, zeroFixture));
  assert.equal(container.querySelector("[data-bequest-group]"), null);
  assert.equal(container.querySelectorAll("[data-bequest-beneficiary]").length, 0);
  assert.ok(container.querySelector("[data-bequest-steps]"));
  assert.ok(container.querySelectorAll("[data-bequest-step]").length > 0);
});

test("a result without a bequest block shows none of it", async () => {
  await render(preview((presented) => {
    presented.bequest = null;
    presented.rows = presented.rows.map((row: { kind: string }) => ({ ...row, kind: row.kind === "bequest" ? "fixed" : row.kind }));
  }));
  assert.equal(container.querySelector("[data-bequest-group]"), null);
  assert.equal(container.querySelector("[data-bequest-steps]"), null);
  assert.equal(container.querySelector("[data-bequest-remainder]"), null);
  assert.equal(container.querySelector("[data-bequest-table-note]"), null);
});

test("a voluntary part above the obligatory one is a line of its own, and none shows without it", async () => {
  await render(preview());
  assert.equal(container.querySelector("[data-bequest-voluntary]"), null);
  await render(preview(undefined, voluntaryFixture));
  const line = container.querySelector("[data-bequest-voluntary]")!;
  const { voluntary, share } = voluntaryFixture.bequest;
  assert.equal(line.textContent, voluntary.label + voluntary.share.text + voluntary.amount.text);
  assert.ok(container.querySelector("[data-bequest-group] strong + span")!.textContent!.startsWith(share.text));
  assert.equal(container.querySelectorAll("[data-bequest-step=reduction]").length, 3);
});

test("the contract refuses a voluntary part that does not reconcile with the rows", () => {
  assert.throws(() => parsePresentedResult({ ...voluntaryFixture, bequest: { ...voluntaryFixture.bequest, voluntary: { ...voluntaryFixture.bequest.voluntary, share: voluntaryFixture.bequest.share } } }));
  const { voluntary: _voluntary, ...without } = voluntaryFixture.bequest; // eslint-disable-line @typescript-eslint/no-unused-vars
  assert.throws(() => parsePresentedResult({ ...voluntaryFixture, bequest: without }));
  assert.ok(parsePresentedResult(voluntaryFixture));
});

test("the gifts panel names a child who died before the deceased, who has no row", () => {
  const names = bequestLabels({ heirs: [], persons: [{ id: "S", name: "Salim", relationship: "son" }, { id: "T", name: null, relationship: "son" }] } as never, { G: "Ghada" }, en.interview.relationships, en.interview.heirNumbered);
  assert.deepEqual(names, { G: "Ghada", S: "Salim", T: en.interview.relationships.son });
});

test("a dead child whose name is only spaces falls back to the relationship", () => {
  const kase = { heirs: [], persons: [{ id: "T", name: "  ", relationship: "son", status: "died_before_or_with" }] } as never;
  assert.deepEqual(bequestLabels(kase, {}, en.interview.relationships, en.interview.heirNumbered), { T: en.interview.relationships.son });
});

test("two unnamed dead children are told apart, with the numbers the tree and the rows show", () => {
  const dead = (id: string, relationship: string, number: number) => ({ id, name: null, relationship, gender: relationship === "son" ? "male" : "female", status: "died_before_or_with", death_order: null, number });
  const kase = {
    deceased: { gender: "male" }, deaths: [], heir_options: {},
    heirs: [{ id: "L", name: null, relationship: "son", gender: "male", number: 1 }],
    persons: [dead("A", "son", 2), dead("B", "son", 4), dead("D", "daughter", 1), { id: "N", name: null, relationship: null, status: "alive", death_order: null }],
  } as never;
  for (const { interview } of Object.values(messages)) {
    const { relationships, heirNumbered, previewOf } = interview;
    const numbered = (n: number) => heirNumbered.replace("{heir}", relationships.son).replace("{n}", String(n));
    const names = bequestLabels(kase, rowLabels(kase, relationships, heirNumbered, previewOf), relationships, heirNumbered);
    assert.deepEqual(names, { L: numbered(1), A: numbered(2), B: numbered(4), D: relationships.daughter });
    const tree = treeDescription(interview, estateModel(kase, null, null)).people;
    assert.deepEqual(Object.fromEntries(tree.map((person) => [person.id, person.label])), names);
  }
});

test("the contract accepts the already-inherited step and its rule", () => {
  const step = {
    key: "already_inherited", text: "These descendants already inherited.", persons: ["G"],
    sources: [{ key: "bequest_excluded_if_inherited", kind: "statute", text: "Family Code, art. 172", context: null }],
  };
  const parsed = parsePresentedResult({ ...bequestFixture, bequest: { ...bequestFixture.bequest, steps: [...bequestFixture.bequest.steps, step] } });
  assert.deepEqual(parsed.bequest!.steps.at(-1), step);
});
