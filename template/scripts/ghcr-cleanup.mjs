// managed by project-template: change it upstream
import { execFileSync } from "node:child_process";
import { pathToFileURL } from "node:url";

/** @typedef {{ id: number; tags: string[]; created: string }} Version */

const KEEP_NEWEST = 20;
const PAGE_SIZE = 100;
const FAILED_EXIT = 1;
const SHA_TAG = "sha-";
const JQ_VERSION = "{ id, tags: .metadata.container.tags, created: .created_at }";

/** @param {unknown} value @returns {value is Record<string, unknown>} */
function isRecord(value) {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

/** The ids of old sha images to delete: only a tagged version whose tags all start with sha- is a candidate, so a release (v*), any other tag and an untagged manifest that an image still uses are never touched. @param {Version[]} versions every version of one package @param {number} [keep] how many of the newest sha images stay @returns {number[]} the ids to delete, newest first */
export function cleanupPlan(versions, keep = KEEP_NEWEST) {
  return versions
    .filter(({ tags }) => tags.length > 0 && tags.every((tag) => tag.startsWith(SHA_TAG)))
    .sort((a, b) => Date.parse(b.created) - Date.parse(a.created) || b.id - a.id)
    .slice(keep)
    .map(({ id }) => id);
}

/** @param {string} text one JSON version per line, as `gh api --paginate --jq` prints them @returns {Version[]} the versions; a missing tag list becomes none */
export function parseVersions(text) {
  return text
    .split("\n")
    .filter((line) => line.trim() !== "")
    .map((line) => {
      /** @type {unknown} */
      const version = JSON.parse(line);
      if (
        !isRecord(version) ||
        typeof version.id !== "number" ||
        typeof version.created !== "string"
      ) {
        throw new Error(`not a package version: ${line}`);
      }
      const tags = Array.isArray(version.tags)
        ? version.tags.filter((tag) => typeof tag === "string")
        : [];
      return { id: version.id, tags, created: version.created };
    });
}

/** @param {string[]} args @returns {string} what gh printed */
function gh(args) {
  return execFileSync("gh", args, { encoding: "utf8", stdio: ["ignore", "pipe", "pipe"] });
}

/** @param {unknown} error @returns {string} */
function messageOf(error) {
  const stderr = isRecord(error) ? error.stderr : undefined;
  return String(stderr ?? error);
}

/** The only place that talks to GitHub; --paginate follows every page, so the plan sees all versions. @param {string} repository owner/repo @param {string} target the image target @param {string | undefined} apply the GHCR_CLEANUP_APPLY value @returns {number} the exit code */
function main(repository, target, apply) {
  const [owner = "", repo = ""] = repository.split("/");
  const pkg = encodeURIComponent(`${repo.toLowerCase()}/${target}`);
  const kind =
    gh([`api`, `users/${owner}`, `--jq`, `.type`]).trim() === "Organization" ? "orgs" : "users";
  const base = `${kind}/${owner}/packages/container/${pkg}/versions`;
  let listing;
  try {
    listing = gh([
      "api",
      "--paginate",
      `${base}?per_page=${PAGE_SIZE}`,
      "--jq",
      `.[] | ${JQ_VERSION}`,
    ]);
  } catch (error) {
    if (!messageOf(error).includes("HTTP 404")) throw error;
    process.stdout.write(
      `::warning::${repo}/${target}: the package is missing or the token cannot see it. Check the package's Actions access and its link to this repository\n`,
    );
    return 0;
  }
  const plan = cleanupPlan(parseVersions(listing));
  const word = plan.length === 1 ? "version" : "versions";
  if (apply !== "true") {
    process.stdout.write(
      `${repo}/${target}: would delete ${plan.length} ${word}: ${plan.join(" ") || "none"}\n`,
    );
    process.stdout.write(
      "::notice::Dry run. Set the repository variable GHCR_CLEANUP_APPLY to true to delete\n",
    );
    return 0;
  }
  for (const id of plan) gh(["api", "-X", "DELETE", `${base}/${id}`]);
  process.stdout.write(`${repo}/${target}: deleted ${plan.length} ${word}\n`);
  return 0;
}

const [, entry = "", repository = "", target = ""] = process.argv;
if (import.meta.url === pathToFileURL(entry).href) {
  try {
    // eslint-disable-next-line no-restricted-properties -- CLI entry reads the workflow input
    process.exitCode = main(repository, target, process.env.APPLY);
  } catch (error) {
    process.stderr.write(`ghcr-cleanup: ${messageOf(error)}\n`);
    process.exitCode = FAILED_EXIT;
  }
}
