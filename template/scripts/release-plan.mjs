// managed by project-template: change it upstream
import { spawnSync } from "node:child_process";
import { parseArgs } from "node:util";
import { pathToFileURL } from "node:url";
import { compareVersions, nextVersion, normalizeVersion } from "./next-version.mjs";

export const SERVER_DEPLOY_NOT_ACTIVE =
  "The server deploy is not active yet (phase 2): no server was changed.";
export const BLOCKED_BY_HOTFIX =
  "main is not an ancestor of staging: merge the back-merge PR (main into dev), run make deploy-staging, then run make deploy-production again.";
export const UNREVIEWED =
  "Unreviewed release: required_approvals is 0, so no commit in it needed an approval.";

const FAILED_EXIT = 1;
const FIELD_SEPARATOR = "\u001f";
const RECORD_SEPARATOR = "\u001e";
const LOG_FORMAT = "--format=%s%x1f%b%x1e";
const MAIN_REF = "origin/main";
const STAGING_REF = "origin/staging";

/** @typedef {"normal" | "hotfix" | "blocked"} Mode */

/** @typedef {(args: string[]) => { code: number; stdout: string }} Git */

/** @typedef {{ mode: "normal" | "hotfix"; branch: "staging" | "main"; target: string; from: string | null; suggested: string; version?: string }} Plan */

/** @param {{ mainIsAncestorOfStaging: boolean; mainHeadTag: string | null }} state @returns {Mode} normal fast-forwards main to staging; hotfix releases main as it is; blocked waits for the back-merge */
export function releaseMode({ mainIsAncestorOfStaging, mainHeadTag }) {
  if (mainIsAncestorOfStaging) return "normal";
  return mainHeadTag === null ? "hotfix" : "blocked";
}

/** @param {string} version what the person typed @param {{ latest: string | null; releaseExists: boolean; tagTarget: string | null; target: string }} state latest is the newest release tag; tagTarget is the commit the version's tag already points at @returns {string[]} one line per problem; empty when the version can be released */
export function versionProblems(version, { latest, releaseExists, tagTarget, target }) {
  const wanted = normalizeVersion(version);
  if (wanted === null) return [`version must be x.y.z or vx.y.z, got: ${version}`];
  const problems = [];
  if (latest !== null && compareVersions(wanted, latest) <= 0) {
    problems.push(`version ${wanted} must be greater than the latest release ${latest}`);
  }
  if (releaseExists) problems.push(`a GitHub Release for v${wanted} already exists`);
  if (tagTarget !== null && tagTarget !== target) {
    problems.push(`tag v${wanted} already points at ${tagTarget}, not at ${target}`);
  }
  return problems;
}

/** @param {Git} git @param {string} ref @returns {string | null} the commit sha, or null when the ref does not exist */
function revParse(git, ref) {
  const { code, stdout } = git(["rev-parse", "--verify", "--quiet", `${ref}^{commit}`]);
  return code === 0 ? stdout.trim() : null;
}

/** @param {string} text @returns {string[]} the non-empty lines */
const linesOf = (text) => text.split("\n").filter((line) => line.trim() !== "");

/** @param {Git} git @param {string} target @param {string | null} skip a tag to leave out @returns {string | null} the newest release tag that target contains */
function latestTag(git, target, skip) {
  const { stdout } = git(["tag", "--merged", target, "--list", "v*"]);
  const [newest = null] = linesOf(stdout)
    .filter((tag) => tag !== skip && normalizeVersion(tag) !== null)
    .sort((a, b) => compareVersions(b, a));
  return newest;
}

/** @param {Git} git @param {string | null} from @param {string} target @returns {{ subject: string; body: string }[]} the non-merge commits in from..target */
function commitsBetween(git, from, target) {
  const range = from === null ? target : `refs/tags/${from}..${target}`;
  const { stdout } = git(["log", "--no-merges", LOG_FORMAT, range]);
  return stdout
    .split(RECORD_SEPARATOR)
    .filter((record) => record.trim() !== "")
    .map((record) => {
      const [subject = "", body = ""] = record.replace(/^\n/, "").split(FIELD_SEPARATOR);
      return { subject, body: body.trim() };
    });
}

/** @param {Git} git @returns {{ mode: Mode; branch: "staging" | "main"; target: string | null }} */
function readMode(git) {
  const main = revParse(git, MAIN_REF);
  const staging = revParse(git, STAGING_REF);
  const ancestor =
    main === null || git(["merge-base", "--is-ancestor", MAIN_REF, STAGING_REF]).code === 0;
  const tags = main === null ? "" : git(["tag", "--points-at", main, "--list", "v*"]).stdout;
  const [mainHeadTag = null] = linesOf(tags);
  const mode = releaseMode({ mainIsAncestorOfStaging: ancestor, mainHeadTag });
  return mode === "hotfix"
    ? { mode, branch: "main", target: main }
    : { mode, branch: "staging", target: staging };
}

/** @param {Git} git @param {string | undefined} latest the caller's latest release tag @param {string} target @param {string | null} wanted the normalized version being released @returns {string | null} the tag the range starts at */
function startTag(git, latest, target, wanted) {
  if (latest !== undefined) return `v${normalizeVersion(latest) ?? latest}`;
  return latestTag(git, target, wanted === null ? null : `v${wanted}`);
}

/** @param {string} problem @returns {{ plan: null; problems: string[] }} */
const refused = (problem) => ({ plan: null, problems: [problem] });

/** @param {Git} git @param {string} version what the person typed @param {string | null} from @param {string} target @returns {string[]} */
function checkVersion(git, version, from, target) {
  const wanted = normalizeVersion(version);
  return versionProblems(version, {
    latest: from,
    releaseExists: false,
    tagTarget: wanted === null ? null : revParse(git, `refs/tags/v${wanted}`),
    target,
  });
}

/** @param {{ git: Git; version?: string; latest?: string }} input @returns {{ plan: Plan | null; problems: string[] }} */
export function planRelease({ git, version, latest }) {
  const { mode, branch, target } = readMode(git);
  if (mode === "blocked") return refused(BLOCKED_BY_HOTFIX);
  if (target === null)
    return refused(`${STAGING_REF} does not exist: run make deploy-staging first`);
  const wanted = version === undefined ? null : normalizeVersion(version);
  const from = startTag(git, latest, target, wanted);
  if (from !== null && revParse(git, `refs/tags/${from}`) === null) {
    return refused(`tag ${from} does not exist`);
  }
  const suggested = nextVersion(from, commitsBetween(git, from, target));
  const problems = version === undefined ? [] : checkVersion(git, version, from, target);
  if (problems.length > 0) return { plan: null, problems };
  const plan = {
    mode,
    branch,
    target,
    from,
    suggested,
    ...(wanted === null ? {} : { version: wanted }),
  };
  return { plan, problems };
}

/** @type {Git} */
function runGit(args) {
  const { status, stdout } = spawnSync("git", args, { encoding: "utf8" });
  return { code: status ?? FAILED_EXIT, stdout };
}

/** @param {string[]} args the command line after the script name @returns {number} the exit code */
function main(args) {
  const { values } = parseArgs({
    args,
    options: { version: { type: "string" }, latest: { type: "string" } },
  });
  const { plan, problems } = planRelease({ git: runGit, ...values });
  for (const problem of problems) process.stderr.write(`${problem}\n`);
  if (plan !== null) process.stdout.write(`${JSON.stringify(plan)}\n`);
  return plan === null ? FAILED_EXIT : 0;
}

const [, entry = "", ...rest] = process.argv;
if (import.meta.url === pathToFileURL(entry).href) {
  try {
    process.exitCode = main(rest);
  } catch (error) {
    process.stderr.write(
      `release-plan: ${error instanceof Error ? error.message : String(error)}\n`,
    );
    process.exitCode = FAILED_EXIT;
  }
}
