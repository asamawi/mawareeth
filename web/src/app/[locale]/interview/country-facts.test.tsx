import { test, before, after, afterEach } from "node:test";
import assert from "node:assert/strict";
import { createRoot } from "react-dom/client";
import { act, createRef } from "react";
import type { Window } from "happy-dom";

import { parseCase, parsePreview, type CountryFact } from "@/api/case";
import { messages, type Locale } from "@/i18n/messages";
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
  question, person, value,
  options: question === "sect" ? ["sunni", "shia", "other_religion", "unknown"] : question === "religion" ? ["sunni", "shia", "not_muslim", "unknown"] : [true, false],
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
  const r = await mount(<CountryFacts messages={en} locale="en" facts={{ items, labels: {} }} saving={false} failed={null} onAnswer={() => {}} />);
  try {
    const sets = [...r.node.querySelectorAll("fieldset")];
    assert.equal(sets.length, 5);
    assert.equal(sets[0].querySelector("legend")?.textContent, "Was the deceased registered as Sunni when they died? If you are not sure, choose “Not known”.");
    assert.deepEqual([...sets[0].querySelectorAll("label")].map((l) => l.textContent), ["Sunni", "Shia or Alawite", "Another community (Druze, Christian or other)", "Not known"]);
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
  const r = await mount(<CountryFacts messages={en} locale="en" facts={{ items, labels: {} }} saving={false} failed={null} onAnswer={(a) => asked.push(a)} />);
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

test("the religion and other-law questions have their own wording and answers", async () => {
  const asked: unknown[] = [];
  const items = [fact("religion"), fact("other_law")];
  const r = await mount(<CountryFacts messages={en} locale="en" facts={{ items, labels: {} }} saving={false} failed={null} onAnswer={(a) => asked.push(a)} />);
  try {
    assert.deepEqual([...r.node.querySelectorAll("legend")].map((l) => l.textContent), ["What was the deceased's religion?", "Will another law decide this estate, such as the law of the deceased's home country?"]);
    assert.deepEqual([...r.node.querySelectorAll("label")].map((l) => l.textContent), ["Sunni Muslim", "Shia Muslim", "Not Muslim", "Not known", "Yes", "No"]);
    await act(async () => { r.node.querySelectorAll<HTMLInputElement>("input")[2].click(); });
    assert.deepEqual(asked, [{ question: "religion", person: null, value: "not_muslim" }]);
  } finally { await r.done(); }
});

test("Lebanon has its own wording of two questions, in every language; another Country keeps the shared one", async () => {
  const items = [fact("other_law"), fact("killing"), fact("pregnancy")];
  for (const [locale, { interview }] of Object.entries(messages)) {
    const text = interview.countryFacts;
    for (const [country, expected] of [["lb", [text.countryLegends.lb.other_law, text.countryLegends.lb.killing, text.legends.pregnancy]], ["ae", [text.legends.other_law, text.legends.killing, text.legends.pregnancy]], [undefined, [text.legends.other_law, text.legends.killing, text.legends.pregnancy]]] as const) {
      const r = await mount(<CountryFacts messages={interview} locale={locale} facts={{ items, labels: {}, country }} saving={false} failed={null} onAnswer={() => {}} />);
      try {
        assert.deepEqual([...r.node.querySelectorAll("legend")].map((l) => l.textContent), expected, `${locale} ${country}`);
      } finally { await r.done(); }
    }
    assert.notEqual(text.countryLegends.lb.other_law, text.legends.other_law, locale);
    // The hint names the option by its label.
    assert.ok(text.legends.sect.includes(text.sect.unknown), locale);
  }
  assert.ok(en.countryFacts.countryLegends.lb.other_law?.includes("miri"));
  assert.ok(en.countryFacts.countryLegends.lb.killing?.includes("accident"));
});

test("a later estate's questions sit under a heading naming that person, bidi-isolated", async () => {
  const items = [...ROOT, ...YES_NO.map((question) => fact(question, "son1"))];
  const r = await mount(<CountryFacts messages={en} locale="en" facts={{ items, labels: { son1: "Ahmad" } }} saving={false} failed={null} onAnswer={() => {}} />);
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

test("a dead child's questions name the child in the heading and in each question", async () => {
  const items = [...ROOT, fact("child_spouse_alive", "d1"), fact("child_other_parent", "d1", false)];
  const r = await mount(<CountryFacts messages={en} locale="en" facts={{ items, labels: { d1: "Salma" } }} saving={false} failed={null} onAnswer={() => {}} />);
  try {
    const group = r.node.querySelector('[data-country-facts-estate="d1"]')!;
    assert.equal(group.querySelector("h5")?.textContent, "Salma");
    assert.deepEqual([...group.querySelectorAll("legend")].map((l) => l.textContent), [
      "Did \u2068Salma\u2069 leave a husband or wife who was still alive when the deceased died?",
      "Is \u2068Salma\u2069's father or mother someone other than the deceased's husband or wife entered here?",
    ]);
  } finally { await r.done(); }
});

test("saving blocks a choice, and a failure shows the existing alert text", async () => {
  const asked: unknown[] = [];
  const r = await mount(<CountryFacts messages={en} locale="en" facts={{ items: ROOT, labels: {} }} saving failed={null} onAnswer={(a) => asked.push(a)} />);
  try {
    await act(async () => { r.node.querySelector<HTMLInputElement>("input")!.click(); });
    assert.equal(asked.length, 0);
  } finally { await r.done(); }
  for (const [failed, text] of [["failed", en.failed], ["throttled", en.throttled]] as const) {
    const f = await mount(<CountryFacts messages={en} locale="en" facts={{ items: ROOT, labels: {} }} saving={false} failed={failed} onAnswer={() => {}} />);
    try { assert.equal(f.node.querySelector("[role=alert]")?.textContent, text); } finally { await f.done(); }
  }
});

test("every language has the legends, the options and the estate heading", () => {
  for (const locale of ["ar", "en", "fr"] as const) {
    const text = messages[locale].interview.countryFacts;
    for (const value of [text.heading, text.estateHeading, text.yes, text.no, ...Object.values(text.legends), ...Object.values(text.sect), ...Object.values(text.religion)]) assert.ok(value.length > 0, locale);
    assert.ok(text.estateHeading.includes("{name}"), locale);
  }
  for (const { interview } of Object.values(messages)) {
    for (const [question, legend] of Object.entries(interview.countryFacts.legends)) assert.equal(legend.includes("{name}"), question.startsWith("child_"), legend);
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

test("answering the date-of-death question sends the date it named", async () => {
  const asked: unknown[] = [];
  const items: CountryFact[] = [{ ...fact("died_before_law"), date: "2019-07-02" }];
  const r = await mount(<CountryFacts messages={en} locale="en" facts={{ items, labels: {} }} saving={false} failed={null} onAnswer={(a) => asked.push(a)} />);
  try {
    await act(async () => { r.node.querySelector<HTMLInputElement>("input")!.click(); });
    assert.deepEqual(asked, [{ question: "died_before_law", person: null, value: true, date: "2019-07-02" }]);
  } finally { await r.done(); }
});

test("a switch to another Country version removes the earlier questions while the next answer is awaited", async () => {
  const fixture = previewFixture("Hanbali wife and son with an estate");
  const version = (preset_version: string) => ({ kind: "country", preset_id: "zz", preset_version });
  const base = { ...(fixture.case as object), madhab: null };
  const body = fixture.response as { basis: object; presented: Record<string, unknown> };
  const refused = { status: "unavailable", madhab: null, reason: "facts_required",
    basis: { ...body.basis, madhab: null, country: { preset_id: "zz", preset_version: "2026-01-01" } },
    country_facts: [{ ...fact("died_before_law"), value: false, date: "1984-06-14" }],
    presented: { ...body.presented, basis: version("2026-01-01"), state: "refused", school_line: null, comparison_outcome: null, rows: [], rounding: null, unallocated: null, evidence: [], table: null,
      notices: [{ code: "disclaimer", text: "d" }], refusals: [{ school: "hanbali", reason: "facts_required", text: "Answers needed." }] } };
  assert.equal(parsePreview(refused)?.status, "unavailable");
  globalThis.fetch = (() => Promise.resolve(Response.json(refused))) as typeof fetch;
  const kase = (revision: number, preset: string) => parseCase({ case: { ...base, basis: version(preset), revision } })!;
  const props = { messages: en, locale: "en", showBar: true, onSignal: () => {}, onChooseBasis: () => {}, onAnswerFact: () => {} };
  const r = await mount(<SharePreviewController {...props} kase={kase(3, "2026-01-01")} />);
  const shown = () => r.node.querySelector("dialog [data-fact=died_before_law]");
  try {
    await act(async () => { r.node.querySelector<HTMLElement>("[data-summary-expand]")?.click(); });
    for (let i = 0; i < 40 && !shown(); i++) await act(async () => { await new Promise((resolve) => setTimeout(resolve, 25)); });
    assert.ok(shown());
    globalThis.fetch = (() => new Promise<Response>(() => {})) as typeof fetch;
    await r.draw(<SharePreviewController {...props} kase={kase(4, "2026-01-01")} />);
    assert.ok(shown(), "the same Basis keeps its questions");
    await r.draw(<SharePreviewController {...props} kase={kase(5, "2026-03-01")} />);
    assert.equal(shown(), null, "another Basis drops them at once");
    await r.draw(<SharePreviewController {...props} kase={kase(6, "2026-01-01")} />);
    assert.equal(shown(), null, "and switching back before an answer does not bring them back");
  } finally { await r.done(); }
});

// A dated Country's available shares, then whatever `served` holds next.
function datedShares() {
  const fixture = previewFixture("Hanbali wife and son with an estate");
  const version = (preset_version: string) => ({ kind: "country" as const, preset_id: "zz", preset_version });
  const base = { ...(fixture.case as object), madhab: null };
  const body = fixture.response as { basis: object; presented: Record<string, unknown> };
  const evidence = (body.presented.evidence as { heirs: object[] }[]).map((estate) => ({
    ...estate, heirs: estate.heirs.map((heir) => ({ ...heir, sources: [{ key: null, kind: "gap", text: "Default School for gaps: Hanbali", context: null }] })),
  }));
  const available = { ...body, status: "available", madhab: null, revision: 3,
    basis: { ...body.basis, madhab: null, country: { preset_id: "zz", preset_version: "2026-01-01" } },
    presented: { ...body.presented, basis: version("2026-01-01"), evidence, comparison_outcome: null, school_line: { code: "country", text: "Country law: Zedland" },
      notices: [{ code: "disclaimer", text: "d" }, { code: "country_beta", text: "Beta" }] },
    country_facts: [{ ...fact("died_before_law"), value: false, date: "1984-06-14" }] };
  const { revision: _revision, ...bare } = available;
  assert.equal(parsePreview(bare)?.status, "available");
  const kase = (revision: number, preset: string, heirs = true) =>
    parseCase({ case: { ...base, ...(heirs ? {} : { heirs: [] }), basis: version(preset), revision } })!;
  return { available, kase };
}

const settle = async (check: () => boolean) => { for (let i = 0; i < 40 && !check(); i++) await act(async () => { await new Promise((resolve) => setTimeout(resolve, 25)); }); };
const held = () => { globalThis.fetch = (() => new Promise<Response>(() => {})) as typeof fetch; };
const controllerProps = { messages: en, locale: "en", showBar: true, onSignal: () => {}, onChooseBasis: () => {}, onAnswerFact: () => {} };

for (const offline of [false, true]) {
  test(`a switch from a dated Country drops its shares while the next preview is ${offline ? "failed offline" : "pending"}`, async () => {
    const { available, kase } = datedShares();
    globalThis.fetch = (() => Promise.resolve(Response.json(available))) as typeof fetch;
    const r = await mount(<SharePreviewController {...controllerProps} kase={kase(3, "2026-01-01")} />);
    const rows = () => r.node.querySelectorAll("dialog ul > li").length;
    try {
      await act(async () => { r.node.querySelector<HTMLElement>("[data-summary-expand]")?.click(); });
      await settle(() => rows() > 0);
      assert.ok(rows() > 0);
      if (offline) {
        Object.defineProperty(window.navigator, "onLine", { configurable: true, get: () => false });
        globalThis.fetch = (() => Promise.reject(new TypeError("offline"))) as typeof fetch;
      } else held();
      await r.draw(<SharePreviewController {...controllerProps} kase={kase(4, "2026-03-01")} />);
      if (offline) await settle(() => Boolean(r.node.querySelector("dialog")?.textContent?.includes(en.previewFailed)));
      assert.equal(rows(), 0);
    } finally {
      delete (window.navigator as { onLine?: boolean }).onLine;
      await r.done();
    }
  });
}

test("a switch away and back while the heirs are removed does not bring back the dropped answer or its shares", async () => {
  const { available, kase } = datedShares();
  globalThis.fetch = (() => Promise.resolve(Response.json(available))) as typeof fetch;
  const r = await mount(<SharePreviewController {...controllerProps} kase={kase(3, "2026-01-01")} />);
  const shown = () => r.node.querySelector("dialog [data-fact=died_before_law]");
  try {
    await act(async () => { r.node.querySelector<HTMLElement>("[data-summary-expand]")?.click(); });
    await settle(() => Boolean(shown()));
    assert.ok(shown());
    held();
    await r.draw(<SharePreviewController {...controllerProps} kase={kase(4, "2026-01-01", false)} />);
    await r.draw(<SharePreviewController {...controllerProps} kase={kase(5, "2026-03-01", false)} />);
    await r.draw(<SharePreviewController {...controllerProps} kase={kase(6, "2026-01-01", false)} />);
    await r.draw(<SharePreviewController {...controllerProps} kase={kase(7, "2026-01-01")} />);
    assert.equal(shown(), null);
    assert.equal(r.node.querySelectorAll("dialog ul > li").length, 0);
  } finally { await r.done(); }
});

// Offsets: the gifts and voluntary bequests of the first estate.
const OFFSET_ITEMS = [
  { kind: "gift" as const, person: "s1", amount: null },
  { kind: "gift" as const, person: "g1", amount: "0" },
  { kind: "bequest" as const, person: "g1", amount: "1250.5" },
];
const offsetFacts = (over: Partial<{ estateRequired: boolean; items: typeof OFFSET_ITEMS }> = {}) => ({
  items: [], labels: { s1: "Salem", g1: "Ghada" }, offsets: { items: over.items ?? OFFSET_ITEMS, estateRequired: over.estateRequired ?? false },
});
const setValue = async (input: HTMLInputElement, value: string) => {
  const setter = Object.getOwnPropertyDescriptor(Object.getPrototypeOf(input), "value")!.set!;
  await act(async () => {
    input.focus();
    setter.call(input, value);
    for (const type of ["input", "keyup", "change"]) input.dispatchEvent(new dom.Event(type, { bubbles: true }) as unknown as Event);
  });
};

test("offsets: one fieldset per fact under a heading per person, with None and An amount radios of 44px", async () => {
  const r = await mount(<CountryFacts messages={en} locale="en" facts={offsetFacts()} saving={false} failed={null} onAnswer={() => {}} onOffset={() => {}} />);
  try {
    assert.deepEqual([...r.node.querySelectorAll("[data-offsets-person] > h6")].map((h) => h.textContent), ["Salem", "Ghada"]);
    const sets = [...r.node.querySelectorAll("fieldset")];
    assert.deepEqual(sets.map((f) => f.querySelector("legend")?.textContent), ["Gift to \u2068Salem\u2069 during the deceased's life", "Gift to \u2068Ghada\u2069 during the deceased's life", "Voluntary bequest to \u2068Ghada\u2069"]);
    for (const set of sets) {
      assert.deepEqual([...set.querySelectorAll("label")].slice(0, 2).map((l) => l.textContent), ["None", "An amount"]);
      for (const label of set.querySelectorAll("label")) if (label.querySelector("input[type=radio]")) assert.ok(label.className.includes("min-h-11") && label.className.includes("has-focus-visible:outline-2"));
    }
    // Unknown: neither radio checked and no field. None: the first radio. An amount: the second, with its field and Save.
    const checked = sets.map((set) => [...set.querySelectorAll<HTMLInputElement>("input[type=radio]")].map((i) => i.checked));
    assert.deepEqual(checked, [[false, false], [true, false], [false, true]]);
    assert.equal(sets[0].querySelector("input[type=text]"), null);
    assert.equal(sets[1].querySelector("input[type=text]"), null);
    const field = sets[2].querySelector<HTMLInputElement>("input[type=text]")!;
    assert.equal(field.value, "1250.5");
    assert.equal(field.getAttribute("inputmode"), "decimal");
    assert.equal(sets[2].querySelector(`label[for="${field.id}"]`)?.textContent, "Amount in SAR");
    assert.ok(field.className.includes("min-h-11") && field.className.includes("focus-visible:outline-2"));
    assert.equal(sets[2].querySelector("button")?.textContent, "Save");
    assert.ok(r.node.querySelector("[data-offsets-note]")?.textContent?.includes("without deducting") === false);
    assert.ok(r.node.querySelector("[data-offsets-note]")?.textContent?.includes("Do not deduct the Obligatory bequest"));
    assert.equal(r.node.querySelector("[data-offsets-estate-required]"), null);
  } finally { await r.done(); }
});

test("offsets: a person with no label never shows the raw id, and the estate-required line shows", async () => {
  const facts = { ...offsetFacts({ estateRequired: true }), labels: {} };
  const r = await mount(<CountryFacts messages={en} locale="en" facts={facts} saving={false} failed={null} onAnswer={() => {}} onOffset={() => {}} />);
  try {
    assert.deepEqual([...r.node.querySelectorAll("[data-offsets-person] > h6")].map((h) => h.textContent), ["\u2014", "\u2014"]);
    assert.equal(r.node.querySelector("[data-offsets-estate-required]")?.textContent, en.countryFacts.offsets.estateRequired);
  } finally { await r.done(); }
});

test("offsets: the amount label names the case currency when it is not the legacy SAR", async () => {
  for (const [currency, expected] of [[undefined, en.countryFacts.offsets.amountLabel], ["JOD", "Amount in JOD"]] as const) {
    const facts = { ...offsetFacts(), ...(currency ? { currency } : {}) };
    const r = await mount(<CountryFacts messages={en} locale="en" facts={facts} saving={false} failed={null} onAnswer={() => {}} onOffset={() => {}} />);
    try {
      const first = r.node.querySelectorAll("fieldset")[0];
      await act(async () => { first.querySelector<HTMLInputElement>("input[value=amount]")!.click(); });
      assert.equal(first.querySelector("label[for$=-amount]")!.textContent!.replace(/[\u2068\u2069]/g, ""), expected);
    } finally { await r.done(); }
  }
});

test("offsets: None stores \"0\"; An amount reveals the field and Save stores the typed text, by keyboard too", async () => {
  const stored: unknown[] = [];
  const r = await mount(<CountryFacts messages={en} locale="en" facts={offsetFacts()} saving={false} failed={null} onAnswer={() => {}} onOffset={(o) => stored.push(o)} />);
  try {
    const first = r.node.querySelectorAll("fieldset")[0];
    await act(async () => { first.querySelector<HTMLInputElement>("input[value=none]")!.click(); });
    assert.deepEqual(stored, [{ kind: "gift", person: "s1", amount: "0" }]);
    // Opening the field stores nothing; the radio shows the choice while nothing has been refused.
    await act(async () => { first.querySelector<HTMLInputElement>("input[value=amount]")!.click(); });
    assert.equal(stored.length, 1);
    const field = first.querySelector<HTMLInputElement>("input[type=text]")!;
    assert.ok(field);
    await setValue(field, " 75,5 ");
    await act(async () => { first.querySelector("button")!.click(); });
    assert.deepEqual(stored[1], { kind: "gift", person: "s1", amount: "75,5" });
    await act(async () => { field.dispatchEvent(new dom.KeyboardEvent("keydown", { key: "Enter", bubbles: true, cancelable: true }) as unknown as Event); });
    assert.equal(stored.length, 3);
    // The stored None does not ask again.
    const none = r.node.querySelectorAll("fieldset")[1].querySelector<HTMLInputElement>("input[value=none]")!;
    await act(async () => { none.click(); });
    assert.equal(stored.length, 3);
  } finally { await r.done(); }
});

test("offsets: a refusal is tied to its field, keeps the typed text, and the radios still show the server's state", async () => {
  const fault = { kind: "bequest" as const, person: "g1", code: "decimals" };
  const r = await mount(<CountryFacts messages={en} locale="en" facts={offsetFacts()} saving={false} failed={null} onAnswer={() => {}} onOffset={() => {}} offsetFault={fault} />);
  try {
    const set = r.node.querySelectorAll("fieldset")[2];
    const field = set.querySelector<HTMLInputElement>("input[type=text]")!;
    await setValue(field, "1.234");
    const error = set.querySelector("[data-offset-error]")!;
    assert.equal(error.textContent, "Use at most two decimals.");
    assert.equal(field.getAttribute("aria-invalid"), "true");
    assert.equal(field.getAttribute("aria-describedby"), error.id);
    assert.equal(field.value, "1.234");
    assert.deepEqual([...set.querySelectorAll<HTMLInputElement>("input[type=radio]")].map((i) => i.checked), [false, true]);
    // A fact that was not refused shows no error.
    assert.equal(r.node.querySelectorAll("[data-offset-error]").length, 1);
    // An unknown fact that was refused stays open on its field, with neither radio checked.
    const unknown = await mount(<CountryFacts messages={en} locale="en" facts={offsetFacts()} saving={false} failed={null} onAnswer={() => {}} onOffset={() => {}} offsetFault={{ kind: "gift", person: "s1", code: "invalid" }} />);
    try {
      const own = unknown.node.querySelectorAll("fieldset")[0];
      assert.ok(own.querySelector("input[type=text]"));
      assert.deepEqual([...own.querySelectorAll<HTMLInputElement>("input[type=radio]")].map((i) => i.checked), [false, false]);
      assert.equal(own.querySelector("[data-offset-error]")?.textContent, "Enter a number such as 1250 or 1250.50.");
    } finally { await unknown.done(); }
  } finally { await r.done(); }
});

test("offsets: saving blocks every control, and without onOffset nothing is drawn", async () => {
  const stored: unknown[] = [];
  const r = await mount(<CountryFacts messages={en} locale="en" facts={offsetFacts()} saving failed={null} onAnswer={() => {}} onOffset={(o) => stored.push(o)} />);
  try {
    await act(async () => { r.node.querySelectorAll("fieldset")[0].querySelector<HTMLInputElement>("input[value=none]")!.click(); });
    await act(async () => { r.node.querySelectorAll("fieldset")[2].querySelector("button")!.click(); });
    assert.equal(stored.length, 0);
  } finally { await r.done(); }
  const none = await mount(<CountryFacts messages={en} locale="en" facts={offsetFacts()} saving={false} failed={null} onAnswer={() => {}} />);
  try { assert.equal(none.node.querySelector("[data-country-offsets]"), null); } finally { await none.done(); }
});

test("offsets: the copy exists in Arabic, English and French, and the status label names death at the same time", () => {
  for (const locale of ["ar", "en", "fr"] as const) {
    const text = messages[locale].interview.countryFacts.offsets;
    for (const key of ["heading", "estateNote", "legendGift", "legendBequest", "none", "amount", "amountLabel", "save", "estateRequired"] as const) assert.ok(text[key].length > 0, `${locale} ${key}`);
    assert.deepEqual(Object.keys(text.errors).sort(), ["currency_precision", "decimals", "generic", "invalid", "too_large"]);
    assert.ok(text.legendGift.includes("{name}") && text.legendBequest.includes("{name}"));
  }
  assert.equal(messages.en.interview.statusDiedBefore, "Died before or at the same time as the deceased");
});

test("a refused Country result shows its served notice once, and none without it", async () => {
  globalThis.fetch = (() => Promise.resolve(Response.json({ choices: [] }))) as typeof fetch;
  const text = "A constitutional challenge to the bequest article has been reported.";
  const refusals = [{ text: "This country's law needs a few answers about this family before shares can be shown." }];
  const withNotice = refusedContent({ reason: "facts_required", presented: { refusals, notices: [{ code: "disclaimer", text: "d" }, { code: "country_notice", text }] } }, en.previewReasons);
  const r = await mount(<SharePreviewBody {...view(withNotice)} messages={en} locale="en" />);
  try {
    const shown = r.node.querySelectorAll("[data-notice=country_notice]");
    assert.equal(shown.length, 1);
    assert.equal(shown[0].textContent, text);
    assert.ok(shown[0].className.includes("border-current/60") && shown[0].className.includes("rounded-[6px]"));
    const without = refusedContent({ reason: "facts_required", presented: { refusals, notices: [{ code: "disclaimer", text: "d" }] } }, en.previewReasons);
    await r.draw(<SharePreviewBody {...view(without)} messages={en} locale="en" />);
    assert.equal(r.node.querySelector("[data-notice=country_notice]"), null);
  } finally { await r.done(); }
});

// The date as each Locale writes it: Gregorian and Western digits, never shifted by a time zone.
const LONG_DATES: Record<Locale, RegExp> = {
  ar: /^2 يوليو 2019$/, en: /^July 2, 2019$/, fr: /^2 juillet 2019$/, ur: /^2 جولائی،? 2019$/,
  hi: /^2 जुलाई 2019$/, id: /^2 Juli 2019$/, ms: /^2 Julai 2019$/, tr: /^2 Temmuz 2019$/,
  de: /^2\. Juli 2019$/, es: /^2 de julio de 2019$/, it: /^2 luglio 2019$/, zh: /^2019年7月2日$/,
};

test("the date-of-death question names the law's date as each Locale writes it", async () => {
  for (const [locale, expected] of Object.entries(LONG_DATES)) {
    const text = messages[locale as keyof typeof messages].interview;
    const items: CountryFact[] = [{ ...fact("died_before_law"), date: "2019-07-02" }];
    const r = await mount(<CountryFacts messages={text} locale={locale} facts={{ items, labels: {} }} saving={false} failed={null} onAnswer={() => {}} />);
    try {
      const legend = r.node.querySelector("legend")?.textContent ?? "";
      const [start, end] = text.countryFacts.legends.died_before_law.split("{date}");
      assert.ok(legend.startsWith(start) && legend.endsWith(end), `${locale}: ${legend}`);
      // The date is isolated (FSI ... PDI), so it reads correctly inside a right-to-left sentence.
      const shown = legend.slice(start.length, legend.length - end.length);
      assert.ok(shown.startsWith("\u2068") && shown.endsWith("\u2069"), `${locale}: ${legend}`);
      assert.match(shown.slice(1, -1), expected, locale);
      assert.equal(r.node.querySelectorAll("input").length, 2);
    } finally { await r.done(); }
  }
});

test("the already-inherited question names the child and the share, left to right in every Locale", async () => {
  for (const locale of Object.keys(LONG_DATES)) {
    const text = messages[locale as keyof typeof messages].interview;
    const items: CountryFact[] = [{ ...fact("child_already_inherited", "d1"), share: { numerator: 1, denominator: 4 } }];
    const r = await mount(<CountryFacts messages={text} locale={locale} facts={{ items, labels: { d1: "Salma" } }} saving={false} failed={null} onAnswer={() => {}} />);
    try {
      const legend = r.node.querySelector("legend")?.textContent ?? "";
      // FSI ... PDI around digits and a slash, which have no strong direction, so they read left to right.
      assert.ok(legend.includes("\u20681/4\u2069"), `${locale}: ${legend}`);
      assert.ok(legend.includes("\u2068Salma\u2069"), `${locale}: ${legend}`);
      assert.doesNotMatch(legend, /\{|\}/);
    } finally { await r.done(); }
  }
});

test("answering the already-inherited question sends no share", async () => {
  const items: CountryFact[] = [{ ...fact("child_already_inherited", "d1"), share: { numerator: 1, denominator: 4 } }];
  const asked: unknown[] = [];
  const r = await mount(<CountryFacts messages={en} locale="en" facts={{ items, labels: { d1: "Salma" } }} saving={false} failed={null} onAnswer={(a) => asked.push(a)} />);
  try {
    await act(async () => { r.node.querySelector<HTMLInputElement>('input[value="true"]')!.click(); });
    assert.deepEqual(asked, [{ question: "child_already_inherited", person: "d1", value: true }]);
  } finally { await r.done(); }
});
