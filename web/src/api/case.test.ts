import assert from "node:assert/strict";
import { afterEach, test } from "node:test";

import { locales, messages } from "../i18n/messages.ts";
import { mixedRefusalFixture, previewFixture } from "../test/preview-fixtures.ts";
import {
  addHeir,
  addHeirs,
  countryPin,
  fetchCase,
  fetchCountryChoices,
  fetchCaseOrExpired,
  EXPIRED,
  fetchPreview,
  markDeceased,
  unmarkDeceased,
  noHeirOptions,
  parseCase,
  hasUnsavedChanges,
  savedBehind,
  hasEntries,
  isPreviewReason,
  parseHeirOptions,
  currencyFault,
  parsePreview,
  parseServedPreview,
  parseQuestions,
  MADHAB_IDS,
  readCsrfToken,
  removeHeir,
  restoreCase,
  saveDeceased,
  setAnswer,
  setOffset,
  dismissBequestPrompt,
  setBasis,
  setMadhab,
  startCase,
  updateHeir,
} from "./case.ts";

const realFetch = globalThis.fetch;

type Call = { url: unknown; init?: RequestInit };

function stubFetch(answer: (call: Call) => Promise<Response>): Call[] {
  const calls: Call[] = [];
  globalThis.fetch = ((url: unknown, init?: RequestInit) => {
    const call = { url, init };
    calls.push(call);
    return answer(call);
  }) as typeof fetch;
  return calls;
}

afterEach(() => {
  globalThis.fetch = realFetch;
});

const CASE = { id: "abc123", revision: 4, started_at: "2026-11-06T10:00:00Z", madhab: null, deceased: null, heirs: [], heir_options: { blocked: [], invalid: {}, room: {} }, deaths: [], persons: [], edges: [], placement: {} };
const signal = () => new AbortController().signal;
const withToken = { cookie: () => "other=1; csrftoken=tok%3D1" };
const header = (call: Call, name: string) => (call.init?.headers as Record<string, string>)[name];

test("readCsrfToken finds the cookie among others and decodes it", () => {
  assert.equal(readCsrfToken("a=1; csrftoken=abc%2B; b=2"), "abc+");
  assert.equal(readCsrfToken("a=1"), undefined);
});

test("fetchCase returns the case, or null when there is none", async () => {
  stubFetch(async () => Response.json({ case: CASE }));
  assert.deepEqual(await fetchCase(signal()), CASE);
  stubFetch(async () => Response.json({ case: null }));
  assert.equal(await fetchCase(signal()), null);
});

test("fetchCaseOrExpired tells the expired code from no case, and fetchCase reads both as null", async () => {
  globalThis.fetch = async () => Response.json({ case: null, code: "expired" });
  assert.equal(await fetchCaseOrExpired(signal()), EXPIRED);
  assert.equal(await fetchCase(signal()), null);
  globalThis.fetch = async () => Response.json({ case: null });
  assert.equal(await fetchCaseOrExpired(signal()), null);
});

test("fetchCase rejects on a server error or a bad body", async () => {
  stubFetch(async () => new Response("", { status: 500 }));
  await assert.rejects(fetchCase(signal()));
  stubFetch(async () => Response.json({ nope: true }));
  await assert.rejects(fetchCase(signal()));
});

test("parseCase preserves edit_options on heirs and falls back to noHeirOptions() for malformed ones", () => {
  const validEditOptions = { blocked: [], invalid: { father: "second_father" }, room: {} };
  const caseWithEditOptions = {
    case: {
      ...CASE,
      heirs: [
        { id: "h1", relationship: "son", gender: "male", name: null, edit_options: validEditOptions },
        { id: "h2", relationship: "daughter", gender: "female", name: null, edit_options: { blocked: ["bad_value"], invalid: {}, room: {} } },
        { id: "h3", relationship: "mother", gender: "female", name: null },
      ],
    },
  };
  const parsed = parseCase(caseWithEditOptions);
  assert.ok(parsed !== null);
  assert.deepEqual(parsed!.heirs[0].edit_options, validEditOptions);
  // Malformed edit_options (bad blocked value) reads as noHeirOptions().
  assert.deepEqual(parsed!.heirs[1].edit_options, noHeirOptions());
  // Missing edit_options reads as noHeirOptions().
  assert.deepEqual(parsed!.heirs[2].edit_options, noHeirOptions());
});

test("a hung read rejects at the timeout", async () => {
  stubFetch(
    ({ init }) =>
      new Promise((_resolve, reject) => {
        init?.signal?.addEventListener("abort", () =>
          reject(new DOMException("aborted", "AbortError")),
        );
      }),
  );
  await assert.rejects(fetchCase(signal(), { timeoutMs: 10 }));
});

test("startCase sends the CSRF token and returns the started case", async () => {
  const calls = stubFetch(async () => Response.json({ case: CASE }, { status: 201 }));
  assert.deepEqual(await startCase(signal(), withToken), { kind: "started", case: CASE });
  assert.equal(calls.length, 1);
  assert.equal(calls[0].url, "/api/v1/case/");
  assert.equal(calls[0].init?.method, "POST");
  assert.equal(header(calls[0], "X-CSRFToken"), "tok=1");
  assert.equal(calls[0].init?.body, "{}");
});

test("startCase asks to replace only when told to", async () => {
  const calls = stubFetch(async () => Response.json({ case: CASE }, { status: 201 }));
  await startCase(signal(), { ...withToken, replace: true });
  assert.equal(calls[0].init?.body, '{"replace":true}');
});

test("startCase probes the session first when there is no CSRF cookie", async () => {
  let cookie = "";
  const calls = stubFetch(async ({ url }) => {
    if (url === "/api/v1/session/") {
      cookie = "csrftoken=issued";
      return Response.json({ authenticated: false });
    }
    return Response.json({ case: CASE }, { status: 201 });
  });
  const result = await startCase(signal(), { cookie: () => cookie });
  assert.equal(result.kind, "started");
  assert.deepEqual(
    calls.map((call) => call.url),
    ["/api/v1/session/", "/api/v1/case/"],
  );
  assert.equal(header(calls[1], "X-CSRFToken"), "issued");
});

test("startCase reports an existing case on 409 and throttling on 429", async () => {
  stubFetch(async () => Response.json({ case: CASE }, { status: 409 }));
  assert.deepEqual(await startCase(signal(), withToken), { kind: "exists", case: CASE });
  stubFetch(async () => Response.json({ detail: "slow" }, { status: 429 }));
  assert.deepEqual(await startCase(signal(), withToken), { kind: "throttled" });
});

const failures: Record<string, () => Promise<Response>> = {
  "a network failure": async () => {
    throw new TypeError("fetch failed");
  },
  "a CSRF rejection": async () => new Response("{}", { status: 403 }),
  "a server error": async () => new Response("", { status: 503 }),
  "an unexpected body": async () => Response.json({ case: 5 }, { status: 201 }),
};

for (const [name, answer] of Object.entries(failures)) {
  test(`${name} reports failed after exactly one attempt`, async () => {
    const calls = stubFetch(answer);
    assert.deepEqual(await startCase(signal(), withToken), { kind: "failed" });
    assert.equal(calls.length, 1);
  });
}

test("a hung API reports failed at the timeout", async () => {
  stubFetch(
    ({ init }) =>
      new Promise((_resolve, reject) => {
        init?.signal?.addEventListener("abort", () =>
          reject(new DOMException("aborted", "AbortError")),
        );
      }),
  );
  assert.deepEqual(await startCase(signal(), { ...withToken, timeoutMs: 10 }), { kind: "failed" });
});

function strings(value: unknown, path: string): [string, string][] {
  if (typeof value === "string") return [[path, value]];
  return Object.entries(value as Record<string, unknown>).flatMap(([key, inner]) =>
    strings(inner, `${path}.${key}`),
  );
}

test("every locale has its own interview text", () => {
  const byLocale = locales.map((locale) => new Map(strings(messages[locale].interview, "interview")));
  for (const path of byLocale[0].keys()) {
    const texts = byLocale.map((map) => map.get(path));
    assert.ok(texts.every((text) => typeof text === "string" && text.length > 0), path);
    // Strings that are only placeholders and punctuation, such as "{label} ({order})",
    // have nothing to translate and may match across locales.
    const translatable = /\p{L}/u.test(String(texts[0]).replace(/\{[^}]*\}/g, ""));
    for (let i = 0; translatable && i < locales.length; i++) {
      for (let j = i + 1; j < locales.length; j++) {
        // The spec deliberately uses the same Zoom status sentence in English and French.
        // German and Spanish use the word "Zoom" too.
        if (path === "interview.treeZoomStatus" && ["en", "fr", "de", "es"].includes(locales[i]) && ["en", "fr", "de", "es"].includes(locales[j])) {
          assert.equal(byLocale[i].get(path), "Zoom {percent}");
          assert.equal(byLocale[j].get(path), "Zoom {percent}");
          continue;
        }
        // "Parents" is the same word in English and French.
        if (path === "interview.addGroupParents" && locales[i] === "en" && locales[j] === "fr") {
          assert.equal(byLocale[i].get(path), byLocale[j].get(path));
          continue;
        }
        // "Name (optional)" and the numbered heir "{heir} {n}" are written the same in English and German.
        if ((path === "interview.heirNameLabel" || path === "interview.heirNumbered") && locales[i] === "en" && locales[j] === "de") {
          const literal = path === "interview.heirNameLabel" ? "Name (optional)" : "{heir} {n}";
          assert.equal(byLocale[i].get(path), literal);
          assert.equal(byLocale[j].get(path), literal);
          continue;
        }
        // Spanish writes the numbered heir "{heir} {n}" as English and German do.
        if (path === "interview.heirNumbered" && locales[j] === "es" && ["en", "de"].includes(locales[i])) {
          assert.equal(byLocale[i].get(path), "{heir} {n}");
          assert.equal(byLocale[j].get(path), "{heir} {n}");
          continue;
        }
        // Chinese writes the numbered heir "{heir} {n}" as English, German, Spanish and Italian do.
        if (path === "interview.heirNumbered" && locales[j] === "zh" && ["en", "de", "es", "it"].includes(locales[i])) {
          assert.equal(byLocale[i].get(path), "{heir} {n}");
          assert.equal(byLocale[j].get(path), "{heir} {n}");
          continue;
        }
        // "No" is the same word in English and Spanish.
        if ((path === "interview.relativesNo" || path === "interview.countryFacts.no") && locales[i] === "en" && locales[j] === "es") {
          assert.equal(byLocale[i].get(path), "No");
          assert.equal(byLocale[j].get(path), "No");
          continue;
        }
        // Italian writes "Zoom {percent}" as English, French, German and Spanish do.
        if (path === "interview.treeZoomStatus" && locales[j] === "it" && ["en", "fr", "de", "es"].includes(locales[i])) {
          assert.equal(byLocale[i].get(path), "Zoom {percent}");
          assert.equal(byLocale[j].get(path), "Zoom {percent}");
          continue;
        }
        // Italian writes the numbered heir "{heir} {n}" as English, German and Spanish do.
        if (path === "interview.heirNumbered" && locales[j] === "it" && ["en", "de", "es"].includes(locales[i])) {
          assert.equal(byLocale[i].get(path), "{heir} {n}");
          assert.equal(byLocale[j].get(path), "{heir} {n}");
          continue;
        }
        // "No" is the same word in English, Spanish and Italian.
        if ((path === "interview.relativesNo" || path === "interview.countryFacts.no") && locales[j] === "it" && ["en", "es"].includes(locales[i])) {
          assert.equal(byLocale[i].get(path), "No");
          assert.equal(byLocale[j].get(path), "No");
          continue;
        }
        // Italian writes "Beta" as English, German, Indonesian, Malay, Turkish and Spanish do.
        if (path === "interview.countryLawBeta" && locales[j] === "it" && ["en", "de", "id", "ms", "tr", "es"].includes(locales[i])) {
          assert.equal(byLocale[i].get(path), "Beta");
          assert.equal(byLocale[j].get(path), "Beta");
          continue;
        }
        // Spanish and Italian use the same words for the father and the mother.
        const parent = path === "interview.relationships.father" ? "Padre" : path === "interview.relationships.mother" ? "Madre" : null;
        if (parent && locales[i] === "es" && locales[j] === "it") {
          assert.equal(byLocale[i].get(path), parent);
          assert.equal(byLocale[j].get(path), parent);
          continue;
        }
        // "de" is the same word in French and Spanish.
        if (path === "interview.previewOf" && locales[i] === "fr" && locales[j] === "es") {
          assert.equal(byLocale[i].get(path), "{heir} de {deceased}");
          assert.equal(byLocale[j].get(path), "{heir} de {deceased}");
          continue;
        }
        // Spanish writes "Beta" as English, German, Indonesian, Malay and Turkish do.
        if (path === "interview.countryLawBeta" && locales[j] === "es" && ["en", "de", "id", "ms", "tr"].includes(locales[i])) {
          assert.equal(byLocale[i].get(path), "Beta");
          assert.equal(byLocale[j].get(path), "Beta");
          continue;
        }
        // German writes "Beta" as English, Indonesian, Malay and Turkish do.
        if (path === "interview.countryLawBeta" && (locales[i] === "de" || locales[j] === "de")
          && ["en", "id", "ms", "tr"].includes(locales[i] === "de" ? locales[j] : locales[i])) {
          assert.equal(byLocale[i].get(path), "Beta");
          assert.equal(byLocale[j].get(path), "Beta");
          continue;
        }
        // Indonesian and Malay share short common words ("Ya", "Tidak", "Batal", "Pasangan"). Their distinctness
        // is asserted as a whole below and on the confirmed fiqh terms in locale-distinct.test.ts.
        const pair = new Set([locales[i], locales[j]]);
        if (pair.has("id") && pair.has("ms")) continue;
        // The School names and "Beta" and "Sunni" are the same proper names in English, Indonesian and Malay.
        if (/^interview\.(madhabs\.(hanafi|maliki|hanbali)\.name|countryLawBeta|countryFacts\.sect\.sunni)$/.test(path)
          && pair.has("en") && (pair.has("id") || pair.has("ms"))) {
          assert.equal(byLocale[i].get(path), byLocale[j].get(path));
          continue;
        }
        // Turkish spells Hanafi, Hanbali and Sunni its own way (Hanefi, Hanbeli, Sünni) and shares only "Beta" and
        // "Maliki" with English, Indonesian and Malay. Pairs are tested as sets, so the order of locales never matters.
        if (/^interview\.(madhabs\.maliki\.name|countryLawBeta)$/.test(path)
          && pair.has("tr") && (pair.has("en") || pair.has("id") || pair.has("ms"))) {
          assert.equal(byLocale[i].get(path), byLocale[j].get(path));
          continue;
        }
        assert.notEqual(byLocale[i].get(path), byLocale[j].get(path), `${path} [${locales[i]} vs ${locales[j]}]`);
      }
    }
  }
  const idText = byLocale[locales.indexOf("id")], msText = byLocale[locales.indexOf("ms")];
  const wording = [...idText.keys()].filter((path) => /\p{L}/u.test(String(idText.get(path)).replace(/\{[^}]*\}/g, "")));
  const shared = wording.filter((path) => idText.get(path) === msText.get(path));
  assert.ok(shared.length < wording.length / 4, `id and ms share ${shared.length} of ${wording.length} interview strings`);
  assert.ok(byLocale[0].has("interview.madhabs.hanbali.name"));
  for (const key of ["treeHeading", "treeDeceased", "treeNoShare", "treeFit", "treeZoomStatus", "addRelativesHeading", "addGroupSpouse", "addGroupParents", "addGroupChildren", "addGroupSiblings", "addRelative", "conflictNotice"]) {
    assert.ok(byLocale[0].has(`interview.${key}`), key);
  }
  assert.deepEqual(
    byLocale.map((map) => [...map.keys()].sort()),
    byLocale.map(() => [...byLocale[0].keys()].sort()),
  );
});

test("every madhab has a name and a description in every locale", () => {
  for (const locale of locales) {
    assert.deepEqual(Object.keys(messages[locale].interview.madhabs), [...MADHAB_IDS]);
  }
});

test("parseCase reads a missing or unknown madhab as none and keeps a known one", async () => {
  for (const [madhab, expected] of [
    [undefined, null],
    ["zaydi", null],
    [4, null],
    ["jafari", "jafari"],
  ] as const) {
    stubFetch(async () => Response.json({ case: { ...CASE, madhab } }));
    assert.equal((await fetchCase(signal()))?.madhab, expected, String(madhab));
  }
});

test("setMadhab patches with the CSRF token, the school and the case id", async () => {
  const chosen = { ...CASE, madhab: "hanafi" };
  const calls = stubFetch(async () => Response.json({ case: chosen }));
  assert.deepEqual(await setMadhab(signal(), "hanafi", "abc123", 4, withToken), {
    kind: "updated",
    case: chosen,
  });
  assert.equal(calls.length, 1);
  assert.equal(calls[0].init?.method, "PATCH");
  assert.equal(header(calls[0], "X-CSRFToken"), "tok=1");
  assert.deepEqual(JSON.parse(String(calls[0].init?.body)), { madhab: "hanafi", case_id: "abc123", expected_revision: 4 });
});

test("setMadhab maps 404, 409 and 429", async () => {
  stubFetch(async () => Response.json({ detail: "x" }, { status: 404 }));
  assert.deepEqual(await setMadhab(signal(), "hanafi", "abc123", 4, withToken), { kind: "gone" });
  stubFetch(async () => Response.json({ case: CASE }, { status: 409 }));
  assert.deepEqual(await setMadhab(signal(), "hanafi", "abc123", 4, withToken), {
    kind: "replaced",
    case: { ...CASE, madhab: null },
  });
  stubFetch(async () => Response.json({ detail: "slow" }, { status: 429 }));
  assert.deepEqual(await setMadhab(signal(), "hanafi", "abc123", 4, withToken), { kind: "throttled" });
});

test("setMadhab probes the session first when there is no CSRF cookie", async () => {
  let cookie = "";
  const calls = stubFetch(async ({ url }) => {
    if (url === "/api/v1/session/") {
      cookie = "csrftoken=issued";
      return Response.json({ authenticated: false });
    }
    return Response.json({ case: CASE });
  });
  assert.equal((await setMadhab(signal(), "maliki", "abc123", 4, { cookie: () => cookie })).kind, "updated");
  assert.deepEqual(calls.map((call) => call.url), ["/api/v1/session/", "/api/v1/case/"]);
});

for (const [name, answer] of Object.entries(failures)) {
  test(`setMadhab: ${name} reports failed after exactly one attempt`, async () => {
    const calls = stubFetch(answer);
    assert.deepEqual(await setMadhab(signal(), "hanafi", "abc123", 4, withToken), { kind: "failed" });
    assert.equal(calls.length, 1);
  });
}

test("a hung PATCH reports failed at the timeout", async () => {
  stubFetch(
    ({ init }) =>
      new Promise((_resolve, reject) => {
        init?.signal?.addEventListener("abort", () =>
          reject(new DOMException("aborted", "AbortError")),
        );
      }),
  );
  assert.deepEqual(await setMadhab(signal(), "hanafi", "abc123", 4, { ...withToken, timeoutMs: 10 }), { kind: "failed" });
});

const FULL_CASE = {
  ...CASE,
  madhab: "hanafi",
  deceased: { gender: "male", estate: "1250.5" },
  heirs: [{ id: "h1", relationship: "son", gender: "male", name: null, edit_options: noHeirOptions() }],
};

test("parseCase reads deceased and heirs, and tolerates the older shape", async () => {
  stubFetch(async () => Response.json({ case: { ...FULL_CASE, deaths: [{ unknown: true }] } }));
  assert.deepEqual(await fetchCase(signal()), FULL_CASE);
  stubFetch(async () => Response.json({ case: { id: "a", started_at: "t" } }));
  assert.deepEqual(await fetchCase(signal()), {
    id: "a",
    revision: null,
    started_at: "t",
    madhab: null,
    deceased: null,
    heirs: [],
    heir_options: { blocked: [], invalid: {}, room: {} },
    deaths: [],
    persons: [],
    edges: [],
    placement: {},
  });
  stubFetch(async () =>
    Response.json({
      case: {
        ...CASE,
        deceased: { gender: "other", estate: "5" },
        heirs: [
          { id: "h1", relationship: "cousin", gender: "male", name: null },
          { id: 2, relationship: "son", gender: "male", name: null },
          "text",
          { id: "h3", relationship: "wife", gender: "female", name: 5 },
        ],
      },
    }),
  );
  const tolerated = await fetchCase(signal());
  assert.equal(tolerated?.deceased, null);
  assert.deepEqual(tolerated?.heirs, [{ id: "h3", relationship: "wife", gender: "female", name: null, edit_options: noHeirOptions() }]);
});

test("saveDeceased puts the fields and the case id to its own URL", async () => {
  const calls = stubFetch(async () => Response.json({ case: FULL_CASE }));
  const result = await saveDeceased(signal(), "abc123", 4, { gender: "male", estate: "5" }, withToken);
  assert.deepEqual(result, { kind: "saved", case: FULL_CASE });
  assert.equal(calls.length, 1);
  assert.equal(calls[0].url, "/api/v1/case/deceased/");
  assert.equal(calls[0].init?.method, "PUT");
  assert.equal(header(calls[0], "X-CSRFToken"), "tok=1");
  assert.deepEqual(JSON.parse(String(calls[0].init?.body)), { gender: "male", estate: "5", case_id: "abc123", expected_revision: 4 });
});

test("addHeir posts, updateHeir puts and removeHeir deletes, each with the case id", async () => {
  const calls = stubFetch(async () => Response.json({ case: FULL_CASE }, { status: 201 }));
  await addHeir(signal(), "abc123", 4, { relationship: "son", name: "A" }, withToken);
  await updateHeir(signal(), "abc123", 4, "h 1", { relationship: "wife", name: null }, withToken);
  await removeHeir(signal(), "abc123", 4, "h1", false, withToken);
  assert.deepEqual(
    calls.map((call) => [call.init?.method, call.url]),
    [
      ["POST", "/api/v1/case/heirs/"],
      ["PUT", "/api/v1/case/heirs/h%201/"],
      ["DELETE", "/api/v1/case/heirs/h1/?case_id=abc123&expected_revision=4"],
    ],
  );
  assert.deepEqual(JSON.parse(String(calls[0].init?.body)), { relationship: "son", name: "A", case_id: "abc123", expected_revision: 4 });
  assert.deepEqual(JSON.parse(String(calls[1].init?.body)), { relationship: "wife", name: null, case_id: "abc123", expected_revision: 4 });
  assert.equal(calls[2].init?.body, undefined, "a DELETE body may be dropped on the way, so there is none");
});

test("bulk add sends one revision-checked POST of unnamed rows to the active layer", async () => {
  for (const layer of [undefined, "h1"]) {
    const calls = stubFetch(async () => Response.json({ case: FULL_CASE }, { status: 201 }));
    const result = await addHeirs(signal(), "abc123", 4, "daughter", 4, layer, withToken);
    assert.deepEqual(result, { kind: "saved", case: FULL_CASE });
    assert.equal(calls.length, 1);
    assert.equal(calls[0].url, "/api/v1/case/heirs/bulk/");
    assert.equal(calls[0].init?.method, "POST");
    assert.equal(header(calls[0], "X-CSRFToken"), "tok=1");
    assert.deepEqual(JSON.parse(String(calls[0].init?.body)), {
      case_id: "abc123", expected_revision: 4, ...(layer ? { layer } : {}),
      heirs: Array(4).fill({ relationship: "daughter", name: null }),
    });
  }
});

test("bulk add maps capacity and the lowest indexed refusal, and rejects malformed bodies", async () => {
  const send = () => addHeirs(signal(), "abc123", 4, "father", 12, undefined, withToken);
  for (const [status, body, expected] of [
    [400, { error: "over_capacity" }, { kind: "invalid", errors: { heirs: "limit" } }],
    [400, { error: "invalid_input", errors: { "10": { heirs: "limit" }, "2": { relationship: "second_father" } } },
      { kind: "invalid", errors: { relationship: "second_father" } }],
    [404, { case: null }, { kind: "gone" }],
    [404, { case: FULL_CASE }, { kind: "missing", case: FULL_CASE }],
    [409, { case: FULL_CASE }, { kind: "replaced", case: FULL_CASE }],
    [429, {}, { kind: "throttled" }],
    [201, {}, { kind: "failed" }],
    [409, {}, { kind: "failed" }],
  ] as const) {
    stubFetch(async () => Response.json(body, { status }));
    assert.deepEqual(await send(), expected);
  }
  for (const errors of [null, [], {}, { relationship: "invalid" }, { "1": {} }, { "0": { name: 5 } }]) {
    stubFetch(async () => Response.json({ error: "invalid_input", errors }, { status: 400 }));
    assert.deepEqual(await send(), { kind: "failed" });
  }
});

test("parseCase keeps a plain-object snapshot opaque and drops anything else", () => {
  const snapshot = { madhab: "hanbali", heirs: [{ id: "h1" }] };
  assert.deepEqual(parseCase({ case: { ...CASE, snapshot } })?.snapshot, snapshot);
  for (const bad of [null, [], "x", 5]) {
    assert.equal("snapshot" in (parseCase({ case: { ...CASE, snapshot: bad } }) ?? {}), false);
  }
  assert.equal("snapshot" in (parseCase({ case: CASE }) ?? {}), false);
});

test("restoreCase posts the snapshot at the revision and maps its outcomes", async () => {
  const snapshot = { madhab: "hanbali", heirs: [] };
  const calls = stubFetch(async () => Response.json({ case: FULL_CASE }));
  assert.deepEqual(await restoreCase(signal(), "abc123", 7, snapshot, withToken), { kind: "saved", case: FULL_CASE });
  assert.equal(calls[0].url, "/api/v1/case/restore/");
  assert.equal(calls[0].init?.method, "POST");
  assert.equal(header(calls[0], "X-CSRFToken"), "tok=1");
  const body = JSON.parse(String(calls[0].init?.body));
  assert.equal(body.case_id, "abc123");
  assert.equal(body.expected_revision, 7);
  assert.equal("snapshot" in body, false);
  // The snapshot is sent gzipped+base64; decoding it must give back the exact snapshot.
  const bytes = Uint8Array.from(atob(body.snapshot_gz), (c) => c.charCodeAt(0));
  const decoded = await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"))).text();
  assert.deepEqual(JSON.parse(decoded), snapshot);
  const send = () => restoreCase(signal(), "abc123", 7, snapshot, withToken);
  for (const [status, body, expected] of [
    [409, { error: "conflict", case: FULL_CASE }, { kind: "replaced", case: FULL_CASE }],
    [404, { case: null }, { kind: "gone" }],
    [400, { error: "invalid_snapshot" }, { kind: "failed" }],
    [400, { error: "invalid_revision" }, { kind: "failed" }],
    [429, {}, { kind: "throttled" }],
    [200, {}, { kind: "failed" }],
  ] as const) {
    stubFetch(async () => Response.json(body, { status }));
    assert.deepEqual(await send(), expected);
  }
  stubFetch(async () => {
    throw new TypeError("fetch failed");
  });
  assert.deepEqual(await send(), { kind: "failed" });
});

test("restoreCase falls back to a plain snapshot when CompressionStream is unavailable", async () => {
  const snapshot = { madhab: "hanafi", heirs: [] };
  const Original = globalThis.CompressionStream;
  // Simulate a runtime without CompressionStream: gzipBase64 throws, and restoreCase must still send.
  (globalThis as { CompressionStream: unknown }).CompressionStream = undefined;
  try {
    const calls = stubFetch(async () => Response.json({ case: FULL_CASE }));
    assert.deepEqual(await restoreCase(signal(), "abc123", 7, snapshot, withToken), { kind: "saved", case: FULL_CASE });
    const body = JSON.parse(String(calls[0].init?.body));
    assert.deepEqual(body.snapshot, snapshot, "the plain snapshot is sent when compression is unavailable");
    assert.equal("snapshot_gz" in body, false);
  } finally {
    (globalThis as { CompressionStream: unknown }).CompressionStream = Original;
  }
});

test("confirmed removal uses the impact revision and validates a cascade response", async () => {
  const impact = { persons: ["h2"], estates: [2] };
  const cascade = { error: "cascade_unconfirmed", impact, case: FULL_CASE };
  const calls = stubFetch(async () => Response.json(cascade, { status: 409 }));
  const remove = () => removeHeir(signal(), "abc123", 5, "h1", true, withToken);
  assert.deepEqual(await remove(), { kind: "cascade", impact, case: FULL_CASE });
  assert.match(String(calls[0].url), /expected_revision=5&confirm_cascade=true$/);
  for (const bad of [{ persons: [1], estates: [] }, { persons: [], estates: ["2"] }, null]) {
    stubFetch(async () => Response.json({ ...cascade, impact: bad }, { status: 409 }));
    assert.deepEqual(await remove(), { kind: "failed" });
  }
});

test("an edit refused as lineage_locked reads as an invalid answer with text in every locale", async () => {
  stubFetch(async () => Response.json({ errors: { relationship: "lineage_locked" } }, { status: 400 }));
  assert.deepEqual(
    await updateHeir(signal(), "abc123", 4, "h1", { relationship: "daughter", name: null }, withToken),
    { kind: "invalid", errors: { relationship: "lineage_locked" } },
  );
  for (const locale of locales) {
    assert.ok(messages[locale].interview.fieldErrors.relationship.lineage_locked, locale);
  }
});

test("answer writes map 400, 404, 409 and 429", async () => {
  const send = () => addHeir(signal(), "abc123", 4, { relationship: "son", name: null }, withToken);
  stubFetch(async () => Response.json({ errors: { name: "too_long", x: 5 } }, { status: 400 }));
  assert.deepEqual(await send(), { kind: "invalid", errors: { name: "too_long" } });
  stubFetch(async () => Response.json({ detail: "bad" }, { status: 400 }));
  assert.deepEqual(await send(), { kind: "failed" }, "a 400 with no field errors is a failure");
  stubFetch(async () => Response.json({ detail: "x", case: null }, { status: 404 }));
  assert.deepEqual(await send(), { kind: "gone" });
  stubFetch(async () => Response.json({ detail: "x", case: FULL_CASE }, { status: 404 }));
  assert.deepEqual(await send(), { kind: "missing", case: FULL_CASE });
  stubFetch(async () => Response.json({ detail: "x", case: FULL_CASE }, { status: 409 }));
  assert.deepEqual(await send(), { kind: "replaced", case: FULL_CASE });
  stubFetch(async () => Response.json({ detail: "slow" }, { status: 429 }));
  assert.deepEqual(await send(), { kind: "throttled" });
  stubFetch(async () => new Response("", { status: 403 }));
  assert.deepEqual(await send(), { kind: "failed" });
});

test("answer writes make exactly one attempt and report failure", async () => {
  const calls = stubFetch(async () => {
    throw new TypeError("fetch failed");
  });
  assert.deepEqual(await removeHeir(signal(), "abc123", 4, "h1", false, withToken), { kind: "failed" });
  assert.equal(calls.length, 1);
  stubFetch(
    ({ init }) =>
      new Promise((_resolve, reject) => {
        init?.signal?.addEventListener("abort", () => reject(new DOMException("aborted", "AbortError")));
      }),
  );
  assert.deepEqual(
    await saveDeceased(signal(), "abc123", 4, { gender: "male", estate: null }, { ...withToken, timeoutMs: 10 }),
    { kind: "failed" },
  );
});

test("startCase names the case being replaced, and only when replacing", async () => {
  const calls = stubFetch(async () => Response.json({ case: CASE }, { status: 201 }));
  await startCase(signal(), { ...withToken, replace: true, caseId: "abc123" });
  await startCase(signal(), { ...withToken, caseId: "abc123" });
  await startCase(signal(), { ...withToken, replace: true });
  assert.deepEqual(JSON.parse(String(calls[0].init?.body)), { replace: true, case_id: "abc123" });
  assert.deepEqual(JSON.parse(String(calls[1].init?.body)), {});
  assert.deepEqual(JSON.parse(String(calls[2].init?.body)), { replace: true });
});

test("parseCase drops an estate that is not a stored amount, so it never renders as NaN", async () => {
  for (const [estate, expected] of [
    ["NaN", null], ["1e5", null], ["007", null], ["-5", null], ["1.2345", null], ["1.234", "1.234"], ["", null],
    ["1234567890123456", null], ["0.50", "0.50"], ["7", "7"], ["999999999999999.99", "999999999999999.99"],
  ] as const) {
    stubFetch(async () => Response.json({ case: { ...CASE, deceased: { gender: "male", estate } } }));
    assert.equal((await fetchCase(signal()))?.deceased?.estate, expected, estate);
  }
});

const SERVED = previewFixture("Hanbali wife and son with an estate").response as Record<string, unknown>;
const AVAILABLE = SERVED as { status: string; madhab: string; basis: Record<string, unknown>; presented: Record<string, unknown> };
const BASIS = AVAILABLE.basis as { madhab: string; gender: string; estate: string | null; heirs: { id: string; relationship: string }[] };
const LEGACY = {
  shares: [{ heir_id: "h1", numerator: 1, denominator: 8, blocked: false, amount: "1000.00" }],
  unallocated: null,
  proof: null,
  table: null,
};

test("fetchPreview makes one read with the case id and returns the typed preview", async () => {
  const calls = stubFetch(async () => Response.json(SERVED));
  assert.deepEqual(await fetchPreview(signal(), "a b"), { kind: "preview", preview: SERVED });
  assert.equal((SERVED.presented as { version: number }).version, 7);
  assert.equal(calls.length, 1);
  assert.equal(calls[0].url, "/api/v1/case/preview/?case_id=a%20b");
  assert.equal(calls[0].init?.method, undefined);
  assert.equal(header(calls[0], "X-CSRFToken"), undefined);
  assert.equal(header(calls[0], "Accept-Language"), undefined);
});

test("the case revision the server sends beside every preview is read, a School choice included", async () => {
  // The schools differ here, so the answer is the School choice: its strict shape must not see the revision.
  const titles = ["Hanbali wife and son with an estate", "Differ: grandfather and full brother", "Refusal: Malikiyya makes the schools differ"];
  const statuses = [];
  for (const title of titles) {
    const served = previewFixture(title).response as Record<string, unknown>;
    stubFetch(async () => Response.json({ ...served, revision: 7 }));
    const result = await fetchPreview(signal(), "abc");
    assert.ok(result.kind === "preview", title);
    assert.equal(result.revision, 7, title);
    statuses.push(result.preview.status);
  }
  assert.deepEqual(statuses, ["available", "choose_school", "choose_school"]);
});

test("an answer with no valid PresentedResult for its status and heirs is a failure, never numbers", async () => {
  const presented = SERVED.presented as Record<string, unknown>;
  const bad: unknown[] = [
    (({ presented: _kept, ...bare }) => bare)(SERVED),
    { ...SERVED, presented: { ...presented, version: 2 } },
    { ...SERVED, presented: { ...presented, state: "refused" } },
    { ...SERVED, presented: { ...presented, rows: (presented.rows as unknown[]).slice(1) } },
    { ...SERVED, presented: { ...presented, table: { columns: [{ code: "base" }], rows: [] } } },
  ];
  for (const body of bad) {
    stubFetch(async () => Response.json(body));
    assert.deepEqual(await fetchPreview(signal(), "abc"), { kind: "failed" });
  }
  // Without its PresentedResult a body is nothing: there is no legacy shape to fall back to.
  const { presented: _kept, ...bare } = SERVED;
  assert.equal(parsePreview(bare), null);
});

test("fetchPreview asks for the page's language, so labels follow the page and not the browser", async () => {
  const calls = stubFetch(async () => Response.json(SERVED));
  await fetchPreview(signal(), "abc", { locale: "ar" });
  assert.equal(header(calls[0], "Accept-Language"), "ar");
});

test("fetchPreview marks a read from the results page, and only then", async () => {
  const calls = stubFetch(async () => Response.json(SERVED));
  await fetchPreview(signal(), "abc", { view: "results" });
  await fetchPreview(signal(), "abc");
  assert.equal(calls[0].url, "/api/v1/case/preview/?case_id=abc&view=results");
  assert.equal(calls[1].url, "/api/v1/case/preview/?case_id=abc");
});

test("fetchPreview reads each status", async () => {
  const refused = previewFixture("Jafari is not supported").response;
  const cases: [number, unknown, unknown][] = [
    [200, { status: "not_ready" }, { kind: "preview", preview: { status: "not_ready" } }],
    [200, refused, { kind: "preview", preview: refused }],
    [429, { detail: "x" }, { kind: "throttled" }],
    [404, { detail: "x", case: null }, { kind: "gone" }],
    [409, { detail: "x", case: CASE }, { kind: "replaced" }],
    [500, { detail: "x" }, { kind: "failed" }],
    [503, { detail: "x" }, { kind: "failed" }],
  ];
  for (const [status, body, expected] of cases) {
    stubFetch(async () => Response.json(body, { status }));
    assert.deepEqual(await fetchPreview(signal(), "abc"), expected, String(status));
  }
});

test("fetchPreview never throws: a network error, bad JSON or a bad body is a failure", async () => {
  stubFetch(async () => {
    throw new TypeError("network");
  });
  assert.deepEqual(await fetchPreview(signal(), "abc"), { kind: "failed" });
  stubFetch(async () => new Response("not json"));
  assert.deepEqual(await fetchPreview(signal(), "abc"), { kind: "failed" });
  stubFetch(async () => Response.json({ status: "available" }));
  assert.deepEqual(await fetchPreview(signal(), "abc"), { kind: "failed" });
});

test("a hung preview fails at the timeout, and an aborted one fails at once", async () => {
  const hang = ({ init }: Call) =>
    new Promise<Response>((_resolve, reject) => {
      init?.signal?.addEventListener("abort", () => reject(new DOMException("aborted", "AbortError")));
    });
  stubFetch(hang);
  assert.deepEqual(await fetchPreview(signal(), "abc", { timeoutMs: 10 }), { kind: "failed" });
  const own = new AbortController();
  stubFetch(hang);
  const pending = fetchPreview(own.signal, "abc", { timeoutMs: 60_000 });
  own.abort();
  assert.deepEqual(await pending, { kind: "failed" });
});

test("parsePreview rejects anything but the exact shape", () => {
  assert.deepEqual(parsePreview(AVAILABLE), AVAILABLE);
  const presented = AVAILABLE.presented;
  const bad: unknown[] = [
    null,
    "x",
    {},
    { status: "other", madhab: "hanbali" },
    { ...AVAILABLE, madhab: "zaydi" },
    { ...AVAILABLE, madhab: undefined },
    { ...AVAILABLE, madhab: null },
    { ...AVAILABLE, agreement: "all" },
    { ...AVAILABLE, agreement: "some" },
    { ...AVAILABLE, basis: undefined },
    { ...AVAILABLE, basis: { ...BASIS, madhab: "zaydi" } },
    { ...AVAILABLE, basis: { ...BASIS, gender: "x" } },
    { ...AVAILABLE, basis: { ...BASIS, estate: "1,5" } },
    { ...AVAILABLE, basis: { ...BASIS, heirs: [{ id: "a1", relationship: "cousin" }] } },
    { ...AVAILABLE, basis: { ...BASIS, heirs: [{ id: 1, relationship: "wife" }] } },
    // every answer carries its PresentedResult, and nothing else
    { ...AVAILABLE, presented: undefined },
    { ...AVAILABLE, presented: { ...presented, rows: (presented.rows as unknown[]).slice(1) } },
    { ...AVAILABLE, extra: true },
    // the legacy fields are no longer part of the shape
    ...Object.entries(LEGACY).map(([key, value]) => ({ ...AVAILABLE, [key]: value })),
    { ...AVAILABLE, ...LEGACY },
    { status: "unavailable", madhab: "jafari", reason: "", basis: BASIS, presented },
    { status: "unavailable", madhab: "jafari", reason: 5, basis: BASIS, presented },
    { status: "unavailable", madhab: "jafari", reason: "made_up", presented },
    { status: "unavailable", madhab: "jafari", basis: BASIS, presented },
    { status: "unavailable", madhab: "jafari", reason: "made_up", basis: BASIS },
  ];
  for (const body of bad) assert.equal(parsePreview(body), null, JSON.stringify(body));
  assert.deepEqual(parsePreview({ ...AVAILABLE, basis: { ...BASIS, estate: null } })?.status, "available");
});

test("an older body with the legacy fields, or a School choice carrying its schools, is a failure", async () => {
  const choice = previewFixture("Differ: grandfather and full brother").response as Record<string, unknown>;
  assert.equal(parsePreview(choice)?.status, "choose_school");
  const schools = Object.fromEntries(["hanafi", "maliki", "shafii", "hanbali"].map((id) => [id, { status: "unavailable", madhab: id, reason: "made_up", basis: choice.basis }]));
  const old = [{ ...choice, schools }, { ...AVAILABLE, ...LEGACY }];
  for (const body of old) {
    assert.equal(parsePreview(body), null);
    stubFetch(async () => Response.json(body));
    assert.deepEqual(await fetchPreview(signal(), "abc"), { kind: "failed" });
  }
  const bare = { ...choice };
  delete bare.presented;
  assert.equal(parsePreview(bare), null);
  assert.equal(parsePreview({ ...choice, rules: "x" }), null);
});

test("presented rows are matched to the people of the Basis, a repeated row being the person it repeats", () => {
  const layered = previewFixture("Layered two under hanafi").response as { basis: { deaths: { heirs: { id: string; same_as?: string }[] }[] }; presented: { rows: unknown[] } };
  assert.equal(parsePreview(layered)?.status, "available");
  assert.ok(layered.basis.deaths.some((death) => death.heirs.some((row) => row.same_as)));
  assert.equal(parsePreview({ ...layered, presented: { ...layered.presented, rows: layered.presented.rows.slice(1) } }), null);
});

test("layered previews keep strict death records in the Basis", () => {
  const layered = previewFixture("Layered two under hanafi").response as { basis: { deaths: Record<string, unknown>[] } };
  const [death] = layered.basis.deaths;
  const heirs = death.heirs as Record<string, unknown>[];
  const malformed: unknown[] = [
    null, {}, [], [null], [death, death, death],
    [{ ...death, heir_id: 1 }],
    [{ ...death, order: "2" }],
    [{ ...death, order: 3 }],
    [{ ...death, extra: true }],
    [{ ...death, heirs: null }],
    [{ ...death, heirs: [null] }],
    [{ ...death, heirs: [{ id: "b", relationship: "cousin" }] }],
    [{ ...death, heirs: [{ id: 1, relationship: "son" }] }],
    ...[null, 1, ""].map((same_as) => [{ ...death, heirs: [{ ...heirs[0], same_as }] }]),
    [{ ...death, heirs: [{ ...heirs[0], extra: true }] }],
  ];
  for (const deaths of malformed) {
    assert.equal(parsePreview({ ...layered, basis: { ...layered.basis, deaths } }), null, JSON.stringify(deaths));
  }
});

test("every locale has the preview text", () => {
  for (const locale of locales) {
    const text = messages[locale].interview;
    assert.ok(text.previewSchool.includes("{school}"), locale);
    for (const key of ["previewHeading", "previewPrompt", "previewWaiting", "previewUpdated", "previewUnavailable", "previewFailed", "previewThrottled", "previewGone", "previewExpired", "previewRetry"] as const) {
      assert.ok(text[key].length > 0, `${locale} ${key}`);
    }
  }
});

test("heir_options is read strictly: anything malformed reads as nothing hidden", async () => {
  const good = { blocked: ["brother", "sister"], invalid: { father: "second_father" }, room: {} };
  stubFetch(async () => Response.json({ case: { ...CASE, heir_options: good } }));
  assert.deepEqual((await fetchCase(signal()))?.heir_options, good);
  const bad: unknown[] = [
    null,
    "brother",
    [],
    {},
    { blocked: "brother", invalid: {}, room: {} },
    { blocked: ["cousin"], invalid: {}, room: {} },
    { blocked: [1], invalid: {}, room: {} },
    { blocked: ["brother"] },
    { blocked: ["brother"], invalid: [] },
    { blocked: ["brother"], invalid: { cousin: "second_father" }, room: {} },
    { blocked: ["brother"], invalid: { father: 1 }, room: {} },
    { blocked: ["brother"], invalid: { father: "" }, room: {} },
    { blocked: ["brother"], invalid: { father: "second_cousin" }, room: {} },
    { blocked: ["brother"], invalid: { father: "blocked" }, room: {} },
    { blocked: ["father"], invalid: { father: "second_father" }, room: {} },
  ];
  for (const value of bad) {
    stubFetch(async () => Response.json({ case: { ...CASE, heir_options: value } }));
    assert.deepEqual((await fetchCase(signal()))?.heir_options, { blocked: [], invalid: {}, room: {} }, JSON.stringify(value));
  }
});

test("each read of missing options is a fresh object", async () => {
  stubFetch(async () => Response.json({ case: { ...CASE, heir_options: null } }));
  const first = (await fetchCase(signal()))!.heir_options;
  first.blocked.push("brother");
  const second = (await fetchCase(signal()))!.heir_options;
  assert.deepEqual(second, { blocked: [], invalid: {}, room: {} });
});


// Story 1.7b: successive deaths

const LAYERED = {
  ...FULL_CASE,
  heirs: [
    { id: "w", relationship: "wife", gender: "female", name: "Amal", edit_options: noHeirOptions() },
    { id: "s1", relationship: "son", gender: "male", name: null, edit_options: noHeirOptions() },
    { id: "s2", relationship: "son", gender: "male", name: null, edit_options: noHeirOptions() },
  ],
  deaths: [
    {
      heir_id: "s1",
      order: 2,
      gender: "male",
      heir_options: { blocked: [], invalid: {}, room: {} },
      heirs: [
        { id: "r1", relationship: "mother", gender: "female", name: "Amal", same_as: "w", edit_options: noHeirOptions() },
        { id: "r2", relationship: "brother", gender: "male", name: null, same_as: "s2", edit_options: noHeirOptions() },
        { id: "r3", relationship: "wife", gender: "female", name: null, edit_options: noHeirOptions() },
      ],
    },
    {
      heir_id: "w",
      order: 3,
      gender: "female",
      heir_options: { blocked: [], invalid: {}, room: {} },
      heirs: [{ id: "r4", relationship: "son", gender: "male", name: null, same_as: "s2", edit_options: noHeirOptions() }],
    },
  ],
};

test("parseCase keeps gender_locked in root and later-estate edit options", () => {
  const locked = { blocked: [], invalid: { daughter: "gender_locked" }, room: {} };
  const kase = parseCase({
    case: {
      ...LAYERED,
      heirs: [LAYERED.heirs[0], { ...LAYERED.heirs[2], edit_options: locked }],
      deaths: [{ ...LAYERED.deaths[0], heir_id: "w", heirs: [{ ...LAYERED.deaths[0].heirs[1], edit_options: locked }] }],
    },
  });
  assert.deepEqual(kase?.heirs[1].edit_options, locked);
  assert.deepEqual(kase?.deaths[0].heirs[0].edit_options, locked);
});

async function parsed(value: unknown) {
  stubFetch(async () => Response.json({ case: value }));
  return fetchCase(signal());
}

test("parseCase reads later deaths with their heirs, links and options", async () => {
  const kase = await parsed(LAYERED);
  assert.equal(kase?.deaths.length, 2);
  assert.deepEqual(kase?.deaths[0].heirs[0], { id: "r1", relationship: "mother", gender: "female", name: "Amal", same_as: "w", edit_options: noHeirOptions() });
  assert.deepEqual(kase?.deaths[0].heirs[2], { id: "r3", relationship: "wife", gender: "female", name: null, edit_options: noHeirOptions() });
  assert.equal(kase?.deaths[1].heir_id, "w");
  assert.deepEqual(kase?.deaths[1].heirs.map((row) => row.same_as), ["s2"]);
});

test("parseCase drops a malformed death or row and parses the rest, never throwing", async () => {
  const death = LAYERED.deaths[0];
  const dropped = [
    { ...death, extra: 1 },
    { ...death, order: 3 },
    { ...death, order: "2" },
    { ...death, heir_id: "nobody" },
    { ...death, heir_id: 5 },
    { ...death, gender: "x" },
    { ...death, heirs: "none" },
    "text",
    null,
  ];
  for (const bad of dropped) {
    const kase = await parsed({ ...LAYERED, deaths: [bad] });
    assert.deepEqual(kase?.deaths, [], JSON.stringify(bad));
    assert.equal(kase?.heirs.length, 3);
  }
  // A row with unknown keys, a bad relationship, a duplicate id, or a link to an unknown row is
  // dropped from its layer; the others stay.
  const rows = [
    { id: "r1", relationship: "mother", gender: "female", name: null, same_as: "w" },
    { id: "x1", relationship: "mother", gender: "female", name: null, extra: 1 },
    { id: "x2", relationship: "cousin", gender: "female", name: null },
    { id: "r1", relationship: "sister", gender: "female", name: null },
    { id: "x3", relationship: "brother", gender: "male", name: null, same_as: "ghost" },
    { id: "x4", relationship: "brother", gender: "male", name: null, same_as: "s1" },
    { id: "x5", relationship: "brother", gender: "male", name: null, same_as: "s2" },
    { id: "x6", relationship: "brother", gender: "male", name: null, same_as: "s2" },
    { id: "s1", relationship: "uncle", gender: "male", name: null },
  ];
  const kase = await parsed({ ...LAYERED, deaths: [{ ...death, heirs: rows }] });
  assert.deepEqual(kase?.deaths[0].heirs.map((row) => row.id), ["r1", "x5"]);
});

test("parseCase refuses a link to a later layer, a third later death and a repeated death", async () => {
  const [first, second] = LAYERED.deaths;
  const forward = { ...first, heirs: [{ id: "r9", relationship: "brother", gender: "male", name: null, same_as: "r3" }] };
  assert.deepEqual((await parsed({ ...LAYERED, deaths: [forward] }))?.deaths[0].heirs, []);
  const third = { ...second, order: 4, heir_id: "r2" };
  assert.equal((await parsed({ ...LAYERED, deaths: [first, second, third] }))?.deaths.length, 2);
  const repeated = { ...second, heir_id: "s1", heirs: [] };
  assert.deepEqual((await parsed({ ...LAYERED, deaths: [first, repeated] }))?.deaths.map((d) => d.heir_id), ["s1"]);
});

test("markDeceased posts the row and the answer to the order question; unmarkDeceased deletes", async () => {
  const calls = stubFetch(async () => Response.json({ case: FULL_CASE }, { status: 201 }));
  assert.deepEqual(await markDeceased(signal(), "abc123", 4, "s1", undefined, withToken), { kind: "saved", case: FULL_CASE });
  assert.equal(calls[0].url, "/api/v1/case/deaths/");
  assert.equal(calls[0].init?.method, "POST");
  assert.deepEqual(JSON.parse(String(calls[0].init?.body)), { heir_id: "s1", case_id: "abc123", expected_revision: 4 });
  await markDeceased(signal(), "abc123", 4, "s2", "s1", withToken);
  assert.deepEqual(JSON.parse(String(calls[1].init?.body)), { heir_id: "s2", first: "s1", case_id: "abc123", expected_revision: 4 });
  await unmarkDeceased(signal(), "abc123", 4, "s 1", withToken);
  assert.equal(calls[2].url, "/api/v1/case/deaths/s%201/?case_id=abc123&expected_revision=4&confirm_cascade=true");
  assert.equal(calls[2].init?.method, "DELETE");
  assert.equal(calls[2].init?.body, undefined);
});

test("markDeceased sends empty: true only when asked", async () => {
  const calls = stubFetch(async () => Response.json({ case: FULL_CASE }, { status: 201 }));
  await markDeceased(signal(), "abc123", 4, "s1", undefined, withToken, {}, true);
  assert.deepEqual(JSON.parse(String(calls[0].init?.body)), { heir_id: "s1", empty: true, case_id: "abc123", expected_revision: 4 });
  await markDeceased(signal(), "abc123", 4, "s1", undefined, withToken, {}, false);
  assert.equal("empty" in JSON.parse(String(calls[1].init?.body)), false);
});

test("a refused death comes back as its codes", async () => {
  stubFetch(async () => Response.json({ errors: { death: "order_required" } }, { status: 400 }));
  assert.deepEqual(await markDeceased(signal(), "abc123", 4, "s2", undefined, withToken), {
    kind: "invalid",
    errors: { death: "order_required" },
  });
});


test("a third-death row cannot link to the second deceased", async () => {
  const [first, second] = LAYERED.deaths;
  const kase = await parsed({ ...LAYERED, deaths: [first, { ...second, heirs: [
    ...second.heirs,
    { id: "dead-link", relationship: "son", gender: "male", name: null, same_as: "s1" },
  ] }] });
  assert.deepEqual(kase?.deaths[1].heirs.map((row) => row.id), ["r4"]);
});


test("relative questions reject malformed or unoffered choices", () => {
  const question = { id: "w", person: "w", kind: "relative", options: ["mother", "none"], suggested: "mother" };
  assert.deepEqual(parseQuestions([question]), [question]);
  for (const bad of [null, {}, [null], [{ ...question, kind: "unknown" }],
    [{ ...question, options: ["invented", "none"] }], [{ ...question, suggested: "father" }],
    [question, question], [{ ...question, options: ["mother", "mother"] }]]) {
    assert.equal(parseQuestions(bad), null);
  }
});

test("malformed questions or a non-object 400 body never hide the error codes", async () => {
  for (const body of [{ errors: { relatives: "invalid" }, questions: "oops" }, { errors: { relatives: "invalid" }, questions: [1] }]) {
    stubFetch(async () => new Response(JSON.stringify(body), { status: 400 }));
    const result = await markDeceased(signal(), CASE.id, 4, "s", undefined, { cookie: () => "csrftoken=token" });
    assert.deepEqual(result, { kind: "invalid", errors: { relatives: "invalid" } });
  }
  stubFetch(async () => new Response("null", { status: 400 }));
  assert.deepEqual(await markDeceased(signal(), CASE.id, 4, "s", undefined, { cookie: () => "csrftoken=token" }), { kind: "failed" });
});

test("death writes carry relative answers and parse questions alongside order errors", async () => {
  const questions = [{ id: "w", person: "w", kind: "relative", options: ["mother", "none"], suggested: "mother" }];
  const calls = stubFetch(async () => new Response(JSON.stringify({ errors: { death: "order_required", relatives: "required" }, questions }), { status: 400 }));
  const result = await markDeceased(signal(), CASE.id, 4, "s", "x", { cookie: () => "csrftoken=token" }, { relatives: { w: "mother" }, shared_father: "no" });
  assert.deepEqual(result, { kind: "invalid", errors: { death: "order_required", relatives: "required" }, questions });
  assert.deepEqual(JSON.parse(calls[0].init?.body as string), { case_id: CASE.id, expected_revision: 4, heir_id: "s", first: "x", relatives: { w: "mother" }, shared_father: "no" });
});


test("parseCase reads an integer revision and nothing else", async () => {
  for (const [revision, expected] of [[7, 7], [0, null], [1.5, null], ["3", null], [undefined, null], [null, null]] as const) {
    stubFetch(async () => Response.json({ case: { ...CASE, revision } }));
    assert.equal((await fetchCase(signal()))?.revision, expected, String(revision));
  }
});

test("a preview answer carries the revision it was computed from", async () => {
  stubFetch(async () => Response.json({ ...SERVED, revision: 6 }));
  assert.deepEqual(await fetchPreview(signal(), "a b"), { kind: "preview", preview: SERVED, revision: 6 });
});

test("startCase names the revision of the case it replaces", async () => {
  const calls = stubFetch(async () => Response.json({ case: CASE }, { status: 201 }));
  await startCase(signal(), { ...withToken, replace: true, caseId: "abc123", revision: 4 });
  assert.deepEqual(JSON.parse(String(calls[0].init?.body)), { replace: true, case_id: "abc123", expected_revision: 4 });
});

// Story 9.1b: lineage, statuses and placement

const LINEAGE = {
  ...FULL_CASE,
  persons: [
    { id: "w", gender: "female", name: null, relationship: "wife", status: "alive", death_order: null },
    { id: "s1", gender: "male", name: "Ali", relationship: "son", status: "died_later", death_order: 2 },
    { id: "omar", gender: "male", name: "Omar", relationship: "son", status: "died_before_or_with", death_order: null },
    { id: "g", gender: "male", name: null, relationship: null, status: "alive", death_order: null },
  ],
  edges: [
    { kind: "parent_of", from: "root", to: "omar" },
    { kind: "parent_of", from: "omar", to: "g" },
    { kind: "spouse_of", from: "root", to: "w" },
  ],
  placement: {
    root: [
      { relationship: "father", link: "parent", blocked: false },
      { relationship: "son", link: "child", blocked: false },
    ],
    omar: [{ relationship: "son_of_son", link: "child", blocked: true }],
    w: [],
  },
};

test("parseCase round-trips persons, edges and placement and reads them as absent when missing", async () => {
  const placement = { root: [{ relationship: "husband", link: "spouse", blocked: false }] };
  const kase = await parsed({ ...LAYERED, persons: LINEAGE.persons, edges: LINEAGE.edges, placement: LINEAGE.placement, deaths: [{ ...LAYERED.deaths[0], placement }] });
  assert.deepEqual(kase?.persons, LINEAGE.persons);
  assert.deepEqual(kase?.edges, LINEAGE.edges);
  assert.deepEqual(kase?.placement, LINEAGE.placement);
  assert.deepEqual(kase?.deaths[0]?.placement, placement);
  const bare = await parsed({ id: "a", started_at: "t" });
  assert.deepEqual([bare?.persons, bare?.edges, bare?.placement], [[], [], {}]);
  const older = await parsed({ ...LAYERED });
  assert.deepEqual(older?.deaths[0].placement, {});
});

test("parseCase keeps a valid placement gender and reads the entry without an invalid one", async () => {
  const kase = await parsed({
    ...LINEAGE,
    placement: {
      root: [
        { relationship: "son", link: "child", blocked: false, gender: "male" },
        { relationship: "daughter", link: "child", blocked: false, gender: "robot" },
        { relationship: "wife", link: "spouse", blocked: false },
      ],
    },
  });
  assert.deepEqual(kase?.placement?.root, [
    { relationship: "son", link: "child", blocked: false, gender: "male" },
    { relationship: "daughter", link: "child", blocked: false },
    { relationship: "wife", link: "spouse", blocked: false },
  ]);
});

test("parseCase keeps a valid gender in a later death's placement and drops an invalid one", async () => {
  const placement = { root: [
    { relationship: "husband", link: "spouse", blocked: false, gender: "male" },
    { relationship: "son", link: "child", blocked: false, gender: "robot" },
  ] };
  const kase = await parsed({ ...LAYERED, deaths: [{ ...LAYERED.deaths[0], placement }] });
  assert.deepEqual(kase?.deaths[0]?.placement?.root, [
    { relationship: "husband", link: "spouse", blocked: false, gender: "male" },
    { relationship: "son", link: "child", blocked: false },
  ]);
});

test("addHeir sends anchor only when set", async () => {
  const calls = stubFetch(async () => Response.json({ case: FULL_CASE }, { status: 201 }));
  await addHeir(signal(), "abc123", 4, { relationship: "son_of_son", name: null, anchor: "p1" }, withToken);
  await addHeir(signal(), "abc123", 4, { relationship: "son", name: null }, withToken);
  assert.deepEqual(JSON.parse(String(calls[0].init?.body)), { relationship: "son_of_son", name: null, anchor: "p1", case_id: "abc123", expected_revision: 4 });
  assert.equal("anchor" in JSON.parse(String(calls[1].init?.body)), false);
});

test("parseCase keeps a __proto__ placement anchor as an own entry", async () => {
  const body = JSON.parse(JSON.stringify({ ...LINEAGE, placement: {} }).replace('"placement":{}', '"placement":{"__proto__":[{"relationship":"son","link":"child","blocked":false}]}'));
  const kase = await parsed(body);
  assert.deepEqual(Object.keys(kase?.placement ?? {}), ["__proto__"]);
  assert.equal(Object.getPrototypeOf(kase?.placement), Object.prototype);
});

test("parseCase rejects malformed persons, edges and placement like the other fields", async () => {
  const kase = await parsed({
    ...LINEAGE,
    persons: [
      ...LINEAGE.persons,
      { id: "w", gender: "female", name: null, relationship: "wife", status: "alive", death_order: null },
      { id: "x", gender: "other", name: null, relationship: "son", status: "alive", death_order: null },
      { id: "y", gender: "male", name: null, relationship: "cousin", status: "alive", death_order: null },
      { id: "z", gender: "male", name: null, relationship: "son", status: "gone", death_order: null },
      { id: "late", gender: "male", name: null, relationship: "son", status: "died_later", death_order: null },
      { id: "early", gender: "male", name: null, relationship: "son", status: "alive", death_order: 2 },
      { id: "root", gender: "male", name: null, relationship: null, status: "alive", death_order: null },
      { id: "extra", gender: "male", name: null, relationship: null, status: "alive", death_order: null, more: 1 },
      "text",
    ],
    edges: [
      ...LINEAGE.edges,
      { kind: "friend_of", from: "root", to: "w" },
      { kind: "parent_of", from: "w", to: "w" },
      { kind: "parent_of", from: "ghost", to: "w" },
      { kind: "parent_of", from: "root", to: "w", extra: 1 },
      { kind: "parent_of", from: 1, to: "w" },
    ],
    placement: {
      ...LINEAGE.placement,
      bad: [{ relationship: "cousin", link: "child", blocked: false }],
      worse: [{ relationship: "son", link: "sideways", blocked: false }],
      flag: [{ relationship: "son", link: "child", blocked: "no" }],
      notAList: { relationship: "son" },
    },
  });
  assert.deepEqual(kase?.persons, LINEAGE.persons);
  assert.deepEqual(kase?.edges, LINEAGE.edges);
  assert.deepEqual(kase?.placement, { ...LINEAGE.placement, bad: [], worse: [], flag: [], notAList: [] });
  for (const bad of [null, [], "x", 3]) {
    const none = await parsed({ ...LINEAGE, persons: bad, edges: bad, placement: bad });
    assert.deepEqual([none?.persons, none?.edges, none?.placement], [[], [], {}]);
  }
});

test("parseCase keeps link_candidates on later rows that point at earlier people and drops the rest", () => {
  const options = { blocked: [], invalid: {}, room: {} };
  const parsed = parseCase({ case: {
    id: "c", revision: 1, started_at: "2026-11-22T10:00:00Z", madhab: null, deceased: { gender: "male", estate: null },
    heirs: [{ id: "w", relationship: "wife", gender: "female", name: null, edit_options: options }],
    heir_options: options,
    deaths: [{ heir_id: "w", order: 2, gender: "female", heir_options: options, heirs: [
      { id: "r1", relationship: "mother", gender: "female", name: null, edit_options: options, link_candidates: ["w", "nobody", 4] },
      { id: "r2", relationship: "sister", gender: "female", name: null, edit_options: options, link_candidates: "w" },
    ] }],
  } });
  assert.deepEqual(parsed?.deaths[0].heirs[0].link_candidates, ["w"]);
  assert.equal(parsed?.deaths[0].heirs[1].link_candidates, undefined);
});

test("parseCase reads the saved state: absent or malformed is unknown", () => {
  const base = { id: "c", started_at: "now", revision: 3, deceased: { gender: "male", estate: null }, heirs: [] };
  const read = (saved?: unknown) => parseCase({ case: { ...base, ...(saved === undefined ? {} : { saved }) } })!;
  assert.equal(read().saved, undefined);
  assert.equal(read("x").saved, undefined);
  assert.equal(read({ revision: "2" }).saved, undefined);
  assert.equal(read({ revision: 0 }).saved, undefined);
  assert.equal(read(null).saved, null);
  assert.deepEqual(read({ revision: null }).saved, { revision: null });
  assert.deepEqual(read({ revision: 3 }).saved, { revision: 3 });
});

test("hasUnsavedChanges and savedBehind follow the revision, never-saved content and unreadable state", () => {
  const base = { id: "c", started_at: "now", revision: 3, deceased: { gender: "male", estate: null }, heirs: [] };
  const read = (saved?: unknown, extra: object = {}) => parseCase({ case: { ...base, ...extra, ...(saved === undefined ? {} : { saved }) } });
  assert.equal(hasUnsavedChanges(null), false);
  assert.equal(hasUnsavedChanges(read({ revision: 3 })), false);
  assert.equal(hasUnsavedChanges(read({ revision: 2 })), true);
  assert.equal(hasUnsavedChanges(read({ revision: null })), true);
  assert.equal(hasUnsavedChanges(read()), true);
  assert.equal(hasUnsavedChanges(read(null)), true);
  assert.equal(hasUnsavedChanges(read(null, { deceased: null })), false);
  assert.equal(savedBehind(read({ revision: 2 })), true);
  assert.equal(savedBehind(read({ revision: null })), true);
  assert.equal(savedBehind(read({ revision: 3 })), false);
  assert.equal(savedBehind(read(null)), false);
  assert.equal(savedBehind(read()), false);
});

test("hasEntries is false only for a case with nothing to discard", () => {
  const read = (extra: object = {}) => parseCase({ case: { id: "c", started_at: "now", revision: 1, deceased: null, heirs: [], ...extra } });
  assert.equal(hasEntries(read()), false);
  assert.equal(hasEntries(read({ saved: null })), false);
  assert.equal(hasEntries(read({ madhab: "hanafi" })), true);
  assert.equal(hasEntries(read({ deceased: { gender: "male", estate: null } })), true);
  assert.equal(hasEntries(read({ saved: { revision: 1 } })), true);
});

test("a mixed-reason all-refused envelope reads as unavailable with every presented refusal", async () => {
  const served = mixedRefusalFixture().response as Record<string, unknown>;
  stubFetch(async () => Response.json(served));
  const result = await fetchPreview(signal(), "abc");
  assert.ok(result.kind === "preview");
  assert.equal(result.revision, 7);
  assert.ok(result.preview.status === "unavailable");
  assert.equal(result.preview.madhab, null);
  assert.equal(result.preview.reason, "invalid_family");
  assert.deepEqual(result.preview.presented?.refusals.map((r) => r.reason), ["manasikhat_unsupported", "invalid_family"]);
  assert.equal(result.preview.presented?.rows.length, 0);
});

test("parseCase keeps a row's number, in the first estate and in a later one, and ignores a bad one", async () => {
  const kase = await parsed({
    ...LAYERED,
    heirs: [{ ...LAYERED.heirs[0], number: 3 }, { ...LAYERED.heirs[1], number: 0 }, { ...LAYERED.heirs[2], number: "2" }],
    deaths: [{ ...LAYERED.deaths[0], heirs: [{ ...LAYERED.deaths[0].heirs[0], number: 2 }, { ...LAYERED.deaths[0].heirs[2], number: 1 }] }],
  });
  assert.deepEqual(kase?.heirs.map((row) => row.number), [3, undefined, undefined]);
  assert.deepEqual(kase?.deaths[0].heirs.map((row) => row.number), [2, 1], "a later layer's row is not dropped");
});

test("parseCase keeps a died-before person's number and ignores one that is invalid or on another status", async () => {
  const before = { id: "p1", gender: "male", name: null, relationship: "son", status: "died_before_or_with", death_order: null };
  const kase = await parsed({
    ...LAYERED,
    persons: [
      { ...before, number: 2 },
      { ...before, id: "p2", number: 0 },
      { ...before, id: "p3", number: "1" },
      { ...before, id: "p4", status: "alive", number: 1 },
    ],
  });
  assert.deepEqual(kase?.persons?.map((p) => p.number), [2, undefined, undefined, undefined]);
});

test("parseHeirOptions reads room leniently: missing or malformed is empty, bad entries are dropped", () => {
  const base = { blocked: [], invalid: {} };
  assert.deepEqual(parseHeirOptions(base).room, {});
  assert.deepEqual(parseHeirOptions({ ...base, room: [1] }).room, {});
  assert.deepEqual(parseHeirOptions({ ...base, room: "x" }).room, {});
  assert.deepEqual(parseHeirOptions({ ...base, room: { father: "x", son: 2, wife: 0, mother: 1.5, nobody: 1 } }).room, { son: 2 });
  assert.deepEqual(parseHeirOptions({ ...base, room: { father: 1, wife: 4 } }).room, { father: 1, wife: 4 });
});

const PIN = { kind: "country", preset_id: "zz", preset_version: "2026-01-01" } as const;

test("parseCase reads the server's derived Basis, and falls back to the madhab when it is malformed", () => {
  assert.equal(parseCase({ case: CASE })?.basis, undefined, "an older server sends none");
  assert.deepEqual(parseCase({ case: { ...CASE, basis: { kind: "compare" } } })?.basis, { kind: "compare" });
  const pinned = parseCase({ case: { ...CASE, basis: PIN } });
  assert.deepEqual(pinned?.basis, PIN);
  assert.deepEqual(countryPin(pinned), { preset_id: "zz", preset_version: "2026-01-01" });
  assert.equal(countryPin(parseCase({ case: { ...CASE, basis: { kind: "compare" } } })), null);
  assert.deepEqual(parseCase({ case: { ...CASE, madhab: "hanafi", basis: { kind: "school", school: "hanafi" } } })?.basis, { kind: "school", school: "hanafi" });
  assert.deepEqual(parseCase({ case: { ...CASE, madhab: "hanafi", basis: { kind: "compare" } } })?.basis, { kind: "school", school: "hanafi" });
  assert.deepEqual(parseCase({ case: { ...CASE, basis: { kind: "country", preset_id: "ZZ" } } })?.basis, { kind: "compare" });
});

test("setBasis patches the Basis with the CSRF token, the case id and the revision", async () => {
  const chosen = { ...CASE, basis: PIN };
  const calls = stubFetch(async () => Response.json({ case: chosen }));
  const result = await setBasis(signal(), PIN, "abc123", 4, withToken);
  assert.equal(result.kind, "updated");
  assert.equal(calls[0].init?.method, "PATCH");
  assert.equal(header(calls[0], "X-CSRFToken"), "tok=1");
  assert.deepEqual(JSON.parse(String(calls[0].init?.body)), { basis: PIN, case_id: "abc123", expected_revision: 4 });
});

test("setBasis maps 404, 409, 429 and an unavailable Country version, and never applies a refusal", async () => {
  stubFetch(async () => Response.json({ detail: "x" }, { status: 404 }));
  assert.deepEqual(await setBasis(signal(), PIN, "abc123", 4, withToken), { kind: "gone" });
  stubFetch(async () => Response.json({ case: CASE }, { status: 409 }));
  assert.equal((await setBasis(signal(), PIN, "abc123", 4, withToken)).kind, "replaced");
  stubFetch(async () => Response.json({ detail: "slow" }, { status: 429 }));
  assert.deepEqual(await setBasis(signal(), PIN, "abc123", 4, withToken), { kind: "throttled" });
  stubFetch(async () => Response.json({ detail: "no", code: "preset_unavailable" }, { status: 400 }));
  assert.deepEqual(await setBasis(signal(), PIN, "abc123", 4, withToken), { kind: "unavailable" });
  stubFetch(async () => Response.json({ detail: "no", code: "invalid_basis" }, { status: 400 }));
  assert.deepEqual(await setBasis(signal(), PIN, "abc123", 4, withToken), { kind: "failed" });
  stubFetch(async () => Response.json({ detail: "boom" }, { status: 500 }));
  assert.deepEqual(await setBasis(signal(), { kind: "compare" }, "abc123", 4, withToken), { kind: "failed" });
});

test("fetchCountryChoices reads only what the server lists, in the page's Locale", async () => {
  const choice = { preset_id: "zz", preset_version: "2026-01-01", name: "Zedland", version_label: "January 1, 2026", beta: true };
  const calls = stubFetch(async () => Response.json({ choices: [choice] }));
  assert.deepEqual(await fetchCountryChoices(signal(), { locale: "fr" }), { kind: "choices", choices: [choice] });
  assert.equal(calls[0].url, "/api/v1/presets/");
  assert.equal(header(calls[0], "Accept-Language"), "fr");
  stubFetch(async () => Response.json({ choices: [] }));
  assert.deepEqual(await fetchCountryChoices(signal()), { kind: "choices", choices: [] });
  for (const body of [{}, { choices: "x" }, { choices: [{ ...choice, beta: "yes" }] }, { choices: [{ ...choice, preset_id: "ZZ" }] }, { choices: [{ ...choice, extra: 1 }] }, { choices: [{ ...choice, name: "" }] }]) {
    stubFetch(async () => Response.json(body));
    assert.deepEqual(await fetchCountryChoices(signal()), { kind: "failed" }, JSON.stringify(body));
  }
  stubFetch(async () => Response.json({}, { status: 503 }));
  assert.deepEqual(await fetchCountryChoices(signal()), { kind: "failed" });
  stubFetch(async () => { throw new Error("offline"); });
  assert.deepEqual(await fetchCountryChoices(signal()), { kind: "failed" });
});

function countryBody(over: Record<string, unknown> = {}) {
  const base = previewFixture("Hanbali wife and son with an estate").response as Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any
  const presented = {
    ...base.presented,
    basis: PIN,
    evidence: base.presented.evidence.map((estate: { heirs: object[] }) => ({
      ...estate, heirs: estate.heirs.map((heir) => ({ ...heir, sources: [{ key: null, kind: "gap", text: "Default School for gaps: Hanbali", context: null }] })),
    })),
    // A Country answer reports no comparison outcome.
    comparison_outcome: null,
    school_line: { code: "country", text: "Country law: Zedland, version of January 1, 2026" },
    notices: [{ code: "disclaimer", text: "d" }, { code: "country_beta", text: "Beta: this country preset has not yet been reviewed by a qualified scholar." }],
  };
  return { ...base, madhab: null, basis: { ...base.basis, madhab: null, country: { preset_id: "zz", preset_version: "2026-01-01" } }, presented, ...over };
}

test("a Country preview is one answer with the country line, no agreement flag, and its own pin", () => {
  const preview = parsePreview(countryBody());
  assert.equal(preview?.status, "available");
  assert.deepEqual(preview?.status === "available" && preview.basis.country, { preset_id: "zz", preset_version: "2026-01-01" });
  assert.equal(parsePreview(countryBody({ agreement: "all" })), null);
  const body = countryBody();
  assert.equal(parsePreview({ ...body, presented: { ...body.presented, basis: { ...PIN, preset_version: "2025-01-01" } } }), null, "a result for another version");
  assert.equal(parsePreview({ ...body, presented: { ...body.presented, school_line: { code: "school", text: "x" } } }), null);
  assert.equal(parsePreview({ ...body, madhab: "hanbali" }), null);
});

test("a Country law that refuses the family is unavailable with its own refusal, only for the same pin", () => {
  const answer = countryBody();
  const presented = {
    ...answer.presented, state: "refused", school_line: null, rows: [], rounding: null, unallocated: null, evidence: [], table: null,
    refusals: [{ school: "hanbali", reason: "distant_kin_unsupported", text: "Distant kin are not supported." }],
  };
  const body = { status: "unavailable", madhab: null, reason: "distant_kin_unsupported", basis: answer.basis, presented };
  const preview = parsePreview(body);
  assert.equal(preview?.status, "unavailable");
  assert.equal(preview?.status === "unavailable" && preview.presented?.refusals[0].reason, "distant_kin_unsupported");
  assert.equal(parsePreview({ ...body, presented: { ...presented, basis: { ...PIN, preset_version: "2025-01-01" } } }), null, "a refusal for another version");
  assert.equal(parsePreview({ ...body, basis: { ...answer.basis, country: undefined } }), null, "a Country refusal for a case with no pin");
});

test("a pinned Country version the server cannot resolve is unavailable with no presented result", () => {
  const body = { status: "unavailable", madhab: null, reason: "preset_unavailable", presented: null, basis: countryBody().basis };
  const preview = parsePreview(body);
  assert.equal(preview?.status, "unavailable");
  assert.equal(preview?.status === "unavailable" && preview.presented, null);
  assert.equal(parsePreview({ ...body, reason: "invalid_family" }), null);
  assert.equal(parsePreview({ ...body, basis: { ...body.basis, country: undefined } }), null);
});

test("a pinned Country version whose law cannot cite a needed rule is unavailable with no presented result", () => {
  const body = { status: "unavailable", madhab: null, reason: "citation_missing", presented: null, basis: countryBody().basis };
  const preview = parsePreview(body);
  assert.equal(preview?.status, "unavailable");
  assert.equal(preview?.status === "unavailable" && preview.reason, "citation_missing");
  assert.equal(preview?.status === "unavailable" && preview.presented, null);
  assert.equal(parsePreview({ ...body, basis: { ...body.basis, country: undefined } }), null);
  assert.equal(parsePreview({ ...body, madhab: "hanbali", basis: { ...body.basis, madhab: "hanbali" } }), null);
});

test("fetchPreview keeps statute, keyed gap and unkeyed gap-with-context sources of a Country answer", async () => {
  const sources = [
    [{ key: "grandfather_with_siblings", kind: "statute", text: "Law, art. 212", context: null }],
    [{ key: "distant_kin", kind: "gap", text: "Default School for gaps: Hanbali", context: null }],
  ];
  const unkeyed = { key: null, kind: "gap", text: "Default School for gaps: Hanbali", context: "Law, art. 1 refers matters to the default School." };
  const body = countryBody();
  const evidence = body.presented.evidence.map((estate: { heirs: object[] }) => ({
    ...estate, heirs: estate.heirs.map((heir, i) => ({ ...heir, sources: i === 0 ? sources[0] : i === 1 ? sources[1] : [unkeyed] })),
  }));
  const served = { ...body, revision: 4, presented: { ...body.presented, evidence } };
  stubFetch(async () => Response.json(served));
  const result = await fetchPreview(signal(), "abc");
  assert.ok(result.kind === "preview" && result.preview.status === "available");
  assert.equal(result.revision, 4);
  const heirs = result.preview.presented.evidence[0].heirs;
  assert.deepEqual(heirs[0].sources, sources[0]);
  assert.deepEqual(heirs[1].sources, sources[1]);
  const rest = heirs.slice(2);
  if (rest.length) assert.deepEqual(rest[0].sources, [unkeyed]);
  // A third heir carries the unkeyed source with context: make sure the fixture has one.
  assert.ok(heirs.length >= 2);
  const swapped = { ...served, presented: { ...served.presented, evidence: evidence.map((e: { heirs: object[] }) => ({ ...e, heirs: e.heirs.map((h) => ({ ...h, sources: [unkeyed] })) })) } };
  stubFetch(async () => Response.json(swapped));
  const second = await fetchPreview(signal(), "abc");
  assert.ok(second.kind === "preview" && second.preview.status === "available");
  assert.deepEqual(second.preview.presented.evidence[0].heirs[0].sources, [unkeyed]);
});

test("fetchPreview reads the full revision-bearing unavailable citation_missing envelope", async () => {
  const body = { status: "unavailable", madhab: null, reason: "citation_missing", presented: null, basis: countryBody().basis, revision: 6 };
  stubFetch(async () => Response.json(body));
  const result = await fetchPreview(signal(), "abc");
  assert.ok(result.kind === "preview");
  assert.equal(result.revision, 6);
  assert.deepEqual(result.preview, { status: "unavailable", madhab: null, reason: "citation_missing", basis: countryBody().basis, presented: null });
});

test("a pinned preview carries country_update, parsed strictly and absent for other bases", () => {
  const version = (v: string, label: string) => ({ preset_id: "zz", preset_version: v, version_label: label });
  const update = { pinned: version("2026-01-01", "January 1, 2026"), newer: version("2026-06-01", "June 1, 2026") };
  const preview = parsePreview(countryBody({ country_update: update }));
  assert.deepEqual(preview?.country_update, update);
  assert.equal(parsePreview(countryBody({ country_update: { ...update, newer: null } }))?.country_update?.newer, null);
  assert.equal(parsePreview(countryBody())?.country_update, undefined);
  for (const bad of [null, {}, { pinned: update.pinned }, { ...update, extra: 1 }, { pinned: update.pinned, newer: { ...update.newer, preset_version: "x" } },
    { pinned: { ...update.pinned, version_label: "" }, newer: null }]) {
    assert.equal(parsePreview(countryBody({ country_update: bad })), null, JSON.stringify(bad));
  }
  const compare = previewFixture("Hanbali wife and son with an estate").response;
  assert.equal(parsePreview(compare)?.country_update, undefined);
});

test("fetchPreview reads the full envelope of every pinned status that carries country_update", async () => {
  const version = (v: string, label: string) => ({ preset_id: "zz", preset_version: v, version_label: label });
  const update = { pinned: version("2026-01-01", "January 1, 2026"), newer: version("2026-06-01", "June 1, 2026") };
  const answer = countryBody();
  const refused = {
    ...answer.presented, state: "refused", school_line: null, rows: [], rounding: null, unallocated: null, evidence: [], table: null,
    refusals: [{ school: "hanbali", reason: "distant_kin_unsupported", text: "Distant kin are not supported." }],
  };
  const bodies: Record<string, unknown>[] = [
    { status: "unavailable", madhab: null, reason: "preset_unavailable", presented: null, basis: answer.basis },
    { status: "unavailable", madhab: null, reason: "citation_missing", presented: null, basis: answer.basis },
    { status: "unavailable", madhab: null, reason: "distant_kin_unsupported", presented: refused, basis: answer.basis },
    { ...answer },
  ];
  for (const body of bodies) {
    stubFetch(async () => Response.json({ ...body, revision: 3, country_update: update }));
    const result = await fetchPreview(signal(), "abc");
    assert.ok(result.kind === "preview", JSON.stringify(body.reason ?? body.status));
    assert.equal(result.revision, 3);
    assert.deepEqual(result.preview.country_update, update);
    assert.equal(result.preview.status, body.status);
  }
  // A pinned not_ready answer keeps its update for the recipient banners.
  assert.deepEqual(parsePreview({ status: "not_ready", country_update: update })?.country_update, update);
});

const FACTS = ["pregnancy", "killing", "mixed_religion", "unknown_death_order"].map((question) => ({ question, person: null, options: [true, false], value: null }));

function refusedCountryBody(over: Record<string, unknown> = {}) {
  const answer = countryBody();
  const refused = {
    ...answer.presented, state: "refused", school_line: null, rows: [], rounding: null, unallocated: null, evidence: [], table: null,
    refusals: [{ school: "hanbali", reason: "facts_required", text: "This country's law needs a few answers." }],
  };
  return { status: "unavailable", madhab: null, reason: "facts_required", presented: refused, basis: answer.basis, ...over };
}

test("the Country refusal reasons are accepted, and mirror the server's list", () => {
  for (const reason of ["facts_required", "sect_shia_unsupported", "sect_other_religion", "sect_unknown", "pregnancy_unsupported", "killing_unsupported", "mixed_religion_unsupported", "unknown_death_order_unsupported", "no_heirs_unsupported", "heir_without_share_unsupported", "bequest_family_unsupported", "bequest_above_part_unsupported", "death_before_law_unsupported", "religion_shia_unsupported", "religion_not_muslim", "religion_unknown", "other_law_unsupported", "grandfather_siblings_unsupported"]) {
    assert.ok(isPreviewReason(reason), reason);
  }
});

test("a pinned preview carries country_facts, parsed strictly for any status and absent for other bases", () => {
  const preview = parsePreview(refusedCountryBody({ country_facts: FACTS }));
  assert.equal(preview?.status, "unavailable");
  assert.deepEqual(preview?.country_facts, FACTS);
  assert.deepEqual(parsePreview(countryBody({ country_facts: FACTS.map((f) => ({ ...f, value: false })) }))?.country_facts?.map((f) => f.value), [false, false, false, false]);
  const sect = { question: "sect", person: null, options: ["sunni", "shia", "other_religion", "unknown"], value: "sunni" };
  assert.deepEqual(parsePreview(refusedCountryBody({ country_facts: [sect, ...FACTS] }))?.country_facts?.[0], sect);
  assert.deepEqual(parsePreview(refusedCountryBody({ country_facts: [{ ...FACTS[0], person: "p1" }] }))?.country_facts?.[0].person, "p1");
  assert.equal(parsePreview(refusedCountryBody())?.country_facts, undefined);
  assert.equal(parsePreview(previewFixture("Hanbali wife and son with an estate").response)?.country_facts, undefined);
  const religion = { question: "religion", person: null, options: ["sunni", "shia", "not_muslim", "unknown"], value: "not_muslim" };
  assert.deepEqual(parsePreview(refusedCountryBody({ country_facts: [religion, ...FACTS] }))?.country_facts?.[0], religion);
  for (const bad of [{ ...religion, value: "other_religion" }, { ...religion, options: sect.options }]) {
    assert.equal(parsePreview(refusedCountryBody({ country_facts: [bad] })), null, JSON.stringify(bad));
  }
  for (const bad of [null, [], {}, [{ ...FACTS[0], extra: 1 }], [{ ...FACTS[0], question: "mood" }], [{ ...FACTS[0], options: [true] }], [{ ...FACTS[0], options: [false, true] }],
    [{ ...FACTS[0], value: "yes" }], [{ ...FACTS[0], value: 1 }], [{ ...FACTS[0], person: 3 }], [{ ...sect, value: "maybe" }], [{ ...sect, options: ["sunni"] }], [{ ...FACTS[0], options: ["sunni", "shia", "other_religion", "unknown"] }]]) {
    assert.equal(parsePreview(refusedCountryBody({ country_facts: bad })), null, JSON.stringify(bad));
  }
});

test("died_before_law alone carries the date its question names", () => {
  const dated = { question: "died_before_law", person: null, options: [true, false], value: null, date: "2019-07-02" };
  assert.deepEqual(parsePreview(refusedCountryBody({ country_facts: [dated, ...FACTS] }))?.country_facts?.[0], dated);
  assert.ok(isPreviewReason("death_before_law_unsupported"));
  const { date: _date, ...undated } = dated;
  for (const bad of [undated, { ...dated, date: "2019-02-30" }, { ...dated, date: "0000-01-01" }, { ...dated, date: "2 July 2019" }, { ...dated, date: null },
    { ...dated, person: "p1" }, { ...FACTS[0], date: "2019-07-02" }]) {
    assert.equal(parsePreview(refusedCountryBody({ country_facts: [bad] })), null, JSON.stringify(bad));
  }
});

test("one preview holds both the date fact and the share fact", () => {
  const dated = { question: "died_before_law", person: null, options: [true, false], value: false, date: "1984-06-14" };
  const shared = { question: "child_already_inherited", person: "p1", options: [true, false], value: null, share: { numerator: 1, denominator: 4 } };
  assert.deepEqual(parsePreview(refusedCountryBody({ country_facts: [dated, ...FACTS, shared] }))?.country_facts, [dated, ...FACTS, shared]);
});

test("child_already_inherited alone carries the share its question compares with", () => {
  const shared = { question: "child_already_inherited", person: "p1", options: [true, false], value: null, share: { numerator: 1, denominator: 4 } };
  assert.deepEqual(parsePreview(refusedCountryBody({ country_facts: [shared, ...FACTS] }))?.country_facts?.[0], shared);
  const { share: _share, ...bare } = shared;
  for (const bad of [bare, { ...shared, share: null }, { ...shared, share: "1/4" }, { ...shared, share: { numerator: 2, denominator: 8 } },
    { ...shared, share: { numerator: 0, denominator: 1 } }, { ...shared, share: { numerator: 3, denominator: 2 } },
    { ...shared, person: null }, { ...FACTS[0], share: shared.share }]) {
    assert.equal(parsePreview(refusedCountryBody({ country_facts: [bad] })), null, JSON.stringify(bad));
  }
});

test("parseCase keeps valid answers and drops the rest", () => {
  const answers = [{ question: "sect", person: null, value: "sunni" }, { question: "religion", person: null, value: "not_muslim" }, { question: "other_law", person: "h1", value: true }, { question: "killing", person: "h1", value: false }];
  assert.deepEqual(parseCase({ case: { ...CASE, answers } })?.answers, answers);
  assert.deepEqual(parseCase({ case: { ...CASE, answers: [...answers, { question: "sect", person: null, value: "maybe" }, { question: "x", person: null, value: true }, { question: "killing", person: null, value: 1 }, { question: "killing", person: null }] } })?.answers, answers);
  assert.equal(parseCase({ case: CASE })?.answers, undefined);
  assert.equal(parseCase({ case: { ...CASE, answers: [] } })?.answers, undefined);
});

test("setAnswer sends the date the date-of-death question named, and no date otherwise", async () => {
  const calls = stubFetch(async () => Response.json({ case: CASE }));
  const dated = { question: "died_before_law", person: null, value: false, date: "2019-07-02" } as const;
  await setAnswer(signal(), dated, "abc123", 4, withToken);
  await setAnswer(signal(), { question: "killing", person: null, value: false }, "abc123", 4, withToken);
  assert.deepEqual(JSON.parse(String(calls[0].init?.body)).answer, dated);
  assert.deepEqual(Object.keys(JSON.parse(String(calls[1].init?.body)).answer), ["question", "person", "value"]);
});

test("setAnswer patches the answer with the CSRF token, the case id and the revision, and maps each outcome", async () => {
  const answer = { question: "sect", person: null, value: "shia" } as const;
  const calls = stubFetch(async () => Response.json({ case: CASE }));
  assert.equal((await setAnswer(signal(), answer, "abc123", 4, withToken)).kind, "updated");
  assert.equal(calls[0].init?.method, "PATCH");
  assert.equal(header(calls[0], "X-CSRFToken"), "tok=1");
  assert.deepEqual(JSON.parse(String(calls[0].init?.body)), { answer, case_id: "abc123", expected_revision: 4 });
  stubFetch(async () => Response.json({ detail: "x" }, { status: 404 }));
  assert.deepEqual(await setAnswer(signal(), answer, "abc123", 4, withToken), { kind: "gone" });
  stubFetch(async () => Response.json({ case: CASE }, { status: 409 }));
  assert.equal((await setAnswer(signal(), answer, "abc123", 4, withToken)).kind, "replaced");
  stubFetch(async () => Response.json({ detail: "slow" }, { status: 429 }));
  assert.deepEqual(await setAnswer(signal(), answer, "abc123", 4, withToken), { kind: "throttled" });
  stubFetch(async () => Response.json({ errors: { value: "invalid" } }, { status: 400 }));
  assert.deepEqual(await setAnswer(signal(), answer, "abc123", 4, withToken), { kind: "invalid" });
  stubFetch(async () => Response.json({ detail: "boom" }, { status: 500 }));
  assert.deepEqual(await setAnswer(signal(), { ...answer, value: null }, "abc123", 4, withToken), { kind: "failed" });
  for (const uaeAnswer of [{ question: "religion", person: null, value: "shia" }, { question: "other_law", person: null, value: true }] as const) {
    const sent = stubFetch(async () => Response.json({ case: CASE }));
    assert.equal((await setAnswer(signal(), uaeAnswer, "abc123", 4, withToken)).kind, "updated", uaeAnswer.question);
    assert.deepEqual(JSON.parse(String(sent[0].init?.body)), { answer: uaeAnswer, case_id: "abc123", expected_revision: 4 });
    stubFetch(async () => Response.json({ case: CASE }, { status: 409 }));
    assert.equal((await setAnswer(signal(), uaeAnswer, "abc123", 4, withToken)).kind, "replaced", uaeAnswer.question);
  }
});

const OFFSETS = {
  items: [{ kind: "gift", person: "s1", amount: null }, { kind: "gift", person: "g1", amount: "0" }, { kind: "bequest", person: "g1", amount: "1250.5" }],
  estate_required: true,
};

test("a pinned preview carries country_offsets, parsed strictly, beside or without country_facts", () => {
  const preview = parsePreview(refusedCountryBody({ country_offsets: OFFSETS }));
  assert.equal(preview?.status, "unavailable");
  assert.deepEqual(preview?.country_offsets, OFFSETS);
  assert.equal(preview?.country_facts, undefined);
  assert.deepEqual(parsePreview(countryBody({ country_offsets: OFFSETS, country_facts: FACTS }))?.country_offsets, OFFSETS);
  assert.equal(parsePreview(refusedCountryBody())?.country_offsets, undefined);
  assert.equal(parsePreview(previewFixture("Hanbali wife and son with an estate").response)?.country_offsets, undefined);
  const [first] = OFFSETS.items;
  for (const bad of [null, [], {}, { items: OFFSETS.items }, { ...OFFSETS, extra: 1 }, { ...OFFSETS, items: [] }, { ...OFFSETS, estate_required: "yes" },
    { ...OFFSETS, items: [{ ...first, extra: 1 }] }, { ...OFFSETS, items: [{ ...first, kind: "loan" }] }, { ...OFFSETS, items: [{ ...first, person: "" }] },
    { ...OFFSETS, items: [{ ...first, person: 3 }] }, { ...OFFSETS, items: [{ ...first, amount: 5 }] }, { ...OFFSETS, items: [{ ...first, amount: "-5" }] },
    { ...OFFSETS, items: [{ ...first, amount: "1.2345" }] }, { ...OFFSETS, items: [{ ...first, amount: "007" }] },
    { ...OFFSETS, items: [{ ...first, amount: "0.00" }] }, { ...OFFSETS, items: [{ ...first, amount: "1.50" }] }, { ...OFFSETS, items: [{ ...first, amount: "1.0" }] },
    { ...OFFSETS, items: [{ ...first, amount: "12345678901234" }] }, { ...OFFSETS, items: [first, first] }]) {
    assert.equal(parsePreview(refusedCountryBody({ country_offsets: bad })), null, JSON.stringify(bad));
  }
});

test("parseCase keeps valid offsets and drops the rest", () => {
  const offsets = [{ kind: "gift", person: "h1", amount: "0" }, { kind: "bequest", person: "h1", amount: "12.5" }];
  assert.deepEqual(parseCase({ case: { ...CASE, offsets } })?.offsets, offsets);
  assert.deepEqual(parseCase({ case: { ...CASE, offsets: [{ kind: "gift", person: "h1", amount: "0.05" }, { kind: "gift", person: "h2", amount: "1234567890123" }] } })?.offsets?.length, 2);
  const bad = [{ kind: "gift", person: "h1", amount: "0.00" }, { kind: "gift", person: "h1", amount: "1.50" }, { kind: "gift", person: "h1", amount: "12345678901234" }, { kind: "loan", person: "h1", amount: "1" }, { kind: "gift", person: "h1", amount: "1.2345" }, { kind: "gift", person: 1, amount: "1" }, { kind: "gift", person: "h1" }];
  assert.deepEqual(parseCase({ case: { ...CASE, offsets: [...offsets, ...bad] } })?.offsets, offsets);
  assert.equal(parseCase({ case: CASE })?.offsets, undefined);
});

test("setOffset patches the offset with the CSRF token, the case id and the revision, and maps each outcome", async () => {
  const offset = { kind: "gift", person: "g1", amount: "1250.5" } as const;
  const calls = stubFetch(async () => Response.json({ case: CASE }));
  assert.equal((await setOffset(signal(), offset, "abc123", 4, withToken)).kind, "updated");
  assert.equal(calls[0].init?.method, "PATCH");
  assert.equal(header(calls[0], "X-CSRFToken"), "tok=1");
  assert.deepEqual(JSON.parse(String(calls[0].init?.body)), { offset, case_id: "abc123", expected_revision: 4 });
  assert.deepEqual(JSON.parse(String((await (async () => { const c = stubFetch(async () => Response.json({ case: CASE })); await setOffset(signal(), { ...offset, amount: null }, "abc123", 4, withToken); return c[0].init; })())?.body)).offset.amount, null);
  stubFetch(async () => Response.json({ detail: "x" }, { status: 404 }));
  assert.deepEqual(await setOffset(signal(), offset, "abc123", 4, withToken), { kind: "gone" });
  stubFetch(async () => Response.json({ case: CASE }, { status: 409 }));
  assert.equal((await setOffset(signal(), offset, "abc123", 4, withToken)).kind, "replaced");
  stubFetch(async () => Response.json({ detail: "slow" }, { status: 429 }));
  assert.deepEqual(await setOffset(signal(), offset, "abc123", 4, withToken), { kind: "throttled" });
  stubFetch(async () => Response.json({ errors: { amount: "decimals" } }, { status: 400 }));
  assert.deepEqual(await setOffset(signal(), offset, "abc123", 4, withToken), { kind: "invalid", errors: { amount: "decimals" } });
  stubFetch(async () => Response.json({ detail: "bad" }, { status: 400 }));
  assert.deepEqual(await setOffset(signal(), offset, "abc123", 4, withToken), { kind: "invalid", errors: {} });
  stubFetch(async () => Response.json({ detail: "boom" }, { status: 500 }));
  assert.deepEqual(await setOffset(signal(), offset, "abc123", 4, withToken), { kind: "failed" });
});

const COUNTRY_REASONS = ["facts_required", "sect_shia_unsupported", "sect_other_religion", "sect_unknown", "pregnancy_unsupported", "killing_unsupported", "mixed_religion_unsupported", "unknown_death_order_unsupported", "no_heirs_unsupported", "heir_without_share_unsupported", "bequest_family_unsupported", "bequest_above_part_unsupported", "death_before_law_unsupported", "religion_shia_unsupported", "religion_not_muslim", "religion_unknown", "other_law_unsupported", "grandfather_siblings_unsupported"];
const UPDATE_BODY = {
  pinned: { preset_id: "zz", preset_version: "2026-01-01", version_label: "January 1, 2026" },
  newer: { preset_id: "zz", preset_version: "2026-06-01", version_label: "June 1, 2026" },
};

const RELIGIONS = ["sunni", "shia", "not_muslim", "unknown"];
const uae = (religion: string | null, otherLaw: boolean | null) => [
  { question: "died_before_law", person: null, options: [true, false], value: religion === null ? null : false, date: "2025-04-15" },
  { question: "religion", person: null, options: RELIGIONS, value: religion },
  { question: "other_law", person: null, options: [true, false], value: otherLaw },
  ...FACTS.map((f) => ({ ...f, value: religion === null ? null : false })),
];

test("fetchPreview reads the owner's full envelopes that carry country_facts", async () => {
  const withFacts = (value: boolean | null) => FACTS.map((f) => ({ ...f, value }));
  const refusal = (reason: string) => refusedCountryBody({ reason, presented: { ...refusedCountryBody().presented, refusals: [{ school: "hanbali", reason, text: "Refused." }] } });
  const dated = (value: boolean | null) => [{ question: "died_before_law", person: null, options: [true, false], value, date: "2019-07-02" }, ...withFacts(false)];
  const bodies: [string, Record<string, unknown>][] = [
    ["dated available", { ...countryBody(), country_update: UPDATE_BODY, country_facts: dated(false) }],
    ["dated refusal", { ...refusal("death_before_law_unsupported"), country_update: UPDATE_BODY, country_facts: dated(true) }],
    ["dated unanswered", { ...refusedCountryBody(), country_update: UPDATE_BODY, country_facts: dated(null) }],
    ["available", { ...countryBody(), country_update: UPDATE_BODY, country_facts: withFacts(false) }],
    ["facts_required", { ...refusedCountryBody(), country_update: UPDATE_BODY, country_facts: withFacts(null) }],
    ["citation_missing", { status: "unavailable", madhab: null, reason: "citation_missing", presented: null, basis: countryBody().basis, country_facts: withFacts(false) }],
    ...COUNTRY_REASONS.map((reason): [string, Record<string, unknown>] => [reason, { ...refusal(reason), country_update: UPDATE_BODY, country_facts: withFacts(true) }]),
    ["UAE available", { ...countryBody(), country_facts: uae("sunni", false) }],
    ["UAE unanswered", { ...refusedCountryBody(), country_facts: uae(null, null) }],
    ["UAE citation_missing", { status: "unavailable", madhab: null, reason: "citation_missing", presented: null, basis: countryBody().basis, country_facts: uae("sunni", false) }],
    ["UAE religion_shia_unsupported", { ...refusal("religion_shia_unsupported"), country_facts: uae("shia", false) }],
    ["UAE religion_not_muslim", { ...refusal("religion_not_muslim"), country_facts: uae("not_muslim", false) }],
    ["UAE religion_unknown", { ...refusal("religion_unknown"), country_facts: uae("unknown", false) }],
    ["UAE other_law_unsupported", { ...refusal("other_law_unsupported"), country_facts: uae("sunni", true) }],
    ["UAE grandfather_siblings_unsupported", { ...refusal("grandfather_siblings_unsupported"), country_facts: uae("sunni", false) }],
    ["UAE later person", { ...refusal("religion_shia_unsupported"), country_facts: [...uae("sunni", false), { question: "religion", person: "h1", options: RELIGIONS, value: "shia" }] }],
  ];
  for (const [name, body] of bodies) {
    stubFetch(async () => Response.json({ ...body, revision: 5 }));
    const result = await fetchPreview(signal(), "abc");
    assert.ok(result.kind === "preview", name);
    assert.equal(result.revision, 5, name);
    assert.deepEqual(result.preview.country_facts, body.country_facts, name);
    if ("country_update" in body) assert.deepEqual(result.preview.country_update, UPDATE_BODY, name);
    else assert.equal(result.preview.country_update, undefined, name);
    if (body.reason) assert.equal((result.preview as { reason: string }).reason, body.reason, name);
  }
  stubFetch(async () => Response.json({ ...countryBody(), revision: 5, country_facts: [{ ...FACTS[0], extra: 1 }] }));
  assert.notEqual((await fetchPreview(signal(), "abc")).kind, "preview", "a malformed list is not a preview");
});

test("a recipient's served preview carries country_facts through the shared parser", () => {
  const preview = parseServedPreview({ ...countryBody(), country_update: UPDATE_BODY, country_facts: FACTS.map((f) => ({ ...f, value: false })) });
  assert.equal(preview?.status, "available");
  assert.equal(preview?.country_facts?.length, 4);
  assert.deepEqual(preview?.country_update, UPDATE_BODY);
  assert.equal(parseServedPreview({ ...countryBody(), country_facts: [] }), null);
});

const EG_CHOICE = { preset_id: "eg", preset_version: "1946-08-01", name: "Egypt", version_label: "August 1, 1946", beta: true };
const PROMPT_NOTICE = { code: "obligatory_bequest_prompt", text: "Some countries' laws give these grandchildren an Obligatory bequest." };

/** A served School or compare body with the prompt's notice (and the prompt itself unless `prompt` is false). */
function promptBody(over: { prompt?: unknown; notice?: boolean; base?: Record<string, unknown> } = {}) {
  const fixture = previewFixture("Agree: wife, son and daughter in every school");
  const base = (over.base ?? (fixture.response as Record<string, unknown>)) as Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any
  const notices = over.notice === false ? base.presented.notices : [...base.presented.notices, PROMPT_NOTICE];
  return { ...base, presented: { ...base.presented, notices }, ...(over.prompt === false ? {} : { bequest_prompt: "prompt" in over ? over.prompt : { choices: [EG_CHOICE] } }) };
}

test("parsePreview accepts the bequest prompt only with its notice, on a School or compare answer", () => {
  const parsed = parsePreview(promptBody());
  assert.deepEqual(parsed?.bequest_prompt, { choices: [EG_CHOICE] });
  assert.equal(parsePreview(promptBody({ prompt: false, notice: false }))?.bequest_prompt, undefined);
  const choose = previewFixture("Differ: grandfather and full brother").response as Record<string, unknown>;
  assert.equal(parsePreview(promptBody({ base: choose }))?.status, "choose_school");
});

test("parsePreview refuses a prompt and a notice that disagree, and any malformed prompt", () => {
  assert.equal(parsePreview(promptBody({ prompt: false })), null, "the notice without the prompt");
  assert.equal(parsePreview(promptBody({ notice: false })), null, "the prompt without the notice");
  for (const prompt of [
    { choices: [] },
    { choices: [] , extra: 1 },
    { choices: [EG_CHOICE, EG_CHOICE] },
    { choices: [{ ...EG_CHOICE, beta: "yes" }] },
    { choices: [{ ...EG_CHOICE, preset_id: "EGYPT!" }] },
    { choices: [{ preset_id: "eg", preset_version: "1946-08-01" }] },
    { choices: [{ ...EG_CHOICE, extra: 1 }] },
    { choices: "eg" },
    [EG_CHOICE],
    null,
  ]) {
    assert.equal(parsePreview(promptBody({ prompt })), null, JSON.stringify(prompt));
  }
  const refused = previewFixture("Impossible family").response as Record<string, unknown>;
  assert.equal(parsePreview(promptBody({ base: refused })), null, "a refusal carries no prompt");
});

test("dismissBequestPrompt patches the dismissal with the case id and revision, and maps each outcome", async () => {
  const calls = stubFetch(async () => Response.json({ case: CASE }));
  assert.equal((await dismissBequestPrompt(signal(), "abc123", 4, withToken)).kind, "updated");
  assert.equal(calls[0].init?.method, "PATCH");
  assert.equal(header(calls[0], "X-CSRFToken"), "tok=1");
  assert.deepEqual(JSON.parse(String(calls[0].init?.body)), { dismiss_bequest_prompt: true, case_id: "abc123", expected_revision: 4 });
  stubFetch(async () => Response.json({ detail: "x" }, { status: 404 }));
  assert.deepEqual(await dismissBequestPrompt(signal(), "abc123", 4, withToken), { kind: "gone" });
  stubFetch(async () => Response.json({ case: CASE }, { status: 409 }));
  assert.equal((await dismissBequestPrompt(signal(), "abc123", 4, withToken)).kind, "replaced");
  stubFetch(async () => Response.json({ detail: "slow" }, { status: 429 }));
  assert.deepEqual(await dismissBequestPrompt(signal(), "abc123", 4, withToken), { kind: "throttled" });
  stubFetch(async () => Response.json({ code: "prompt_not_shown" }, { status: 400 }));
  assert.deepEqual(await dismissBequestPrompt(signal(), "abc123", 4, withToken), { kind: "invalid" });
  stubFetch(async () => Response.json({ detail: "boom" }, { status: 500 }));
  assert.deepEqual(await dismissBequestPrompt(signal(), "abc123", 4, withToken), { kind: "failed" });
  stubFetch(async () => { throw new Error("offline"); });
  assert.deepEqual(await dismissBequestPrompt(signal(), "abc123", 4, withToken), { kind: "failed" });
});

test("parseCase reads the effective currency, the chooser flag, the options and the estate text, and drops malformed ones", () => {
  const options = [{ code: "SAR", label: "Saudi Riyal (SAR)", minor_digits: 2 }, { code: "JOD", label: "Jordanian Dinar (JOD)", minor_digits: 3 }];
  const served = parseCase({ case: { ...CASE, currency: { code: "JOD", explicit: false }, currency_choice: true, currency_options: options, estate_text: "JOD 12.345" } });
  assert.deepEqual(served?.currency, { code: "JOD", explicit: false });
  assert.equal(served?.currencyChoice, true);
  assert.deepEqual(served?.currencyOptions, options);
  assert.equal(served?.estateText, "JOD 12.345");
  const older = parseCase({ case: CASE });
  assert.equal(older?.currency, undefined);
  assert.equal(older?.currencyChoice, undefined);
  assert.equal(older?.currencyOptions, undefined);
  const broken = parseCase({ case: { ...CASE, currency: { code: "jod", explicit: 1 }, currency_choice: "yes", currency_options: [{ code: "JOD", label: "x", minor_digits: 9 }] } });
  assert.equal(broken?.currency, undefined);
  assert.equal(broken?.currencyChoice, undefined);
  assert.equal(broken?.currencyOptions, undefined);
});

test("a deceased save sends the currency only when one was chosen, and the page's language with every case request", async () => {
  const holder = globalThis as unknown as { document?: unknown };
  const before = holder.document;
  holder.document = { documentElement: { lang: "fr" }, cookie: "csrftoken=t" };
  try {
    const calls = stubFetch(async () => Response.json({ case: CASE }));
    await fetchCase(signal());
    assert.equal(header(calls[0], "Accept-Language"), "fr");
    await saveDeceased(signal(), "abc123", 4, { gender: "male", estate: "12.345", currency: "JOD" }, withToken);
    const sent = calls.at(-1)!;
    assert.equal(header(sent, "Accept-Language"), "fr");
    assert.deepEqual(JSON.parse(String(sent.init?.body)), { gender: "male", estate: "12.345", currency: "JOD", case_id: "abc123", expected_revision: 4 });
  } finally {
    holder.document = before;
  }
});

test("a page marked zh-Hans still asks for zh when it reads and writes the case", async () => {
  const holder = globalThis as unknown as { document?: unknown };
  const before = holder.document;
  holder.document = { documentElement: { lang: "zh-Hans" }, cookie: "csrftoken=t" };
  try {
    const calls = stubFetch(async () => Response.json({ case: CASE }));
    await fetchCase(signal());
    assert.equal(header(calls[0], "Accept-Language"), "zh");
    await saveDeceased(signal(), "abc123", 4, { gender: "male", estate: null }, withToken);
    assert.equal(header(calls.at(-1)!, "Accept-Language"), "zh");
  } finally {
    holder.document = before;
  }
});

test("parsePreview accepts an available and a choose_school body whose basis names a currency, and rejects a malformed one", () => {
  const choice = previewFixture("Differ: grandfather and full brother").response as Record<string, unknown>;
  const choiceBasis = choice.basis as Record<string, unknown>;
  const available = { ...AVAILABLE, basis: { ...BASIS, currency: "EUR" } };
  assert.equal(parsePreview(available)?.status, "available");
  assert.equal((parsePreview(available) as { basis: { currency?: string } }).basis.currency, "EUR");
  const school = { ...choice, basis: { ...choiceBasis, currency: "EUR" } };
  assert.equal(parsePreview(school)?.status, "choose_school");
  assert.equal((parsePreview(school) as { basis: { currency?: string } }).basis.currency, "EUR");
  for (const currency of ["eur", "EURO", 5, null, ""]) {
    assert.equal(parsePreview({ ...available, basis: { ...BASIS, currency } }), null, JSON.stringify(currency));
    assert.equal(parsePreview({ ...choice, basis: { ...choiceBasis, currency } }), null, JSON.stringify(currency));
  }
});

test("setBasis and setMadhab turn a 400 errors body into a typed invalid result, and anything else stays failed", async () => {
  const errors = { estate: "currency_precision" };
  stubFetch(async () => Response.json({ detail: "Invalid input.", errors }, { status: 400 }));
  assert.deepEqual(await setBasis(signal(), PIN, "abc123", 4, withToken), { kind: "invalid", errors });
  assert.deepEqual(await setMadhab(signal(), "hanafi", "abc123", 4, withToken), { kind: "invalid", errors });
  stubFetch(async () => Response.json({ errors: { currency: "offsets_precision" } }, { status: 400 }));
  assert.deepEqual(await setBasis(signal(), { kind: "compare" }, "abc123", 4, withToken), { kind: "invalid", errors: { currency: "offsets_precision" } });
  assert.equal(currencyFault({ currency: "offsets_precision" }), "currency_offsets");
  assert.equal(currencyFault(errors), "currency_estate");
  assert.equal(currencyFault({ estate: "too_large" }), "estate_too_large");
  assert.equal(currencyFault({ gender: "invalid" }), null);
  for (const body of [{ errors: {} }, { errors: [] }, { errors: "x" }, { detail: "no" }]) {
    stubFetch(async () => Response.json(body, { status: 400 }));
    assert.deepEqual(await setBasis(signal(), PIN, "abc123", 4, withToken), { kind: "failed" });
    assert.deepEqual(await setMadhab(signal(), "hanafi", "abc123", 4, withToken), { kind: "failed" });
  }
});
