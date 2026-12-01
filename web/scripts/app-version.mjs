// The release number the footer shows, by the same rule as Django's settings.APP_VERSION
// (mawareeth/settings.py): the publish workflow passes APP_VERSION; otherwise the repository's
// VERSION (major.minor) with the patch after the latest v<major.minor>.N release tag + "-dev"
// (".0-dev" without git or tags). The Docker web stage copies VERSION to /VERSION, which is
// this default path from /web/scripts/.
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

export const DEFAULT_VERSION_FILE = new URL("../../VERSION", import.meta.url);

const RELEASED = /^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(-[0-9A-Za-z.-]+)?$/;
const BASE = /^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$/;

/**
 * The release tags v<base>.* in the repository's history, or none without git (the Docker web
 * stage has no .git; a release passes APP_VERSION there).
 * @param {string} base
 * @returns {string[]}
 */
export function gitReleaseTags(base) {
  try {
    const cwd = fileURLToPath(new URL(".", DEFAULT_VERSION_FILE));
    const out = execFileSync("git", ["tag", "--merged", "HEAD", "--list", `v${base}.*`], {
      cwd,
      encoding: "utf8",
      stdio: ["ignore", "pipe", "ignore"],
      timeout: 5000,
    });
    return out.split(/\s+/).filter(Boolean);
  } catch {
    return [];
  }
}

/**
 * @param {{ APP_VERSION?: string }} [env]
 * @param {string | URL} [versionFile]
 * @param {(base: string) => string[]} [releaseTags]
 */
export function appVersion(env = process.env, versionFile = DEFAULT_VERSION_FILE, releaseTags = gitReleaseTags) {
  const released = env.APP_VERSION?.trim();
  if (released) {
    if (!RELEASED.test(released)) throw new Error(`APP_VERSION must be major.minor.patch, not "${released}".`);
    return released;
  }
  const base = readFileSync(versionFile, "utf8").trim();
  if (!BASE.test(base)) throw new Error("The VERSION file must contain major.minor.");
  const prefix = `v${base}.`;
  const patches = releaseTags(base)
    .filter((tag) => tag.startsWith(prefix) && /^(0|[1-9][0-9]*)$/.test(tag.slice(prefix.length)))
    .map((tag) => Number(tag.slice(prefix.length)));
  return `${base}.${patches.length > 0 ? Math.max(...patches) + 1 : 0}-dev`;
}

// The footer's version markup, shared by the component test and check-export.
export function versionMarkup(version) {
  return `<span dir="ltr" translate="no" data-app-version="">v${version}</span>`;
}
