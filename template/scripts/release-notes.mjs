// managed by project-template: change it upstream
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname } from "node:path";
import { parseArgs } from "node:util";
import { FAILED_EXIT, mustOutput, runCli, runGit } from "./cli-tools.mjs";
import { parseCommit } from "./conventional.mjs";
import { normalizeVersion } from "./next-version.mjs";
import { UNREVIEWED } from "./release-plan.mjs";

const SHORT_SHA_LENGTH = 7;
const FIELD_SEPARATOR = "\u001f";
const LOG_FORMAT = "--format=%H%x1f%s%x1f%b%x1e";
const RECORD_SEPARATOR = "\u001e";
const MERGE_SUBJECT = /^Merge /;
const COMMIT_LINE = /^[-*] \S/m;
const ENV_ASSIGNMENT = /^([A-Za-z_][A-Za-z0-9_]*)=/gm;
const ENV_FILE = ".env.example";
const MIGRATIONS_DIR = "db/migrations/";
const NOTES_FILE = ".release/notes.md";
const EMPTY_NOTES = "release notes are empty";
const USAGE =
  "usage: release-notes.mjs --version <v> --from <ref|empty> --to <ref> --cliff <file> --required <n>";

/** @typedef {{ envAdded: string[]; envRemoved: string[]; migrations: string[] }} Upgrade */

/** @typedef {{ sha: string; subject: string; body?: string }} Commit */

/** @param {Commit[]} commits @returns {string[]} one "<7 characters of the sha> <subject>" line per commit that is not a Conventional Commit; merge commits are skipped */
export function unconventional(commits) {
  return commits
    .filter(
      ({ subject, body = "" }) =>
        !MERGE_SUBJECT.test(subject) && parseCommit(subject, body) === null,
    )
    .map(({ sha, subject }) => `${sha.slice(0, SHORT_SHA_LENGTH)} ${subject}`);
}

/** @param {string} text @returns {string[]} the names assigned in an env file, in order, without duplicates */
function envNames(text) {
  return [...new Set([...text.matchAll(ENV_ASSIGNMENT)].map(([, name = ""]) => name))];
}

/** @param {string} envBefore @param {string} envAfter @param {string[]} added the paths of the files added in the range @returns {Upgrade} */
export function upgradeNotes(envBefore, envAfter, added) {
  const before = envNames(envBefore);
  const after = envNames(envAfter);
  return {
    envAdded: after.filter((name) => !before.includes(name)),
    envRemoved: before.filter((name) => !after.includes(name)),
    migrations: added.filter((path) => path.startsWith(MIGRATIONS_DIR)),
  };
}

/** @param {Upgrade} upgrade @returns {string[]} the bullet lines of the upgrade notes */
function upgradeLines({ envAdded, envRemoved, migrations }) {
  const lines = [
    ...envAdded.map((name) => `- Env var added: ${name}`),
    ...envRemoved.map((name) => `- Env var removed: ${name}`),
    ...migrations.map((path) => `- Migration added: ${path}`),
  ];
  return lines.length === 0 ? ["- None."] : lines;
}

/** @param {{ cliff: string; version: string; upgrade: Upgrade; unreviewed: boolean }} input the git-cliff body and what the range changed @returns {string} the release notes; throws when no commit line is in the body */
export function composeNotes({ cliff, upgrade, unreviewed }) {
  if (!COMMIT_LINE.test(cliff)) throw new Error(EMPTY_NOTES);
  const head = unreviewed ? [UNREVIEWED, ""] : [];
  const body = [...head, cliff.trim(), "", "## Upgrade notes", "", ...upgradeLines(upgrade)];
  return `${body.join("\n")}\n`;
}

/** @param {string | null} from @param {string} to @returns {string} the revision range for git log and diff */
const rangeOf = (from, to) => (from === null ? to : `${from}..${to}`);

/** @param {string} from empty for the whole history @returns {string | null} */
const fromOrNull = (from) => (from === "" ? null : from);

/** @param {string} to @param {string | null} from @returns {Commit[]} the non-merge commits in the range */
function commitsIn(from, to) {
  const stdout = mustOutput("git", runGit, ["log", "--no-merges", LOG_FORMAT, rangeOf(from, to)]);
  return stdout
    .split(RECORD_SEPARATOR)
    .filter((record) => record.trim() !== "")
    .map((record) => {
      const [sha = "", subject = "", body = ""] = record.replace(/^\n/, "").split(FIELD_SEPARATOR);
      return { sha, subject, body: body.trim() };
    });
}

/** @param {string | null} ref null means before the first commit @returns {string} the env file at the ref, empty when it has none */
function envAt(ref) {
  if (ref === null) return "";
  const spec = `${ref}:${ENV_FILE}`;
  return runGit(["cat-file", "-e", spec]).code === 0
    ? mustOutput("git", runGit, ["show", spec])
    : "";
}

/** @param {string | null} from @param {string} to @returns {string[]} the paths added under the migrations folder */
function addedMigrations(from, to) {
  const args =
    from === null
      ? ["ls-tree", "-r", "--name-only", to, "--", MIGRATIONS_DIR]
      : ["diff", "--name-only", "--no-renames", "--diff-filter=A", from, to, "--", MIGRATIONS_DIR];
  return mustOutput("git", runGit, args)
    .split("\n")
    .filter((line) => line !== "");
}

/** @param {string | undefined} text @returns {number} the approvals a release needs */
function requiredCount(text) {
  const required = Number(text);
  if (text === undefined || !Number.isInteger(required) || required < 0) {
    throw new Error(`--required must be 0 or more, got: ${text}`);
  }
  return required;
}

/** @param {string[]} args @returns {{ version: string; from: string | null; to: string; cliff: string; required: number }} the checked command line */
function parseOptions(args) {
  const { values } = parseArgs({
    args,
    options: {
      version: { type: "string" },
      from: { type: "string" },
      to: { type: "string" },
      cliff: { type: "string" },
      required: { type: "string" },
    },
  });
  const { version = "", from = "", to = "", cliff = "" } = values;
  const normal = normalizeVersion(version);
  const looksLikeFlag = [from, to, cliff].some((value) => value.startsWith("-"));
  if (normal === null || to === "" || cliff === "" || looksLikeFlag) throw new Error(USAGE);
  return {
    version: normal,
    from: fromOrNull(from),
    to,
    cliff,
    required: requiredCount(values.required),
  };
}

/** @param {string[]} args the command line after the script name @returns {number} the exit code */
function main(args) {
  const { version, from, to, cliff, required } = parseOptions(args);
  const bad = unconventional(commitsIn(from, to));
  if (bad.length > 0) {
    process.stderr.write(`not Conventional Commits:\n${bad.map((line) => `  ${line}\n`).join("")}`);
    return FAILED_EXIT;
  }
  const upgrade = upgradeNotes(envAt(from), envAt(to), addedMigrations(from, to));
  const notes = composeNotes({
    cliff: readFileSync(cliff, "utf8"),
    version,
    upgrade,
    unreviewed: required === 0,
  });
  mkdirSync(dirname(NOTES_FILE), { recursive: true });
  writeFileSync(NOTES_FILE, notes);
  process.stdout.write(notes);
  return 0;
}

runCli("release-notes", import.meta.url, main);
