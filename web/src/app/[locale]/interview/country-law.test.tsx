import { test, before, after, afterEach } from "node:test";
import assert from "node:assert/strict";
import type { createRoot } from "react-dom/client";
import { act, createRef } from "react";
import type { Window } from "happy-dom";

import { parseCase, parsePreview, type Basis, type Preview } from "@/api/case";
import { messages } from "@/i18n/messages";
import { installDom, teardownDom } from "@/test/dom";
import { createNoticeRoot } from "@/test/notices";
import { previewFixture } from "@/test/preview-fixtures";
import type { PreviewContent, SharePreviewView } from "./share-preview";

let dom: Window;
before(() => { dom = installDom("http://localhost/en/interview/"); });
after(() => teardownDom(dom));

const realFetch = globalThis.fetch;
afterEach(() => { globalThis.fetch = realFetch; });

const { BequestPrompt, CountryLawHost, CountryLawList } = await import("./country-law.tsx");
const { SharePreviewBody, SharePreviewSummary, refusedContent } = await import("./share-preview.tsx");
const en = messages.en.interview;

const ZZ = { preset_id: "zz", preset_version: "2026-01-01", name: "Zedland", version_label: "January 1, 2026", beta: true };
const PIN = { kind: "country", preset_id: "zz", preset_version: "2026-01-01" } as const;
const COMPARE = { kind: "compare" } as const;

function stubChoices(answer: () => Response | Promise<Response>) {
  const urls: string[] = [];
  globalThis.fetch = ((url: unknown) => { urls.push(String(url)); return Promise.resolve(answer()); }) as typeof fetch;
  return urls;
}

/** The dialog methods happy-dom lacks, as the summary tests fake them. */
function dialogs() {
  const proto = (dom.HTMLDialogElement as unknown as { prototype: object }).prototype as unknown as { showModal?: () => void; close?: () => void };
  proto.showModal = function (this: HTMLDialogElement) { this.setAttribute("open", ""); };
  proto.close = function (this: HTMLDialogElement) {
    if (!this.hasAttribute("open")) return;
    this.removeAttribute("open");
    this.dispatchEvent(new dom.Event("close") as unknown as Event);
  };
}

async function mount(element: React.ReactElement) {
  dialogs();
  const node = document.createElement("div");
  document.body.append(node);
  const root = createNoticeRoot(node);
  await act(async () => root.render(element));
  return { node, root, draw: (next: React.ReactElement) => act(async () => root.render(next)), done: async () => { await act(async () => root.unmount()); node.remove(); } };
}

const settle = () => act(async () => { await new Promise((resolve) => setTimeout(resolve, 0)); });
const pressed = (node: Element) => [...node.querySelectorAll("[data-country-choice]")].map((b) => b.getAttribute("aria-pressed"));

test("the list shows only the server's choices, with name, date and Beta, and an explanation under any Beta card", async () => {
  const urls = stubChoices(() => Response.json({ choices: [ZZ, { ...ZZ, preset_id: "yy", name: "Yland", beta: false }] }));
  const r = await mount(<CountryLawList messages={en} locale="en" basis={PIN} saving={false} failed={null} onChoose={() => {}} />);
  try {
    await settle();
    assert.deepEqual(urls, ["/api/v1/presets/"]);
    const cards = [...r.node.querySelectorAll<HTMLElement>("[data-country-choice]")];
    assert.equal(cards.length, 2);
    assert.ok(cards[0].textContent?.includes("Zedland") && cards[0].textContent?.includes("January 1, 2026"));
    assert.ok(cards[0].querySelector("[data-badge-beta]"), "Beta pill");
    assert.equal(cards[1].querySelector("[data-badge-beta]"), null);
    assert.deepEqual(pressed(r.node), ["true", "false"], "checked when the case is pinned to it");
    assert.ok(cards.every((card) => card.className.includes("min-h-11") && card.className.includes("border-2")));
    const note = r.node.querySelector("[data-notice=country_beta]")!;
    assert.equal(note.textContent, en.countryLawBetaNote);
    assert.equal(note.querySelector("button"), null, "not dismissible");
    assert.equal(r.node.querySelector("[data-country-law-back]")?.textContent, en.countryLawBack);
  } finally { await r.done(); }
});

test("while the choices load the list says so", async () => {
  globalThis.fetch = (() => new Promise<Response>(() => {})) as typeof fetch;
  const r = await mount(<CountryLawList messages={en} locale="en" basis={COMPARE} saving={false} failed={null} onChoose={() => {}} />);
  try {
    assert.equal(r.node.querySelector("[role=status]")?.textContent, en.countryLawLoading);
    assert.equal(r.node.querySelectorAll("[data-country-choice]").length, 0);
  } finally { await r.done(); }
});

test("no Beta card means no Beta explanation, and an empty registry says so without inventing a choice", async () => {
  stubChoices(() => Response.json({ choices: [{ ...ZZ, beta: false }] }));
  let r = await mount(<CountryLawList messages={en} locale="en" basis={COMPARE} saving={false} failed={null} onChoose={() => {}} />);
  try {
    await settle();
    assert.equal(r.node.querySelector("[data-notice=country_beta]"), null);
    assert.deepEqual(pressed(r.node), ["false"]);
  } finally { await r.done(); }
  stubChoices(() => Response.json({ choices: [] }));
  r = await mount(<CountryLawList messages={en} locale="en" basis={COMPARE} saving={false} failed={null} onChoose={() => {}} />);
  try {
    await settle();
    assert.ok(r.node.textContent?.includes(en.countryLawNone));
    assert.equal(r.node.querySelectorAll("[data-country-choice]").length, 0);
    assert.ok(r.node.querySelector("[data-country-law-back]"), "Back to the four Schools stays");
  } finally { await r.done(); }
});

test("a failed load explains itself and Retry asks again", async () => {
  let ok = false;
  const urls = stubChoices(() => (ok ? Response.json({ choices: [ZZ] }) : Response.json({}, { status: 503 })));
  const r = await mount(<CountryLawList messages={en} locale="en" basis={COMPARE} saving={false} failed={null} onChoose={() => {}} />);
  try {
    await settle();
    assert.equal(r.node.querySelector("[role=alert]")?.textContent, en.countryLawLoadFailed);
    assert.equal(r.node.querySelectorAll("[data-country-choice]").length, 0);
    ok = true;
    await act(async () => { [...r.node.querySelectorAll("button")].find((b) => b.textContent === en.retry)!.click(); });
    await settle();
    assert.equal(urls.length, 2);
    assert.equal(r.node.querySelectorAll("[data-country-choice]").length, 1);
  } finally { await r.done(); }
});

test("choosing a card or Back asks for exactly that Basis, and a refusal shows as an alert", async () => {
  stubChoices(() => Response.json({ choices: [ZZ] }));
  const chosen: Basis[] = [];
  const r = await mount(<CountryLawList messages={en} locale="en" basis={COMPARE} saving={false} failed="unavailable" onChoose={(b) => chosen.push(b)} />);
  try {
    await settle();
    assert.equal([...r.node.querySelectorAll("[role=alert]")].at(-1)?.textContent, en.countryLawGone);
    await act(async () => { r.node.querySelector<HTMLElement>("[data-country-choice]")!.click(); });
    await act(async () => { r.node.querySelector<HTMLElement>("[data-country-law-back]")!.click(); });
    assert.deepEqual([...chosen], [PIN, COMPARE]);
    await r.draw(<CountryLawList messages={en} locale="en" basis={COMPARE} saving failed={null} onChoose={(b) => chosen.push(b)} />);
    await act(async () => { r.node.querySelector<HTMLElement>("[data-country-choice]")!.click(); });
    assert.equal(chosen.length, 2, "nothing is sent while saving");
    await r.draw(<CountryLawList messages={en} locale="en" basis={COMPARE} saving={false} failed="throttled" onChoose={() => {}} />);
    assert.equal([...r.node.querySelectorAll("[role=alert]")].at(-1)?.textContent, en.throttled);
  } finally { await r.done(); }
});

const host = (basis: Basis | undefined, over: { failed?: "failed" | null; onChooseBasis?: (b: Basis) => void } = {}) => (
  <CountryLawHost messages={en} locale="en" basis={basis} failed={over.failed ?? null} onChooseBasis={over.onChooseBasis ?? (() => {})} />
);

test("the link is a quiet 44px text button; it opens one dialog and Escape or Close returns focus to it", async () => {
  stubChoices(() => Response.json({ choices: [ZZ] }));
  const r = await mount(host(COMPARE));
  try {
    const link = r.node.querySelector<HTMLButtonElement>("[data-country-law-link]")!;
    assert.equal(link.textContent, en.countryLawLink);
    assert.ok(link.className.includes("min-h-11") && link.className.includes("underline") && link.className.includes("text-accent"));
    assert.equal(r.node.querySelector("dialog")!.hasAttribute("open"), false);
    await act(async () => { link.click(); });
    await settle();
    const dialog = r.node.querySelector("dialog")!;
    assert.ok(dialog.hasAttribute("open"));
    assert.equal(r.node.querySelectorAll("dialog").length, 1);
    assert.equal(document.activeElement?.tagName, "H3");
    await act(async () => { dialog.removeAttribute("open"); dialog.dispatchEvent(new dom.Event("close") as unknown as Event); });
    assert.equal(dialog.hasAttribute("open"), false);
    assert.equal(document.activeElement, link, "Escape returns to the opener");
    await act(async () => { link.click(); });
    await settle();
    await act(async () => { [...dialog.querySelectorAll("button")].find((b) => b.textContent === en.editClose)!.click(); });
    assert.equal(dialog.hasAttribute("open"), false);
    assert.equal(document.activeElement, link, "Close returns to the opener");
  } finally { await r.done(); }
});

test("the dialog closes only once the case holds the chosen Basis, never on a refusal", async () => {
  stubChoices(() => Response.json({ choices: [ZZ] }));
  const chosen: Basis[] = [];
  const onChooseBasis = (b: Basis) => chosen.push(b);
  const r = await mount(host(COMPARE, { onChooseBasis }));
  try {
    await act(async () => { r.node.querySelector<HTMLElement>("[data-country-law-link]")!.click(); });
    await settle();
    const dialog = r.node.querySelector("dialog")!;
    await act(async () => { dialog.querySelector<HTMLElement>("[data-country-choice]")!.click(); });
    assert.deepEqual([...chosen], [PIN]);
    assert.ok(dialog.hasAttribute("open"), "still open while the write is out");
    await r.draw(host(COMPARE, { onChooseBasis, failed: "failed" }));
    assert.ok(dialog.hasAttribute("open"), "a failure keeps the list");
    assert.ok(dialog.textContent?.includes(en.failed));
    await r.draw(host(COMPARE, { onChooseBasis }));
    await act(async () => { dialog.querySelector<HTMLElement>("[data-country-choice]")!.click(); });
    await r.draw(host(PIN, { onChooseBasis }));
    assert.equal(dialog.hasAttribute("open"), false, "closed on the accepted Basis");
    assert.equal(document.activeElement, r.node.querySelector("[data-country-law-link]"));
  } finally { await r.done(); }
});

test("choosing the Basis the case already holds writes nothing and closes", async () => {
  stubChoices(() => Response.json({ choices: [ZZ] }));
  const chosen: Basis[] = [];
  const r = await mount(host(PIN, { onChooseBasis: (b) => chosen.push(b) }));
  try {
    await act(async () => { r.node.querySelector<HTMLElement>("[data-country-law-link]")!.click(); });
    await settle();
    const dialog = r.node.querySelector("dialog")!;
    assert.deepEqual(pressed(dialog), ["true"]);
    await act(async () => { dialog.querySelector<HTMLElement>("[data-country-choice]")!.click(); });
    assert.deepEqual([...chosen], []);
    assert.equal(dialog.hasAttribute("open"), false);
  } finally { await r.done(); }
});

// ---- the link inside Share preview ----

type Available = Extract<Preview, { status: "available" }>;
function available(): Available {
  const preview = parsePreview(previewFixture("Hanbali wife and son with an estate").response);
  assert.equal(preview?.status, "available");
  return preview as Available;
}
const labelsOf = (preview: Available) => Object.fromEntries(preview.presented!.rows.map((row) => [row.person, row.name?.text ?? row.person]));
function view(content: PreviewContent, over: Partial<SharePreviewView> = {}): SharePreviewView {
  return { state: "ready", revision: 1, pending: false, kept: false, slowLevel: 0, heirCount: 2, content, reserve: 0, bodyRef: createRef(), retry: () => {}, basis: COMPARE, ...over };
}

test("the link is in every Share preview state except waiting and none", async () => {
  stubChoices(() => Response.json({ choices: [ZZ] }));
  const preview = available();
  const choose = parsePreview(previewFixture("Differ: grandfather and full brother").response) as Extract<Preview, { status: "choose_school" }>;
  const states: [PreviewContent, boolean][] = [
    [{ kind: "prompt", layered: false }, true],
    [{ kind: "available", preview, labels: labelsOf(preview) }, true],
    [{ kind: "choose", preview: choose, labels: {} }, true],
    [{ kind: "refused", reason: null }, true],
    [{ kind: "error", text: en.previewFailed, retry: true }, true],
    [{ kind: "waiting" }, false],
    [{ kind: "none" }, false],
  ];
  for (const [content, shown] of states) {
    const r = await mount(<SharePreviewBody {...view(content)} messages={en} locale="en" onChooseBasis={() => {}} />);
    try { assert.equal(r.node.querySelectorAll("[data-country-law-link]").length, shown ? 1 : 0, content.kind); } finally { await r.done(); }
  }
  // A body with no way to choose a Basis offers no list it could not act on.
  const bare = await mount(<SharePreviewBody {...view({ kind: "refused", reason: null })} messages={en} locale="en" />);
  try { assert.equal(bare.node.querySelector("[data-country-law-link]"), null); } finally { await bare.done(); }
});

test("a Country answer shows its line and a Beta notice with the badge, neither dismissible", async () => {
  const base = available();
  const presented = {
    ...base.presented!,
    basis: PIN,
    school_line: { code: "country", text: "Country law: Zedland, version of January 1, 2026" },
    notices: [{ code: "disclaimer", text: "d" }, { code: "country_beta", text: null }],
  } as unknown as Available["presented"];
  const preview: Available = { ...base, presented };
  const r = await mount(<SharePreviewBody {...view({ kind: "available", preview, labels: labelsOf(preview) }, { basis: PIN })} messages={en} locale="en" />);
  try {
    assert.equal(r.node.querySelector("[data-school-line=country]")?.textContent, "Country law: Zedland, version of January 1, 2026");
    const beta = r.node.querySelector("[data-notice=country_beta]")!;
    assert.ok(beta.querySelector("[data-badge-beta]"));
    assert.ok(beta.textContent?.includes("not yet been reviewed"), "the catalog text backs a null served text");
    assert.equal(beta.querySelector("button"), null);
  } finally { await r.done(); }
});

test("an unavailable pin says the law is no longer available and keeps the link", async () => {
  stubChoices(() => Response.json({ choices: [] }));
  const { refusedContent } = await import("./share-preview.tsx");
  const content = refusedContent({ reason: "preset_unavailable", presented: null }, en.previewReasons, en.countryLawGone);
  const r = await mount(<SharePreviewBody {...view(content, { state: "refused", basis: PIN })} messages={en} locale="en" onChooseBasis={() => {}} />);
  try {
    assert.ok(r.node.textContent?.includes(en.countryLawGone));
    assert.ok(r.node.querySelector("[data-country-law-link]"));
  } finally { await r.done(); }
});

test("an uncited law says no shares are shown and keeps the Country link", async () => {
  stubChoices(() => Response.json({ choices: [] }));
  const { refusedContent } = await import("./share-preview.tsx");
  const content = refusedContent({ reason: "citation_missing", presented: null }, en.previewReasons, en.countryLawGone, en.countryLawUncited);
  assert.equal(en.countryLawUncited, "This country law cannot cite a rule this family needs, so no shares are shown.");
  const r = await mount(<SharePreviewBody {...view(content, { state: "refused", basis: PIN })} messages={en} locale="en" onChooseBasis={() => {}} />);
  try {
    assert.ok(r.node.textContent?.includes(en.countryLawUncited));
    assert.ok(!r.node.textContent?.includes(en.countryLawGone));
    assert.ok(r.node.querySelector("[data-country-law-link]"));
  } finally { await r.done(); }
});

const sheet = (v: SharePreviewView, onChooseBasis: (b: Basis) => void = () => {}) => (
  <SharePreviewSummary view={v} messages={en} locale="en" showBar onChooseBasis={onChooseBasis} />
);

test("in the summary sheet the list replaces the body: one dialog, Escape and Close return to the preview and the link", async () => {
  stubChoices(() => Response.json({ choices: [ZZ] }));
  const preview = available();
  const v = view({ kind: "available", preview, labels: labelsOf(preview) });
  const r = await mount(sheet(v));
  try {
    await act(async () => { r.node.querySelector<HTMLElement>("[data-summary-expand]")!.click(); });
    const dialog = r.node.querySelector("dialog")!;
    assert.ok(dialog.querySelector("[data-preview-body]"));
    const link = dialog.querySelector<HTMLElement>("[data-country-law-link]")!;
    await act(async () => { link.click(); });
    await settle();
    assert.equal(r.node.querySelectorAll("dialog").length, 1, "never stacked");
    assert.equal(dialog.querySelector("[data-preview-body]"), null, "the list replaces the body");
    assert.ok(dialog.querySelector("[data-country-law-list]"));
    assert.equal(document.activeElement?.tagName, "H3");
    // Escape: the dialog's cancel event returns to the preview and does not close the sheet.
    const cancel = new dom.Event("cancel", { cancelable: true });
    await act(async () => { dialog.dispatchEvent(cancel as unknown as Event); });
    assert.equal(cancel.defaultPrevented, true);
    assert.ok(dialog.hasAttribute("open"));
    assert.ok(dialog.querySelector("[data-preview-body]"));
    assert.equal(document.activeElement, dialog.querySelector("[data-country-law-link]"));
    // Close from the list does the same; Close in the preview closes the sheet.
    await act(async () => { dialog.querySelector<HTMLElement>("[data-country-law-link]")!.click(); });
    await settle();
    const close = () => [...dialog.querySelectorAll("button")].find((b) => b.textContent === en.editClose)!;
    await act(async () => { close().click(); });
    assert.ok(dialog.hasAttribute("open"));
    assert.ok(dialog.querySelector("[data-preview-body]"));
    await act(async () => { close().click(); });
    assert.equal(dialog.hasAttribute("open"), false);
  } finally { await r.done(); }
});

test("in the sheet a choice returns to the preview only when the case holds the Basis", async () => {
  stubChoices(() => Response.json({ choices: [ZZ] }));
  const preview = available();
  const chosen: Basis[] = [];
  const content: PreviewContent = { kind: "available", preview, labels: labelsOf(preview) };
  const r = await mount(sheet(view(content), (b) => chosen.push(b)));
  try {
    await act(async () => { r.node.querySelector<HTMLElement>("[data-summary-expand]")!.click(); });
    const dialog = r.node.querySelector("dialog")!;
    await act(async () => { dialog.querySelector<HTMLElement>("[data-country-law-link]")!.click(); });
    await settle();
    await act(async () => { dialog.querySelector<HTMLElement>("[data-country-choice]")!.click(); });
    assert.deepEqual([...chosen], [PIN]);
    assert.ok(dialog.querySelector("[data-country-law-list]"), "not applied yet");
    await r.draw(sheet(view(content, { basis: PIN }), (b) => chosen.push(b)));
    assert.equal(dialog.querySelector("[data-country-law-list]"), null);
    assert.ok(dialog.querySelector("[data-preview-body]"));
  } finally { await r.done(); }
});

test("the mounted Interview preview shows and announces the uncited message for a revision-bearing citation_missing answer", async () => {
  const { SharePreviewController } = await import("./share-preview.tsx");
  const fixture = previewFixture("Hanbali wife and son with an estate");
  const pinned = { kind: "country", preset_id: "zz", preset_version: "2026-01-01" };
  const kase = parseCase({ case: { ...(fixture.case as object), madhab: null, basis: pinned, revision: 3 } })!;
  const basis = { ...(fixture.response as { basis: object }).basis, madhab: null, country: { preset_id: "zz", preset_version: "2026-01-01" } };
  globalThis.fetch = ((url: unknown) => Promise.resolve(String(url).includes("/api/v1/case/preview/")
    ? Response.json({ status: "unavailable", madhab: null, reason: "citation_missing", basis, presented: null, revision: 3 })
    : Response.json({ choices: [ZZ] }))) as typeof fetch;
  const posted: [string, string][] = [];
  const r = await mount(<SharePreviewController messages={en} locale="en" kase={kase} showBar onSignal={() => {}}
    post={(kind: string, text: string) => posted.push([kind, text])} onChooseBasis={() => {}} />);
  try {
    for (let i = 0; i < 20 && !posted.length; i++) await act(async () => { await new Promise((resolve) => setTimeout(resolve, 50)); });
    assert.ok(posted.some(([kind, text]) => kind === "preview" && text === `${en.previewUnavailable} ${en.countryLawUncited}`), JSON.stringify(posted));
    await act(async () => { r.node.querySelector<HTMLElement>("[data-summary-expand]")!.click(); });
    await settle();
    const sheet = r.node.querySelector("dialog")!;
    assert.ok(sheet.textContent?.includes(en.countryLawUncited));
    assert.equal(r.node.querySelectorAll("[data-fraction], table").length, 0);
    assert.ok(r.node.querySelector("[data-country-law-link]"));
  } finally { await r.done(); }
});

// ---- Recalculate ----

const UPDATE = {
  pinned: { preset_id: "zz", preset_version: "2026-01-01", version_label: "January 1, 2026" },
  newer: { preset_id: "zz", preset_version: "2026-06-01", version_label: "June 1, 2026" },
};

test("the offer names both dates and Recalculate asks for the newer version only", async () => {
  const { CountryRecalculate } = await import("./country-law.tsx");
  const chosen: Basis[] = [];
  const r = await mount(<CountryRecalculate messages={en} locale="en" update={UPDATE} saving={false} failed={null} onRecalculate={(b) => chosen.push(b)} />);
  try {
    const text = r.node.textContent ?? "";
    assert.ok(text.includes("June 1, 2026") && text.includes("January 1, 2026") && text.includes("Recalculate?"), text);
    assert.equal(r.node.querySelectorAll("button").length, 1, "no dismiss");
    await act(async () => { (r.node.querySelector("[data-country-recalculate-button]") as HTMLElement).click(); });
    assert.deepEqual(chosen, [{ kind: "country", preset_id: "zz", preset_version: "2026-06-01" }]);
  } finally { await r.done(); }
});

test("a failed Recalculate says so in an alert and offers nothing else; no newer version shows no offer", async () => {
  const { CountryRecalculate } = await import("./country-law.tsx");
  const r = await mount(<CountryRecalculate messages={en} locale="en" update={UPDATE} saving={false} failed="unavailable" onRecalculate={() => {}} />);
  try { assert.equal(r.node.querySelector("[role=alert]")?.textContent, en.countryLawGone); } finally { await r.done(); }
  const none = await mount(<CountryRecalculate messages={en} locale="en" update={{ ...UPDATE, newer: null }} saving={false} failed={null} onRecalculate={() => {}} />);
  try { assert.equal(none.node.querySelector("[data-country-recalculate]"), null); } finally { await none.done(); }
});

test("Share preview offers Recalculate for an available pinned answer with a newer version", async () => {
  stubChoices(() => Response.json({ choices: [ZZ] }));
  const base = available();
  const preview: Available = { ...base, country_update: UPDATE };
  const chosen: Basis[] = [];
  const r = await mount(<SharePreviewBody {...view({ kind: "available", preview, labels: labelsOf(preview) }, { basis: PIN })} messages={en} locale="en" onChooseBasis={(b) => chosen.push(b)} />);
  try {
    await act(async () => { (r.node.querySelector("[data-country-recalculate-button]") as HTMLElement).click(); });
    assert.equal(chosen[0]?.kind === "country" && chosen[0].preset_version, "2026-06-01");
  } finally { await r.done(); }
  const quiet = await mount(<SharePreviewBody {...view({ kind: "available", preview: base, labels: labelsOf(base) })} messages={en} locale="en" onChooseBasis={() => {}} />);
  try { assert.equal(quiet.node.querySelector("[data-country-recalculate]"), null); } finally { await quiet.done(); }
});

test("Share preview offers Recalculate beside a refusal of the pinned version, and not for a refusal with no newer one", async () => {
  stubChoices(() => Response.json({ choices: [ZZ] }));
  const { refusedContent } = await import("./share-preview.tsx");
  const chosen: Basis[] = [];
  for (const reason of ["preset_unavailable", "citation_missing", "distant_kin_unsupported"]) {
    const content = refusedContent({ reason, presented: null, country_update: UPDATE }, en.previewReasons, en.countryLawGone, en.countryLawUncited);
    const r = await mount(<SharePreviewBody {...view(content, { basis: PIN, state: "refused" })} messages={en} locale="en" onChooseBasis={(b) => chosen.push(b)} />);
    try {
      await act(async () => { (r.node.querySelector("[data-country-recalculate-button]") as HTMLElement).click(); });
    } finally { await r.done(); }
  }
  assert.deepEqual(chosen.map((b) => b.kind === "country" && b.preset_version), ["2026-06-01", "2026-06-01", "2026-06-01"]);
  const none = refusedContent({ reason: "preset_unavailable", presented: null, country_update: { ...UPDATE, newer: null } }, en.previewReasons, en.countryLawGone, en.countryLawUncited);
  const r = await mount(<SharePreviewBody {...view(none, { basis: PIN })} messages={en} locale="en" onChooseBasis={() => {}} />);
  try { assert.equal(r.node.querySelector("[data-country-recalculate]"), null); } finally { await r.done(); }
});

const EG = { preset_id: "eg", preset_version: "1946-08-01", name: "Egypt", version_label: "August 1, 1946", beta: true };
const MA = { preset_id: "ma", preset_version: "2004-02-03", name: "Morocco", version_label: "February 3, 2004", beta: false };
const PROMPT_TEXT = "Some countries' laws give these grandchildren an Obligatory bequest.";

function BequestHarness({ choices = [EG], dismiss = async () => true, choose = () => {}, saving = false, failed = null }: {
  choices?: typeof EG[]; dismiss?: () => Promise<boolean>; choose?: (basis: Basis) => void; saving?: boolean; failed?: "failed" | null;
}) {
  return (
    <div>
      <button type="button" data-before>before</button>
      <BequestPrompt messages={en} text={PROMPT_TEXT} choices={choices} saving={saving} failed={failed} onChoose={choose} onDismiss={dismiss} />
      <button type="button" data-country-law-link>link</button>
    </div>
  );
}

test("the bequest prompt is a labelled section with the notice, one 44px choice per law (name, date, Beta) and Not now", async () => {
  const r = await mount(<BequestHarness choices={[EG, MA]} />);
  try {
    const section = r.node.querySelector("section[data-bequest-prompt]")!;
    assert.equal(section.getAttribute("aria-label"), en.bequestPromptLabel);
    assert.equal(section.querySelector("[data-notice=obligatory_bequest_prompt]")?.textContent, PROMPT_TEXT);
    const choices = [...section.querySelectorAll<HTMLElement>("[data-bequest-choice]")];
    assert.equal(choices.length, 2);
    assert.ok(choices[0].textContent?.includes("Egypt") && choices[0].textContent?.includes("August 1, 1946"));
    assert.ok(choices[0].querySelector("[data-badge-beta]"), "Beta pill");
    assert.equal(choices[1].querySelector("[data-badge-beta]"), null);
    assert.ok(choices.every((b) => b.className.includes("min-h-11") && b.className.includes("w-full") && b.className.includes("border-accent")));
    assert.ok(section.className.includes("bg-accent-soft") && section.className.includes("border-s-[5px]") && section.className.includes("rounded-node"));
    assert.equal(section.querySelector("[data-bequest-dismiss]")?.textContent, en.bequestPromptNotNow);
    assert.ok(section.querySelector("[data-bequest-dismiss]")!.className.includes("min-h-11"));
    assert.notEqual(document.activeElement, choices[0], "appearing never moves focus");
    assert.equal(section.contains(document.activeElement), false);
  } finally { await r.done(); }
});

test("choosing a law asks for exactly that Country Basis", async () => {
  const chosen: Basis[] = [];
  const r = await mount(<BequestHarness choices={[EG, MA]} choose={(basis) => chosen.push(basis)} />);
  try {
    await act(async () => { r.node.querySelectorAll<HTMLElement>("[data-bequest-choice]")[1].click(); });
    assert.deepEqual(chosen, [{ kind: "country", preset_id: "ma", preset_version: "2004-02-03" }]);
  } finally { await r.done(); }
});

test("a choice that fails shows the Basis failure beside the prompt, which stays", async () => {
  const r = await mount(<BequestHarness />);
  try {
    await act(async () => { r.node.querySelector<HTMLElement>("[data-bequest-choice]")!.click(); });
    await r.draw(<BequestHarness failed="failed" />);
    assert.equal(r.node.querySelector("[role=alert]")?.textContent, en.failed);
    assert.ok(r.node.querySelector("[data-bequest-prompt]"));
  } finally { await r.done(); }
});

test("Not now stored: the prompt goes and focus moves to the country-law link", async () => {
  let asked = 0;
  const r = await mount(<BequestHarness dismiss={async () => { asked += 1; return true; }} />);
  try {
    await act(async () => { r.node.querySelector<HTMLElement>("[data-bequest-dismiss]")!.click(); });
    await settle();
    assert.equal(asked, 1);
    assert.equal(r.node.querySelector("[data-bequest-prompt]"), null);
    assert.equal(document.activeElement, r.node.querySelector("[data-country-law-link]"));
  } finally { await r.done(); }
});

test("Not now that is not stored keeps the prompt with an alert, never shown as saved", async () => {
  const r = await mount(<BequestHarness dismiss={async () => false} />);
  try {
    await act(async () => { r.node.querySelector<HTMLElement>("[data-bequest-dismiss]")!.click(); });
    await settle();
    assert.ok(r.node.querySelector("[data-bequest-prompt]"));
    assert.equal(r.node.querySelector("[role=alert]")?.textContent, en.bequestPromptDismissFailed);
    assert.notEqual(document.activeElement, r.node.querySelector("[data-country-law-link]"));
  } finally { await r.done(); }
});

function promptContent() {
  const base = available();
  const presented = { ...base.presented!, notices: [...base.presented!.notices, { code: "obligatory_bequest_prompt", text: PROMPT_TEXT }] } as Available["presented"];
  const preview: Available = { ...base, presented, bequest_prompt: { choices: [EG] } };
  return { kind: "available", preview, labels: labelsOf(preview) } as const;
}

test("Share preview shows the prompt after the shares and before the notices, beside the link, and only for an owner", async () => {
  stubChoices(() => Response.json({ choices: [ZZ] }));
  const owner = await mount(<SharePreviewBody {...view(promptContent())} messages={en} locale="en" onChooseBasis={() => {}} onDismissBequestPrompt={async () => true} />);
  try {
    const section = owner.node.querySelector("[data-bequest-prompt]")!;
    const body = owner.node.querySelector("[data-preview-body]")!;
    assert.ok(body.compareDocumentPosition(section) & dom.Node.DOCUMENT_POSITION_FOLLOWING, "after the shares");
    assert.ok(section.compareDocumentPosition(owner.node.querySelector("[data-notice=disclaimer]")!) & dom.Node.DOCUMENT_POSITION_FOLLOWING);
    assert.equal(section.textContent?.includes(PROMPT_TEXT), true);
    assert.equal(owner.node.querySelectorAll("[data-country-law-link]").length, 1, "the link stays");
    assert.equal(section.contains(document.activeElement), false);
  } finally { await owner.done(); }
  const reader = await mount(<SharePreviewBody {...view(promptContent())} messages={en} locale="en" />);
  try { assert.equal(reader.node.querySelector("[data-bequest-prompt]"), null); } finally { await reader.done(); }
});

test("Share preview shows no prompt when the answer carries none", async () => {
  stubChoices(() => Response.json({ choices: [ZZ] }));
  const preview = available();
  const r = await mount(<SharePreviewBody {...view({ kind: "available", preview, labels: labelsOf(preview) })} messages={en} locale="en" onChooseBasis={() => {}} onDismissBequestPrompt={async () => true} />);
  try { assert.equal(r.node.querySelector("[data-bequest-prompt]"), null); } finally { await r.done(); }
});

test("the served Country notice shows in the preview body, and a School result removes it", async () => {
  const base = available();
  const text = "Family Code of 2004 (Law 70-03); where it is silent, the Maliki School and ijtihad apply. A reform is being prepared but is not yet law. Moroccan Jews follow their own personal status rules. A will that leaves something to other people or charities is not included in these shares.";
  const country = { ...base.presented!, basis: PIN, school_line: { code: "country", text: "Country law" },
    notices: [{ code: "disclaimer", text: "d" }, { code: "country_notice", text }, { code: "country_beta", text: null }] } as unknown as Available["presented"];
  const preview: Available = { ...base, presented: country };
  const r = await mount(<SharePreviewBody {...view({ kind: "available", preview, labels: labelsOf(preview) }, { basis: PIN })} messages={en} locale="en" />);
  try {
    const notice = r.node.querySelectorAll("[data-notice=country_notice]");
    assert.equal(notice.length, 1);
    assert.equal(notice[0].textContent, text);
    assert.ok(notice[0].className.includes("border-current/60") && notice[0].className.includes("rounded-[6px]") && notice[0].className.includes("p-3"));
    assert.equal(notice[0].querySelector("button"), null);
    assert.equal(notice[0].previousElementSibling?.getAttribute("data-notice"), "disclaimer");
    const school = { ...country!, basis: { kind: "school", school: "hanafi" }, notices: [{ code: "disclaimer", text: "d" }] } as unknown as Available["presented"];
    const next: Available = { ...base, presented: school };
    await r.draw(<SharePreviewBody {...view({ kind: "available", preview: next, labels: labelsOf(next) }, {})} messages={en} locale="en" />);
    assert.equal(r.node.querySelector("[data-notice=country_notice]"), null);
  } finally { await r.done(); }
});

const EG_PIN = { kind: "country", preset_id: "eg", preset_version: "1946-08-01" } as const;
const MA_PIN = { kind: "country", preset_id: "ma", preset_version: "2004-02-05" } as const;

test("a change to another Country shows only the new Country's served notice", async () => {
  const base = available();
  const shaped = (pin: Basis, text: string) => ({ ...base.presented!, basis: pin, school_line: { code: "country", text: "Country law" },
    notices: [{ code: "disclaimer", text: "d" }, { code: "country_notice", text }] }) as unknown as Available["presented"];
  const egypt: Available = { ...base, presented: shaped(EG_PIN, "A constitutional challenge to the bequest article has been reported.") };
  const morocco: Available = { ...base, presented: shaped(MA_PIN, "Family Code of 2004 (Law 70-03); where it is silent, the Maliki School and ijtihad apply. A reform is being prepared but is not yet law. Moroccan Jews follow their own personal status rules. A will that leaves something to other people or charities is not included in these shares.") };
  const r = await mount(<SharePreviewBody {...view({ kind: "available", preview: egypt, labels: labelsOf(egypt) }, { basis: EG_PIN })} messages={en} locale="en" />);
  try {
    await r.draw(<SharePreviewBody {...view({ kind: "available", preview: morocco, labels: labelsOf(morocco) }, { basis: MA_PIN })} messages={en} locale="en" />);
    const shown = r.node.querySelectorAll("[data-notice=country_notice]");
    assert.equal(shown.length, 1);
    assert.equal(shown[0].textContent, "Family Code of 2004 (Law 70-03); where it is silent, the Maliki School and ijtihad apply. A reform is being prepared but is not yet law. Moroccan Jews follow their own personal status rules. A will that leaves something to other people or charities is not included in these shares.");
    assert.ok(!r.node.textContent?.includes("constitutional challenge"));
  } finally { await r.done(); }
});

test("a kept Country notice shows only while the current Basis is the kept one", async () => {
  const base = available();
  const text = "A constitutional challenge to the bequest article has been reported.";
  const kept: Available = { ...base, presented: { ...base.presented!, basis: EG_PIN, school_line: { code: "country", text: "Country law" },
    notices: [{ code: "disclaimer", text: "d" }, { code: "country_notice", text }] } as unknown as Available["presented"] };
  const content = { kind: "available", preview: kept, labels: labelsOf(kept) } as const;
  for (const other of [{ kind: "school", school: "hanafi" } as Basis, MA_PIN]) {
    const r = await mount(<SharePreviewBody {...view(content, { basis: other, kept: true, pending: true })} messages={en} locale="en" />);
    try { assert.equal(r.node.querySelector("[data-notice=country_notice]"), null); } finally { await r.done(); }
  }
  const same = await mount(<SharePreviewBody {...view(content, { basis: EG_PIN, kept: true, pending: true })} messages={en} locale="en" />);
  try { assert.equal(same.node.querySelectorAll("[data-notice=country_notice]").length, 1); } finally { await same.done(); }
});

test("the served civil-law notice shows in the preview body (available and choose), follows the Basis and hides when kept for another one", async () => {
  const base = available();
  const text = "Ask a local lawyer.";
  const withCode = (notices: unknown[], basis: unknown = { kind: "school", school: "hanafi" }) => ({ ...base, presented: { ...base.presented!, basis, notices } }) as unknown as Available;
  const school = withCode([{ code: "disclaimer", text: "d" }, { code: "civil_law", text }]);
  const r = await mount(<SharePreviewBody {...view({ kind: "available", preview: school, labels: labelsOf(school) }, { basis: { kind: "school", school: "hanafi" } as Basis })} messages={en} locale="en" />);
  try {
    const notice = r.node.querySelectorAll("[data-notice=civil_law]");
    assert.equal(notice.length, 1);
    assert.equal(notice[0].textContent, text);
    assert.ok(notice[0].className.includes("border-current/60") && notice[0].className.includes("rounded-[6px]") && notice[0].className.includes("p-3"));
    assert.equal(notice[0].querySelector("button"), null);
    assert.equal(notice[0].previousElementSibling?.getAttribute("data-notice"), "disclaimer");
    const country = withCode([{ code: "disclaimer", text: "d" }], EG_PIN);
    await r.draw(<SharePreviewBody {...view({ kind: "available", preview: country, labels: labelsOf(country) }, { basis: EG_PIN })} messages={en} locale="en" />);
    assert.equal(r.node.querySelector("[data-notice=civil_law]"), null);
  } finally { await r.done(); }
  const content = { kind: "available", preview: school, labels: labelsOf(school) } as const;
  const kept = await mount(<SharePreviewBody {...view(content, { basis: MA_PIN, kept: true, pending: true })} messages={en} locale="en" />);
  try { assert.equal(kept.node.querySelector("[data-notice=civil_law]"), null); } finally { await kept.done(); }
  const same = await mount(<SharePreviewBody {...view(content, { basis: { kind: "school", school: "hanafi" } as Basis, kept: true, pending: true })} messages={en} locale="en" />);
  try { assert.equal(same.node.querySelectorAll("[data-notice=civil_law]").length, 1); } finally { await same.done(); }
});

test("a refused preview shows its served civil-law notice once, and none without it", async () => {
  globalThis.fetch = (() => Promise.resolve(Response.json({ choices: [] }))) as typeof fetch;
  const refusals = [{ text: "This family cannot be calculated." }];
  const withNotice = refusedContent({ reason: "invalid_family", presented: { refusals, notices: [{ code: "disclaimer", text: "d" }, { code: "civil_law", text: "Ask a local lawyer." }] } }, en.previewReasons);
  const r = await mount(<SharePreviewBody {...view(withNotice)} messages={en} locale="en" />);
  try {
    assert.equal(r.node.querySelectorAll("[data-notice=civil_law]").length, 1);
    assert.equal(r.node.querySelector("[data-notice=civil_law]")?.textContent, "Ask a local lawyer.");
    const without = refusedContent({ reason: "invalid_family", presented: { refusals, notices: [{ code: "disclaimer", text: "d" }] } }, en.previewReasons);
    await r.draw(<SharePreviewBody {...view(without)} messages={en} locale="en" />);
    assert.equal(r.node.querySelector("[data-notice=civil_law]"), null);
  } finally { await r.done(); }
});

test("a compare answer whose Schools differ (choose) shows the served civil-law notice once", async () => {
  stubChoices(() => Response.json({ choices: [] }));
  const choose = parsePreview(previewFixture("Differ: grandfather and full brother").response) as Extract<Preview, { status: "choose_school" }>;
  const served = choose.presented!.notices.find((notice) => notice.code === "civil_law")?.text;
  assert.ok(served, "the bridge fixture serves the civil-law notice under compare");
  const r = await mount(<SharePreviewBody {...view({ kind: "choose", preview: choose, labels: {} })} messages={en} locale="en" />);
  try {
    const shown = r.node.querySelectorAll("[data-notice=civil_law]");
    assert.equal(shown.length, 1);
    assert.equal(shown[0].textContent, served);
    assert.equal(shown[0].querySelector("button"), null);
  } finally { await r.done(); }
});
