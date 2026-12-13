import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import { createRoot } from "react-dom/client";
import { act } from "react";
import type { Window } from "happy-dom";

import { messages } from "@/i18n/messages";
import { installDom, teardownDom } from "@/test/dom";

let dom: Window;
before(() => { dom = installDom("http://localhost/en/interview/"); });
after(() => teardownDom(dom));

const { DeceasedForm } = await import("./deceased-form.tsx");
const en = messages.en.interview;

async function mount(offsetsNote: boolean) {
  const node = document.createElement("div");
  document.body.append(node);
  const root = createRoot(node);
  await act(async () => root.render(
    <DeceasedForm messages={en} initial={{ gender: "male", estate: "" }} errors={null} notice={null} saving={false} editing={false}
      onChange={() => {}} onBlur={() => {}} onSubmit={() => {}} onCancel={() => {}} offsetsNote={offsetsNote} />,
  ));
  return { node, done: async () => { await act(async () => root.unmount()); node.remove(); } };
}

test("the estate field repeats the offsets note only when the pinned law asks offsets", async () => {
  const plain = await mount(false);
  try { assert.equal(plain.node.querySelector("[data-offsets-note]"), null); } finally { await plain.done(); }
  const asked = await mount(true);
  try {
    const note = asked.node.querySelector("[data-offsets-note]")!;
    assert.equal(note.textContent, en.countryFacts.offsets.estateNote);
    assert.ok(asked.node.querySelector("#deceased-estate")!.getAttribute("aria-describedby")!.includes(note.id));
  } finally { await asked.done(); }
});

const OPTIONS = [
  { code: "SAR", label: "Saudi Riyal (SAR)", minor_digits: 2 },
  { code: "JOD", label: "Jordanian Dinar (JOD)", minor_digits: 3 },
  { code: "LBP", label: "Lebanese Pound (LBP)", minor_digits: 0 },
];

async function mountChooser(props: { errors?: Record<string, string> | null; options?: typeof OPTIONS; onChange?: (values: unknown, field: string) => void; onBlur?: (field: string, values: unknown) => void; implicit?: boolean } = {}) {
  const node = document.createElement("div");
  document.body.append(node);
  const root = createRoot(node);
  await act(async () => root.render(
    <DeceasedForm messages={en} initial={{ gender: "male", estate: "12.5" }} errors={props.errors ?? null} notice={null} saving={false} editing={false}
      onChange={props.onChange ?? (() => {})} onBlur={props.onBlur ?? (() => {})} onSubmit={() => {}} onCancel={() => {}}
      currencyOptions={props.options} currentCurrency="JOD" currentExplicit={!props.implicit} />,
  ));
  return { node, done: async () => { await act(async () => root.unmount()); node.remove(); } };
}

test("the currency chooser is absent unless the server offers it", async () => {
  const off = await mountChooser();
  try { assert.equal(off.node.querySelector("#deceased-currency"), null); } finally { await off.done(); }
});

test("the currency chooser lists the server's options, shows the effective currency and labels its hint and error", async () => {
  const on = await mountChooser({ options: OPTIONS, errors: { currency: "offsets_precision" } });
  try {
    const select = on.node.querySelector<HTMLSelectElement>("#deceased-currency")!;
    assert.deepEqual([...select.options].map((option) => [option.value, option.textContent]), OPTIONS.map((o) => [o.code, o.label]));
    assert.equal(select.value, "JOD");
    assert.equal(on.node.querySelector(`label[for="deceased-currency"]`)!.textContent, en.currencyLabel);
    assert.equal(select.getAttribute("aria-invalid"), "true");
    const described = select.getAttribute("aria-describedby")!.split(" ");
    assert.deepEqual(described, ["deceased-currency-hint", "deceased-currency-error"]);
    assert.equal(on.node.querySelector("#deceased-currency-hint")!.textContent, en.currencyHint);
    assert.equal(on.node.querySelector("#deceased-currency-error")!.textContent, en.fieldErrors.currency.offsets_precision);
    assert.ok(select.className.includes("min-h-11"));
  } finally { await on.done(); }
});

test("a pick is reported as the visitor's currency and re-checks the estate against it", async () => {
  const changes: [unknown, string][] = [];
  const blurs: [string, unknown][] = [];
  const on = await mountChooser({ options: OPTIONS, onChange: (values, field) => changes.push([values, field]), onBlur: (field, values) => blurs.push([field, values]) });
  try {
    const select = on.node.querySelector<HTMLSelectElement>("#deceased-currency")!;
    await act(async () => {
      select.value = "LBP";
      select.dispatchEvent(new window.Event("change", { bubbles: true }));
    });
    assert.deepEqual(changes.at(-1), [{ gender: "male", estate: "12.5", currency: "LBP" }, "currency"]);
    assert.deepEqual(blurs.at(-1), ["estate", { gender: "male", estate: "12.5", currency: "LBP" }]);
  } finally { await on.done(); }
});

test("while the currency is implicit the first option is Automatic, selected, and choosing the same code is a change that is reported", async () => {
  const changes: [unknown, string][] = [];
  const on = await mountChooser({ options: OPTIONS, implicit: true, onChange: (values, field) => changes.push([values, field]) });
  try {
    const select = on.node.querySelector<HTMLSelectElement>("#deceased-currency")!;
    assert.deepEqual([...select.options].map((option) => [option.value, option.textContent]), [
      ["", "Automatic: Jordanian Dinar (JOD)"],
      ...OPTIONS.map((o) => [o.code, o.label]),
    ]);
    assert.equal(select.value, "");
    await act(async () => {
      select.value = "JOD";
      select.dispatchEvent(new window.Event("change", { bubbles: true }));
    });
    assert.deepEqual(changes.at(-1), [{ gender: "male", estate: "12.5", currency: "JOD" }, "currency"]);
    assert.equal(select.value, "JOD");
  } finally { await on.done(); }
});

test("an explicit currency has no automatic option", async () => {
  const on = await mountChooser({ options: OPTIONS });
  try {
    const select = on.node.querySelector<HTMLSelectElement>("#deceased-currency")!;
    assert.ok(![...select.options].some((option) => option.value === ""));
  } finally { await on.done(); }
});
