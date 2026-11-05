// managed by project-template: change it upstream
import { pathToFileURL } from "node:url";

/** @typedef {{ ids?: string[]; max_severity?: string }} Group */

/** @typedef {{ package?: { name?: string }; ranges?: { events?: { fixed?: string }[] }[] }} Affected */

/** @typedef {{ id: string; database_specific?: { severity?: string }; affected?: Affected[] }} Vulnerability */

/** @typedef {{ package: { name: string; version: string }; licenses?: string[]; groups?: Group[]; vulnerabilities?: Vulnerability[] }} Pkg */

export const LICENSE_ALLOWLIST = Object.freeze([
  "MIT",
  "MIT-0",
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
const MODERATE_CVSS = 4;
const LOW_CVSS = 1;
// osv-scanner scores a group from its CVSS v3 and v4 vectors; the advisory label is the fallback, at the lowest score of its band.
const LABEL_SCORES = new Map([
  ["LOW", LOW_CVSS],
  ["MODERATE", MODERATE_CVSS],
  ["HIGH", MIN_CVSS],
  ["CRITICAL", CRITICAL_CVSS],
]);
const UNKNOWN_LICENSE = "UNKNOWN";
const NOT_A_REPORT = "not an osv-scanner report";
const NO_PACKAGES = "osv-scanner found no packages";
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

/** @param {Group} group @param {Vulnerability[]} vulns @returns {number | undefined} the score, or undefined when nothing scores it */
function scoreOf(group, vulns) {
  const score = Number.parseFloat(group.max_severity ?? "");
  if (Number.isFinite(score)) return score;
  const labels = vulns.flatMap((v) => LABEL_SCORES.get(v.database_specific?.severity ?? "") ?? []);
  return labels.length > 0 ? Math.max(...labels) : undefined;
}

/** @param {string} a @param {string} b @returns {number} negative, zero or positive, like a sort comparator */
function compareIdentifier(a, b) {
  const [x, y] = [Number(a), Number(b)];
  const [numX, numY] = [/^\d+$/.test(a), /^\d+$/.test(b)];
  if (numX && numY) return x - y;
  if (numX !== numY) return numX ? -1 : 1;
  return a < b ? -1 : Number(a > b);
}

/** @param {string[]} a @param {string[]} b @returns {number} negative, zero or positive; no prerelease outranks any prerelease */
function comparePrerelease(a, b) {
  if (a.length === 0 || b.length === 0) return b.length - a.length;
  for (let i = 0; i < Math.min(a.length, b.length); i += 1) {
    const diff = compareIdentifier(a[i] ?? "", b[i] ?? "");
    if (diff !== 0) return diff;
  }
  return a.length - b.length;
}

/** @param {number[]} a @param {number[]} b @returns {number} negative, zero or positive; a missing part counts as 0 */
function compareCore(a, b) {
  for (let i = 0; i < Math.max(a.length, b.length); i += 1) {
    const diff = (a[i] ?? 0) - (b[i] ?? 0);
    if (diff !== 0) return diff;
  }
  return 0;
}

/** @param {string} version @returns {{ core: number[]; pre: string[] }} the numbers and the prerelease identifiers, without build metadata */
function splitVersion(version) {
  const [main = "", pre] = (version.split("+")[0] ?? "").split(/-(.*)/s);
  return { core: main.split(".").map(Number), pre: pre === undefined ? [] : pre.split(".") };
}

/** Semver precedence: the numbers first, then a prerelease sorts below its release, and build metadata is ignored. @param {string} a @param {string} b @returns {number} negative, zero or positive */
function compareVersions(a, b) {
  const [left, right] = [splitVersion(a), splitVersion(b)];
  return compareCore(left.core, right.core) || comparePrerelease(left.pre, right.pre);
}

/** @param {Pkg} pkg @param {Vulnerability[]} vulns @returns {string | undefined} the lowest fixed version above the installed one, or undefined when none is */
function fixedIn(pkg, vulns) {
  return vulns
    .flatMap((v) => v.affected ?? [])
    .filter((a) => a.package?.name === pkg.package.name)
    .flatMap((a) => a.ranges ?? [])
    .flatMap((range) => range.events ?? [])
    .flatMap((event) => (event.fixed ? [event.fixed] : []))
    .filter((fix) => compareVersions(fix, pkg.package.version) > 0)
    .sort(compareVersions)[0];
}

/** @param {Pkg} pkg @returns {string[]} */
function vulnerabilityFailures(pkg) {
  const who = `${pkg.package.name}@${pkg.package.version}`;
  return (pkg.groups ?? []).flatMap((group) => {
    const ids = (group.ids ?? []).join(", ");
    const vulns = (pkg.vulnerabilities ?? []).filter((v) => group.ids?.includes(v.id));
    const fix = fixedIn(pkg, vulns);
    if (fix === undefined) return [];
    const score = scoreOf(group, vulns);
    if (score === undefined) return [`${who}: ${ids} has no severity score (fixed in ${fix})`];
    return score >= MIN_CVSS ? [`${who}: ${ids} (CVSS ${score.toFixed(1)}, fixed in ${fix})`] : [];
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
  if (packages.length === 0) return [NO_PACKAGES];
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
