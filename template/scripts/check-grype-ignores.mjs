// managed by project-template: change it upstream
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
import { parse } from "yaml";
import { systemClock } from "../packages/core/src/clock.ts";

const REASON = /^expires=(?<date>\d{4}-\d{2}-\d{2}); owner=(?<owner>@[A-Za-z0-9-]+); why=.+$/;
const REASON_FORMAT = "reason must read expires=YYYY-MM-DD; owner=@handle; why=<text>";
const DEFAULT_FILE = ".grype.yaml";
const ISO_DATE_LENGTH = 10;
const FAILED_EXIT = 1;

/** @param {unknown} value @returns {value is Record<string, unknown>} */
function isRecord(value) {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

/** @param {string} date a YYYY-MM-DD string @returns {boolean} whether the calendar has that day */
function isRealDate(date) {
  const parsed = new Date(`${date}T00:00:00Z`);
  return !Number.isNaN(parsed.getTime()) && parsed.toISOString().startsWith(date);
}

/** @param {unknown} entry @param {number} index @param {string} today @returns {string[]} */
function entryFailures(entry, index, today) {
  if (!isRecord(entry)) return [`ignore entry ${index + 1}: not a mapping`];
  const name =
    typeof entry.vulnerability === "string" ? entry.vulnerability : `ignore entry ${index + 1}`;
  const reason =
    typeof entry.reason === "string" ? REASON.exec(entry.reason.trim())?.groups : undefined;
  if (reason === undefined) return [`${name}: ${REASON_FORMAT}`];
  const { date = "", owner = "" } = reason;
  if (!isRealDate(date)) return [`${name}: ${date} is not a real date`];
  // Both sides are zero-padded ISO dates, so string order is date order.
  return date < today ? [`${name}: expired on ${date} (owner ${owner})`] : [];
}

/** One failure per ignore entry whose reason is not `expires=<date>; owner=@<handle>; why=<text>`, names an impossible date, or expired before today. @param {string} yamlText the content of .grype.yaml @param {string} today the UTC day as YYYY-MM-DD, from an injected clock @returns {string[]} one line per finding */
export function checkGrypeIgnores(yamlText, today) {
  /** @type {unknown} */
  let config;
  try {
    config = parse(yamlText);
  } catch {
    return ["not valid YAML"];
  }
  if (config === null || config === undefined) return [];
  if (!isRecord(config)) return ["not a grype config: the top level must be a mapping"];
  const ignore = config.ignore ?? [];
  if (!Array.isArray(ignore)) return ["not a grype config: ignore must be a list"];
  return ignore.flatMap((entry, index) => entryFailures(entry, index, today));
}

/** @param {string} file @param {import("../packages/core/src/clock.ts").Clock} clock @returns {number} the exit code */
function main(file, clock) {
  let text;
  try {
    text = readFileSync(file, "utf8");
  } catch {
    process.stderr.write(`check-grype-ignores: cannot read ${file}\n`);
    return FAILED_EXIT;
  }
  const failures = checkGrypeIgnores(text, clock.now().toISOString().slice(0, ISO_DATE_LENGTH));
  for (const failure of failures) process.stderr.write(`check-grype-ignores: ${failure}\n`);
  if (failures.length === 0) process.stdout.write("check-grype-ignores: ok\n");
  return failures.length === 0 ? 0 : FAILED_EXIT;
}

const [, entry = "", file = DEFAULT_FILE] = process.argv;
if (import.meta.url === pathToFileURL(entry).href) process.exitCode = main(file, systemClock);
