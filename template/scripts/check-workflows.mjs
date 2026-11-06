// managed by project-template: change it upstream
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

// zizmor covers pins, credentials and triggers; this covers the three rules it has no audit for.
const EXPRESSION = /\$\{\{.*?\}\}/g;
const JOB_KEY = /^ {2}[\w-]+:\s*$/;

/** @param {string[]} lines @returns {string[][]} */
function jobBlocks(lines) {
  const first = lines.findIndex((line) => line === "jobs:");
  if (first === -1) return [];
  const body = lines.slice(first + 1);
  const starts = body.flatMap((line, i) => (JOB_KEY.test(line) ? [i] : []));
  return starts.map((from, n) => body.slice(from, starts[n + 1]));
}

/** @param {string[]} code @param {string} file @returns {string[]} */
function checkTopLevel(code, file) {
  const found = [];
  const permissions = code.find((line) => /^permissions:/.test(line));
  if (permissions === undefined) found.push(`${file}: top-level permissions is missing`);
  else if (!/^permissions:\s*\{\s*\}\s*$/.test(permissions)) {
    found.push(`${file}: top-level permissions must be exactly {}`);
  }
  if (code.some((line) => /\bpull_request\b/.test(line.replace(EXPRESSION, "")))) {
    const start = code.findIndex((line) => /^concurrency:/.test(line));
    const block = start === -1 ? [] : code.slice(start + 1).filter((line) => /^\s/.test(line));
    if (!block.some((line) => /^\s+cancel-in-progress:\s*\S/.test(line))) {
      found.push(`${file}: pull_request workflows need concurrency with cancel-in-progress`);
    }
  }
  return found;
}

/** @param {string} text @param {string} file @returns {string[]} */
export function checkWorkflow(text, file) {
  const lines = text.split("\n");
  const code = lines.filter((line) => !line.trimStart().startsWith("#"));
  const found = checkTopLevel(code, file);
  for (const job of jobBlocks(lines)) {
    const isCall = job.some((line) => /^ {4}uses:/.test(line));
    if (!isCall && !job.some((line) => /^ {4}timeout-minutes:/.test(line))) {
      found.push(`${file}: job ${(job[0] ?? "").trim().replace(/:$/, "")} needs timeout-minutes`);
    }
  }
  return found;
}

/** @param {string} dir */
function main(dir) {
  const files = readdirSync(dir).filter((name) => /\.ya?ml$/.test(name));
  const found = files.flatMap((name) => checkWorkflow(readFileSync(join(dir, name), "utf8"), name));
  for (const message of found) process.stderr.write(`${message}\n`);
  return found.length === 0 ? 0 : 1;
}

const [, entry = "", dir = ".github/workflows"] = process.argv;
if (import.meta.url === pathToFileURL(entry).href) process.exitCode = main(dir);
