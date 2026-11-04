// managed by project-template: change it upstream
import { parseArgs } from "node:util";
import { FAILED_EXIT, jsonLines, mustOutput, repoSlug, runCli, runGh } from "./cli-tools.mjs";

/** The workflow whose successful runs record the scanned staging digests. */
export const PROMOTE_PATH = ".github/workflows/promote.yml";

const FULL_SHA = /^[0-9a-f]{40}$/;

/** @typedef {{ name: string; expired: boolean; workflow_run: { id: number; head_sha: string } }} Artifact */

/** @typedef {{ path: string; conclusion: string | null }} WorkflowRun */

/** @param {string} sha @returns {string} the artifact name promote.yml records the digests under */
export const digestArtifact = (sha) => `staging-digests-${sha}`;

/** @param {WorkflowRun | undefined} run @returns {boolean} true for a successful promote.yml run; the API may suffix the path with the ref */
const isSuccessfulPromote = (run) =>
  run !== undefined && run.path.split("@")[0] === PROMOTE_PATH && run.conclusion === "success";

/** @param {Artifact[]} artifacts @param {Record<number, WorkflowRun>} runs by run id @param {string} sha @returns {number | null} the newest successful promote.yml run that left an unexpired digests artifact for the sha */
export function pickDigestRun(artifacts, runs, sha) {
  const ids = artifacts
    .filter((artifact) => artifact.name === digestArtifact(sha) && !artifact.expired)
    .map((artifact) => artifact.workflow_run.id)
    .filter((id) => isSuccessfulPromote(runs[id]));
  return ids.length === 0 ? null : Math.max(...ids);
}

/** @param {string[]} args the command line after the script name @returns {number} the exit code */
function main(args) {
  const { values } = parseArgs({ args, options: { sha: { type: "string" } } });
  const { sha } = values;
  if (sha === undefined || !FULL_SHA.test(sha)) {
    throw new Error("usage: staging-digests.mjs --sha <40-character commit sha>");
  }
  // eslint-disable-next-line no-restricted-properties -- CLI entry reads the repository CI sets
  const { GH_REPO: fromEnv = "" } = process.env;
  const repo = repoSlug(runGh, fromEnv);
  const listing = [
    "api",
    "--paginate",
    `repos/${repo}/actions/artifacts?name=${digestArtifact(sha)}`,
  ];
  const artifacts = /** @type {Artifact[]} */ (
    jsonLines(mustOutput("gh", runGh, [...listing, "--jq", ".artifacts[]"]))
  );
  /** @type {Record<number, WorkflowRun>} */
  const runs = {};
  for (const id of new Set(artifacts.map((artifact) => artifact.workflow_run.id))) {
    const path = `repos/${repo}/actions/runs/${id}`;
    const run = mustOutput("gh", runGh, ["api", path, "--jq", "{path, conclusion}"]);
    const parsed = /** @type {unknown} */ (JSON.parse(run));
    runs[id] = /** @type {WorkflowRun} */ (parsed);
  }
  const id = pickDigestRun(artifacts, runs, sha);
  if (id === null) {
    process.stderr.write(`no scanned staging images for ${sha}: run make deploy-staging again\n`);
    return FAILED_EXIT;
  }
  process.stdout.write(`${id}\n`);
  return 0;
}

runCli("staging-digests", import.meta.url, main);
