// The release number the footer shows, by the same rule as Django's settings.APP_VERSION
// (mawareeth/settings.py): the publish workflow passes APP_VERSION; otherwise the repository's
// VERSION (major.minor) + ".0-dev". The Docker web stage copies VERSION to /VERSION, which is
// this default path from /web/scripts/.
import { readFileSync } from "node:fs";

export const DEFAULT_VERSION_FILE = new URL("../../VERSION", import.meta.url);

const RELEASED = /^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(-[0-9A-Za-z.-]+)?$/;
const BASE = /^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$/;

/**
 * @param {{ APP_VERSION?: string }} [env]
 * @param {string | URL} [versionFile]
 */
export function appVersion(env = process.env, versionFile = DEFAULT_VERSION_FILE) {
  const released = env.APP_VERSION?.trim();
  if (released) {
    if (!RELEASED.test(released)) throw new Error(`APP_VERSION must be major.minor.patch, not "${released}".`);
    return released;
  }
  const base = readFileSync(versionFile, "utf8").trim();
  if (!BASE.test(base)) throw new Error("The VERSION file must contain major.minor.");
  return `${base}.0-dev`;
}

// The footer's version markup, shared by the component test and check-export.
export function versionMarkup(version) {
  return `<span dir="ltr" translate="no" data-app-version="">v${version}</span>`;
}
