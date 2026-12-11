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
