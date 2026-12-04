import { test } from "node:test";
import assert from "node:assert/strict";

import { locales } from "./messages.ts";
import { publicText } from "./public-pages.ts";

// The retention facts the support deletion job implements (deploy/README.md, "Support data retention and deletion").
// The privacy text is owned by Epic 12; this guards that every locale still states them.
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
