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

const { DeceasedSummary } = await import("./heir-list.tsx");

async function render(estateText?: string) {
  const container = document.createElement("div");
  document.body.append(container);
  const root = createRoot(container);
  const deceased = { gender: "male", estate: "1250000.50" } as never;
  await act(() => { root.render(<DeceasedSummary messages={messages.fr.interview} locale="fr" deceased={deceased} estateText={estateText} disabled={false} onEdit={() => {}} />); });
  const bdi = container.querySelector("bdi")!;
  await act(async () => { root.unmount(); });
  return bdi;
}

test("the estate summary shows the server text, else the raw stored decimal, never browser formatting", async () => {
  assert.equal((await render("1 250 000,500 JOD")).textContent, "1 250 000,500 JOD");
  const raw = await render();
  assert.equal(raw.textContent, "1250000.50");
  assert.equal(raw.getAttribute("dir"), "ltr");
});
