// managed by project-template: change it upstream
import { createInterface } from "node:readline/promises";
import { parseArgs } from "node:util";
import { FAILED_EXIT, runCli, runGit, shortSha } from "./cli-tools.mjs";
import { latestRelease, releaseExists } from "./github-release.mjs";
import { normalizeVersion } from "./next-version.mjs";
import {
  BLOCKED_BY_HOTFIX,
  mainHeadTags,
  planRelease,
  releaseRange,
  SERVER_DEPLOY_NOT_ACTIVE,
} from "./release-plan.mjs";
import { fetchOrigin, ghWithLiveWatch, must, runWorkflow } from "./workflow-run.mjs";

/** release.yml names each run `release <x.y.z>` (its run-name), which is how a dispatched run is found again. */
export const RUN_TITLE_PREFIX = "release ";
export const NO_TERMINAL = "usage: make deploy-production V=<x.y.z> (no terminal to ask)";

const WORKFLOW = "release.yml";
const YES = new Set(["y", "Y"]);

/** @typedef {import("./cli-tools.mjs").Run} Git */

/** @typedef {import("./release-plan.mjs").Plan} Plan */

/** @typedef {import("./cli-tools.mjs").AsyncRun} Run */

/** @typedef {{ git: Git; gh: Run; ask: (question: string) => Promise<string>; print: (line: string) => void; sleep?: (ms: number) => Promise<void> }} Deps */

/** @param {Plan} plan @returns {string} what the release does to the branches */
function modeLine({ mode, target }) {
  const short = shortSha(target);
  return mode === "normal"
    ? `Mode: normal: main moves to staging at ${short}, whose images passed staging`
    : `Mode: hotfix: main at ${short} is released as it is, after verify and a fresh image build`;
}

/** @param {Git} git @param {Plan} plan @param {(line: string) => void} print @returns {Promise<boolean>} true when the range holds a commit to release */
async function printCommits(git, { from, target }, print) {
  print(from === null ? "Commits (no release yet):" : `Commits since ${from}:`);
  const args = ["log", "--no-merges", "--format=%h %s", releaseRange(from, target)];
  const log = (await must("git", git, args)).trim();
  for (const line of log === "" ? ["(none)"] : log.split("\n")) print(`  ${line}`);
  return log !== "";
}

/** @param {{ plan: Plan | null; problems: string[] }} result @param {(line: string) => void} print @returns {Plan | null} the plan, after printing every problem when there is none */
function planOrProblems({ plan, problems }, print) {
  for (const problem of problems) print(problem);
  return plan;
}

/** @param {Git} git @param {Run} gh @returns {Promise<string | null>} the version of a v* tag at main HEAD that has no GitHub Release: a hotfix whose publish did not finish */
async function unreleasedMainTag(git, gh) {
  const versions = mainHeadTags(git).flatMap((tag) => normalizeVersion(tag) ?? []);
  const released = await Promise.all(versions.map((version) => releaseExists(gh, version)));
  return versions.find((_, index) => released[index] === false) ?? null;
}

/** @param {string[]} problems why there is no plan @param {Context} context @param {(line: string) => void} print names the V= that finishes an interrupted hotfix, when that is what blocks */
async function hintPendingHotfix(problems, { git, gh }, print) {
  if (!problems.includes(BLOCKED_BY_HOTFIX)) return;
  const pending = await unreleasedMainTag(git, gh);
  if (pending === null) return;
  print(
    `main HEAD carries v${pending}, which has no GitHub Release yet: to finish that hotfix, run make deploy-production V=${pending}`,
  );
}

/** @typedef {{ git: Git; gh: Run; latest: string | undefined }} Context */

/** @param {string} wanted the version typed or given as V @param {Context} context @returns {Promise<{ plan: Plan | null; problems: string[] }>} the plan for that version, knowing whether a GitHub Release already has it */
async function planFor(wanted, { git, gh, latest }) {
  const normal = normalizeVersion(wanted);
  const exists = normal !== null && (await releaseExists(gh, normal));
  return planRelease({ git, latest, version: wanted, releaseExists: exists });
}

/** @param {string | undefined} version V, when given @param {Context} context @returns {Promise<{ plan: Plan | null; problems: string[] }>} with V, the plan for it (so a hotfix whose tag is already at main HEAD can run again); else the plan that carries the suggestion */
function firstPlan(version, context) {
  if (version !== undefined) return planFor(version, context);
  return Promise.resolve(planRelease({ git: context.git, latest: context.latest }));
}

/** @param {string | undefined} version V, when given @param {Context} context @param {(line: string) => void} print @returns {Promise<Plan | null>} the first plan after printing its mode and commits; null after printing why nothing can be released */
async function firstLook(version, context, print) {
  const planned = await firstPlan(version, context);
  const first = planOrProblems(planned, print);
  if (first === null) {
    if (version === undefined) await hintPendingHotfix(planned.problems, context, print);
    return null;
  }
  print(modeLine(first));
  if (await printCommits(context.git, first, print)) return first;
  print(first.from === null ? "nothing to release" : `nothing to release since ${first.from}`);
  return null;
}

/** @param {Plan} first @param {Deps["ask"]} ask @param {Context} context @returns {Promise<{ plan: Plan | null; problems: string[] }>} the plan for the version typed, or the suggestion on Enter */
async function askedPlan(first, ask, context) {
  const typed = (await ask(`Version [${first.suggested}]: `)).trim();
  return planFor(typed === "" ? first.suggested : typed, context);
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
  const context = { git, gh, latest: (await latestRelease(gh)) ?? undefined };
  const first = await firstLook(version, context, print);
  if (first === null) return FAILED_EXIT;
  const plan =
    version === undefined ? planOrProblems(await askedPlan(first, ask, context), print) : first;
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
