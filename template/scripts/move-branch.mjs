// managed by project-template: change it upstream
import { parseArgs } from "node:util";
import { mustOutput, repoSlug, runCli, runGh } from "./cli-tools.mjs";

const BRANCHES = new Set(["staging", "main"]);
const FULL_SHA = /^[0-9a-f]{40}$/;
const USAGE = "usage: move-branch.mjs --branch staging|main --sha <40-character commit sha>";

/** @typedef {import("./cli-tools.mjs").Run} Run */

/** @param {Run} gh @param {{ repo: string; branch: string; sha: string }} move @returns {"unchanged" | "created" | "moved"} what happened; a move is never forced, so GitHub refuses one that is not a fast-forward */
export function moveBranch(gh, { repo, branch, sha }) {
  const ref = `refs/heads/${branch}`;
  const select = `.[] | select(.ref == "${ref}") | .object.sha`;
  const current = mustOutput("gh", gh, [
    "api",
    `repos/${repo}/git/matching-refs/heads/${branch}`,
    "--jq",
    select,
  ]).trim();
  if (current === sha) return "unchanged";
  if (current === "") {
    mustOutput("gh", gh, [
      "api",
      "--method",
      "POST",
      `repos/${repo}/git/refs`,
      "-f",
      `ref=${ref}`,
      "-f",
      `sha=${sha}`,
    ]);
    return "created";
  }
  const update = `repos/${repo}/git/refs/heads/${branch}`;
  mustOutput("gh", gh, [
    "api",
    "--method",
    "PATCH",
    update,
    "-f",
    `sha=${sha}`,
    "-F",
    "force=false",
  ]);
  return "moved";
}

/** @param {string[]} args the command line after the script name @returns {number} the exit code */
function main(args) {
  const { values } = parseArgs({
    args,
    options: { branch: { type: "string" }, sha: { type: "string" } },
  });
  const { branch = "", sha = "" } = values;
  if (!BRANCHES.has(branch) || !FULL_SHA.test(sha)) throw new Error(USAGE);
  // eslint-disable-next-line no-restricted-properties -- CLI entry reads the repository CI sets
  const { GH_REPO: fromEnv = "" } = process.env;
  const done = moveBranch(runGh, { repo: repoSlug(runGh, fromEnv), branch, sha });
  const said = { unchanged: "is already at", created: "was created at", moved: "moved to" };
  process.stdout.write(`${branch} ${said[done]} ${sha}\n`);
  return 0;
}

runCli("move-branch", import.meta.url, main);
