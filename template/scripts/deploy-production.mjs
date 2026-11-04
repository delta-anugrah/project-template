// managed by project-template: change it upstream
import { createInterface } from "node:readline/promises";
import { parseArgs } from "node:util";
import { FAILED_EXIT, runCli, runGit } from "./cli-tools.mjs";
import { latestRelease, releaseExists } from "./github-release.mjs";
import { normalizeVersion } from "./next-version.mjs";
import { planRelease, SERVER_DEPLOY_NOT_ACTIVE } from "./release-plan.mjs";
import { fetchOrigin, ghWithLiveWatch, must, runWorkflow } from "./workflow-run.mjs";

/** release.yml names each run `release <x.y.z>` (its run-name), which is how a dispatched run is found again. */
export const RUN_TITLE_PREFIX = "release ";
export const NO_TERMINAL = "usage: make deploy-production V=<x.y.z> (no terminal to ask)";

const WORKFLOW = "release.yml";
const SHORT_SHA = 7;
const YES = new Set(["y", "Y"]);

/** @typedef {import("./release-plan.mjs").Git} Git */

/** @typedef {import("./release-plan.mjs").Plan} Plan */

/** @typedef {import("./workflow-run.mjs").Run} Run */

/** @typedef {{ git: Git; gh: Run; ask: (question: string) => Promise<string>; print: (line: string) => void; sleep?: (ms: number) => Promise<void> }} Deps */

/** @param {Plan} plan @returns {string} what the release does to the branches */
function modeLine({ mode, target }) {
  const short = target.slice(0, SHORT_SHA);
  return mode === "normal"
    ? `Mode: normal: main moves to staging at ${short}, whose images passed staging`
    : `Mode: hotfix: main at ${short} is released as it is, after verify and a fresh image build`;
}

/** @param {Git} git @param {Plan} plan @param {(line: string) => void} print */
async function printCommits(git, { from, target }, print) {
  print(from === null ? "Commits (no release yet):" : `Commits since ${from}:`);
  const range = from === null ? target : `refs/tags/${from}..${target}`;
  const log = (await must("git", git, ["log", "--no-merges", "--format=%h %s", range])).trim();
  for (const line of log === "" ? ["(none)"] : log.split("\n")) print(`  ${line}`);
}

/** @param {{ plan: Plan | null; problems: string[] }} result @param {(line: string) => void} print @returns {Plan | null} the plan, after printing every problem when there is none */
function planOrProblems({ plan, problems }, print) {
  for (const problem of problems) print(problem);
  return plan;
}

/** @param {Plan} suggestion @param {string | undefined} version @param {{ git: Git; gh: Run; ask: Deps["ask"]; latest: string | undefined }} context @returns {Promise<{ plan: Plan | null; problems: string[] }>} the plan for the version typed, or V, or the suggestion on Enter */
async function planVersion(suggestion, version, { git, gh, ask, latest }) {
  const typed = version ?? (await ask(`Version [${suggestion.suggested}]: `)).trim();
  const wanted = typed === "" ? suggestion.suggested : typed;
  const normal = normalizeVersion(wanted);
  const exists = normal !== null && (await releaseExists(gh, normal));
  return planRelease({ git, latest, version: wanted, releaseExists: exists });
}

/** @param {Plan & { version: string }} plan @param {Deps} deps @returns {Promise<number>} 0 when the release run succeeded */
async function release(plan, { gh, print, sleep }) {
  const spec = {
    workflow: WORKFLOW,
    ref: plan.branch,
    inputs: { version: plan.version },
    title: `${RUN_TITLE_PREFIX}${plan.version}`,
  };
  if (!(await runWorkflow(spec, { gh, print, sleep }))) return FAILED_EXIT;
  const tag = `v${plan.version}`;
  const url = await must("gh", gh, ["release", "view", tag, "--json", "url", "--jq", ".url"]);
  print(`Tagged ${tag} at ${plan.target}`);
  print(`Release: ${url.trim()}`);
  print(SERVER_DEPLOY_NOT_ACTIVE);
  return 0;
}

/** @param {{ version?: string; interactive: boolean }} opts version (V=) is the typed confirmation, so nothing is asked when it is set @param {Deps} deps @returns {Promise<number>} 0 when release.yml tagged and released the version */
export async function deployProduction({ version, interactive }, deps) {
  const { git, gh, ask, print } = deps;
  if (version === undefined && !interactive) throw new Error(NO_TERMINAL);
  await fetchOrigin(git, ["--tags"]);
  const latest = (await latestRelease(gh)) ?? undefined;
  const suggestion = planOrProblems(planRelease({ git, latest }), print);
  if (suggestion === null) return FAILED_EXIT;
  print(modeLine(suggestion));
  await printCommits(git, suggestion, print);
  const plan = planOrProblems(
    await planVersion(suggestion, version, { git, gh, ask, latest }),
    print,
  );
  if (plan?.version === undefined) return FAILED_EXIT;
  const confirmed =
    version !== undefined ||
    YES.has((await ask(`Release v${plan.version} to production? [y/N] `)).trim());
  if (confirmed) return release({ ...plan, version: plan.version }, deps);
  print("Stopped: nothing was released.");
  return FAILED_EXIT;
}

/** @param {string} question @returns {Promise<string>} the line the person typed */
async function askTerminal(question) {
  const terminal = createInterface({ input: process.stdin, output: process.stdout });
  try {
    return await terminal.question(question);
  } finally {
    terminal.close();
  }
}

/** @param {string[]} args the command line after the script name @returns {Promise<number>} the exit code */
function main(args) {
  const { values } = parseArgs({ args, options: { version: { type: "string" } } });
  return deployProduction(
    { version: values.version, interactive: process.stdin.isTTY === true },
    {
      git: runGit,
      gh: ghWithLiveWatch,
      ask: askTerminal,
      print: (line) => process.stdout.write(`${line}\n`),
    },
  );
}

runCli("deploy-production", import.meta.url, main);
