import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import { locales } from "./messages.ts";
import { publicText } from "./public-pages.ts";

// The retention facts the support deletion job implements (deploy/README.md, "Support data retention and deletion").
// This guards that every locale still states them, and the figures the public API code and the backup use.
function flatText(value: unknown): string[] {
  if (typeof value === "string") return [value];
  if (Array.isArray(value)) return value.flatMap(flatText);
  if (value && typeof value === "object") return Object.values(value).flatMap(flatText);
  return [];
}

test("every locale's privacy text has a support-Ticket statement with the 12-month and 30-day facts", () => {
  for (const locale of locales) {
    const strings = flatText(publicText[locale].privacy);
    const statement = strings.find((s) => /\b12\b/.test(s) && /\b30\b/.test(s));
    assert.ok(statement, `${locale}: no statement naming 12 and 30`);
  }
});

/** The one number `pattern` captures in a file of the repository. */
function figure(path: string, pattern: RegExp): string {
  const found = readFileSync(new URL(`../../../${path}`, import.meta.url), "utf8").match(pattern);
  assert.ok(found, `${path}: ${pattern} not found`);
  return found[1];
}

test("every locale's privacy text states the periods of prefilled links, API usage counts and backups as configured", () => {
  const linkDays = figure("public_api/prefill.py", /^LIFETIME = timedelta\(days=(\d+)\)/m);
  const usageMonths = figure("mawareeth/settings.py", /^PUBLIC_API_USAGE_RETENTION_MONTHS = (\d+)/m);
  const backupMonths = figure("deploy/backup.sh", /^retention=\(.*--keep-monthly (\d+)\)/m);
  for (const locale of locales) {
    const { blocks } = publicText[locale].privacy;
    const api = blocks.filter((block) => block.kind === "ul").at(-1);
    assert.ok(api && api.kind === "ul" && api.items.length === 3, `${locale}: the API list`);
    const [links, limit, keys] = api.items.map((item) => item.join(" "));
    assert.match(links, new RegExp(`\\b${linkDays}\\b`), `${locale}: prefilled links`);
    assert.match(limit, /\bIP\b/, `${locale}: hourly limit`);
    assert.match(keys, new RegExp(`\\b${usageMonths}\\b`), `${locale}: API usage counts`);
    assert.match(keys, /\b30\b/, `${locale}: erasure of the holder's details`);
    const backups = blocks[blocks.indexOf(api) + 2];
    assert.ok(backups.kind === "p", `${locale}: backups`);
    assert.match(backups.parts.join(" "), new RegExp(`\\b${backupMonths}\\b`), `${locale}: backups`);
  }
});
