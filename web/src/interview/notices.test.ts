import assert from "node:assert/strict";
import test from "node:test";

import { terms } from "@/i18n/terms.generated";
import { suppliedFactsText } from "./notices";

test("the supplied-facts text depends on the Locale's catalog and on whether an amount was entered", () => {
  for (const locale of ["ar", "en", "fr"]) {
    const catalog = (terms as Record<string, Record<string, string>>)[locale];
    assert.equal(suppliedFactsText(catalog, true), catalog["notice.supplied_facts"]);
    assert.equal(suppliedFactsText(catalog, false), catalog["notice.supplied_facts_no_amount"]);
    assert.notEqual(suppliedFactsText(catalog, true), suppliedFactsText(catalog, false));
  }
  assert.equal(suppliedFactsText({}, true), null);
});
