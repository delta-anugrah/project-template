// managed by project-template: change it upstream
import { spawnSync } from "node:child_process";
import { parseArgs } from "node:util";
import { systemClock } from "../packages/core/src/clock.ts";
import { FAILED_EXIT, outputOf, runCli, runGh, runGit } from "./cli-tools.mjs";
import { SERVER_DEPLOY_NOT_ACTIVE } from "./release-plan.mjs";

/** promote.yml names each run `promote <sha>` (its run-name), which is how a dispatched run is found again. */
export const RUN_TITLE_PREFIX = "promote ";

const WORKFLOW = "promote.yml";
const DEV_REF = "origin/dev";
const STAGING_REF = "refs/remotes/origin/staging";
const USAGE = "usage: make deploy-staging [SHA=<commit on dev>]";
const SHA_INPUT = /^[0-9a-f]{7,40}$/;
const RUN_URL = /\/actions\/runs\/(\d+)/;
const NOT_FOUND = 1;
const SHORT_SHA = 7;
const LOOKUP_ATTEMPTS = 10;
const LOOKUP_DELAY_MS = 3000;
const LOOKUP_LIMIT = "20";
const CLOCK_SKEW_MS = 60_000;

/** @typedef {{ code: number; stdout: string; stderr: string }} Result */

/** @typedef {(args: string[]) => Promise<Result>} Run */

/** @typedef {{ git: Run; gh: Run; print: (line: string) => void; now: () => Date; sleep?: (ms: number) => Promise<void> }} Deps */

/** @typedef {{ databaseId: number; createdAt: string; displayTitle: string }} RunSummary */

/** @param {number} ms */
const pause = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

/** @param {string} tool @param {Run} run @param {string[]} args @returns {Promise<string>} stdout of a command that must succeed */
async function must(tool, run, args) {
  return outputOf(tool, args, await run(args));
}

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

/** @param {Run} gh @param {string} target @param {Date} since @param {(ms: number) => Promise<void>} sleep @returns {Promise<string | null>} the newest run for the target created since the dispatch */
async function findRun(gh, target, since, sleep) {
  const title = `${RUN_TITLE_PREFIX}${target}`;
  const earliest = since.getTime() - CLOCK_SKEW_MS;
  const args = ["run", "list", "--workflow", WORKFLOW, "--event", "workflow_dispatch"];
  const listing = [...args, "--json", "databaseId,createdAt,displayTitle", "--limit", LOOKUP_LIMIT];
  for (let attempt = 0; attempt < LOOKUP_ATTEMPTS; attempt += 1) {
    const parsed = /** @type {unknown} */ (JSON.parse(await must("gh", gh, listing)));
    const runs = /** @type {RunSummary[]} */ (parsed);
    const [newest] = runs
      .filter((run) => run.displayTitle === title && Date.parse(run.createdAt) >= earliest)
      .sort((a, b) => Date.parse(b.createdAt) - Date.parse(a.createdAt));
    if (newest !== undefined) return String(newest.databaseId);
    await sleep(LOOKUP_DELAY_MS);
  }
  return null;
}

/** @param {{ sha?: string }} opts @param {Deps} deps @returns {Promise<number>} 0 when promote.yml moved staging to the commit */
export async function deployStaging({ sha }, { git, gh, print, now, sleep = pause }) {
  if (sha !== undefined && !SHA_INPUT.test(sha)) throw new Error(USAGE);
  await must("git", git, ["fetch", "--quiet", "origin"]);
  const target = await resolveTarget(git, sha);
  await printCommits(git, target, print);
  const dispatchedAt = now();
  const dispatch = ["workflow", "run", WORKFLOW, "--ref", "dev", "-f", `sha=${target}`];
  const started = await gh(dispatch);
  outputOf("gh", dispatch, started);
  const id =
    RUN_URL.exec(`${started.stdout}\n${started.stderr}`)?.[1] ??
    (await findRun(gh, target, dispatchedAt, sleep));
  if (id === null) {
    throw new Error(
      `could not find the promote.yml run that was started; see gh run list --workflow ${WORKFLOW}`,
    );
  }
  print(`Watching promote.yml run ${id}`);
  const watched = await gh(["run", "watch", id, "--exit-status"]);
  if (watched.code !== 0) {
    print(`promote.yml run ${id} failed; see gh run view ${id} --log-failed`);
    return FAILED_EXIT;
  }
  print(`staging is at ${target}`);
  print(SERVER_DEPLOY_NOT_ACTIVE);
  return 0;
}

/** @param {(args: string[]) => { code: number; stdout: string; stderr?: string }} run @returns {Run} */
const later = (run) => (args) => {
  const { code, stdout, stderr = "" } = run(args);
  return Promise.resolve({ code, stdout, stderr });
};

/** @type {Run} gh run watch redraws its status in place, so it gets the terminal instead of a pipe */
async function ghWithLiveWatch(args) {
  if (args[0] !== "run" || args[1] !== "watch") return later(runGh)(args);
  const { status } = spawnSync("gh", args, { stdio: "inherit" });
  return { code: status ?? FAILED_EXIT, stdout: "", stderr: "" };
}

/** @param {string[]} args the command line after the script name @returns {Promise<number>} the exit code */
function main(args) {
  const { values } = parseArgs({ args, options: { sha: { type: "string" } } });
  return deployStaging(
    { sha: values.sha },
    {
      git: later(runGit),
      gh: ghWithLiveWatch,
      print: (line) => process.stdout.write(`${line}\n`),
      now: () => systemClock.now(),
    },
  );
}

runCli("deploy-staging", import.meta.url, main);
