import { expect, test as base, type Page, type Route } from "@playwright/test";

export type CaseBody = { id: string; revision: number; started_at: string };

export const CASE: CaseBody = { id: "0123456789abcdef", revision: 1, started_at: "2026-11-13T00:00:00Z" };

type Answer = (route: Route) => Promise<void> | void;

export const json = (status: number, body: unknown): Answer => (route) =>
  route.fulfill({ status, contentType: "application/json", body: JSON.stringify(body) });

/** The fields the preview endpoint no longer serves: no browser code reads them. */
const LEGACY_PREVIEW_FIELDS = ["shares", "unallocated", "proof", "table", "schools"];

/** A preview body as the server serves it: fixtures keep the legacy fields, the stubs cut them here, once. */
export function slimPreview(body: unknown): unknown {
  if (typeof body !== "object" || body === null || Array.isArray(body)) return body;
  return Object.fromEntries(Object.entries(body).filter(([key]) => !LEGACY_PREVIEW_FIELDS.includes(key)));
}

/** Answers `stub` through `route`, with the embedded or served preview in its JSON body slimmed. */
function slimmed(route: Route, embedded: boolean): void {
  const original = route.fulfill.bind(route);
  route.fulfill = (options) => {
    if (typeof options?.body !== "string") return original(options);
    const body = JSON.parse(options.body) as Record<string, unknown>;
    const slim = embedded ? (typeof body === "object" && body !== null && "preview" in body ? { ...body, preview: slimPreview(body.preview) } : body) : slimPreview(body);
    return original({ ...options, body: JSON.stringify(slim) });
  };
}

/** A network failure: the browser sees no response at all. */
export const abort: Answer = (route) => route.abort("failed");

/** What the page's API calls answer. Anything left unset fails the test when it is requested. */
export type Stubs = {
  session?: Answer;
  getCase?: Answer;
  postCase?: Answer;
  patchCase?: Answer;
  putDeceased?: Answer;
  postHeir?: Answer;
  postBulk?: Answer;
  postRestore?: Answer;
  postDeath?: Answer;
  putHeir?: Answer;
  deleteHeir?: Answer;
  getPreview?: Answer;
  getPresets?: Answer;
  getSavedCases?: Answer;
  getReceived?: Answer;
  postOpen?: Answer;
  postSaved?: Answer;
  postCreate?: Answer;
  postAutosave?: Answer;
  getNameSuggestion?: Answer;
  getInvites?: Answer;
  postRename?: Answer;
  deleteSaved?: Answer;
  postShareView?: Answer;
  postShareCreate?: Answer;
  getShares?: Answer;
  postReceivedView?: Answer;
  postInviteAccept?: Answer;
  postPrefill?: Answer;
  postPrefillRedeem?: Answer;
  getDraftReport?: Answer;
  getContactMeta?: Answer;
  postTicket?: Answer;
  getPublicApi?: Answer;
};

export const sessionAnonymous = json(200, { authenticated: false });
export const sessionAuthenticated = json(200, { authenticated: true });
/** A guest Case that has passed its 24 hours: the server says so with a code. */
export const expiredCase = json(200, { case: null, code: "expired" });
export const noCase = json(200, { case: null });
export const liveCase = (id = CASE.id) => json(200, { case: { ...CASE, id } });
export const startedCase = (id = CASE.id) => json(201, { case: { ...CASE, id } });

/** A case as the API sends it, from a shared fixture's case; it keeps the fixture's ids and school. */
export function fullCase(fixtureCase: Record<string, unknown>, changes: Record<string, unknown> = {}) {
  const options = { blocked: [], invalid: {}, room: {} };
  const heirs = fixtureCase.heirs as Record<string, unknown>[];
  return { revision: 1, ...fixtureCase, heir_options: options, heirs: heirs.map((heir) => ({ ...heir, edit_options: options })), deaths: [], ...changes };
}

export class Api {
  readonly stubs: Stubs = {};
  readonly unstubbed: string[] = [];
  sessionGets = 0;
  caseGets = 0;
  casePosts: { body: string; csrf: string | undefined }[] = [];
  casePatches: { body: string; csrf: string | undefined }[] = [];
  deceasedPuts: { body: string; csrf: string | undefined }[] = [];
  heirPosts: { body: string; csrf: string | undefined }[] = [];
  bulkPosts: { body: string; csrf: string | undefined }[] = [];
  restorePosts: { body: string; csrf: string | undefined }[] = [];
  deathPosts: { body: string; csrf: string | undefined }[] = [];
  heirPuts: string[] = [];
  /** The order the mocked writes arrived in. */
  writes: string[] = [];
  heirDeletes: URL[] = [];
  previewGets = 0;
  presetsGets = 0;
  openPosts: { url: string; body: string }[] = [];
  savedPosts: { body: string; csrf: string | undefined }[] = [];
  createPosts: { body: string; csrf: string | undefined }[] = [];
  autosavePosts: { body: string; csrf: string | undefined }[] = [];
  renamePosts: { url: string; body: string; csrf: string | undefined }[] = [];
  deleteSaves: { url: string; csrf: string | undefined }[] = [];
  shareViewPosts: string[] = [];
  inviteAcceptPosts: string[] = [];
  prefillPosts: string[] = [];
  prefillRedeemPosts: string[] = [];
  ticketPosts: { body: string; csrf: string | undefined }[] = [];

  set(stubs: Stubs): void {
    Object.assign(this.stubs, stubs);
  }

  async attach(page: Page): Promise<void> {
    await page.route("**/api/**", async (route) => {
      const request = route.request();
      const { pathname } = new URL(request.url());
      // The pattern also matches the API page itself, `/{locale}/api/`: that is the export's to serve.
      if (!pathname.startsWith("/api/")) return route.fallback();
      const method = request.method();
      if (pathname === "/api/v1/session/" && method === "GET") {
        this.sessionGets += 1;
        return this.answer(route, this.stubs.session, "session");
      }
      if (pathname === "/api/v1/case/" && method === "GET") {
        this.caseGets += 1;
        return this.answer(route, this.stubs.getCase, "get case");
      }
      if (pathname === "/api/v1/case/" && method === "POST") {
        this.casePosts.push({ body: request.postData() ?? "", csrf: request.headers()["x-csrftoken"] });
        return this.answer(route, this.stubs.postCase, "post case");
      }
      if (pathname === "/api/v1/case/" && method === "PATCH") {
        this.casePatches.push({ body: request.postData() ?? "", csrf: request.headers()["x-csrftoken"] });
        return this.answer(route, this.stubs.patchCase, "patch case");
      }
      if (pathname === "/api/v1/case/deceased/" && method === "PUT") {
        this.deceasedPuts.push({ body: request.postData() ?? "", csrf: request.headers()["x-csrftoken"] });
        return this.answer(route, this.stubs.putDeceased, "put deceased");
      }
      if (pathname === "/api/v1/case/heirs/" && method === "POST") {
        this.heirPosts.push({ body: request.postData() ?? "", csrf: request.headers()["x-csrftoken"] });
        return this.answer(route, this.stubs.postHeir, "post heir");
      }
      if (pathname === "/api/v1/case/heirs/bulk/" && method === "POST") {
        this.bulkPosts.push({ body: request.postData() ?? "", csrf: request.headers()["x-csrftoken"] });
        return this.answer(route, this.stubs.postBulk, "bulk add");
      }
      if (pathname === "/api/v1/case/restore/" && method === "POST") {
        this.restorePosts.push({ body: request.postData() ?? "", csrf: request.headers()["x-csrftoken"] });
        return this.answer(route, this.stubs.postRestore, "restore");
      }
      if (pathname === "/api/v1/case/deaths/" && method === "POST") {
        this.deathPosts.push({ body: request.postData() ?? "", csrf: request.headers()["x-csrftoken"] });
        this.writes.push("post death");
        return this.answer(route, this.stubs.postDeath, "post death");
      }
      if (/^\/api\/v1\/case\/heirs\/[^/]+\/$/.test(pathname)) {
        if (method === "PUT") {
          this.heirPuts.push(request.postData() ?? "");
          this.writes.push("put heir");
          return this.answer(route, this.stubs.putHeir, "put heir");
        }
        if (method === "DELETE") {
          this.heirDeletes.push(new URL(request.url()));
          return this.answer(route, this.stubs.deleteHeir, "delete heir");
        }
      }
      if (pathname === "/api/v1/case/preview/" && method === "GET") {
        this.previewGets += 1;
        return this.answer(route, this.stubs.getPreview, "get preview");
      }
      if (pathname === "/api/v1/presets/" && method === "GET") {
        this.presetsGets += 1;
        return this.answer(route, this.stubs.getPresets, "get presets");
      }
      if (pathname === "/api/v1/saved-cases/" && method === "GET") {
        return this.answer(route, this.stubs.getSavedCases, "get saved cases");
      }
      if (pathname === "/api/v1/saved-cases/" && method === "POST") {
        this.savedPosts.push({ body: request.postData() ?? "", csrf: request.headers()["x-csrftoken"] });
        return this.answer(route, this.stubs.postSaved, "post saved case");
      }
      if (pathname === "/api/v1/saved-cases/autosave/" && method === "POST") {
        this.autosavePosts.push({ body: request.postData() ?? "", csrf: request.headers()["x-csrftoken"] });
        return this.answer(route, this.stubs.postAutosave, "post autosave");
      }
      if (pathname === "/api/v1/saved-cases/create/" && method === "POST") {
        this.createPosts.push({ body: request.postData() ?? "", csrf: request.headers()["x-csrftoken"] });
        return this.answer(route, this.stubs.postCreate, "post create");
      }
      if (/^\/api\/v1\/saved-cases\/\d+\/rename\/$/.test(pathname) && method === "POST") {
        this.renamePosts.push({ url: pathname, body: request.postData() ?? "", csrf: request.headers()["x-csrftoken"] });
        return this.answer(route, this.stubs.postRename, "post rename");
      }
      if (/^\/api\/v1\/saved-cases\/\d+\/$/.test(pathname) && method === "DELETE") {
        this.deleteSaves.push({ url: pathname, csrf: request.headers()["x-csrftoken"] });
        return this.answer(route, this.stubs.deleteSaved, "delete saved case");
      }
      if (pathname === "/api/v1/saved-cases/name-suggestion/" && method === "GET") {
        return this.answer(route, this.stubs.getNameSuggestion, "get name suggestion");
      }
      if (/^\/api\/v1\/saved-cases\/\d+\/invites\/$/.test(pathname) && method === "GET") {
        return this.answer(route, this.stubs.getInvites, "get invites");
      }
      if (pathname === "/api/v1/received/" && method === "GET") {
        return this.answer(route, this.stubs.getReceived, "get received");
      }
      if (/^\/api\/v1\/saved-cases\/\d+\/open\/$/.test(pathname) && method === "POST") {
        this.openPosts.push({ url: pathname, body: request.postData() ?? "" });
        return this.answer(route, this.stubs.postOpen, "post open");
      }
      if (pathname === "/api/v1/shares/view/" && method === "POST") {
        this.shareViewPosts.push(request.postData() ?? "");
        return this.answer(route, this.stubs.postShareView, "post share view");
      }
      if (/^\/api\/v1\/saved-cases\/\d+\/shares\/$/.test(pathname)) {
        if (method === "POST") return this.answer(route, this.stubs.postShareCreate, "post share create");
        if (method === "GET") return this.answer(route, this.stubs.getShares, "get shares");
      }
      if (/^\/api\/v1\/received\/\d+\/view\/$/.test(pathname) && method === "POST") {
        return this.answer(route, this.stubs.postReceivedView, "post received view");
      }
      if (pathname === "/api/v1/invites/accept/" && method === "POST") {
        this.inviteAcceptPosts.push(request.postData() ?? "");
        return this.answer(route, this.stubs.postInviteAccept, "post invite accept");
      }
      if (pathname === "/api/v1/case/prefill/" && method === "POST") {
        this.prefillPosts.push(request.postData() ?? "");
        return this.answer(route, this.stubs.postPrefill, "post prefill");
      }
      if (pathname === "/api/v1/case/prefill/redeem/" && method === "POST") {
        this.prefillRedeemPosts.push(request.postData() ?? "");
        return this.answer(route, this.stubs.postPrefillRedeem, "post prefill redeem");
      }
      if (pathname === "/api/v1/reports/draft/" && method === "GET") {
        return this.answer(route, this.stubs.getDraftReport, "get draft report");
      }
      if (pathname === "/api/v1/support/contact/" && method === "GET") {
        return this.answer(route, this.stubs.getContactMeta, "get contact meta");
      }
      if (pathname === "/api/v1/support/tickets/" && method === "POST") {
        this.ticketPosts.push({ body: request.postData() ?? "", csrf: request.headers()["x-csrftoken"] });
        return this.answer(route, this.stubs.postTicket, "post ticket");
      }
      if (pathname === "/api/v1/public-api/" && method === "GET") {
        return this.answer(route, this.stubs.getPublicApi, "get public api");
      }
      this.unstubbed.push(`${method} ${pathname}`);
      await route.abort("failed");
    });
  }

  private async answer(route: Route, stub: Answer | undefined, name: string): Promise<void> {
    if (!stub) {
      this.unstubbed.push(`${name} (no stub set)`);
      return route.abort("failed");
    }
    if (name === "session") {
      // The session endpoint issues the CSRF cookie, so writes reach the POST.
      const original = route.fulfill.bind(route);
      route.fulfill = (options) =>
        original({
          ...options,
          headers: { ...options?.headers, "Set-Cookie": "csrftoken=e2e-token; Path=/; SameSite=Lax" },
        });
    }
    if (name === "get preview") slimmed(route, false);
    if (name === "post share view" || name === "post received view") slimmed(route, true);
    await stub(route);
  }
}

/** A test whose `api` starts empty and fails at the end if the page asked for an unstubbed API. */
export const test = base.extend<{ api: Api }>({
  api: async ({ page }, provide) => {
    const api = new Api();
    await api.attach(page);
    await provide(api);
    expect(api.unstubbed, "unstubbed API requests").toEqual([]);
  },
});

export { expect };

/** Fails the test on any uncaught page error or console error. */
export function watchErrors(page: Page): string[] {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(`pageerror: ${error.message}`));
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(`console: ${message.text()}`);
  });
  return errors;
}
