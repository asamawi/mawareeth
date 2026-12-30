import { test } from "node:test";
import assert from "node:assert/strict";
import { createRoot } from "react-dom/client";
import { act } from "react";
import { installDom, teardownDom } from "@/test/dom";

async function settle() {
  await act(async () => {
    await new Promise<void>((resolve) => { setTimeout(resolve, 20); });
  });
}

// viewShare POSTs to /api/v1/shares/view/; use 500 so it returns "failed" (not "unavailable"),
// which means forgetToken() is NOT called and the sessionStorage value survives the render.
function viewShareFailedResp() {
  return new Response("{}", { status: 500, headers: { "Content-Type": "application/json" } });
}

const { SharedView } = await import("./shared-view.tsx");

test("hash token moves to sessionStorage and replaceState removes the hash", async () => {
  const dom = installDom("http://localhost/en/shared/#tok123");
  document.cookie = "csrftoken=test-csrf-token";

  const replaceStateCalls: string[] = [];
  const origReplaceState = window.history.replaceState.bind(window.history);
  window.history.replaceState = (_state: unknown, _title: unknown, url?: string | URL | null) => {
    if (url) replaceStateCalls.push(String(url));
    return origReplaceState(_state, String(_title), url);
  };

  (globalThis as Record<string, unknown>).fetch = (_input: RequestInfo | URL, _init?: RequestInit): Promise<Response> => {
    return Promise.resolve(viewShareFailedResp());
  };

  const container = document.createElement("div");
  document.body.appendChild(container);
  const root = createRoot(container);

  try {
    const allMessages = (await import("@/i18n/messages")).messages["en"];
    await act(() => {
      root.render(<SharedView messages={allMessages} locale="en" />);
    });
    await settle();

    assert.strictEqual(sessionStorage.getItem("mawareeth.share-token"), "tok123", "token should be in sessionStorage");
    assert.ok(replaceStateCalls.some((u) => !u.includes("#")), "replaceState should have been called with a hash-free URL");
  } finally {
    await act(async () => { root.unmount(); });
    container.remove();
    await teardownDom(dom);
  }
});

test("sessionStorage fallback: token read from storage, viewShare called with the token", async () => {
  const dom = installDom("http://localhost/en/shared/");
  document.cookie = "csrftoken=test-csrf-token";
  sessionStorage.setItem("mawareeth.share-token", "tok456");

  const postBodies: string[] = [];
  (globalThis as Record<string, unknown>).fetch = (_input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
    if (init?.method === "POST") postBodies.push(String(init?.body ?? ""));
    return Promise.resolve(viewShareFailedResp());
  };

  const replaceStateCalls: string[] = [];
  const origReplaceState = window.history.replaceState.bind(window.history);
  window.history.replaceState = (_state: unknown, _title: unknown, url?: string | URL | null) => {
    if (url) replaceStateCalls.push(String(url));
    return origReplaceState(_state, String(_title), url);
  };

  const container = document.createElement("div");
  document.body.appendChild(container);
  const root = createRoot(container);

  try {
    const allMessages = (await import("@/i18n/messages")).messages["en"];
    await act(() => {
      root.render(<SharedView messages={allMessages} locale="en" />);
    });
    await settle();

    assert.ok(postBodies.some((b) => b.includes("tok456")), `viewShare POST body should include the stored token; bodies: ${JSON.stringify(postBodies)}`);
    // No replaceState with a hash (there was no hash to remove)
    assert.ok(!replaceStateCalls.some((u) => u.includes("#")), "replaceState should not add a hash when reading from storage");
  } finally {
    await act(async () => { root.unmount(); });
    container.remove();
    await teardownDom(dom);
  }
});

const { previewFixture } = await import("@/test/preview-fixtures");
const { terms } = await import("@/i18n/terms.generated");
const { withNotices } = await import("@/test/notices");
const fixture = previewFixture("Grandfather and brother under Hanafi");

async function renderShared(respond: () => Response, locale = "en") {
  const dom = installDom(`http://localhost/${locale}/shared/#tok789`);
  document.cookie = "csrftoken=test-csrf-token";
  (globalThis as Record<string, unknown>).fetch = () => Promise.resolve(respond());
  const container = document.createElement("div");
  document.body.appendChild(container);
  const root = createRoot(container);
  const all = (await import("@/i18n/messages")).messages[locale as "en"];
  await act(() => { root.render(withNotices(<SharedView messages={all} locale={locale} />, locale)); });
  await settle();
  return {
    container,
    all,
    done: async () => { await act(async () => { root.unmount(); }); container.remove(); await teardownDom(dom); },
  };
}
const ok = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
const buttonNames = (container: HTMLElement) => [...container.querySelectorAll("button")].map((b) => b.textContent ?? "");

test("a shared case shows the read-only banner first, with its tokens, and no edit controls", async () => {
  const view = await renderShared(() => ok({ status: "ok", visibility: "private", case: fixture.case, preview: fixture.response }));
  try {
    assert.ok(view.container.querySelector("#results-family"), "family shown");
    const first = view.container.firstElementChild!.firstElementChild!;
    assert.equal(first.getAttribute("role"), "note");
    assert.equal(first.getAttribute("data-component"), "shared-case-banner");
    for (const token of ["bg-accent-soft", "border", "border-accent", "rounded-node", "p-3"]) assert.ok(first.classList.contains(token), token);
    assert.ok(first.textContent!.startsWith(view.all.shared.readOnly));
    assert.ok(first.textContent!.includes(view.all.shared.banner));
    assert.ok(view.container.textContent!.includes(view.all.shared.privateBadge));
    const names = buttonNames(view.container);
    for (const word of ["Save", "Share", "WhatsApp", "Rename", "Open"]) assert.ok(!names.some((n) => n.includes(word) && !n.includes("PDF")), `${word} control: ${names.join("|")}`);
    assert.ok(!/Country|version/i.test(first.textContent!));
  } finally { await view.done(); }
});

test("a shared compare case shows the read-only banner and the agreement line, with no Country text", async () => {
  const compareFixture = {
    ...fixture,
    response: {
      ...(fixture.response as Record<string, unknown>),
      presented: {
        ...((fixture.response as { presented: Record<string, unknown> }).presented),
        basis: { kind: "compare" },
        comparison_outcome: "agreement",
        school_line: { code: "same_in_all_schools", text: "Same result in all four Sunni schools" },
      },
    },
  };
  const view = await renderShared(() => ok({ status: "ok", visibility: "private", case: compareFixture.case, preview: compareFixture.response }));
  try {
    const banner = view.container.querySelector("[data-component=shared-case-banner]")!;
    assert.equal(view.container.firstElementChild!.firstElementChild, banner);
    assert.equal(banner.getAttribute("role"), "note");
    assert.ok(banner.textContent!.startsWith(view.all.shared.readOnly));
    assert.ok(view.container.textContent!.includes("Same result in all four Sunni schools"));
    assert.ok(!/Country|version/i.test(banner.textContent!));
    const names = buttonNames(view.container);
    for (const word of ["Save", "Share", "WhatsApp", "Rename", "Open"]) assert.ok(!names.some((n) => n.includes(word)), `${word} control: ${names.join("|")}`);
  } finally { await view.done(); }
});

test("a shared case whose preview is not available shows the banner then the error alert and no family", async () => {
  const unavailable = {
    status: "not_ready",
  };
  const view = await renderShared(() => ok({ status: "ok", visibility: "private", case: fixture.case, preview: unavailable }));
  try {
    const banner = view.container.querySelector("[data-component=shared-case-banner]")!;
    assert.equal(view.container.firstElementChild!.firstElementChild, banner);
    assert.ok(banner.textContent!.startsWith(view.all.shared.readOnly));
    assert.equal(view.container.querySelector('[role="alert"]')?.textContent, view.all.shared.error);
    assert.equal(view.container.querySelector("#results-family"), null);
    for (const selector of ["#results-shares", "#results-steps", "li", "table", "dl"]) {
      assert.equal(view.container.querySelector(selector), null, `${selector} must not render`);
    }
    for (const heir of fixture.case.heirs) {
      assert.ok(!view.container.textContent!.includes(view.all.interview.relationships[heir.relationship as keyof typeof view.all.interview.relationships] ?? " "), `heir relationship shown: ${heir.relationship}`);
    }
  } finally { await view.done(); }
});

test("unavailable, sign-in and failed shared states render no banner and no family", async () => {
  for (const [status, body] of [[404, {}], [403, { code: "sign_in_required" }], [500, {}]] as const) {
    const view = await renderShared(() => ok(body, status));
    try {
      assert.equal(view.container.querySelector("[data-component=shared-case-banner]"), null, String(status));
      assert.equal(view.container.querySelector("#results-family"), null, String(status));
      if (status === 404) assert.equal(view.container.textContent, view.all.shared.unavailable);
    } finally { await view.done(); }
  }
});
const UPDATE = {
  pinned: { preset_id: "zz", preset_version: "2026-01-01", version_label: "January 1, 2026" },
  newer: { preset_id: "zz", preset_version: "2026-06-01", version_label: "June 1, 2026" },
};

test("a shared pinned case adds the unavailable pin and the newer-version note to the banner, with no recalculate control", async () => {
  const unavailable = { status: "unavailable", madhab: null, reason: "preset_unavailable", presented: null,
    basis: { ...(fixture.response as { basis: Record<string, unknown> }).basis, madhab: null, country: { preset_id: "zz", preset_version: "2026-01-01" } }, country_update: UPDATE };
  const view = await renderShared(() => ok({ status: "ok", visibility: "private", case: fixture.case, preview: unavailable }));
  try {
    const banner = view.container.querySelector("[data-component=shared-case-banner]")!;
    assert.ok(banner.textContent!.includes("January 1, 2026"), banner.textContent!);
    assert.ok(banner.textContent!.includes("A newer version of this country law exists"));
    assert.ok(banner.textContent!.includes("June 1, 2026"));
    assert.equal(view.container.querySelector("[role=alert] p")?.textContent, view.all.interview.countryLawGone);
    assert.equal(view.container.textContent!.split(terms.en["notice.disclaimer"]).length - 1, 1, "exactly one catalog disclaimer");
    assert.equal(view.container.querySelector("button"), null, "no button at all");
  } finally { await view.done(); }
});

test("a shared case that needs Country facts shows the refusal sentence and no controls, shares or buttons", async () => {
  const facts = ["pregnancy", "killing", "mixed_religion", "unknown_death_order"].map((question) => ({ question, person: null, options: [true, false], value: null }));
  const answer = previewFixture("Hanbali wife and son with an estate").response as { presented: Record<string, unknown> };
  const presented = {
    ...answer.presented, basis: { kind: "country", preset_id: "zz", preset_version: "2026-01-01" }, state: "refused", comparison_outcome: null, school_line: null, rows: [],
    rounding: null, unallocated: null, evidence: [], table: null, notices: [{ code: "disclaimer", text: "d" }],
    refusals: [{ school: "hanbali", reason: "facts_required", text: "This country's law needs a few answers about this family before shares can be shown." }],
  };
  const unavailable = { status: "unavailable", madhab: null, reason: "facts_required", presented,
    basis: { ...(previewFixture("Hanbali wife and son with an estate").response as { basis: Record<string, unknown> }).basis, madhab: null, country: { preset_id: "zz", preset_version: "2026-01-01" } }, country_update: UPDATE, country_facts: facts };
  const view = await renderShared(() => ok({ status: "ok", visibility: "private", case: fixture.case, preview: unavailable }));
  try {
    assert.ok(view.container.querySelector("[role=alert]")?.textContent?.includes("needs a few answers"));
    assert.equal(view.container.querySelector("input, fieldset, [data-country-facts], button, li, table"), null, "no controls and no shares");
    const contact = [...view.container.querySelectorAll("a")].find((a) => a.getAttribute("href") === "/en/contact/");
    assert.equal(contact?.textContent, view.all.interview.contactHelp, "Contact us stays");
  } finally { await view.done(); }
});

test("a shared refused Country result shows its served notice once, and none without it", async () => {
  const answer = previewFixture("Hanbali wife and son with an estate").response as { presented: Record<string, unknown>; basis: Record<string, unknown> };
  const refused = (notices: unknown[]) => ({
    status: "unavailable", madhab: null, reason: "facts_required",
    basis: { ...answer.basis, madhab: null, country: { preset_id: "zz", preset_version: "2026-01-01" } },
    presented: {
      ...answer.presented, basis: { kind: "country", preset_id: "zz", preset_version: "2026-01-01" }, state: "refused", comparison_outcome: null, school_line: null, rows: [],
      rounding: null, unallocated: null, evidence: [], table: null, notices,
      refusals: [{ school: "hanbali", reason: "facts_required", text: "This country's law needs a few answers about this family before shares can be shown." }],
    },
  });
  const withNotice = await renderShared(() => ok({ status: "ok", visibility: "private", case: fixture.case, preview: refused([{ code: "disclaimer", text: "d" }, { code: "country_notice", text: "Lebanese notice." }]) }));
  try {
    const shown = withNotice.container.querySelectorAll("[data-notice=country_notice]");
    assert.equal(shown.length, 1);
    assert.equal(shown[0].textContent, "Lebanese notice.");
    assert.ok(shown[0].className.includes("border-current/60") && shown[0].className.includes("rounded-[6px]"));
  } finally { await withNotice.done(); }
  const without = await renderShared(() => ok({ status: "ok", visibility: "private", case: fixture.case, preview: refused([{ code: "disclaimer", text: "d" }]) }));
  try {
    assert.equal(without.container.querySelector("[data-notice=country_notice]"), null);
    assert.equal(without.container.querySelectorAll("[data-notice=disclaimer]").length, 1);
    assert.equal(without.container.querySelector("[data-notice=disclaimer]")?.textContent, "d");
  } finally { await without.done(); }
});

test("a shared refused result shows its served civil-law notice once, and none without it", async () => {
  const answer = previewFixture("Hanbali wife and son with an estate").response as { presented: Record<string, unknown>; basis: Record<string, unknown> };
  const refused = (notices: unknown[]) => ({
    status: "unavailable", madhab: null, reason: "invalid_family",
    basis: { ...answer.basis, madhab: null },
    presented: {
      ...answer.presented, state: "refused", comparison_outcome: null, school_line: null, rows: [],
      rounding: null, unallocated: null, evidence: [], table: null, notices,
      refusals: [{ school: "hanbali", reason: "invalid_family", text: "This family cannot be calculated." }],
    },
  });
  const withNotice = await renderShared(() => ok({ status: "ok", visibility: "private", case: fixture.case, preview: refused([{ code: "disclaimer", text: "d" }, { code: "civil_law", text: "Ask a local lawyer." }]) }));
  try {
    const shown = withNotice.container.querySelectorAll("[data-notice=civil_law]");
    assert.equal(shown.length, 1);
    assert.equal(shown[0].textContent, "Ask a local lawyer.");
    assert.ok(shown[0].className.includes("border-current/60") && shown[0].className.includes("rounded-[6px]"));
  } finally { await withNotice.done(); }
  const without = await renderShared(() => ok({ status: "ok", visibility: "private", case: fixture.case, preview: refused([{ code: "disclaimer", text: "d" }]) }));
  try {
    assert.equal(without.container.querySelector("[data-notice=civil_law]"), null);
  } finally { await without.done(); }
});
