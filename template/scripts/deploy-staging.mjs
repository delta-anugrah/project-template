// managed by project-template: change it upstream
import { parseArgs } from "node:util";
import { FAILED_EXIT, outputOf, runCli, runGit } from "./cli-tools.mjs";
import { SERVER_DEPLOY_NOT_ACTIVE } from "./release-plan.mjs";
import { fetchOrigin, ghWithLiveWatch, must, runWorkflow } from "./workflow-run.mjs";

/** promote.yml names each run `promote <sha>` (its run-name), which is how a dispatched run is found again. */
export const RUN_TITLE_PREFIX = "promote ";

const WORKFLOW = "promote.yml";
const DEV_REF = "origin/dev";
const STAGING_REF = "refs/remotes/origin/staging";
const USAGE = "usage: make deploy-staging [SHA=<commit on dev>]";
const SHA_INPUT = /^[0-9a-f]{7,40}$/;
const NOT_FOUND = 1;
const SHORT_SHA = 7;

/** @typedef {import("./workflow-run.mjs").Run} Run */

/** @typedef {{ git: Run; gh: Run; print: (line: string) => void; sleep?: (ms: number) => Promise<void> }} Deps */

/** @param {Run} git @param {string[]} args @returns {Promise<boolean>} true on exit 0, false on exit 1; any other exit throws */
async function gitYesNo(git, args) {
  const result = await git(args);
  if (result.code !== NOT_FOUND) outputOf("git", args, result);
  return result.code === 0;
}

/** @param {Run} git @param {string | undefined} sha @returns {Promise<string>} the full commit SHA to promote */
async function resolveTarget(git, sha) {
  const ref = sha ?? DEV_REF;
  const target = (await must("git", git, ["rev-parse", "--verify", `${ref}^{commit}`])).trim();
  if (!(await gitYesNo(git, ["merge-base", "--is-ancestor", target, DEV_REF]))) {
    throw new Error(`${target} is not on dev: only commits on ${DEV_REF} are promoted`);
  }
  return target;
}

/** @param {Run} git @param {string} target @param {(line: string) => void} print */
async function printCommits(git, target, print) {
  const staging = await git(["rev-parse", "--verify", "--quiet", STAGING_REF]);
  if (staging.code !== 0 && staging.code !== NOT_FOUND) outputOf("git", ["rev-parse"], staging);
  const exists = staging.code === 0;
  if (exists && !(await gitYesNo(git, ["merge-base", "--is-ancestor", STAGING_REF, target]))) {
    throw new Error(`staging is not an ancestor of ${target}: staging only moves forward`);
  }
  const range = exists ? `${STAGING_REF}..${target}` : target;
  print(
    exists
      ? `Commits going to staging (${target.slice(0, SHORT_SHA)}):`
      : `staging does not exist yet: promote.yml creates it at ${target.slice(0, SHORT_SHA)}. Commits:`,
  );
  const log = (await must("git", git, ["log", "--format=%h %s", range])).trim();
  for (const line of log === "" ? ["(none: staging is already there)"] : log.split("\n")) {
    print(`  ${line}`);
  }
}

/** @param {{ sha?: string }} opts @param {Deps} deps @returns {Promise<number>} 0 when promote.yml moved staging to the commit */
export async function deployStaging({ sha }, { git, gh, print, sleep }) {
  if (sha !== undefined && !SHA_INPUT.test(sha)) throw new Error(USAGE);
  await fetchOrigin(git);
  const target = await resolveTarget(git, sha);
  await printCommits(git, target, print);
  const spec = {
    workflow: WORKFLOW,
    ref: "dev",
    inputs: { sha: target },
    title: `${RUN_TITLE_PREFIX}${target}`,
  };
  if (!(await runWorkflow(spec, { gh, print, sleep }))) return FAILED_EXIT;
  print(`staging is at ${target}`);
  print(SERVER_DEPLOY_NOT_ACTIVE);
  return 0;
}

/** @param {string[]} args the command line after the script name @returns {Promise<number>} the exit code */
function main(args) {
  const { values } = parseArgs({ args, options: { sha: { type: "string" } } });
  return deployStaging(
    { sha: values.sha },
    { git: runGit, gh: ghWithLiveWatch, print: (line) => process.stdout.write(`${line}\n`) },
  );
}

runCli("deploy-staging", import.meta.url, main);
