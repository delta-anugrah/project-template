// managed by project-template: change it upstream
import { spawnSync } from "node:child_process";
import { existsSync, readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { pathToFileURL } from "node:url";
import { parse } from "yaml";
import { findAttribution } from "./check-attribution.mjs";
import { citedPaths } from "./check-doc-links.mjs";

const MAX_CLAUDE_MD_LINES = 150;
const MIN_DESCRIPTION = 20;
const MAX_DESCRIPTION = 1024;
const UNQUOTED_COLON = /^\s*[\w-]+: [^"'[{|>].*: /m;
const HOOK_COMMAND = /^(python3|node) "\$CLAUDE_PROJECT_DIR\/([^"]+)"$/;
const SKILL_FILE = /^\.claude\/skills\/([^/]+)\/SKILL\.md$/;
const PATH_GROUP = 2;
const SKILL_FOLDER_INDEX = 2;
const SYMLINK_MODE = "120000";
const DEFAULT_BASE = "origin/dev";
const TAIL_LINES = 20;
const HOOK_TEST_ARGS = ["-m", "unittest", "discover", "-s", ".claude/hooks", "-p", "test_*.py"];

/** @param {string} text @returns {string | null} the YAML between the leading --- fences */
function frontmatterOf(text) {
  const match = /^---\n([\s\S]*?)\n---\n/.exec(text);
  return match ? (match[1] ?? "") : null;
}

/** @typedef {Record<string, unknown>} Mapping */

/** @param {unknown} value @returns {value is Mapping} */
const isMapping = (value) => typeof value === "object" && value !== null && !Array.isArray(value);

/** @param {string} file @param {Mapping} data @returns {string[]} */
function checkDescription(file, data) {
  const { description } = data;
  const length = typeof description === "string" ? description.length : 0;
  return length < MIN_DESCRIPTION || length > MAX_DESCRIPTION
    ? [`${file}: description must be ${MIN_DESCRIPTION} to ${MAX_DESCRIPTION} characters`]
    : [];
}

/** @param {string} file @param {Mapping} data @returns {string[]} */
function checkContract(file, data) {
  const skill = SKILL_FILE.exec(file);
  const errors = skill || file.startsWith(".claude/agents/") ? checkDescription(file, data) : [];
  if (skill && data["name"] !== skill[1]) errors.push(`${file}: name must equal the folder name`);
  return errors;
}

/** @param {string} file @param {string} text @returns {string[]} */
export function checkFrontmatter(file, text) {
  const raw = frontmatterOf(text);
  if (raw === null) return [`${file}: missing frontmatter`];
  if (UNQUOTED_COLON.test(raw)) return [`${file}: unquoted colon in a frontmatter value`];
  /** @type {unknown} */
  let data;
  try {
    data = parse(raw);
  } catch (error) {
    return [`${file}: invalid YAML frontmatter (${String(error).split("\n")[0]})`];
  }
  return isMapping(data) ? checkContract(file, data) : [`${file}: frontmatter is not a mapping`];
}

/** @param {string} text @returns {string[]} */
export function checkClaudeMd(text) {
  const lines = text.replace(/\n$/, "").split("\n").length;
  return lines > MAX_CLAUDE_MD_LINES
    ? [`CLAUDE.md: ${lines} lines, the limit is ${MAX_CLAUDE_MD_LINES}`]
    : [];
}

/** @param {string} file @param {string} text @param {(p: string) => boolean} exists @returns {string[]} */
export function checkBacktickPaths(file, text, exists) {
  return citedPaths(text)
    .filter((path) => !exists(path))
    .map((path) => `${file}: missing path ${path}`);
}

/** @param {unknown} settings @returns {string[]} hook commands */
function hookCommands(settings) {
  if (!isMapping(settings) || !isMapping(settings["hooks"])) return [];
  const entries = Object.values(settings["hooks"]).flat();
  return entries.flatMap((entry) => {
    const hooks = isMapping(entry) && Array.isArray(entry["hooks"]) ? entry["hooks"] : [];
    return hooks.map((hook) =>
      isMapping(hook) && typeof hook["command"] === "string" ? hook["command"] : "",
    );
  });
}

/** @param {string} command @param {(p: string) => boolean} exists @returns {string[]} */
function checkHookCommand(command, exists) {
  const match = HOOK_COMMAND.exec(command);
  if (!match) return [`.claude/settings.json: hook command needs an interpreter: ${command}`];
  const path = match[PATH_GROUP] ?? "";
  return exists(path) ? [] : [`.claude/settings.json: hook file missing: ${path}`];
}

/** @param {unknown} settings @param {(p: string) => boolean} exists @returns {string[]} */
export function checkSettings(settings, exists) {
  const errors =
    isMapping(settings) && "enableAllProjectMcpServers" in settings
      ? [".claude/settings.json: enableAllProjectMcpServers is not allowed"]
      : [];
  return [...errors, ...hookCommands(settings).flatMap((c) => checkHookCommand(c, exists))];
}

/** @typedef {(args: string[]) => { status: number | null; stdout: string }} Git */

/** @param {Git} git @returns {string[]} */
export function checkRepo(git) {
  const errors = [];
  const entry = git(["ls-files", "-s", "AGENTS.md"]).stdout;
  const target = git(["cat-file", "-p", ":AGENTS.md"]).stdout.trim();
  if (!entry.startsWith(SYMLINK_MODE) || target !== "CLAUDE.md")
    errors.push("AGENTS.md: must be a tracked symlink to CLAUDE.md");
  if (git(["ls-files", ".claude/settings.local.json"]).stdout.trim() !== "")
    errors.push(".claude/settings.local.json: must not be tracked");
  return errors;
}

/** @param {string[]} names @param {string} corpus @returns {string[]} */
export function checkReferences(names, corpus) {
  return names
    .filter((name) => !corpus.includes(name))
    .map((name) => `${name}: not referenced from CLAUDE.md, a skill or a hook`);
}

/** @param {string} messages @param {string} prBody @returns {string[]} */
export function checkAttribution(messages, prBody) {
  const errors = [];
  const inCommits = findAttribution(messages);
  if (inCommits !== null) errors.push(`commit messages: AI attribution: ${inCommits}`);
  const inBody = findAttribution(prBody);
  if (inBody !== null) errors.push(`PR body: AI attribution: ${inBody}`);
  return errors;
}

/** @param {(cmd: string, args: string[]) => { status: number | null; stdout: string; stderr: string }} spawn @returns {string[]} */
export function runHookTests(spawn) {
  const result = spawn("python3", HOOK_TEST_ARGS);
  if (result.status === 0) return [];
  const tail = `${result.stdout}\n${result.stderr}`.trim().split("\n").slice(-TAIL_LINES);
  return [`.claude/hooks: hook tests failed\n${tail.join("\n")}`];
}

/** @param {string} dir @param {(name: string) => boolean} keep @returns {string[]} */
function filesIn(dir, keep) {
  if (!existsSync(dir)) return [];
  return readdirSync(dir, { withFileTypes: true, recursive: true })
    .filter((entry) => entry.isFile() && keep(entry.name))
    .map((entry) => join(entry.parentPath, entry.name));
}

/** @type {Git} */
const realGit = (args) => {
  const result = spawnSync("git", args, { encoding: "utf8" });
  return { status: result.status, stdout: result.stdout ?? "" };
};

/** @param {Git} git @param {string} base @returns {string | null} */
function commitMessages(git, base) {
  if (git(["rev-parse", "--verify", "--quiet", base]).status !== 0) {
    process.stdout.write(`NOT RUN: commit attribution (no ${base})\n`);
    return null;
  }
  return git(["log", "--format=%B", `${base}..HEAD`]).stdout;
}

/** @param {string} file */
const read = (file) => readFileSync(file, "utf8");
/** @param {string} file */
const rel = (file) => file.replaceAll("\\", "/");

/** @returns {string[]} */
function lintFiles() {
  /** @param {string} name */
  const markdown = (name) => name.endsWith(".md");
  const skills = filesIn(".claude/skills", markdown).map(rel);
  const agents = filesIn(".claude/agents", markdown).map(rel);
  const rules = filesIn(".claude/rules", markdown).map(rel);
  const hooks = filesIn(".claude/hooks", (name) => name.endsWith(".py")).map(rel);
  const errors = [];
  const claude = read("CLAUDE.md");
  errors.push(...checkClaudeMd(claude));
  for (const file of ["CLAUDE.md", ".claude/README.md", ...agents, ...skills, ...rules]) {
    if (!existsSync(file)) continue;
    errors.push(...checkBacktickPaths(file, read(file), existsSync));
    if (file !== "CLAUDE.md" && file !== ".claude/README.md")
      errors.push(...checkFrontmatter(file, read(file)));
  }
  errors.push(...checkSettings(JSON.parse(read(".claude/settings.json")), existsSync));
  const skillBodies = skills.filter((file) => file.endsWith("SKILL.md")).map(read);
  const names = [
    ...agents.map((file) => file.replace(/^.*\//, "").replace(/\.md$/, "")),
    ...skills
      .filter((file) => file.endsWith("SKILL.md"))
      .map((file) => file.split("/")[SKILL_FOLDER_INDEX] ?? ""),
  ];
  errors.push(...checkReferences(names, [claude, ...skillBodies, ...hooks.map(read)].join("\n")));
  return errors;
}

/** @param {string} base @param {string} prBody @returns {string[]} */
function lintGit(base, prBody) {
  const messages = commitMessages(realGit, base);
  return [...checkRepo(realGit), ...(messages === null ? [] : checkAttribution(messages, prBody))];
}

/** @returns {number} */
function main() {
  /** @param {string} cmd @param {string[]} args */
  const spawn = (cmd, args) => {
    const result = spawnSync(cmd, args, { encoding: "utf8" });
    return { status: result.status, stdout: result.stdout ?? "", stderr: result.stderr ?? "" };
  };
  // eslint-disable-next-line no-restricted-properties -- CLI entry reads the CI inputs
  const { AI_LINT_BASE: base = DEFAULT_BASE, PR_BODY: prBody = "" } = process.env;
  const errors = [...lintFiles(), ...lintGit(base, prBody), ...runHookTests(spawn)];
  for (const error of errors) process.stderr.write(`ai-lint: ${error}\n`);
  if (errors.length === 0) process.stdout.write("ai-lint: ok\n");
  return errors.length === 0 ? 0 : 1;
}

const [, entry = ""] = process.argv;
if (import.meta.url === pathToFileURL(entry).href) process.exitCode = main();
