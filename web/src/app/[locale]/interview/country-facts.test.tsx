import { test, before, after, afterEach } from "node:test";
import assert from "node:assert/strict";
import { createRoot } from "react-dom/client";
import { act, createRef } from "react";
import type { Window } from "happy-dom";

import { parseCase, parsePreview, type CountryFact } from "@/api/case";
import { messages } from "@/i18n/messages";
import { installDom, teardownDom } from "@/test/dom";
import { previewFixture } from "@/test/preview-fixtures";
import type { SharePreviewView } from "./share-preview";

let dom: Window;
before(() => { dom = installDom("http://localhost/en/interview/"); });
after(() => teardownDom(dom));

const realFetch = globalThis.fetch;
afterEach(() => { globalThis.fetch = realFetch; });

const { CountryFacts } = await import("./country-facts.tsx");
const { SharePreviewBody, SharePreviewController, refusedContent } = await import("./share-preview.tsx");
const en = messages.en.interview;

const YES_NO = ["pregnancy", "killing", "mixed_religion", "unknown_death_order"] as const;
const fact = (question: CountryFact["question"], person: string | null = null, value: CountryFact["value"] = null): CountryFact => ({
  question, person, options: question === "sect" ? ["sunni", "shia", "other_religion", "unknown"] : [true, false], value,
});
const ROOT = YES_NO.map((question) => fact(question));

async function mount(element: React.ReactElement) {
  const node = document.createElement("div");
  document.body.append(node);
  const root = createRoot(node);
  await act(async () => root.render(element));
  return { node, draw: (next: React.ReactElement) => act(async () => root.render(next)), done: async () => { await act(async () => root.unmount()); node.remove(); } };
}

test("each question is a fieldset with a legend and a radio group of 44px choices", async () => {
  const items = [fact("sect", null, "sunni"), ...ROOT];
  const r = await mount(<CountryFacts messages={en} facts={{ items, labels: {} }} saving={false} failed={null} onAnswer={() => {}} />);
  try {
    const sets = [...r.node.querySelectorAll("fieldset")];
    assert.equal(sets.length, 5);
    assert.equal(sets[0].querySelector("legend")?.textContent, "Was the deceased Sunni?");
    assert.deepEqual([...sets[0].querySelectorAll("label")].map((l) => l.textContent), ["Sunni", "Shia", "Another religion", "Not known"]);
    assert.deepEqual([...sets[0].querySelectorAll<HTMLInputElement>("input")].map((i) => i.checked), [true, false, false, false]);
    assert.deepEqual([...sets[1].querySelectorAll("label")].map((l) => l.textContent), ["Yes", "No"]);
    for (const label of r.node.querySelectorAll("label")) assert.ok(label.className.includes("min-h-11") && label.className.includes("has-focus-visible:outline-2"));
    // One name per group, so the arrow keys move inside a question only.
    assert.equal(new Set([...r.node.querySelectorAll<HTMLInputElement>("input")].map((i) => i.name)).size, 5);
    assert.equal(r.node.querySelector("[role=alert]"), null);
  } finally { await r.done(); }
});

test("choosing an option asks for exactly that answer; the stored one stays the checked one", async () => {
  const asked: unknown[] = [];
  const items = [fact("sect", null, "shia"), fact("pregnancy", null, false)];
  const r = await mount(<CountryFacts messages={en} facts={{ items, labels: {} }} saving={false} failed={null} onAnswer={(a) => asked.push(a)} />);
  try {
    const radios = [...r.node.querySelectorAll<HTMLInputElement>("input")];
    await act(async () => { radios[0].click(); }); // sect: Sunni
    await act(async () => { radios[4].click(); }); // pregnancy: Yes
    assert.deepEqual(asked, [{ question: "sect", person: null, value: "sunni" }, { question: "pregnancy", person: null, value: true }]);
    assert.deepEqual(radios.map((i) => i.checked), [false, true, false, false, false, true], "unchanged until the server says so");
    // The checked one does not ask again.
    await act(async () => { radios[1].click(); });
    assert.equal(asked.length, 2);
  } finally { await r.done(); }
});

test("a later estate's questions sit under a heading naming that person, bidi-isolated", async () => {
  const items = [...ROOT, ...YES_NO.map((question) => fact(question, "son1"))];
  const r = await mount(<CountryFacts messages={en} facts={{ items, labels: { son1: "Ahmad" } }} saving={false} failed={null} onAnswer={() => {}} />);
  try {
    const groups = [...r.node.querySelectorAll("[data-country-facts-estate]")];
    assert.deepEqual(groups.map((g) => g.getAttribute("data-country-facts-estate")), ["root", "son1"]);
    assert.equal(groups[0].querySelector("h5"), null);
    assert.equal(groups[1].querySelector("h5")?.textContent, "For \u2068Ahmad\u2069's estate");
    assert.equal(groups[1].querySelectorAll("fieldset").length, 4);
    const names = [...r.node.querySelectorAll<HTMLInputElement>("input")].map((i) => i.name);
    assert.equal(new Set(names).size, 8, "the same question for two estates is two groups");
  } finally { await r.done(); }
});

test("saving blocks a choice, and a failure shows the existing alert text", async () => {
  const asked: unknown[] = [];
  const r = await mount(<CountryFacts messages={en} facts={{ items: ROOT, labels: {} }} saving failed={null} onAnswer={(a) => asked.push(a)} />);
  try {
    await act(async () => { r.node.querySelector<HTMLInputElement>("input")!.click(); });
    assert.equal(asked.length, 0);
  } finally { await r.done(); }
  for (const [failed, text] of [["failed", en.failed], ["throttled", en.throttled]] as const) {
    const f = await mount(<CountryFacts messages={en} facts={{ items: ROOT, labels: {} }} saving={false} failed={failed} onAnswer={() => {}} />);
    try { assert.equal(f.node.querySelector("[role=alert]")?.textContent, text); } finally { await f.done(); }
  }
});

test("every language has the legends, the options and the estate heading", () => {
  for (const locale of ["ar", "en", "fr"] as const) {
    const text = messages[locale].interview.countryFacts;
    for (const value of [text.heading, text.estateHeading, text.yes, text.no, ...Object.values(text.legends), ...Object.values(text.sect)]) assert.ok(value.length > 0, locale);
    assert.ok(text.estateHeading.includes("{name}"), locale);
  }
});

function view(content: SharePreviewView["content"], over: Partial<SharePreviewView> = {}): SharePreviewView {
  return { state: "refused", revision: 1, pending: false, kept: false, slowLevel: 0, heirCount: 2, content, reserve: 0, bodyRef: createRef(), retry: () => {}, basis: { kind: "country", preset_id: "zz", preset_version: "2026-01-01" }, ...over };
}

test("a facts_required refusal shows the questions, Contact us and Back to all four Schools, and no shares", async () => {
  globalThis.fetch = (() => Promise.resolve(Response.json({ choices: [] }))) as typeof fetch;
  const content = refusedContent({ reason: "facts_required", presented: { refusals: [{ text: "This country's law needs a few answers about this family before shares can be shown." }] } }, en.previewReasons);
  const asked: unknown[] = [];
  const r = await mount(<SharePreviewBody {...view(content, { facts: { items: ROOT, labels: {} } })} messages={en} locale="en" onChooseBasis={() => {}} onAnswerFact={(a) => asked.push(a)} />);
  try {
    assert.ok(r.node.textContent?.includes("needs a few answers"));
    assert.equal(r.node.querySelectorAll("[data-country-facts] fieldset").length, 4);
    assert.ok([...r.node.querySelectorAll("a")].some((a) => a.getAttribute("href") === "/en/contact/"));
    assert.ok(r.node.querySelector("[data-country-law-link]"));
    assert.equal(r.node.querySelectorAll("ul > li, [data-fraction]").length, 0);
    await act(async () => { r.node.querySelector<HTMLInputElement>("[data-fact=pregnancy] input")!.click(); });
    assert.deepEqual(asked, [{ question: "pregnancy", person: null, value: true }]);
  } finally { await r.done(); }
});

test("the same body without an answer handler (a recipient) draws no controls", async () => {
  const content = refusedContent({ reason: "facts_required", presented: null }, en.previewReasons);
  const r = await mount(<SharePreviewBody {...view(content, { facts: { items: ROOT, labels: {} } })} messages={en} locale="en" />);
  try {
    assert.equal(r.node.querySelector("[data-country-facts], input"), null);
    assert.ok(r.node.textContent?.includes(en.previewReasons.facts_required));
  } finally { await r.done(); }
});

test("the Interview preview: shares, then a refusing answer, shows the questions and none of the earlier shares", async () => {
  const fixture = previewFixture("Hanbali wife and son with an estate");
  const pinned = { kind: "country", preset_id: "zz", preset_version: "2026-01-01" };
  const base = { ...(fixture.case as object), madhab: null, basis: pinned };
  const body = fixture.response as { basis: object; presented: Record<string, unknown> };
  const basis = { ...body.basis, madhab: null, country: { preset_id: "zz", preset_version: "2026-01-01" } };
  const answers = (value: boolean | null) => YES_NO.map((question) => ({ ...fact(question), value }));
  const evidence = (body.presented.evidence as { heirs: object[] }[]).map((estate) => ({
    ...estate, heirs: estate.heirs.map((heir) => ({ ...heir, sources: [{ key: null, kind: "gap", text: "Default School for gaps: Hanbali", context: null }] })),
  }));
  const available = { ...body, status: "available", madhab: null, basis, presented: { ...body.presented, basis: pinned, evidence, comparison_outcome: null, school_line: { code: "country", text: "Country law: Zedland, version of January 1, 2026" },
    notices: [{ code: "disclaimer", text: "d" }, { code: "country_beta", text: "Beta" }] }, country_facts: answers(false), revision: 3 };
  const refused = { status: "unavailable", madhab: null, reason: "pregnancy_unsupported", basis, revision: 4, country_facts: answers(false).map((f) => (f.question === "pregnancy" ? { ...f, value: true } : f)),
    presented: { ...available.presented, state: "refused", school_line: null, rows: [], rounding: null, unallocated: null, evidence: [], table: null,
      refusals: [{ school: "hanbali", reason: "pregnancy_unsupported", text: "A pregnancy changes how the estate is divided." }] } };
  const { revision: _a, ...bareAvailable } = available; // eslint-disable-line @typescript-eslint/no-unused-vars
  const { revision: _r, ...bareRefused } = refused; // eslint-disable-line @typescript-eslint/no-unused-vars
  assert.equal(parsePreview(bareAvailable)?.status, "available");
  assert.equal(parsePreview(bareRefused)?.status, "unavailable");
  let served: unknown = available;
  globalThis.fetch = (() => Promise.resolve(Response.json(served))) as typeof fetch;
  const kase = (revision: number) => parseCase({ case: { ...base, revision } })!;
  const props = { messages: en, locale: "en", showBar: true, onSignal: () => {}, onChooseBasis: () => {}, onAnswerFact: () => {} };
  const wait = async (check: () => boolean) => { for (let i = 0; i < 40 && !check(); i++) await act(async () => { await new Promise((resolve) => setTimeout(resolve, 25)); }); };
  const r = await mount(<SharePreviewController {...props} kase={kase(3)} />);
  try {
    await act(async () => { r.node.querySelector<HTMLElement>("[data-summary-expand]")?.click(); });
    await wait(() => Boolean(r.node.querySelector("dialog [data-country-facts]")));
    const dialog = r.node.querySelector("dialog")!;
    dialog.setAttribute("open", "");
    assert.ok(dialog.querySelector("[data-fact=pregnancy] input:checked"), "an available answer still shows the questions");
    served = refused;
    await r.draw(<SharePreviewController {...props} kase={kase(4)} />);
    await wait(() => Boolean(r.node.querySelector("dialog")?.textContent?.includes("A pregnancy changes")));
    const text = r.node.querySelector("dialog")?.textContent ?? "";
    assert.ok(text.includes("A pregnancy changes how the estate is divided."));
    assert.equal(r.node.querySelectorAll("dialog ul > li").length, 0, "no earlier shares remain");
    assert.ok(r.node.querySelector("dialog [data-country-facts]"));
    // While the next answer is awaited, the questions stay and the shares of the first answer do not return.
    served = new Promise<Response>(() => {});
    globalThis.fetch = (() => served as Promise<Response>) as typeof fetch;
    await r.draw(<SharePreviewController {...props} kase={kase(5)} />);
    assert.ok(r.node.querySelector("dialog [data-country-facts]"), "the radios stay mounted");
    assert.equal(r.node.querySelectorAll("dialog ul > li").length, 0, "still no earlier shares");
  } finally { await r.done(); }
});
