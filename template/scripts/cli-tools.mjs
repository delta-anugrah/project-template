// managed by project-template: change it upstream
import { spawnSync } from "node:child_process";
import { pathToFileURL } from "node:url";

export const FAILED_EXIT = 1;
/** Separates the fields of one git log record (%x1f). */
export const FIELD_SEPARATOR = "\u001f";
export const FULL_SHA = /^[0-9a-f]{40}$/;
const SHORT_SHA_LENGTH = 7;
const RECORD_SEPARATOR = "\u001e";
const COMMIT_FORMAT = "--format=%H%x1f%s%x1f%b%x1e";
const NOT_ANCESTOR = 1;
const MAX_OUTPUT_BYTES = 67_108_864;
const SLUG_PARTS = 2;

/** @typedef {{ code: number; stdout: string; stderr?: string }} Result */

/** @typedef {(args: string[]) => Result} Run */

/** @typedef {(args: string[]) => Result | Promise<Result>} AsyncRun a runner that may answer later, such as a test double or a live terminal */

/** @typedef {{ sha: string; subject: string; body: string }} Commit */

/** @param {string} sha @returns {string} the short form people read in logs and messages */
export const shortSha = (sha) => sha.slice(0, SHORT_SHA_LENGTH);

/** @param {string} tool @returns {Run} a runner that never throws: a tool that cannot start is exit 1 with the reason in stderr */
function runner(tool) {
  return (args) => {
    const { status, stdout, stderr, error } = spawnSync(tool, args, {
      encoding: "utf8",
      maxBuffer: MAX_OUTPUT_BYTES,
    });
    return {
      code: status ?? FAILED_EXIT,
      stdout: stdout ?? "",
      stderr: error === undefined ? (stderr ?? "") : error.message,
    };
  };
}

export const runGit = runner("git");
export const runGh = runner("gh");
export const runDocker = runner("docker");

/** @param {string} tool @param {Run} run @param {string[]} args @returns {string} stdout of a command that must succeed */
export function mustOutput(tool, run, args) {
  return outputOf(tool, args, run(args));
}

/** @param {string} tool @param {string[]} args @param {Result} result @returns {string} stdout of a result that must be a success */
export function outputOf(tool, args, { code, stdout, stderr = "" }) {
  if (code !== 0) {
    const detail = stderr.trim() === "" ? "" : `: ${stderr.trim()}`;
    throw new Error(`${tool} ${args.join(" ")} failed with exit ${code}${detail}`);
  }
  return stdout;
}

/** @param {Run} git @param {string} range a git revision range, or one ref for its whole history @returns {Commit[]} the non-merge commits in the range, newest first */
export function commitsIn(git, range) {
  return mustOutput("git", git, ["log", "--no-merges", COMMIT_FORMAT, range])
    .split(RECORD_SEPARATOR)
    .filter((record) => record.trim() !== "")
    .map((record) => {
      const [sha = "", subject = "", body = ""] = record.replace(/^\n/, "").split(FIELD_SEPARATOR);
      return { sha, subject, body: body.trim() };
    });
}

/** @param {string} ancestor @param {string} descendant @returns {string[]} the git args that ask whether descendant contains ancestor */
export const ancestryArgs = (ancestor, descendant) => [
  "merge-base",
  "--is-ancestor",
  ancestor,
  descendant,
];

/** @param {string[]} args ancestryArgs @param {Result} result what git answered @returns {boolean} exit 0 is yes and exit 1 is no; any other exit is a git failure and throws */
export function ancestryAnswer(args, result) {
  if (result.code === NOT_ANCESTOR) return false;
  outputOf("git", args, result);
  return true;
}

/** @param {Run} git @param {string} ancestor @param {string} descendant @returns {boolean} true when descendant contains ancestor */
export function isAncestor(git, ancestor, descendant) {
  const args = ancestryArgs(ancestor, descendant);
  return ancestryAnswer(args, git(args));
}

/** @param {string} text @returns {unknown[]} one parsed JSON value per non-empty line, as `gh api --jq .[]` prints them */
export function jsonLines(text) {
  return text
    .split("\n")
    .filter((line) => line.trim() !== "")
    .map((line) => /** @type {unknown} */ (JSON.parse(line)));
}

/** @param {Run} gh @param {string} fromEnv the GH_REPO value, empty when unset @returns {string} owner/repo from GH_REPO, else from the repository of the current directory */
export function repoSlug(gh, fromEnv) {
  const slug =
    fromEnv.trim() === ""
      ? mustOutput("gh", gh, ["repo", "view", "--json", "nameWithOwner", "-q", ".nameWithOwner"])
      : fromEnv;
  return slug.trim().split("/").slice(-SLUG_PARTS).join("/");
}

/** @param {string} name script name for error lines @param {string} moduleUrl import.meta.url of the script @param {(args: string[]) => number | Promise<number>} main runs only when the script is the entry point */
export function runCli(name, moduleUrl, main) {
  const [, entry = "", ...rest] = process.argv;
  if (moduleUrl !== pathToFileURL(entry).href) return;
  /** @param {unknown} error */
  const fail = (error) => {
    process.stderr.write(`${name}: ${error instanceof Error ? error.message : String(error)}\n`);
    process.exitCode = FAILED_EXIT;
  };
  Promise.resolve(rest)
    .then(main)
    .then((code) => {
      process.exitCode = code;
    }, fail);
}
