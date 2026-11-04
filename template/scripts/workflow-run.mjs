// managed by project-template: change it upstream
import { spawnSync } from "node:child_process";
import { FAILED_EXIT, outputOf, runGh } from "./cli-tools.mjs";

const RUN_URL = /\/actions\/runs\/(\d+)/;
const LOOKUP_ATTEMPTS = 10;
const LOOKUP_DELAY_MS = 3000;
const LOOKUP_LIMIT = "20";

/** @typedef {{ code: number; stdout: string; stderr?: string }} Result */

/** @typedef {(args: string[]) => Result | Promise<Result>} Run */

/** @typedef {{ databaseId: number; displayTitle: string }} RunSummary */

/** @typedef {{ workflow: string; ref: string; inputs: Record<string, string>; title: string }} Dispatch */

/** @typedef {{ gh: Run; print: (line: string) => void; sleep?: (ms: number) => Promise<void> }} DispatchDeps */

/** @param {number} ms */
const pause = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

/** @param {string} tool @param {Run} run @param {string[]} args @returns {Promise<string>} stdout of a command that must succeed */
export async function must(tool, run, args) {
  return outputOf(tool, args, await run(args));
}

/** @param {Run} git @param {string[]} extra more fetch flags, such as --tags @returns {Promise<void>} origin fetched, with branches deleted there removed here */
export async function fetchOrigin(git, extra = []) {
  await must("git", git, ["fetch", "--quiet", "--prune", ...extra, "origin"]);
}

/** @param {Run} gh @param {string} workflow @returns {Promise<RunSummary[]>} the newest dispatched runs of the workflow */
async function listRuns(gh, workflow) {
  const args = ["run", "list", "--workflow", workflow, "--event", "workflow_dispatch"];
  const listing = [...args, "--json", "databaseId,displayTitle", "--limit", LOOKUP_LIMIT];
  const parsed = /** @type {unknown} */ (JSON.parse(await must("gh", gh, listing)));
  return /** @type {RunSummary[]} */ (parsed);
}

/** @param {Run} gh @param {Dispatch} spec @param {Set<number>} before run ids that existed before the dispatch @param {(ms: number) => Promise<void>} sleep @returns {Promise<string | null>} the newest run with the title that did not exist before */
async function findNewRun(gh, { workflow, title }, before, sleep) {
  for (let attempt = 0; attempt < LOOKUP_ATTEMPTS; attempt += 1) {
    const fresh = (await listRuns(gh, workflow))
      .filter((run) => run.displayTitle === title && !before.has(run.databaseId))
      .map((run) => run.databaseId);
    if (fresh.length > 0) return String(Math.max(...fresh));
    await sleep(LOOKUP_DELAY_MS);
  }
  return null;
}

/** @param {Dispatch} spec @param {DispatchDeps} deps @returns {Promise<boolean>} true when the dispatched run succeeded */
export async function runWorkflow(spec, { gh, print, sleep = pause }) {
  const { workflow, ref, inputs } = spec;
  const before = new Set((await listRuns(gh, workflow)).map((run) => run.databaseId));
  const fields = Object.entries(inputs).flatMap(([key, value]) => ["-f", `${key}=${value}`]);
  const dispatch = ["workflow", "run", workflow, "--ref", ref, ...fields];
  const started = await gh(dispatch);
  outputOf("gh", dispatch, started);
  const id =
    RUN_URL.exec(`${started.stdout}\n${started.stderr ?? ""}`)?.[1] ??
    (await findNewRun(gh, spec, before, sleep));
  if (id === null) {
    throw new Error(
      `could not find the ${workflow} run that was started; see gh run list --workflow ${workflow}`,
    );
  }
  print(`Watching ${workflow} run ${id}`);
  const watched = await gh(["run", "watch", id, "--exit-status"]);
  if (watched.code === 0) return true;
  print(`${workflow} run ${id} failed; see gh run view ${id} --log-failed`);
  return false;
}

/** @type {Run} gh run watch redraws its status in place, so it gets the terminal instead of a pipe */
export function ghWithLiveWatch(args) {
  if (args[0] !== "run" || args[1] !== "watch") return runGh(args);
  const { status } = spawnSync("gh", args, { stdio: "inherit" });
  return { code: status ?? FAILED_EXIT, stdout: "" };
}
