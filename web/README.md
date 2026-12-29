# Mawareeth web

The Next.js frontend, built as a static export and served by Django from the site root (`/<locale>/...`). The landing page links to `/<locale>/interview/` (zero-signup case start). Only the landing, about, terms and privacy pages (plus `robots.txt`, `sitemap.xml` and `llms.txt`) are indexable; every other page is `noindex`. Old `/app/...` URLs redirect to the same path without the prefix.

## Local development

Use the Node version in `.nvmrc`. Run Django and Next side by side:

```console
uv run python manage.py runserver
cd web
npm ci
npm run dev
```

Open <http://localhost:3000/>, which redirects to the Arabic landing page `/ar/` (also `/en/` and `/fr/`). In development only, Next forwards `/api/*` to `localhost:8000`, so the browser still sees one origin.

Without a `web-dist/` directory, which is the normal case in development, Django itself answers `/<locale>/` with 404. Use the Next dev server for these pages.

## Checks

These are what the `web` and `web-e2e` jobs in `.github/workflows/django.yml` run. `web-e2e` runs the browser tests, split across six runners with `--shard`:

```console
npm ci
npm run lint
npm run typecheck
npm test
npm run build
node scripts/check-export.mjs
npx playwright install --with-deps chromium
npm run test:e2e
```

`npm run build` writes the export to `out/`. The support WhatsApp number is read from `WHATSAPP_NUMBER` at build time; there is no default, and without it the WhatsApp links are hidden. Release images take it from the `WHATSAPP_NUMBER` GitHub repository variable, and the release workflow refuses to build when it is unset.

## The API page

`/<locale>/api/` explains the public API and MCP server. It is static, except for the free limit, which it reads when viewed from `GET /api/v1/public-api/` (Django's `PUBLIC_API_FREE_PER_IP_PER_HOUR`; the request does not count against the limit). It never calls `/api/public/v1/`. Its example requests are data in `src/app/[locale]/api/examples.json`, which `public_api/tests/test_page_examples.py` posts to the server. The MCP protocol revisions the page names are `mcp.revisions` there, which the same test holds equal to the server's.

## Browser tests

`npm run test:e2e` runs the Playwright suite in `e2e/` against the built export in `out/`, so run `npm run build` first, with `WHATSAPP_NUMBER=+15555550100` set (the fictional number the Contact tests expect); locally, `npx playwright install chromium` is enough. A small static server (`e2e/serve.mjs`) serves the export, and every `/api/v1/` request is answered by stubs in `e2e/api.ts`, so neither Django nor PostgreSQL is needed. The suite covers hydration, the interview's states, no automatic retry, RTL, keyboard use, reduced motion, the no-JavaScript fallback, axe accessibility checks, the school comparison, and recovery from failed or stale script chunks. The `csp` project starts a second server that sends the production Content-Security-Policy, so it needs Python 3 on PATH (`python` on Windows, `python3` elsewhere, or set `E2E_PYTHON`).

## Limits of a static export

There is no server-side rendering, Next middleware or image optimization, and every route must be known at build time. Adding a route means updating the `Messages` type in `src/i18n/messages.ts`, every `src/i18n/locales/<code>.messages.ts` and `scripts/check-export.mjs`. Adding a Locale means an entry in `i18n/locales.json`, its term catalog, its `src/i18n/locales/<code>.messages.ts` and `<code>.public.ts`, and `npm run i18n:write`; Django's `LANGUAGES` and the language switcher derive from the registry. Follow [i18n/ADD_A_LOCALE.md](../i18n/ADD_A_LOCALE.md).
