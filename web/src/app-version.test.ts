import assert from "node:assert/strict";
import { mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { test } from "node:test";

import { appVersion, DEFAULT_VERSION_FILE } from "../scripts/app-version.mjs";

function versionFile(contents: string) {
  const file = join(mkdtempSync(join(tmpdir(), "app-version-")), "VERSION");
  writeFileSync(file, contents);
  return file;
}

// Mirrors the Django rule's tests in mawareeth/tests.py.
test("a released APP_VERSION wins over the VERSION file", () => {
  assert.equal(appVersion({ APP_VERSION: "3.0.7" }, versionFile("9.9\n")), "3.0.7");
  assert.equal(appVersion({ APP_VERSION: " 3.0.7\n" }, versionFile("9.9\n")), "3.0.7");
});

test("without APP_VERSION the VERSION file gives a -dev version", () => {
  for (const env of [{}, { APP_VERSION: "" }, { APP_VERSION: "   " }]) {
    assert.equal(appVersion(env, versionFile("3.1\n")), "3.1.0-dev");
  }
});

test("the repository's VERSION file is the default", () => {
  assert.match(appVersion({}, DEFAULT_VERSION_FILE), /^\d+\.\d+\.0-dev$/);
});

test("malformed values fail the build", () => {
  for (const released of ["v3.0.16", "3.0", "abc1234", "3.0.16 extra"]) {
    assert.throws(() => appVersion({ APP_VERSION: released }, versionFile("3.0")), /APP_VERSION/, released);
  }
  for (const base of ["3", "3.0.1", "v3.0", ""]) {
    assert.throws(() => appVersion({}, versionFile(base)), /VERSION file/, base);
  }
});
