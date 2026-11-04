// managed by project-template: change it upstream
import { outputOf, runCli, runGh } from "./cli-tools.mjs";
import { normalizeVersion } from "./next-version.mjs";

const NOT_FOUND = "release not found";
const USAGE = "usage: github-release.mjs latest | exists <version>";

/** @typedef {import("./cli-tools.mjs").AsyncRun} Run */

/** @param {Run} gh @param {string | undefined} tag the release's tag; none reads the latest release @returns {Promise<string | null>} the tag, or null when there is no such release; any other gh failure throws */
async function releaseTag(gh, tag) {
  const args = ["release", "view", ...(tag === undefined ? [] : [tag])];
  const full = [...args, "--json", "tagName", "--jq", ".tagName"];
  const result = await gh(full);
  if (result.code !== 0 && (result.stderr ?? "").includes(NOT_FOUND)) return null;
  return outputOf("gh", full, result).trim();
}

/** @param {Run} gh @returns {Promise<string | null>} the tag of the latest GitHub Release, or null when there is none */
export function latestRelease(gh) {
  return releaseTag(gh, undefined);
}

/** @param {Run} gh @param {string} version x.y.z @returns {Promise<boolean>} true when a GitHub Release has the tag v<version> */
export async function releaseExists(gh, version) {
  return (await releaseTag(gh, `v${version}`)) !== null;
}

/** @param {string[]} args `latest`, or `exists <version>` @returns {Promise<number>} the exit code */
async function main([command, version = ""]) {
  if (command === "latest") {
    process.stdout.write(`${(await latestRelease(runGh)) ?? ""}\n`);
    return 0;
  }
  if (command !== "exists") throw new Error(USAGE);
  const wanted = normalizeVersion(version);
  // A malformed version is no release; release-plan.mjs refuses it with its own line.
  const exists = wanted !== null && (await releaseExists(runGh, wanted));
  process.stdout.write(`${String(exists)}\n`);
  return 0;
}

runCli("github-release", import.meta.url, main);
