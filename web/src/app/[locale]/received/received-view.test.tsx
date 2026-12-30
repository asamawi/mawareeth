import { test } from "node:test";
import assert from "node:assert/strict";
import { act } from "react";
import { createRoot } from "react-dom/client";
import { installDom, teardownDom } from "@/test/dom";
import { messages } from "@/i18n/messages";
import { terms } from "@/i18n/terms.generated";
import { withNotices } from "@/test/notices";
import { legacyPreviewFixtures, previewFixture } from "@/test/preview-fixtures";
import { ReceivedView } from "./received-view";
test("received fragment accepts only digits and foreign or revoked invites show unavailable", async () => {
  for (const hash of ["7", "7x", "-1", "1?token=secret"]) {
    const dom = installDom(`http://localhost/en/received/#${hash}`);
    document.cookie = "csrftoken=test";
    const urls: string[] = [];
    globalThis.fetch = async (url) => { urls.push(String(url)); return Response.json({}, { status: 404 }); };
    const node = document.createElement("div"); document.body.append(node);
    const root = createRoot(node);
    try {
      await act(async () => { root.render(<ReceivedView messages={messages.en} locale="en" />); });
      await act(async () => { await new Promise((resolve) => setTimeout(resolve, 20)); });
      assert.ok(node.textContent?.includes(messages.en.shared.unavailable));
      assert.deepEqual(urls, hash === "7" ? ["/api/v1/received/7/view/"] : []);
    } finally { await act(async () => root.unmount()); await teardownDom(dom); }
  }
});

const SERVED = previewFixture("Hanbali wife and son with an estate");
const AVAILABLE = SERVED.response;

test("available received results are read-only and Download uses the received report endpoint", async () => {
  const dom = installDom("http://localhost/en/received/#7");
  document.cookie = "csrftoken=test";
  const calls: { url: string; method: string }[] = [];
  globalThis.fetch = async (url, init) => {
    calls.push({ url: String(url), method: init?.method ?? "GET" });
    if (String(url).endsWith("/report/")) return new Response(null, { status: 503 });
    return Response.json({ status: "available", owner: "Owner", case: { id: "invite-7", started_at: "2026-11-01", madhab: "hanbali", deceased: { gender: "male", estate: "8000" }, heirs: SERVED.case.heirs }, preview: AVAILABLE });
  };
  const node = document.createElement("div"); document.body.append(node);
  const root = createRoot(node);
  try {
    await act(async () => root.render(<ReceivedView messages={messages.en} locale="en" />));
    await act(async () => { await new Promise((resolve) => setTimeout(resolve, 20)); });
    assert.ok(node.querySelector("#results-shares"), "available results render");
    // Every number on screen is the server's presented string: share, amount, kirat and the School line.
    const shown = node.textContent ?? "";
    for (const text of ["SAR1,000.00", "SAR7,000.00", "1/8", "87.5%", "12.5%", "3.00", "21.00"]) assert.ok(shown.includes(text), text);
    assert.ok(shown.includes("Same result in all four Sunni schools"), "the School line is the presented one");
    assert.ok(node.querySelector('bdi[lang="ar"][dir="rtl"]'), "the Arabic original relationship is rendered");
    assert.ok(node.textContent?.includes(messages.en.shared.banner));
    const buttons = Array.from(node.querySelectorAll("button"));
    assert.ok(!buttons.some((button) => button.textContent === messages.en.results.save || button.textContent === messages.en.results.shareAction));
    assert.equal(node.querySelector("dialog"), null);
    const download = buttons.find((button) => button.textContent?.includes(messages.en.results.pdfDownload));
    assert.ok(download);
    await act(async () => download.click());
    assert.deepEqual(calls, [
      { url: "/api/v1/received/7/view/", method: "POST" },
      { url: "/api/v1/received/7/report/", method: "POST" },
    ]);
    await act(async () => {
      history.replaceState(null, "", "/en/received/#8");
      window.dispatchEvent(new Event("hashchange"));
    });
    assert.ok(calls.some((call) => call.url === "/api/v1/received/8/view/"));
  } finally { await act(async () => root.unmount()); await teardownDom(dom); }
});

test("the calculation steps show the presented table's totals: awl, radd with a spouse and correction", async () => {
  for (const title of [
    "Husband and two sisters need awl",
    "Hanafi wife, mother and daughter need radd with a spouse",
    "Hanbali wife and three sons need correction",
  ]) {
    const served = previewFixture(title);
    const body = previewFixture(title, legacyPreviewFixtures).response as { proof: { steps: { step: string; value: number }[] } };
    const dom = installDom("http://localhost/en/received/#9");
    document.cookie = "csrftoken=test";
    globalThis.fetch = async () => Response.json({ status: "available", owner: "Owner", case: { id: "invite-9", started_at: "2026-11-01", madhab: served.case.madhab, deceased: served.case.deceased, heirs: served.case.heirs.map((heir) => ({ ...heir, name: heir.name ?? heir.id })) }, preview: served.response });
    const node = document.createElement("div"); document.body.append(node);
    const root = createRoot(node);
    try {
      await act(async () => root.render(<ReceivedView messages={messages.en} locale="en" />));
      await act(async () => { await new Promise((resolve) => setTimeout(resolve, 20)); });
      const steps = Array.from(node.querySelectorAll("#results-steps ~ ol li, section[aria-labelledby='results-steps'] li"));
      // Each step line ends with the engine proof's own value for that step (the served body no longer carries it).
      for (const step of body.proof.steps) {
        assert.ok(steps.some((item) => item.querySelector("bdi")?.textContent === String(step.value)), `${title}: ${step.step} ${step.value}`);
      }
    } finally { await act(async () => root.unmount()); await teardownDom(dom); }
  }
});
const UPDATE = {
  pinned: { preset_id: "zz", preset_version: "2026-01-01", version_label: "January 1, 2026" },
  newer: { preset_id: "zz", preset_version: "2026-06-01", version_label: "June 1, 2026" },
};

test("a received pinned case shows the newer-version note for information only", async () => {
  const dom = installDom("http://localhost/en/received/#7");
  document.cookie = "csrftoken=test";
  const unavailable = { status: "unavailable", madhab: null, reason: "preset_unavailable", presented: null,
    basis: { ...(AVAILABLE as { basis: Record<string, unknown> }).basis, madhab: null, country: { preset_id: "zz", preset_version: "2026-01-01" } }, country_update: UPDATE };
  globalThis.fetch = async () => Response.json({ status: "available", owner: "Owner", case: { id: "invite-7", started_at: "2026-11-01", madhab: null, deceased: { gender: "male", estate: "8000" }, heirs: SERVED.case.heirs }, preview: unavailable });
  const node = document.createElement("div"); document.body.append(node);
  const root = createRoot(node);
  try {
    await act(async () => root.render(withNotices(<ReceivedView messages={messages.en} locale="en" />)));
    await act(async () => { await new Promise((resolve) => setTimeout(resolve, 20)); });
    const shown = node.textContent ?? "";
    assert.ok(shown.includes("A newer version of this country law exists") && shown.includes("June 1, 2026"), shown);
    assert.ok(shown.includes(messages.en.interview.countryLawGone));
    assert.equal(shown.split(terms.en["notice.disclaimer"]).length - 1, 1, "exactly one catalog disclaimer");
    assert.equal(node.querySelector("button"), null);
  } finally { await act(async () => root.unmount()); await teardownDom(dom); }
});

test("a received pinned not_ready answer still shows the newer-version note", async () => {
  const dom = installDom("http://localhost/en/received/#7");
  document.cookie = "csrftoken=test";
  globalThis.fetch = async () => Response.json({ status: "available", owner: "Owner", case: { id: "invite-7", started_at: "2026-11-01", madhab: null, deceased: { gender: "male", estate: "8000" }, heirs: SERVED.case.heirs }, preview: { status: "not_ready", country_update: UPDATE } });
  const node = document.createElement("div"); document.body.append(node);
  const root = createRoot(node);
  try {
    await act(async () => root.render(<ReceivedView messages={messages.en} locale="en" />));
    await act(async () => { await new Promise((resolve) => setTimeout(resolve, 20)); });
    const shown = node.textContent ?? "";
    assert.ok(shown.includes("A newer version of this country law exists") && shown.includes("June 1, 2026"), shown);
    assert.equal(node.querySelector("button"), null);
  } finally { await act(async () => root.unmount()); await teardownDom(dom); }
});

test("a received case that needs Country facts shows the refusal sentence and Contact us, with no controls or shares", async () => {
  const dom = installDom("http://localhost/en/received/#7");
  document.cookie = "csrftoken=test";
  const pin = { kind: "country", preset_id: "zz", preset_version: "2026-01-01" };
  const base = AVAILABLE as { basis: Record<string, unknown>; presented: Record<string, unknown> };
  const refused = {
    status: "unavailable", madhab: null, reason: "facts_required",
    basis: { ...base.basis, madhab: null, country: { preset_id: "zz", preset_version: "2026-01-01" } },
    presented: {
      ...base.presented, basis: pin, state: "refused", comparison_outcome: null, school_line: null, rows: [], rounding: null, unallocated: null, evidence: [], table: null,
      notices: [{ code: "disclaimer", text: "d" }],
      refusals: [{ school: "hanbali", reason: "facts_required", text: "This country's law needs a few answers about this family before shares can be shown." }],
    },
    country_facts: ["pregnancy", "killing", "mixed_religion", "unknown_death_order"].map((question) => ({ question, person: null, options: [true, false], value: null })),
  };
  globalThis.fetch = async () => Response.json({ status: "available", owner: "Owner", case: { id: "invite-7", started_at: "2026-11-01", madhab: null, deceased: { gender: "male", estate: "8000" }, heirs: SERVED.case.heirs }, preview: refused });
  const node = document.createElement("div"); document.body.append(node);
  const root = createRoot(node);
  try {
    await act(async () => root.render(<ReceivedView messages={messages.en} locale="en" />));
    await act(async () => { await new Promise((resolve) => setTimeout(resolve, 20)); });
    assert.ok(node.querySelector("[role=alert]")?.textContent?.includes("needs a few answers"));
    assert.equal(node.querySelectorAll("[data-notice=disclaimer]").length, 1);
    assert.equal(node.querySelector("[data-notice=disclaimer]")?.textContent, "d");
    assert.equal(node.querySelector("[data-notice=country_notice]"), null);
    assert.equal(node.querySelector("input, fieldset, [data-country-facts], button, li, table"), null);
    const contact = Array.from(node.querySelectorAll("a")).find((a) => a.getAttribute("href") === "/en/contact/");
    assert.equal(contact?.textContent, messages.en.interview.contactHelp);
  } finally { await act(async () => root.unmount()); await teardownDom(dom); }
});

test("a received refused Country result shows its served notice once", async () => {
  const dom = installDom("http://localhost/en/received/#7");
  document.cookie = "csrftoken=test";
  const pin = { kind: "country", preset_id: "zz", preset_version: "2026-01-01" };
  const base = AVAILABLE as { basis: Record<string, unknown>; presented: Record<string, unknown> };
  const refused = {
    status: "unavailable", madhab: null, reason: "facts_required",
    basis: { ...base.basis, madhab: null, country: { preset_id: "zz", preset_version: "2026-01-01" } },
    presented: {
      ...base.presented, basis: pin, state: "refused", comparison_outcome: null, school_line: null, rows: [], rounding: null, unallocated: null, evidence: [], table: null,
      notices: [{ code: "disclaimer", text: "d" }, { code: "country_notice", text: "Lebanese notice." }],
      refusals: [{ school: "hanbali", reason: "facts_required", text: "This country's law needs a few answers about this family before shares can be shown." }],
    },
    country_facts: ["pregnancy", "killing", "mixed_religion", "unknown_death_order"].map((question) => ({ question, person: null, options: [true, false], value: null })),
  };
  globalThis.fetch = async () => Response.json({ status: "available", owner: "Owner", case: { id: "invite-7", started_at: "2026-11-01", madhab: null, deceased: { gender: "male", estate: "8000" }, heirs: SERVED.case.heirs }, preview: refused });
  const node = document.createElement("div"); document.body.append(node);
  const root = createRoot(node);
  try {
    await act(async () => root.render(<ReceivedView messages={messages.en} locale="en" />));
    await act(async () => { await new Promise((resolve) => setTimeout(resolve, 20)); });
    assert.equal(node.querySelectorAll("[data-notice=country_notice]").length, 1);
    assert.equal(node.querySelector("[data-notice=country_notice]")?.textContent, "Lebanese notice.");
  } finally { await act(async () => root.unmount()); await teardownDom(dom); }
});

test("a received refused result shows its served civil-law notice once, and none without it", async () => {
  for (const served of [true, false]) {
  const dom = installDom("http://localhost/en/received/#7");
  document.cookie = "csrftoken=test";
  const base = AVAILABLE as { basis: Record<string, unknown>; presented: Record<string, unknown> };
  const refused = {
    status: "unavailable", madhab: null, reason: "invalid_family",
    basis: { ...base.basis, madhab: null },
    presented: {
      ...base.presented, state: "refused", comparison_outcome: null, school_line: null, rows: [], rounding: null, unallocated: null, evidence: [], table: null,
      notices: served ? [{ code: "disclaimer", text: "d" }, { code: "civil_law", text: "Ask a local lawyer." }] : [{ code: "disclaimer", text: "d" }],
      refusals: [{ school: "hanbali", reason: "invalid_family", text: "This family cannot be calculated." }],
    },
  };
  globalThis.fetch = async () => Response.json({ status: "available", owner: "Owner", case: { id: "invite-7", started_at: "2026-11-01", madhab: null, deceased: { gender: "male", estate: "8000" }, heirs: SERVED.case.heirs }, preview: refused });
  const node = document.createElement("div"); document.body.append(node);
  const root = createRoot(node);
  try {
    await act(async () => root.render(<ReceivedView messages={messages.en} locale="en" />));
    await act(async () => { await new Promise((resolve) => setTimeout(resolve, 20)); });
    assert.equal(node.querySelectorAll("[data-notice=civil_law]").length, served ? 1 : 0);
    if (served) assert.equal(node.querySelector("[data-notice=civil_law]")?.textContent, "Ask a local lawyer.");
  } finally { await act(async () => root.unmount()); await teardownDom(dom); }
  }
});
