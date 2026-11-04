// managed by project-template: change it upstream
import { readFileSync } from "node:fs";
import { compareVersions, normalizeVersion } from "./next-version.mjs";
import { mustOutput, runCli, runGh } from "./cli-tools.mjs";

const ANSWERS_FILE = ".copier-answers.yml";
const SOURCES = [
  /^gh:([\w.-]+)\/([\w.-]+?)(?:\.git)?$/,
  /^https:\/\/github\.com\/([\w.-]+)\/([\w.-]+?)(?:\.git)?\/?$/,
  /^(?:ssh:\/\/)?git@github\.com[:/]([\w.-]+)\/([\w.-]+?)(?:\.git)?$/,
];
// `git describe` output such as v0.5.0-3-gabc1234: the project sits after that tag.
const DESCRIBE = /^(v?\d+\.\d+\.\d+)-\d+-g[0-9a-f]+$/;

/** @typedef {{ srcPath: string; commit: string }} Answers */

/** @param {string} srcPath the `_src_path` copier recorded @returns {string | null} owner/repo for a GitHub source, null for anything else (a local path, another host) */
export function templateRepo(srcPath) {
  for (const pattern of SOURCES) {
    const match = pattern.exec(srcPath.trim());
    if (match !== null) return match.slice(1).join("/");
  }
  return null;
}

/** @param {string} commit the `_commit` copier recorded @returns {string | null} x.y.z of the tag the project is at or after, null when it is not a release tag */
export function currentVersion(commit) {
  const trimmed = commit.trim();
  return normalizeVersion(DESCRIBE.exec(trimmed)?.[1] ?? trimmed);
}

/** @param {string} current the project's template version @param {string[]} tags the template's tag names @returns {string | null} the highest vX.Y.Z above current, pre-releases ignored */
export function newerTag(current, tags) {
  const base = currentVersion(current);
  if (base === null) throw new Error(`not a version: ${current}`);
  const higher = tags
    .filter((tag) => tag.startsWith("v") && normalizeVersion(tag) !== null)
    .filter((tag) => compareVersions(tag, base) > 0)
    .sort((a, b) => compareVersions(b, a));
  return higher[0] ?? null;
}

/** @param {string} text the .copier-answers.yml content @returns {Answers} the source and commit, empty when absent */
export function parseAnswers(text) {
  /** @param {string} key */
  const valueOf = (key) => {
    const line = text.split("\n").find((entry) => entry.startsWith(`${key}:`)) ?? "";
    return line
      .slice(key.length + 1)
      .trim()
      .replace(/^(["'])(.*)\1$/, "$2");
  };
  return { srcPath: valueOf("_src_path"), commit: valueOf("_commit") };
}

/** @param {Answers} answers @param {(repo: string) => string[]} listTags @returns {{ tag: string | null; notice: string | null }} the newer tag, or why the check cannot run */
export function updateCheck({ srcPath, commit }, listTags) {
  const repo = templateRepo(srcPath);
  if (repo === null) {
    return {
      tag: null,
      notice: `${srcPath} is not a GitHub repository, so updates are not checked`,
    };
  }
  if (currentVersion(commit) === null) {
    return { tag: null, notice: `${commit} is not a release tag, so updates are not checked` };
  }
  return { tag: newerTag(commit, listTags(repo)), notice: null };
}

/** @param {string} repo owner/repo @returns {string[]} the tag names; gh reads GH_TOKEN from the environment */
function ghTags(repo) {
  const args = ["api", "--paginate", `repos/${repo}/tags`, "--jq", ".[].name"];
  return mustOutput("gh", runGh, args)
    .split("\n")
    .filter((line) => line.trim() !== "");
}

/** @returns {number} the exit code; prints the newer tag, or nothing */
function main() {
  const { tag, notice } = updateCheck(parseAnswers(readFileSync(ANSWERS_FILE, "utf8")), ghTags);
  if (notice !== null) process.stderr.write(`::notice::${notice}\n`);
  if (tag !== null) process.stdout.write(`${tag}\n`);
  return 0;
}

runCli("template-version", import.meta.url, main);
