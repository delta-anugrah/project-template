// managed by project-template: change it upstream
import { parseArgs } from "node:util";
import { FAILED_EXIT, jsonLines, mustOutput, repoSlug, runCli, runGh } from "./cli-tools.mjs";

/** The ci.yml job `verify` calling the _verify.yml job `verify`: GitHub names the check run `<caller job> / <called job>`. */
export const CI_CHECK = "verify / verify";

const CI_APP = "github-actions";
const FULL_SHA = /^[0-9a-f]{40}$/;
const STILL_RUNNING = "9999-12-31T23:59:59Z";

/** @typedef {{ name: string; status: string; conclusion: string | null; completed_at: string | null; app: { slug: string } | null }} CheckRun */

/** @param {CheckRun} run @returns {string} a run that has not finished is newer than any that has */
const finishedAt = (run) => run.completed_at ?? STILL_RUNNING;

/** @param {CheckRun[]} runs @returns {{ green: boolean; reason: string }} green only when the newest verify run completed with success */
export function ciGreen(runs) {
  const verify = runs.filter((run) => run.name === CI_CHECK && run.app?.slug === CI_APP);
  const newest = verify.sort((a, b) => {
    const order = finishedAt(a).localeCompare(finishedAt(b));
    return order !== 0
      ? order
      : Number(a.conclusion !== "success") - Number(b.conclusion !== "success");
  })[verify.length - 1];
  if (newest === undefined)
    return { green: false, reason: `no check run named ${CI_CHECK} from ${CI_APP}` };
  if (newest.status !== "completed") {
    return { green: false, reason: `${CI_CHECK} is ${newest.status}, not finished` };
  }
  if (newest.conclusion !== "success") {
    return { green: false, reason: `${CI_CHECK} concluded ${newest.conclusion}` };
  }
  return { green: true, reason: `${CI_CHECK} succeeded` };
}

/** @param {string[]} args the command line after the script name @returns {number} the exit code */
function main(args) {
  const { values } = parseArgs({ args, options: { sha: { type: "string" } } });
  if (values.sha === undefined || !FULL_SHA.test(values.sha)) {
    throw new Error("usage: ci-status.mjs --sha <40-character commit sha>");
  }
  // eslint-disable-next-line no-restricted-properties -- CLI entry reads the repository CI sets
  const { GH_REPO: fromEnv = "" } = process.env;
  const repo = repoSlug(runGh, fromEnv);
  const path = `repos/${repo}/commits/${values.sha}/check-runs`;
  const listing = ["api", "--paginate", path, "--jq", ".check_runs[]"];
  const runs = /** @type {CheckRun[]} */ (jsonLines(mustOutput("gh", runGh, listing)));
  const { green, reason } = ciGreen(runs);
  (green ? process.stdout : process.stderr).write(`ci: ${reason}\n`);
  return green ? 0 : FAILED_EXIT;
}

runCli("ci-status", import.meta.url, main);
