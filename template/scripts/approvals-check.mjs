// managed by project-template: change it upstream
import { parseArgs } from "node:util";
import {
  FAILED_EXIT,
  FIELD_SEPARATOR,
  jsonLines,
  mustOutput,
  repoSlug,
  runCli,
  runGh,
  runGit,
  shortSha,
} from "./cli-tools.mjs";
import { UNREVIEWED } from "./release-plan.mjs";

const MERGE_TARGETS = ["dev", "main"];
const VERDICT_STATES = ["APPROVED", "CHANGES_REQUESTED", "DISMISSED"];
const TRUSTED_ASSOCIATIONS = ["OWNER", "MEMBER", "COLLABORATOR"];
const BOT_SUFFIX = "[bot]";
const LOG_FORMAT = "--format=%H%x1f%s";
const EACH_ITEM = ".[]";

/** @typedef {import("./cli-tools.mjs").Run} Run */

/** @typedef {{ user: string; state: string; submittedAt: string; association: string; commitId: string }} Review */

/** @typedef {{ number: number; author: string; mergedAt: string | null; base: string; headSha: string; reviews: Review[] }} Pull */

/** @typedef {{ sha: string; subject: string }} Commit */

/** @typedef {{ user: { login: string } | null; state: string; submitted_at: string | null; author_association: string; commit_id: string }} ApiReview */

/** @typedef {{ number: number; user: { login: string } | null; merged_at: string | null; base: { ref: string }; head: { sha: string } }} ApiPull */

/** @param {string} login @returns {boolean} */
const isBot = (login) => login.toLowerCase().endsWith(BOT_SUFFIX);

/** @param {Pull} pull @returns {number} distinct team reviewers, not the author or a bot, whose latest verdict is an approval of the merged head; none without a known head */
function approvalCount(pull) {
  const head = /** @type {unknown} */ (pull.headSha);
  if (typeof head !== "string" || head === "") return 0;
  /** @type {Map<string, Review>} */
  const latest = new Map();
  const verdicts = pull.reviews.filter((review) => VERDICT_STATES.includes(review.state));
  for (const review of verdicts.sort((a, b) => a.submittedAt.localeCompare(b.submittedAt))) {
    latest.set(review.user.toLowerCase(), review);
  }
  const author = pull.author.toLowerCase();
  return [...latest].filter(
    ([user, review]) =>
      review.state === "APPROVED" &&
      TRUSTED_ASSOCIATIONS.includes(review.association) &&
      review.commitId === head &&
      user !== author &&
      !isBot(user),
  ).length;
}

/** @param {Pull[]} pulls @param {number} required @returns {string | null} why the commit fails, or null when one of its PRs passes */
function refusal(pulls, required) {
  const merged = pulls.filter(
    (pull) => pull.mergedAt !== null && MERGE_TARGETS.includes(pull.base),
  );
  if (merged.length === 0) return "no merged PR into dev or main";
  const counted = merged.map((pull) => ({ pull, count: approvalCount(pull) }));
  const best = counted.reduce((top, next) => (next.count > top.count ? next : top));
  return best.count >= required
    ? null
    : `PR #${best.pull.number} has ${best.count} of ${required} approvals`;
}

/** @param {Commit[]} commits @param {Record<string, Pull[]>} prs the PRs of each commit sha @param {number} required @returns {{ failures: string[]; unreviewed: boolean }} */
export function judgeApprovals(commits, prs, required) {
  if (required === 0) return { failures: [], unreviewed: true };
  const failures = [];
  for (const { sha, subject } of commits) {
    const reason = refusal(prs[sha] ?? [], required);
    if (reason !== null) failures.push(`${shortSha(sha)} ${subject}: ${reason}`);
  }
  return { failures, unreviewed: false };
}

/** @param {Run} gh @param {string[]} flags gh api flags before the path @param {string} path @returns {unknown[]} every item of a gh api list */
const listOf = (gh, flags, path) =>
  jsonLines(mustOutput("gh", gh, ["api", ...flags, path, "--jq", EACH_ITEM]));

/** @param {Run} gh @param {string} repo @param {number} number @returns {Review[]} the reviews of a PR, deleted reviewers left out */
function reviewsOf(gh, repo, number) {
  const reviews = /** @type {ApiReview[]} */ (
    listOf(gh, ["--paginate"], `repos/${repo}/pulls/${number}/reviews`)
  );
  return reviews.flatMap((review) =>
    review.user === null
      ? []
      : [
          {
            user: review.user.login,
            state: review.state,
            submittedAt: review.submitted_at ?? "",
            association: review.author_association,
            commitId: review.commit_id,
          },
        ],
  );
}

/** @param {Run} gh @param {string} repo @param {Commit[]} commits @returns {Record<string, Pull[]>} one gh call per commit, and one per PR that can count */
function lookUpPulls(gh, repo, commits) {
  /** @type {Map<number, Review[]>} */
  const cache = new Map();
  /** @type {Record<string, Pull[]>} */
  const prs = {};
  for (const { sha } of commits) {
    const pulls = /** @type {ApiPull[]} */ (listOf(gh, [], `repos/${repo}/commits/${sha}/pulls`));
    prs[sha] = pulls.map((pull) => {
      const counts = pull.merged_at !== null && MERGE_TARGETS.includes(pull.base.ref);
      if (counts && !cache.has(pull.number))
        cache.set(pull.number, reviewsOf(gh, repo, pull.number));
      return {
        number: pull.number,
        author: pull.user?.login ?? "",
        mergedAt: pull.merged_at,
        base: pull.base.ref,
        headSha: pull.head.sha,
        reviews: cache.get(pull.number) ?? [],
      };
    });
  }
  return prs;
}

/** @param {Run} git @param {string} range <a>..<b>, or <b> alone for everything reachable except the root commit @returns {Commit[]} */
function commitsInRange(git, range) {
  const lines = mustOutput("git", git, ["log", LOG_FORMAT, range]).split("\n");
  const commits = lines
    .filter((line) => line !== "")
    .map((line) => {
      const [sha = "", subject = ""] = line.split(FIELD_SEPARATOR);
      return { sha, subject };
    });
  if (range.includes("..")) return commits;
  const roots = mustOutput("git", git, ["rev-list", "--max-parents=0", range]).split("\n");
  return commits.filter(({ sha }) => !roots.includes(sha));
}

/** @param {{ git: Run; gh: Run; repo: string; range: string; required: number }} input @returns {{ failures: string[]; unreviewed: boolean; checked: number }} */
export function checkApprovals({ git, gh, repo, range, required }) {
  if (required === 0) return { failures: [], unreviewed: true, checked: 0 };
  const commits = commitsInRange(git, range);
  const verdict = judgeApprovals(commits, lookUpPulls(gh, repo, commits), required);
  return { ...verdict, checked: commits.length };
}

/** @param {string[]} args @returns {{ range: string; required: number }} the checked command line */
function parseOptions(args) {
  const { values } = parseArgs({
    args,
    options: { range: { type: "string" }, required: { type: "string" } },
  });
  const { range = "", required: text } = values;
  if (range === "" || range.startsWith("-")) {
    throw new Error("usage: approvals-check.mjs --range <a>..<b> | --range <b> --required <n>");
  }
  const required = Number(text);
  if (text === undefined || !Number.isInteger(required) || required < 0) {
    throw new Error(`--required must be 0 or more, got: ${text}`);
  }
  return { range, required };
}

/** @param {string[]} args the command line after the script name @returns {number} the exit code */
function main(args) {
  const { range, required } = parseOptions(args);
  // eslint-disable-next-line no-restricted-properties -- CLI entry reads the repository CI sets
  const { GH_REPO: fromEnv = "" } = process.env;
  const repo = required === 0 ? "" : repoSlug(runGh, fromEnv);
  const result = checkApprovals({ git: runGit, gh: runGh, repo, range, required });
  for (const failure of result.failures) process.stderr.write(`${failure}\n`);
  if (result.failures.length > 0) return FAILED_EXIT;
  const line = result.unreviewed ? UNREVIEWED : `approvals: ${result.checked} commits checked`;
  process.stdout.write(`${line}\n`);
  return 0;
}

runCli("approvals-check", import.meta.url, main);
