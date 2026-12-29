import { test, before, after, beforeEach, afterEach } from "node:test";
import assert from "node:assert/strict";
import type { createRoot } from "react-dom/client";
import { act } from "react";
import { installDom, teardownDom } from "@/test/dom";
import type { Window } from "happy-dom";
import { messages } from "@/i18n/messages";
import { createNoticeRoot } from "@/test/notices";
import { localeConfig } from "@/i18n/catalog.generated";
import { terms } from "@/i18n/terms.generated";
import { mixedRefusalFixture, previewFixture } from "@/test/preview-fixtures";

const en = messages["en"];
const fixture = previewFixture("Differ: grandfather and full brother");

let dom: Window;
let container: HTMLDivElement;
let root: ReturnType<typeof createRoot>;
let calls: { url: string; method: string; body?: string }[];
let patchGate: Promise<void> | null = null;
let onLine = true;
let previewBody: unknown = null;
let caseBody: unknown = null;
let patchRefusal: { status: number; body: unknown } | null = null;

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

before(() => {
  dom = installDom("http://localhost/en/results/");
  document.cookie = "csrftoken=test-csrf-token";
  Object.defineProperty(navigator, "onLine", { configurable: true, get: () => onLine });
});
after(() => teardownDom(dom));

beforeEach(() => {
  onLine = true;
  calls = [];
  patchGate = null;
  previewBody = null;
  caseBody = null;
  patchRefusal = null;
  (globalThis as Record<string, unknown>).fetch = (input: RequestInfo | URL, init?: RequestInit) => {
    const url = typeof input === "string" ? input : String(input);
    const method = init?.method ?? "GET";
    calls.push({ url, method, body: typeof init?.body === "string" ? init.body : undefined });
    if (method === "PATCH") {
      const reply = patchRefusal ? json(patchRefusal.body, patchRefusal.status) : json({ case: { ...fixture.case, madhab: "hanafi" } });
      return patchGate ? patchGate.then(() => reply) : Promise.resolve(reply);
    }
    if (url.includes("/api/v1/case/preview/")) return Promise.resolve(json(previewBody ?? fixture.response));
    if (url.includes("/api/v1/case/")) return Promise.resolve(json({ case: caseBody ?? fixture.case }));
    return Promise.resolve(json({}));
  };
  container = document.createElement("div");
  document.body.appendChild(container);
  root = createNoticeRoot(container);
});

afterEach(async () => {
  await act(async () => { root.unmount(); });
  container.remove();
});

async function settle() {
  await act(async () => {
    await new Promise<void>((resolve) => { setTimeout(resolve, 20); });
  });
}

const { ResultsView } = await import("./results-view.tsx");

const writes = () => calls.filter((c) => c.method === "PATCH" || c.method === "POST").length;
function assertOnePatch() {
  const patches = calls.filter((c) => c.method === "PATCH");
  assert.equal(patches.length, 1);
  assert.equal(patches[0].url, "/api/v1/case/");
  const first = document.querySelector<HTMLInputElement>("input[type=radio]")!.value;
  assert.equal(JSON.parse(patches[0].body ?? "{}").madhab, first);
}
const submit = () => container.querySelector<HTMLButtonElement>("button[type=submit]")!;
const notice = () => [...container.querySelectorAll("[role=status]")].find((p) => p.textContent === en.interview.offlineEditing);

async function setOnline(value: boolean) {
  onLine = value;
  await act(async () => { window.dispatchEvent(new window.Event(value ? "online" : "offline")); });
}

async function render() {
  await act(async () => { root.render(<ResultsView messages={en} locale="en" />); });
  await settle();
  assert.ok(container.querySelector("[data-school-choice]"), "the school choice is shown");
}

async function pickAndContinue() {
  const radio = container.querySelector<HTMLInputElement>("input[type=radio]")!;
  await act(async () => { radio.click(); });
  await act(async () => { submit().click(); });
  await settle();
}

test("online: choosing sends one setMadhab request", async () => {
  await render();
  assert.equal(notice(), undefined);
  assert.equal(submit().getAttribute("aria-disabled"), "false");
  await pickAndContinue();
  assertOnePatch();
});

test("offline: no request, Continue is aria-disabled and the status line shows", async () => {
  onLine = false;
  await render();
  assert.ok(notice());
  assert.equal(submit().getAttribute("aria-disabled"), "true");
  await pickAndContinue();
  assert.equal(writes(), 0);
});

test("going offline on the page shows the status line and disables Continue without a reload", async () => {
  await render();
  const before = calls.length;
  await setOnline(false);
  assert.ok(notice());
  assert.equal(submit().getAttribute("aria-disabled"), "true");
  assert.equal(calls.length, before);
});

test("reconnecting removes the line, keeps the picked radio and sends one request", async () => {
  onLine = false;
  await render();
  const radio = container.querySelector<HTMLInputElement>("input[type=radio]")!;
  await act(async () => { radio.click(); });
  await act(async () => { submit().click(); });
  assert.equal(writes(), 0);
  await setOnline(true);
  assert.equal(notice(), undefined);
  assert.equal(submit().getAttribute("aria-disabled"), "false");
  assert.ok(container.querySelector<HTMLInputElement>("input[type=radio]")!.checked, "pick kept");
  await act(async () => { submit().click(); });
  await settle();
  assertOnePatch();
});

test("a submit after the connection dropped, before any offline event, sends nothing", async () => {
  await render();
  const radio = container.querySelector<HTMLInputElement>("input[type=radio]")!;
  await act(async () => { radio.click(); });
  onLine = false;
  assert.equal(submit().getAttribute("aria-disabled"), "false");
  await act(async () => { submit().click(); });
  await settle();
  assert.equal(writes(), 0);
});

test("a save still in flight keeps Continue disabled across a reconnect", async () => {
  let release!: () => void;
  patchGate = new Promise<void>((resolve) => { release = resolve; });
  await render();
  const radio = container.querySelector<HTMLInputElement>("input[type=radio]")!;
  await act(async () => { radio.click(); });
  await act(async () => { submit().click(); });
  assert.equal(calls.filter((c) => c.method === "PATCH").length, 1);
  await setOnline(false);
  await setOnline(true);
  assert.equal(submit().getAttribute("aria-disabled"), "true");
  await act(async () => { release(); });
  await settle();
});

const { Available } = await import("./results-view.tsx");
const { parseServedPreview, parseCase } = await import("@/api/case");
const hanafiCase = () => parseCase({ case: previewFixture("Grandfather and brother under Hanafi").case })!;
const hanafi = previewFixture("Grandfather and brother under Hanafi");
const availablePreview = parseServedPreview(hanafi.response) as Parameters<typeof Available>[0]["preview"];

async function renderAvailable(gate: boolean, result: { kind: "failed" | "download" }) {
  await act(() => {
    root.render(<Available messages={en} locale="en" kase={hanafiCase()} preview={availablePreview} back={null} gate={gate} download={() => Promise.resolve(result as never)} />);
  });
  await settle();
  const pdf = () => [...container.querySelectorAll("button")].find((b) => b.textContent === en.results.pdfDownload || b.textContent === en.results.pdfRetry)!;
  await act(() => { pdf().click(); });
  await settle();
}

test("Full results: a failed PDF is reported on the single status line and the family stays", async () => {
  await renderAvailable(true, { kind: "failed" });
  const lines = [...container.querySelectorAll("[role=status]")].map((p) => p.textContent);
  assert.deepEqual(lines, [en.results.pdfFailed]);
  assert.equal(container.querySelector("[role=alert]"), null);
  assert.ok(container.querySelector("#results-family"));
  assert.ok([...container.querySelectorAll("button")].some((b) => b.textContent === en.results.pdfRetry));
});

test("Shared view (no gate): DraftDownload keeps its own failure alert", async () => {
  await renderAvailable(false, { kind: "failed" });
  assert.equal(container.querySelector("[role=alert]")?.textContent, en.results.pdfFailed);
  assert.equal(container.querySelector("[role=status]"), null);
});

test("Full results: a button-initiated PDF shows busy while pending and blanks the line after success", async () => {
  let finish!: (value: unknown) => void;
  const pending = new Promise((resolve) => { finish = resolve; });
  const realCreate = URL.createObjectURL;
  URL.createObjectURL = () => "blob:test";
  URL.revokeObjectURL = () => {};
  try {
    await act(() => {
      root.render(<Available messages={en} locale="en" kase={hanafiCase()} preview={availablePreview} back={null} gate download={() => pending as never} />);
    });
    await settle();
    const line = container.querySelector("[role=status]")!;
    const pdf = [...container.querySelectorAll("button")].find((b) => b.textContent === en.results.pdfDownload)!;
    await act(() => { pdf.click(); });
    assert.equal(container.querySelector("[role=status]"), line);
    assert.equal(line.textContent, en.results.pdfBusy);
    await act(async () => { finish({ kind: "download", blob: new Blob(["%PDF"]) }); await new Promise<void>((r) => { setTimeout(r, 20); }); });
    assert.equal(container.querySelector("[role=status]"), line);
    assert.equal(line.textContent, "");
  } finally {
    URL.createObjectURL = realCreate;
  }
});

async function renderResultsFixture(title: string) {
  const { case: kase, response } = previewFixture(title);
  const fetchOther = globalThis.fetch;
  globalThis.fetch = (input, init) => {
    const url = String(input);
    if (url.includes("/api/v1/case/preview/")) return Promise.resolve(json(response));
    if (url === "/api/v1/case/") return Promise.resolve(json({ case: kase }));
    return fetchOther(input, init);
  };
  await act(async () => { root.render(<ResultsView messages={en} locale="en" />); });
  await settle();
}

test("Full results: the results page marks its preview read so the server can count Full results opened", async () => {
  await act(async () => { root.render(<ResultsView messages={en} locale="en" />); });
  await settle();
  const previews = calls.filter((c) => c.url.includes("/api/v1/case/preview/"));
  assert.ok(previews.length > 0);
  assert.ok(previews.every((c) => c.url.includes("&view=results")));
});

test("Full results: agreement under a chosen school shows the shared school line", async () => {
  await renderResultsFixture("Hanbali wife and son with an estate");
  assert.ok([...container.querySelectorAll("p")].some((p) => p.textContent === "Same result in all four Sunni schools"));
  assert.doesNotMatch(container.textContent ?? "", /Calculated under/);
});

test("Full results: a difference under Maliki names the chosen school", async () => {
  await renderResultsFixture("Maliki mushtaraka shares the third");
  const schoolLine = en.results.school.replace("{school}", "Maliki");
  assert.ok([...container.querySelectorAll("p")].some((p) => p.textContent === schoolLine));
  assert.doesNotMatch(container.textContent ?? "", /Same result in all four Sunni schools/);
});

test("Full results: a partial refusal shows the other schools' shares and leaves Maliki selectable", async () => {
  await renderResultsFixture("Refusal: Malikiyya makes the schools differ");
  const choice = container.querySelector("[data-school-choice]");
  assert.ok(choice);
  assert.equal(choice.querySelector("legend")?.textContent, "Which school of law do you follow?");

  const cards = [...choice.querySelectorAll("li > strong")];
  const maliki = cards.find((label) => label.textContent === "Maliki")?.closest("li");
  assert.ok(maliki);
  assert.equal(
    maliki.querySelector("p")?.textContent,
    "For this exact family (a husband, a mother or grandmother, a grandfather, two or more maternal siblings and a paternal brother), Maliki scholars give different answers, so Mawareeth does not choose between them and shows no shares.",
  );
  assert.equal(maliki.querySelectorAll("ul > li").length, 0);

  const radio = choice.querySelector<HTMLInputElement>('input[type="radio"][value="maliki"]');
  assert.ok(radio);
  assert.equal(radio.matches(":disabled"), false);

  const noShare = en.interview.previewNoShare;
  for (const [school, shares] of [
    ["Hanafi", ["1/2", "1/6", "1/3", noShare, noShare, noShare]],
    ["Shafi'i", ["1/2", "1/6", "1/6", noShare, noShare, "1/6"]],
    ["Hanbali", ["1/2", "1/6", "1/6", noShare, noShare, "1/6"]],
  ] as const) {
    const card = cards.find((label) => label.textContent === school)?.closest("li");
    assert.ok(card, `the ${school} comparison card is shown`);
    const shareRows = [...card.querySelectorAll("ul > li")];
    assert.deepEqual(shareRows.map((row) => row.lastElementChild?.textContent), shares, `${school} shares`);
  }
});

test("all four Schools refusing for different reasons shows each presented refusal and no shares", async () => {
  const mixed = mixedRefusalFixture();
  previewBody = mixed.response;
  caseBody = { ...mixed.case, madhab: null };
  await act(async () => { root.render(<ResultsView messages={en} locale="en" />); });
  await settle();
  const shown = container.textContent ?? "";
  for (const refusal of (mixed.response as { presented: { refusals: { text: string }[] } }).presented.refusals) assert.ok(shown.includes(refusal.text), refusal.text);
  assert.ok(shown.includes(en.interview.previewUnavailable));
  assert.equal(container.querySelector("#results-shares"), null);
});

test("Full results: one action row in order PDF (primary), Save, Share link, WhatsApp (secondary), and a disclaimer notice with no button", async () => {
  await act(() => {
    root.render(<Available messages={en} locale="en" kase={hanafiCase()} preview={availablePreview} back={null} gate download={() => Promise.resolve({ kind: "failed" } as never)} />);
  });
  await settle();
  const saveButton = [...container.querySelectorAll("button")].find((x) => x.textContent === en.results.save)!;
  const row = saveButton.parentElement!;
  const buttons = [...row.querySelectorAll("button")] as HTMLButtonElement[];
  assert.deepEqual(buttons.map((b) => b.textContent), [en.results.pdfDownload, en.results.save, en.results.shareAction, en.results.whatsappAction]);
  assert.ok(buttons[0].className.includes("bg-accent"));
  for (const b of buttons.slice(1)) assert.ok(b.className.includes("border-line") && !b.className.includes("bg-accent"));
  const notice = container.querySelector("[data-notice=disclaimer]")!;
  const servedText = availablePreview.presented?.notices.find((n) => n.code === "disclaimer")?.text;
  assert.equal(notice.textContent, servedText ?? (terms as Record<string, Record<string, string>>).en["notice.disclaimer"]);
  for (const b of buttons) assert.ok(b.className.includes("disabled:opacity-60"));
  assert.equal(notice.querySelector("button"), null);
});

test("Shared view (no gate): PDF is primary, with no Save, and the disclaimer shows", async () => {
  await act(() => {
    root.render(<Available messages={en} locale="en" kase={hanafiCase()} preview={availablePreview} back={null} gate={false} />);
  });
  await settle();
  const labels = [...container.querySelectorAll("button")].map((b) => b.textContent);
  assert.ok(labels.includes(en.results.pdfDownload));
  assert.ok(!labels.includes(en.results.save));
  assert.equal(container.querySelectorAll("[data-notice=disclaimer]").length, 1);
  const pdf = [...container.querySelectorAll("button")].find((b) => b.textContent === en.results.pdfDownload)!;
  assert.ok(pdf.className.includes("bg-accent"));
});

test("Full results: a served disclaimer text wins over the catalog", async () => {
  const presented = availablePreview.presented!;
  const preview = { ...availablePreview, presented: { ...presented, notices: [...presented.notices.filter((n) => n.code !== "disclaimer"), { code: "disclaimer", text: "Served disclaimer wording" }] } } as typeof availablePreview;
  await act(() => {
    root.render(<Available messages={en} locale="en" kase={hanafiCase()} preview={preview} back={null} gate />);
  });
  await settle();
  assert.equal(container.querySelector("[data-notice=disclaimer]")?.textContent, "Served disclaimer wording");
});

test("Full results: an unreviewed Locale shows the Beta pill and note, a reviewed one shows neither", async () => {
  const presented = availablePreview.presented!;
  const withBeta = { ...availablePreview, presented: { ...presented, notices: [...presented.notices, { code: "locale_beta", text: "Served Beta note" }] } } as typeof availablePreview;
  const draw = async (preview: typeof availablePreview) => {
    await act(async () => { root.render(<Available messages={en} locale="en" kase={hanafiCase()} preview={preview} back={null} gate />); });
    await settle();
  };
  await draw(withBeta);
  assert.equal(container.querySelector("[data-notice=locale_beta]"), null, "en is reviewed");
  const config = (localeConfig as Record<string, { review: string }>).en;
  const real = config.review;
  config.review = "pending";
  try {
    await draw(withBeta);
    const note = container.querySelector("[data-notice=locale_beta]")!;
    assert.equal(note.querySelector("[data-badge-beta]")?.textContent, (terms as Record<string, Record<string, string>>).en["basis.beta"]);
    assert.ok(note.textContent?.includes("Served Beta note"));
    assert.equal(note.querySelector("button"), null);
    await draw(availablePreview);
    assert.equal(container.querySelector("[data-notice=locale_beta]"), null, "no served notice, no label");
  } finally { config.review = real; }
});

const catalogEn = (terms as Record<string, Record<string, string>>).en;
const withEstate = (estate: string | null) => {
  const base = hanafiCase();
  return { ...base, deceased: { ...base.deceased!, estate } } as typeof base;
};

test("Full results: the supplied-facts notice follows the disclaimer and precedes the actions, with an amount", async () => {
  await act(() => {
    root.render(<Available messages={en} locale="en" kase={withEstate("1200")} preview={availablePreview} back={null} gate />);
  });
  await settle();
  const notice = container.querySelector("[data-notice=supplied-facts]")!;
  assert.equal(notice.textContent, "The family and the estate amount were entered by the user and have not been verified by Mawareeth.");
  assert.equal(notice.textContent, catalogEn["notice.supplied_facts"]);
  assert.equal(notice.querySelector("button"), null);
  assert.ok(!notice.className.includes("font-semibold"));
  const disclaimer = container.querySelector("[data-notice=disclaimer]")!;
  // The civil-law notice, when served, sits between the disclaimer and the supplied-facts notice.
  const between = disclaimer.nextElementSibling;
  assert.ok(between === notice || between?.getAttribute("data-notice") === "civil_law");
  if (between !== notice) assert.equal(between!.nextElementSibling, notice);
  const pdf = [...container.querySelectorAll("button")].find((b) => b.textContent === en.results.pdfDownload)!;
  assert.ok(notice.compareDocumentPosition(pdf) & 4);
});

test("Full results: without an amount the no-amount notice shows and mentions no money figure", async () => {
  await act(() => {
    root.render(<Available messages={en} locale="en" kase={withEstate(null)} preview={availablePreview} back={null} gate />);
  });
  await settle();
  const notice = container.querySelector("[data-notice=supplied-facts]")!;
  assert.equal(notice.textContent, catalogEn["notice.supplied_facts_no_amount"]);
  assert.ok(!/\d/.test(notice.textContent!));
});

test("Shared view (no gate): no supplied-facts notice", async () => {
  await act(() => {
    root.render(<Available messages={en} locale="en" kase={withEstate("1200")} preview={availablePreview} back={null} gate={false} />);
  });
  await settle();
  assert.equal(container.querySelector("[data-notice=supplied-facts]"), null);
});

test("Full results and the shared view show the served rounding line after the shares, none at zero", async () => {
  const cases = [
    ["Two wives and a son, rounded half up", true],
    ["Hanbali wife and three sons need correction", true],
    ["Agree: wife, son and daughter in every school", false],
  ] as const;
  for (const [title, expected] of cases) {
    const fx = previewFixture(title);
    const preview = parseServedPreview(fx.response) as Parameters<typeof Available>[0]["preview"];
    const served = preview.presented?.rounding ?? null;
    assert.equal(served !== null, expected, title);
    for (const gate of [true, false]) {
      await act(() => {
        root.render(<Available messages={en} locale="en" kase={parseCase({ case: fx.case })!} preview={preview} back={null} gate={gate} />);
      });
      await settle();
      const line = container.querySelector("[data-rounding]");
      if (!served) { assert.equal(line, null, title); continue; }
      assert.equal(line!.textContent, `${en.interview.previewRounding}: ${served.text}`);
      assert.equal(line!.closest("li"), null);
      assert.equal(line!.closest("section")!.getAttribute("aria-labelledby"), "results-shares");
      assert.equal(line!.querySelector("bdi")!.getAttribute("dir"), "auto");
    }
  }
});

test("Full results shows the unallocated line and the rounding line as two separate elements", async () => {
  const fx = previewFixture("Wife alone leaves an unallocated remainder");
  const body = fx.response as { presented: Record<string, unknown> };
  const response = { ...body, presented: { ...body.presented, rounding: { amount_minor: -1, currency: "SAR", text: "-SAR0.01", dir: "auto" } } };
  const preview = parseServedPreview(response) as Parameters<typeof Available>[0]["preview"];
  await act(() => {
    root.render(<Available messages={en} locale="en" kase={parseCase({ case: fx.case })!} preview={preview} back={null} gate={false} />);
  });
  await settle();
  const section = container.querySelector("section[aria-labelledby=results-shares]")!;
  const rounding = section.querySelector("[data-rounding]")!;
  const unallocated = [...section.querySelectorAll("p")].find((p) => p.textContent?.startsWith(en.interview.previewUnallocated))!;
  assert.ok(unallocated && rounding && unallocated !== rounding);
  assert.ok(unallocated.compareDocumentPosition(rounding) & 4, "rounding after unallocated");
  assert.ok(!unallocated.contains(rounding) && !rounding.contains(unallocated));
});

// ---- Story 14.4: the Country law link on Full results ----

const ZZ = { preset_id: "zz", preset_version: "2026-01-01", name: "Zedland", version_label: "January 1, 2026", beta: true };
const countryLinks = () => container.querySelectorAll("[data-country-law-link]").length;

function withPresets(onPatch?: () => Response) {
  const previous = (globalThis as Record<string, unknown>).fetch as typeof fetch;
  (globalThis as Record<string, unknown>).fetch = (input: RequestInfo | URL, init?: RequestInit) => {
    const url = typeof input === "string" ? input : String(input);
    if (url.includes("/api/v1/presets/")) { calls.push({ url, method: "GET" }); return Promise.resolve(json({ choices: [ZZ] })); }
    if (onPatch && init?.method === "PATCH") { calls.push({ url, method: "PATCH", body: typeof init.body === "string" ? init.body : undefined }); return Promise.resolve(onPatch()); }
    return previous(input, init);
  };
}

test("the link is offered on Full results in the choose, available, refused and incomplete states, and not on an empty one", async () => {
  const states: [string, unknown, unknown, number][] = [
    ["choose", fixture.case, fixture.response, 1],
    ["available", previewFixture("Hanbali wife and son with an estate").case, previewFixture("Hanbali wife and son with an estate").response, 1],
    ["refused", previewFixture("Impossible family").case, previewFixture("Impossible family").response, 1],
    ["incomplete", previewFixture("No heirs yet").case, { status: "not_ready" }, 1],
  ];
  for (const [name, kase, response, links] of states) {
    caseBody = kase;
    previewBody = response;
    await act(async () => { root.render(<ResultsView messages={en} locale="en" />); });
    await settle();
    assert.equal(countryLinks(), links, name);
    const link = container.querySelector<HTMLElement>("[data-country-law-link]")!;
    assert.ok(link.className.includes("min-h-11"), name);
    await act(async () => { root.unmount(); });
    root = createNoticeRoot(container);
  }
});

test("choosing a Country card sends one PATCH with the Basis and reloads; a refusal keeps the list with an alert", async () => {
  document.cookie = "csrftoken=test-csrf-token";
  const pinned = previewFixture("Hanbali wife and son with an estate");
  caseBody = pinned.case;
  previewBody = pinned.response;
  withPresets(() => json({ detail: "no", code: "preset_unavailable" }, 400));
  await act(async () => { root.render(<ResultsView messages={en} locale="en" />); });
  await settle();
  await act(async () => { container.querySelector<HTMLElement>("[data-country-law-link]")!.click(); });
  await settle();
  const dialog = container.querySelector("dialog")!;
  const card = dialog.querySelector<HTMLElement>("[data-country-choice]")!;
  assert.ok(card.textContent?.includes("Zedland"));
  await act(async () => { card.click(); });
  await settle();
  const patches = calls.filter((c) => c.method === "PATCH");
  assert.equal(patches.length, 1);
  const sent = JSON.parse(patches[0].body ?? "{}");
  assert.deepEqual(sent.basis, { kind: "country", preset_id: "zz", preset_version: "2026-01-01" });
  assert.equal(sent.madhab, undefined);
  assert.ok(dialog.textContent?.includes(en.interview.countryLawGone));
  assert.ok(dialog.querySelector("[role=alert]"), "an alert, and the choice is not shown as applied");
  assert.equal(card.getAttribute("aria-pressed"), "false");
  const readsBefore = calls.filter((c) => c.url.includes("/api/v1/case/preview/")).length;
  withPresets(() => json({ case: { ...(pinned.case as object), basis: { kind: "country", preset_id: "zz", preset_version: "2026-01-01" } } }));
  await act(async () => { container.querySelector<HTMLElement>("[data-country-choice]")!.click(); });
  await settle();
  assert.ok(calls.filter((c) => c.url.includes("/api/v1/case/preview/")).length > readsBefore, "an accepted choice reloads the results");
});

test("a pinned preview whose law cannot cite a needed rule shows the uncited message, the Country link and no table", async () => {
  const pinned = previewFixture("Hanbali wife and son with an estate");
  const basis = { ...(pinned.response as { basis: Record<string, unknown> }).basis, madhab: null, country: { preset_id: "zz", preset_version: "2026-01-01" } };
  caseBody = { ...(pinned.case as object), madhab: null, basis: { kind: "country", preset_id: "zz", preset_version: "2026-01-01" }, revision: 3 };
  previewBody = { status: "unavailable", madhab: null, reason: "citation_missing", basis, presented: null, revision: 3 };
  await act(async () => { root.render(<ResultsView messages={en} locale="en" />); });
  await settle();
  assert.ok(container.textContent?.includes(en.interview.countryLawUncited));
  assert.ok(container.textContent?.includes(en.interview.previewUnavailable));
  assert.equal(container.querySelectorAll("[data-country-law-link]").length, 1);
  assert.equal(container.querySelector("table"), null);
});

test("Full results offers Recalculate beside a refusal of a pinned version when a newer one exists", async () => {
  const pinned = { kind: "country", preset_id: "zz", preset_version: "2026-01-01" };
  const base = fixture.response as { basis: object };
  caseBody = { ...fixture.case, madhab: null, basis: pinned };
  previewBody = {
    status: "unavailable", madhab: null, reason: "preset_unavailable", presented: null,
    basis: { ...base.basis, madhab: null, country: { preset_id: "zz", preset_version: "2026-01-01" } },
    country_update: {
      pinned: { preset_id: "zz", preset_version: "2026-01-01", version_label: "January 1, 2026" },
      newer: { preset_id: "zz", preset_version: "2026-06-01", version_label: "June 1, 2026" },
    },
  };
  await act(async () => { root.render(<ResultsView messages={en} locale="en" />); });
  await settle();
  const offer = container.querySelector("[data-country-recalculate]");
  assert.ok(offer, "the offer is shown beside the refusal");
  assert.ok(offer.textContent!.includes("June 1, 2026") && offer.textContent!.includes("January 1, 2026"));
  await act(async () => { container.querySelector<HTMLButtonElement>("[data-country-recalculate-button]")!.click(); });
  await settle();
  const patch = calls.find((c) => c.method === "PATCH");
  assert.deepEqual(JSON.parse(patch?.body ?? "{}").basis, { kind: "country", preset_id: "zz", preset_version: "2026-06-01" });
});

test("Full results: a Recalculate refused for the currency says which amount to correct, not that the service is unreachable", async () => {
  const pinned = { kind: "country", preset_id: "zz", preset_version: "2026-01-01" };
  const base = fixture.response as { basis: object };
  caseBody = { ...fixture.case, madhab: null, basis: pinned };
  previewBody = {
    status: "unavailable", madhab: null, reason: "preset_unavailable", presented: null,
    basis: { ...base.basis, madhab: null, country: { preset_id: "zz", preset_version: "2026-01-01" } },
    country_update: {
      pinned: { preset_id: "zz", preset_version: "2026-01-01", version_label: "January 1, 2026" },
      newer: { preset_id: "zz", preset_version: "2026-06-01", version_label: "June 1, 2026" },
    },
  };
  patchRefusal = { status: 400, body: { detail: "Invalid input.", errors: { estate: "currency_precision" } } };
  await act(async () => { root.render(<ResultsView messages={en} locale="en" />); });
  await settle();
  await act(async () => { container.querySelector<HTMLButtonElement>("[data-country-recalculate-button]")!.click(); });
  await settle();
  const text = container.querySelector("[data-country-recalculate]")!.textContent!;
  assert.ok(text.includes(en.interview.fieldErrors.estate.currency_precision), text);
  assert.ok(text.includes(en.interview.currencyFit));
  assert.ok(!text.includes(en.interview.failed));
});

test("Full results asks the Country facts beside a facts_required refusal, with Contact us and the way back, and no shares; an answer sends one PATCH and reloads", async () => {
  document.cookie = "csrftoken=test-csrf-token";
  const pinned = previewFixture("Hanbali wife and son with an estate");
  const pin = { kind: "country", preset_id: "zz", preset_version: "2026-01-01" };
  const answer = pinned.response as { basis: object; presented: Record<string, unknown> };
  caseBody = { ...(pinned.case as object), madhab: null, basis: pin, revision: 3 };
  previewBody = {
    status: "unavailable", madhab: null, reason: "facts_required", revision: 3,
    basis: { ...answer.basis, madhab: null, country: { preset_id: "zz", preset_version: "2026-01-01" } },
    presented: {
      ...answer.presented, basis: pin, state: "refused", comparison_outcome: null, school_line: null, rows: [], rounding: null, unallocated: null, evidence: [], table: null,
      notices: [{ code: "disclaimer", text: "d" }],
      refusals: [{ school: "hanbali", reason: "facts_required", text: "This country's law needs a few answers about this family before shares can be shown." }],
    },
    country_facts: ["pregnancy", "killing", "mixed_religion", "unknown_death_order"].map((question) => ({ question, person: null, options: [true, false], value: null })),
  };
  await act(async () => { root.render(<ResultsView messages={en} locale="en" />); });
  await settle();
  assert.ok(container.textContent?.includes("needs a few answers"));
  assert.equal(container.querySelector("[data-notice=disclaimer]")?.textContent, "d");
  assert.equal(container.querySelectorAll("[data-country-facts] fieldset").length, 4);
  assert.ok(container.querySelector("[data-country-law-link]"), "the way back to the Schools stays");
  assert.ok([...container.querySelectorAll("a")].some((a) => a.getAttribute("href") === "/en/contact/"), "Contact us stays");
  assert.equal(container.querySelectorAll("table, [data-fraction]").length, 0);
  const readsBefore = calls.filter((c) => c.url.includes("/api/v1/case/preview/")).length;
  await act(async () => { container.querySelector<HTMLInputElement>("[data-fact=killing] input")!.click(); });
  await settle();
  const patches = calls.filter((c) => c.method === "PATCH");
  assert.equal(patches.length, 1);
  assert.deepEqual(JSON.parse(patches[0].body ?? "{}"), { answer: { question: "killing", person: null, value: true }, case_id: (pinned.case as { id: string }).id, expected_revision: 3 });
  assert.ok(calls.filter((c) => c.url.includes("/api/v1/case/preview/")).length > readsBefore, "an accepted answer reloads the results");
  const active = document.activeElement as HTMLElement | null;
  assert.equal(active?.closest("[data-fact]")?.getAttribute("data-fact"), "killing", "focus returns to the question just answered");
  assert.equal(active?.tagName, "INPUT");
});


test("Full results asks the offsets beside a facts_required refusal; None stores 0, a refused amount keeps its text and shows its code", async () => {
  document.cookie = "csrftoken=test-csrf-token";
  const pinned = previewFixture("Hanbali wife and son with an estate");
  const pin = { kind: "country", preset_id: "zy", preset_version: "2026-01-01" };
  const answer = pinned.response as { basis: object; presented: Record<string, unknown> };
  const caseId = (pinned.case as { id: string }).id;
  caseBody = { ...(pinned.case as object), madhab: null, basis: pin, revision: 3 };
  previewBody = {
    status: "unavailable", madhab: null, reason: "facts_required", revision: 3,
    basis: { ...answer.basis, madhab: null, country: { preset_id: "zy", preset_version: "2026-01-01" } },
    presented: {
      ...answer.presented, basis: pin, state: "refused", comparison_outcome: null, school_line: null, rows: [], rounding: null, unallocated: null, evidence: [], table: null,
      notices: [{ code: "disclaimer", text: "d" }],
      refusals: [{ school: "hanbali", reason: "facts_required", text: "This country's law needs a few answers about this family before shares can be shown." }],
    },
    country_offsets: { items: [{ kind: "gift", person: "s1", amount: null }, { kind: "gift", person: "g1", amount: "100" }], estate_required: true },
  };
  await act(async () => { root.render(<ResultsView messages={en} locale="en" />); });
  await settle();
  assert.equal(container.querySelectorAll("[data-country-offsets] fieldset").length, 2);
  assert.ok(container.querySelector("[data-offsets-estate-required]"), "the estate amount is asked for");
  await act(async () => { container.querySelector<HTMLInputElement>('[data-offset-person=s1] input[value=none]')!.click(); });
  await settle();
  const patches = calls.filter((c) => c.method === "PATCH");
  assert.equal(patches.length, 1);
  assert.deepEqual(JSON.parse(patches[0].body ?? "{}"), { offset: { kind: "gift", person: "s1", amount: "0" }, case_id: caseId, expected_revision: 3 });
  // After the reload focus returns to the fact just stored, so a keyboard visitor keeps their place.
  const active = document.activeElement as HTMLElement | null;
  assert.equal(active?.closest("[data-offset]")?.getAttribute("data-offset-person"), "s1");
  assert.equal(active?.tagName, "INPUT");
  // A refusal shows the server's code beside the field and keeps what was typed.
  patchRefusal = { status: 400, body: { detail: "Invalid input.", errors: { amount: "decimals" } } };
  const field = container.querySelector<HTMLInputElement>('[data-offset-person=g1] input[type=text]')!;
  const setter = Object.getOwnPropertyDescriptor(Object.getPrototypeOf(field), "value")!.set!;
  await act(async () => {
    field.focus();
    setter.call(field, "1.234");
    for (const type of ["input", "keyup", "change"]) field.dispatchEvent(new dom.Event(type, { bubbles: true }) as unknown as Event);
  });
  await act(async () => { container.querySelector<HTMLButtonElement>("[data-offset-person=g1] button")!.click(); });
  await settle();
  const error = container.querySelector("[data-offsets-person] [data-offset-error]");
  assert.equal(error?.textContent, "Use at most two decimals.");
  const kept = container.querySelector<HTMLInputElement>('[data-offset-person=g1] input[type=text]')!;
  assert.equal(kept.value, "1.234");
  assert.equal(kept.getAttribute("aria-describedby"), error?.id);
  assert.equal(container.querySelector("[role=alert]"), null, "a field refusal is not a page failure");
  // Any other field error is the generic text, never the amount copy.
  patchRefusal = { status: 400, body: { detail: "Invalid input.", errors: { person: "invalid" } } };
  await act(async () => { container.querySelector<HTMLButtonElement>("[data-offset-person=g1] button")!.click(); });
  await settle();
  assert.equal(container.querySelector("[data-offsets-person] [data-offset-error]")?.textContent, "That could not be saved. Try again.");
});

const PROMPT_TEXT = "Some countries' laws give these grandchildren an Obligatory bequest.";
const EG_CHOICE = { preset_id: "eg", preset_version: "1946-08-01", name: "Egypt", version_label: "August 1, 1946", beta: true };

function withPrompt(fixtureTitle: string) {
  const source = previewFixture(fixtureTitle);
  const body = source.response as { presented: { notices: unknown[] } };
  caseBody = source.case;
  previewBody = { ...body, presented: { ...body.presented, notices: [...body.presented.notices, { code: "obligatory_bequest_prompt", text: PROMPT_TEXT }] }, bequest_prompt: { choices: [EG_CHOICE] } };
  return source;
}

test("Full results: the bequest prompt follows the shares, beside the country-law link, and Not now sends the dismissal and reloads", async () => {
  withPrompt("Hanbali wife and son with an estate");
  await act(async () => { root.render(<ResultsView messages={en} locale="en" />); });
  await settle();
  const prompt = container.querySelector("[data-bequest-prompt]")!;
  assert.ok(prompt, "shown");
  assert.equal(prompt.getAttribute("aria-label"), en.interview.bequestPromptLabel);
  assert.ok(prompt.textContent?.includes(PROMPT_TEXT) && prompt.textContent?.includes("Egypt"));
  const shares = container.querySelector("#results-shares")!.closest("section")!;
  assert.ok(shares.compareDocumentPosition(prompt) & dom.Node.DOCUMENT_POSITION_FOLLOWING, "after the shares");
  assert.equal(container.querySelectorAll("[data-country-law-link]").length, 1);
  const readsBefore = calls.filter((c) => c.url.includes("/api/v1/case/preview/")).length;
  await act(async () => { prompt.querySelector<HTMLElement>("[data-bequest-dismiss]")!.click(); });
  await settle();
  const patches = calls.filter((c) => c.method === "PATCH");
  assert.equal(patches.length, 1);
  const sent = JSON.parse(patches[0].body ?? "{}");
  assert.equal(sent.dismiss_bequest_prompt, true);
  assert.equal(sent.basis, undefined);
  assert.ok(calls.filter((c) => c.url.includes("/api/v1/case/preview/")).length > readsBefore, "a stored dismissal reloads the results");
  assert.equal(document.activeElement, container.querySelector("[data-country-law-link]"), "focus lands on the country-law link");
});

test("Full results: a dismissal that lost to a newer revision reloads and keeps the prompt with its alert", async () => {
  withPrompt("Hanbali wife and son with an estate");
  await act(async () => { root.render(<ResultsView messages={en} locale="en" />); });
  await settle();
  patchRefusal = { status: 409, body: { error: "conflict", detail: "That case is no longer the current one.", case: caseBody } };
  const readsBefore = calls.filter((c) => c.url.includes("/api/v1/case/preview/")).length;
  await act(async () => { container.querySelector<HTMLElement>("[data-bequest-dismiss]")!.click(); });
  await settle();
  assert.ok(calls.filter((c) => c.url.includes("/api/v1/case/preview/")).length > readsBefore, "reloaded");
  assert.ok(container.querySelector("[data-bequest-prompt]"), "the still-eligible prompt is back");
  assert.equal(container.querySelector("[data-bequest-prompt] [role=alert]")?.textContent, en.interview.bequestPromptDismissFailed);
});

test("Full results: choosing a law from the prompt sends one Basis PATCH", async () => {
  withPrompt("Hanbali wife and son with an estate");
  await act(async () => { root.render(<ResultsView messages={en} locale="en" />); });
  await settle();
  await act(async () => { container.querySelector<HTMLElement>("[data-bequest-choice]")!.click(); });
  await settle();
  const sent = calls.filter((c) => c.method === "PATCH").map((c) => JSON.parse(c.body ?? "{}"));
  assert.deepEqual(sent.map((s) => s.basis), [{ kind: "country", preset_id: "eg", preset_version: "1946-08-01" }]);
});

test("Full results: a refused dismissal keeps the prompt with an alert and does not reload", async () => {
  withPrompt("Hanbali wife and son with an estate");
  await act(async () => { root.render(<ResultsView messages={en} locale="en" />); });
  await settle();
  patchRefusal = { status: 400, body: { code: "prompt_not_shown" } };
  const readsBefore = calls.filter((c) => c.url.includes("/api/v1/case/preview/")).length;
  await act(async () => { container.querySelector<HTMLElement>("[data-bequest-dismiss]")!.click(); });
  await settle();
  assert.ok(container.querySelector("[data-bequest-prompt]"));
  assert.equal(container.querySelector("[data-bequest-prompt] [role=alert]")?.textContent, en.interview.bequestPromptDismissFailed);
  assert.equal(calls.filter((c) => c.url.includes("/api/v1/case/preview/")).length, readsBefore);
});

test("Full results: no prompt appears when the answer carries none", async () => {
  const source = previewFixture("Hanbali wife and son with an estate");
  caseBody = source.case;
  previewBody = source.response;
  await act(async () => { root.render(<ResultsView messages={en} locale="en" />); });
  await settle();
  assert.equal(container.querySelector("[data-bequest-prompt]"), null);
});

test("Full results: the bequest prompt also follows the School choice when the Schools differ", async () => {
  withPrompt("Differ: grandfather and full brother");
  await act(async () => { root.render(<ResultsView messages={en} locale="en" />); });
  await settle();
  const prompt = container.querySelector("[data-bequest-prompt]")!;
  assert.ok(prompt, "shown");
  assert.ok(container.querySelector("[data-school-choice]")!.compareDocumentPosition(prompt) & dom.Node.DOCUMENT_POSITION_FOLLOWING, "after the School choice");
  await act(async () => { prompt.querySelector<HTMLElement>("[data-bequest-dismiss]")!.click(); });
  await settle();
  assert.equal(document.activeElement, container.querySelector("[data-country-law-link]"), "focus lands on the country-law link");
});

test("Full results: the served Country notice shows in a bordered notice, whatever the gate, and none without the code", async () => {
  const text = "Une contestation constitutionnelle de l'article sur le legs a été signalée.";
  const served = (notices: unknown[]) => ({ ...availablePreview, presented: { ...availablePreview.presented!, notices } }) as typeof availablePreview;
  const withNotice = served([{ code: "disclaimer", text: "d" }, { code: "country_notice", text }]);
  for (const gate of [true, false]) {
    await act(() => { root.render(<Available messages={en} locale="en" kase={hanafiCase()} preview={withNotice} back={null} gate={gate} download={() => Promise.resolve({ kind: "failed" } as never)} />); });
    await settle();
    const shown = container.querySelectorAll("[data-notice=country_notice]");
    assert.equal(shown.length, 1, `gate ${gate}`);
    assert.equal(shown[0].textContent, text);
    assert.ok(shown[0].className.includes("border-current/60") && shown[0].className.includes("p-3"));
    assert.equal(shown[0].querySelector("button"), null);
  }
  await act(() => { root.render(<Available messages={en} locale="en" kase={hanafiCase()} preview={served([{ code: "disclaimer", text: "d" }])} back={null} gate download={() => Promise.resolve({ kind: "failed" } as never)} />); });
  await settle();
  assert.equal(container.querySelector("[data-notice=country_notice]"), null);
});

test("Full results: a refused Country result shows its served notice once, and none without it", async () => {
  const pinned = previewFixture("Hanbali wife and son with an estate");
  const pin = { kind: "country", preset_id: "zz", preset_version: "2026-01-01" };
  const answer = pinned.response as { basis: object; presented: Record<string, unknown> };
  const text = "Family Code of 2004 (Law 70-03); where it is silent, the Maliki School and ijtihad apply. A reform is being prepared but is not yet law. Moroccan Jews follow their own personal status rules. A will that leaves something to other people or charities is not included in these shares.";
  const served = (notices: unknown[]) => ({
    status: "unavailable", madhab: null, reason: "facts_required", revision: 3,
    basis: { ...answer.basis, madhab: null, country: { preset_id: "zz", preset_version: "2026-01-01" } },
    presented: {
      ...answer.presented, basis: pin, state: "refused", comparison_outcome: null, school_line: null, rows: [], rounding: null, unallocated: null, evidence: [], table: null,
      notices,
      refusals: [{ school: "hanbali", reason: "facts_required", text: "This country's law needs a few answers about this family before shares can be shown." }],
    },
    country_facts: ["pregnancy", "killing", "mixed_religion", "unknown_death_order"].map((question) => ({ question, person: null, options: [true, false], value: null })),
  });
  caseBody = { ...(pinned.case as object), madhab: null, basis: pin, revision: 3 };
  previewBody = served([{ code: "disclaimer", text: "d" }, { code: "country_notice", text }]);
  await act(async () => { root.render(<ResultsView messages={en} locale="en" />); });
  await settle();
  const shown = container.querySelectorAll("[data-notice=country_notice]");
  assert.equal(shown.length, 1);
  assert.equal(shown[0].textContent, text);
  previewBody = served([{ code: "disclaimer", text: "d" }]);
  await act(async () => { root.render(<ResultsView key="again" messages={en} locale="en" />); });
  await settle();
  assert.equal(container.querySelector("[data-notice=country_notice]"), null);
});

test("Full results: the served civil-law notice shows in a bordered notice, a Country result removes it, and none without the code", async () => {
  const text = "Le droit civil local peut déterminer ce qui compose la succession.";
  const served = (notices: unknown[]) => ({ ...availablePreview, presented: { ...availablePreview.presented!, notices } }) as typeof availablePreview;
  const withNotice = served([{ code: "disclaimer", text: "d" }, { code: "civil_law", text }]);
  for (const gate of [true, false]) {
    await act(() => { root.render(<Available messages={en} locale="en" kase={hanafiCase()} preview={withNotice} back={null} gate={gate} download={() => Promise.resolve({ kind: "failed" } as never)} />); });
    await settle();
    const shown = container.querySelectorAll("[data-notice=civil_law]");
    assert.equal(shown.length, 1, `gate ${gate}`);
    assert.equal(shown[0].textContent, text);
    assert.ok(shown[0].className.includes("border-current/60") && shown[0].className.includes("p-3"));
    assert.equal(shown[0].querySelector("button"), null);
  }
  const country = served([{ code: "disclaimer", text: "d" }, { code: "country_notice", text: "Country." }]);
  for (const preview of [country, served([{ code: "disclaimer", text: "d" }])]) {
    await act(() => { root.render(<Available messages={en} locale="en" kase={hanafiCase()} preview={preview} back={null} gate download={() => Promise.resolve({ kind: "failed" } as never)} />); });
    await settle();
    assert.equal(container.querySelector("[data-notice=civil_law]"), null);
  }
});

test("Full results: a refused result shows its served civil-law notice once, and none without it", async () => {
  const pinned = previewFixture("Hanbali wife and son with an estate");
  const answer = pinned.response as { basis: object; presented: Record<string, unknown> };
  const served = (notices: unknown[]) => ({
    status: "unavailable", madhab: null, reason: "invalid_family", revision: 3,
    basis: { ...answer.basis, madhab: null },
    presented: {
      ...answer.presented, state: "refused", comparison_outcome: null, school_line: null, rows: [], rounding: null, unallocated: null, evidence: [], table: null,
      notices, refusals: [{ school: "hanbali", reason: "invalid_family", text: "This family cannot be calculated." }],
    },
  });
  caseBody = { ...(pinned.case as object), madhab: null, revision: 3 };
  previewBody = served([{ code: "disclaimer", text: "d" }, { code: "civil_law", text: "Ask a local lawyer." }]);
  await act(async () => { root.render(<ResultsView messages={en} locale="en" />); });
  await settle();
  const shown = container.querySelectorAll("[data-notice=civil_law]");
  assert.equal(shown.length, 1);
  assert.equal(shown[0].textContent, "Ask a local lawyer.");
  previewBody = served([{ code: "disclaimer", text: "d" }]);
  await act(async () => { root.render(<ResultsView key="again" messages={en} locale="en" />); });
  await settle();
  assert.equal(container.querySelector("[data-notice=civil_law]"), null);
});

test("Full results: the choose-school screen shows the served civil-law notice once", async () => {
  const served = (fixture.response as { presented: { notices: { code: string; text: string }[] } }).presented.notices.find((n) => n.code === "civil_law")!.text;
  assert.ok(served);
  await act(async () => { root.render(<ResultsView messages={en} locale="en" />); });
  await settle();
  assert.ok(container.querySelector("[data-school-choice]"));
  const shown = container.querySelectorAll("[data-notice=civil_law]");
  assert.equal(shown.length, 1);
  assert.equal(shown[0].textContent, served);
});

test("Full results: a compare all-four-agreement result shows the civil-law notice once and keeps the agreement line", async () => {
  const agree = previewFixture("Agree: wife, son and daughter in every school");
  const presented = (agree.response as { presented: { school_line: { text: string }; notices: { code: string; text: string }[] } }).presented;
  const served = presented.notices.find((n) => n.code === "civil_law")!.text;
  const preview = parseServedPreview(agree.response) as Parameters<typeof Available>[0]["preview"];
  await act(() => { root.render(<Available messages={en} locale="en" kase={parseCase({ case: agree.case })!} preview={preview} back={null} gate download={() => Promise.resolve({ kind: "failed" } as never)} />); });
  await settle();
  const shown = container.querySelectorAll("[data-notice=civil_law]");
  assert.equal(shown.length, 1);
  assert.equal(shown[0].textContent, served);
  assert.ok(container.textContent?.includes(presented.school_line.text));
});

test("Full results: an unreviewed Locale shows the Beta pill and note on a refused result and on the choose-school screen", async () => {
  const config = (localeConfig as Record<string, { review: string }>).en;
  const real = config.review;
  config.review = "pending";
  const beta = { code: "locale_beta", text: "Served Beta note" };
  const check = (state: string) => {
    const shown = container.querySelectorAll("[data-notice=locale_beta]");
    assert.equal(shown.length, 1, state);
    assert.equal(shown[0].querySelector("[data-badge-beta]")?.textContent, (terms as Record<string, Record<string, string>>).en["basis.beta"], state);
    assert.ok(shown[0].textContent?.includes("Served Beta note"), state);
    assert.equal(shown[0].querySelector("button"), null, state);
  };
  try {
    const pinned = previewFixture("Hanbali wife and son with an estate");
    const answer = pinned.response as { basis: object; presented: Record<string, unknown> };
    caseBody = { ...(pinned.case as object), madhab: null, revision: 3 };
    previewBody = {
      status: "unavailable", madhab: null, reason: "invalid_family", revision: 3,
      basis: { ...answer.basis, madhab: null },
      presented: {
        ...answer.presented, state: "refused", comparison_outcome: null, school_line: null, rows: [], rounding: null, unallocated: null, evidence: [], table: null,
        notices: [{ code: "disclaimer", text: "d" }, beta], refusals: [{ school: "hanbali", reason: "invalid_family", text: "This family cannot be calculated." }],
      },
    };
    await act(async () => { root.render(<ResultsView messages={en} locale="en" />); });
    await settle();
    check("refused");
    caseBody = null;
    const response = structuredClone(fixture.response) as { presented: { notices: unknown[] } };
    response.presented.notices.push(beta);
    previewBody = response;
    await act(async () => { root.render(<ResultsView key="choose" messages={en} locale="en" />); });
    await settle();
    assert.ok(container.querySelector("[data-school-choice]"));
    check("choose");
  } finally { config.review = real; }
});
