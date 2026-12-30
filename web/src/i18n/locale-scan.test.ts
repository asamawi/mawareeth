import assert from "node:assert/strict";
import { test } from "node:test";

import { checkPages, createScanner } from "../../scripts/locale-scan.mjs";

const PAGE_ERROR = "Die Seite wurde nicht geladen";
const OWN_NAME = "Deutsch (Deutschland)";
const texts = {
  en: { messages: ["The family you entered is saved", "This page did not load"], terms: ["A first draft, not a ruling"], public: ["Divide an estate between heirs"] },
  de: { messages: ["Die Familie wurde gespeichert", PAGE_ERROR, OWN_NAME], terms: ["Ein erster Entwurf, kein Urteil"], public: ["Den Nachlass & die Erben teilen"] },
};
const scanner = () => createScanner(texts, [PAGE_ERROR, OWN_NAME]);
const SCRIPT = "/_next/static/chunks/a.js";
const page = (body: string) => ({ name: "out/en/account/index.html", locale: "en", html: `<html><script src="${SCRIPT}"></script>${body}</html>` });
const check = (body: string, script: string | null = "") => checkPages([page(body)], scanner(), () => script);

test("a page and script with the Locale's own text pass", () => {
  assert.deepEqual(check(`<p>${texts.en.messages[0]}</p><p>${texts.en.public[0]}</p>`, `x="${texts.en.terms[0]}"`), []);
});

test("a foreign message in a script is reported", () => {
  assert.deepEqual(check("", `x="${texts.de.messages[0]}"`), [
    `out/en/account/index.html loads ${SCRIPT}, which contains de text "${texts.de.messages[0]}"`,
  ]);
});

test("a foreign term in a script is reported, also when escaped", () => {
  const escaped = texts.de.terms[0].replace("E", "\\u0045");
  assert.equal(check("", `x="${escaped}"`).length, 1);
});

test("foreign text in the HTML payload is reported", () => {
  assert.deepEqual(check(`<script>self.__next_f.push([1,"{\\"text\\":\\"${texts.de.terms[0]}\\"}"])</script>`), [
    `out/en/account/index.html contains de text "${texts.de.terms[0]}"`,
  ]);
  assert.equal(check("<p>Den Nachlass &amp; die Erben teilen</p>").length, 1);
});

test("the error page text and the switcher's own names are allowed", () => {
  assert.deepEqual(check(`<a>${OWN_NAME}</a>`, `x=["${PAGE_ERROR}","${OWN_NAME}"]`), []);
});

test("a referenced script that is missing is a problem", () => {
  assert.deepEqual(check("", null), [`out/en/account/index.html references ${SCRIPT}, which is missing`]);
});

test("each script is read once", () => {
  let reads = 0;
  checkPages([page(""), page("")], scanner(), () => { reads += 1; return ""; });
  assert.equal(reads, 1);
});

test("a Locale needs markers for its messages and for its terms", () => {
  assert.deepEqual(createScanner({ ...texts, de: { ...texts.de, terms: ["kurz"] } }, []).problems, [
    "no distinctive string of the de terms to look for",
  ]);
});
