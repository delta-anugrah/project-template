// managed by project-template: change it upstream
import { pathToFileURL } from "node:url";

/** @typedef {{ ids?: string[]; max_severity?: string }} Group */

/** @typedef {{ package?: { name?: string }; ranges?: { events?: { fixed?: string }[] }[] }} Affected */

/** @typedef {{ id: string; database_specific?: { severity?: string }; affected?: Affected[] }} Vulnerability */

/** @typedef {{ package: { name: string; version: string }; licenses?: string[]; groups?: Group[]; vulnerabilities?: Vulnerability[] }} Pkg */

export const LICENSE_ALLOWLIST = Object.freeze([
  "MIT",
  "ISC",
  "Apache-2.0",
  "BSD-2-Clause",
  "BSD-3-Clause",
  "0BSD",
  "BlueOak-1.0.0",
  "CC0-1.0",
  "CC-BY-4.0",
  "Unlicense",
  "Python-2.0",
  "MPL-2.0",
  "LGPL-3.0-or-later",
]);

export const MIN_CVSS = 7;
const CRITICAL_CVSS = 9;
// osv-scanner scores a group from its CVSS v3 and v4 vectors; the advisory label is the fallback.
const LABEL_SCORES = new Map([
  ["HIGH", MIN_CVSS],
  ["CRITICAL", CRITICAL_CVSS],
]);
const UNKNOWN_LICENSE = "UNKNOWN";
const NOT_A_REPORT = "not an osv-scanner report";
const FAILED_EXIT = 1;

/** @param {unknown} value @returns {value is Record<string, unknown>} */
function isRecord(value) {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

/** True when an SPDX expression holds with the allowed ids; AND binds tighter than OR, and anything unreadable is false. @param {string} expression @param {ReadonlySet<string>} allowed @returns {boolean} whether it holds */
function satisfies(expression, allowed) {
  const tokens = expression.match(/[()]|[^\s()]+/g) ?? [];
  let at = 0;
  /** @returns {boolean} */
  const term = () => {
    const token = tokens[at++];
    if (token === "(") {
      const inner = anyOf();
      return tokens[at++] === ")" && inner;
    }
    return token !== undefined && allowed.has(token);
  };
  /** @returns {boolean} */
  const allOf = () => {
    let ok = term();
    while (tokens[at] === "AND") {
      at += 1;
      ok = term() && ok;
    }
    return ok;
  };
  /** @returns {boolean} */
  const anyOf = () => {
    let ok = allOf();
    while (tokens[at] === "OR") {
      at += 1;
      ok = allOf() || ok;
    }
    return ok;
  };
  const ok = anyOf();
  return ok && at === tokens.length;
}

/** @param {Pkg} pkg @param {ReadonlySet<string>} allowed @returns {string[]} */
function licenseFailures(pkg, allowed) {
  const licenses = pkg.licenses?.length ? pkg.licenses : [UNKNOWN_LICENSE];
  return licenses
    .filter((license) => !satisfies(license, allowed))
    .map(
      (license) => `${pkg.package.name}@${pkg.package.version}: license ${license} is not allowed`,
    );
}

/** @param {Group} group @param {Vulnerability[]} vulns @returns {number} -Infinity when nothing scores it */
function scoreOf(group, vulns) {
  const score = Number.parseFloat(group.max_severity ?? "");
  if (Number.isFinite(score)) return score;
  const labels = vulns.flatMap((v) => LABEL_SCORES.get(v.database_specific?.severity ?? "") ?? []);
  return Math.max(...labels);
}

/** The lowest fixed version above the installed one, or the lowest at all. @param {Pkg} pkg @param {Vulnerability[]} vulns @returns {string | undefined} the fix, or undefined */
function fixedIn(pkg, vulns) {
  const natural = (/** @type {string} */ a, /** @type {string} */ b) =>
    a.localeCompare(b, undefined, { numeric: true });
  const fixes = vulns
    .flatMap((v) => v.affected ?? [])
    .filter((a) => a.package?.name === pkg.package.name)
    .flatMap((a) => a.ranges ?? [])
    .flatMap((range) => range.events ?? [])
    .flatMap((event) => (event.fixed ? [event.fixed] : []))
    .sort(natural);
  return fixes.find((fix) => natural(fix, pkg.package.version) > 0) ?? fixes[0];
}

/** @param {Pkg} pkg @returns {string[]} */
function vulnerabilityFailures(pkg) {
  return (pkg.groups ?? []).flatMap((group) => {
    const ids = group.ids ?? [];
    const vulns = (pkg.vulnerabilities ?? []).filter((v) => ids.includes(v.id));
    const score = scoreOf(group, vulns);
    const fix = fixedIn(pkg, vulns);
    if (!(score >= MIN_CVSS) || fix === undefined) return [];
    return [
      `${pkg.package.name}@${pkg.package.version}: ${ids.join(", ")} (CVSS ${score.toFixed(1)}, fixed in ${fix})`,
    ];
  });
}

/** One failure per vulnerability with CVSS 7.0 or more and a fix, and per license outside the allowlist. @param {unknown} report what osv-scanner prints for scan source with --format json, --all-packages and --licenses @param {readonly string[]} allowlist SPDX ids @returns {string[]} one line per finding */
export function judgeOsv(report, allowlist) {
  if (!isRecord(report) || !Array.isArray(report.results)) return [NOT_A_REPORT];
  const results = /** @type {unknown[]} */ (report.results);
  if (!results.every((r) => isRecord(r) && Array.isArray(r.packages))) return [NOT_A_REPORT];
  const allowed = new Set(allowlist);
  const packages = /** @type {Pkg[]} */ (
    results.flatMap((r) => /** @type {Record<string, unknown[]>} */ (r).packages ?? [])
  );
  return packages.flatMap((pkg) => [
    ...vulnerabilityFailures(pkg),
    ...licenseFailures(pkg, allowed),
  ]);
}

/** @returns {Promise<string>} everything on stdin */
async function readStdin() {
  const chunks = [];
  for await (const chunk of process.stdin) chunks.push(chunk);
  return Buffer.concat(chunks).toString("utf8");
}

/** Reads the report from stdin, so an osv-scanner that printed nothing fails the gate. @returns {Promise<number>} the exit code */
async function main() {
  /** @type {unknown} */
  let report;
  try {
    report = JSON.parse(await readStdin());
  } catch {
    process.stderr.write("check-osv: osv-scanner printed no JSON report\n");
    return FAILED_EXIT;
  }
  const failures = judgeOsv(report, LICENSE_ALLOWLIST);
  for (const failure of failures) process.stderr.write(`check-osv: ${failure}\n`);
  if (failures.length === 0) process.stdout.write("check-osv: ok\n");
  return failures.length === 0 ? 0 : FAILED_EXIT;
}

const [, entry = ""] = process.argv;
if (import.meta.url === pathToFileURL(entry).href) process.exitCode = await main();
