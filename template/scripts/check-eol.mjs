// managed by project-template: change it upstream
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
import { systemClock } from "../packages/core/src/clock.ts";

/** @typedef {{ name: string; cycle: string }} Product */

/** @typedef {{ cycle: string; codename?: string; eol: string | boolean }} Cycle */

/** @typedef {{ name: string; cycle: string; eol: string; daysLeft: number }} Finding */

const WARNING_DAYS = 90;
const MS_PER_DAY = 86_400_000;
const ISO_DATE_LENGTH = 10;
const FAILED_EXIT = 1;
const FETCH_TIMEOUT_MS = 20_000;
const DEFAULT_API = "https://endoflife.date/api";
const UNKNOWN_DATE = "unknown";
const NODE_MAJOR = /^v?(?<major>\d+)\./;
const POSTGRES_IMAGE = /^\s*image:\s*postgres:(?<major>\d+)[.@\s-]/m;
const DEBIAN_BASE = /^ARG NODE_IMAGE=node:[\d.]+-(?!slim|alpine)(?<codename>[a-z]+)/m;

/** @param {string} date a YYYY-MM-DD string @returns {number} the UTC midnight of that day */
function dayStart(date) {
  return Date.parse(`${date}T00:00:00Z`);
}

/** The cycle entry a product points at, matched by cycle number or by a release codename such as trixie. @param {Product} product @param {Record<string, Cycle[]>} cycles @returns {Cycle | undefined} the entry, or undefined when the API lacks it */
function entryFor(product, cycles) {
  return (cycles[product.name] ?? []).find(
    (entry) => entry.cycle === product.cycle || entry.codename?.toLowerCase() === product.cycle,
  );
}

/** The products whose end of life is past or at most `days` days away; a cycle with `eol: false` never ends. @param {Product[]} products @param {Record<string, Cycle[]>} cycles the endoflife.date entries by product @param {string} today the UTC day as YYYY-MM-DD, from an injected clock @param {number} [days] how far ahead to warn @returns {Finding[]} one entry per product that needs an issue */
export function eolFindings(products, cycles, today, days = WARNING_DAYS) {
  return products.flatMap((product) => {
    const eol = entryFor(product, cycles)?.eol;
    if (eol === undefined || eol === false) return [];
    // An eol of true means the cycle ended and the API holds no date.
    if (eol === true) return [{ ...product, eol: UNKNOWN_DATE, daysLeft: 0 }];
    const daysLeft = Math.round((dayStart(eol) - dayStart(today)) / MS_PER_DAY);
    return daysLeft <= days ? [{ ...product, eol, daysLeft }] : [];
  });
}

/** A cycle the API does not list cannot be judged, so the caller must fail instead of passing it silently. @param {Product[]} products @param {Record<string, Cycle[]>} cycles @returns {string[]} one `name cycle` per product with no entry */
export function unknownProducts(products, cycles) {
  return products
    .filter((product) => entryFor(product, cycles) === undefined)
    .map((product) => `${product.name} ${product.cycle}`);
}

/** The runtime products the project ships, read from the files that pin them. @param {{ nvmrc: string; compose: string; dockerfile: string }} files the text of .nvmrc, compose.yml and the Dockerfile @returns {Product[]} the products found; a file that does not mention one adds nothing */
export function readCycles({ nvmrc, compose, dockerfile }) {
  const node = NODE_MAJOR.exec(nvmrc.trim())?.groups?.major;
  const postgres = POSTGRES_IMAGE.exec(compose)?.groups?.major;
  const debian = DEBIAN_BASE.exec(dockerfile)?.groups?.codename;
  return [
    ...(node === undefined ? [] : [{ name: "nodejs", cycle: node }]),
    ...(postgres === undefined ? [] : [{ name: "postgresql", cycle: postgres }]),
    ...(debian === undefined ? [] : [{ name: "debian", cycle: debian }]),
  ];
}

/** @param {string} path @returns {string} the file text, or an empty string when it is missing */
function readOrEmpty(path) {
  try {
    return readFileSync(path, "utf8");
  } catch {
    return "";
  }
}

/** @param {unknown} value @returns {value is Record<string, unknown>} */
function isRecord(value) {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

/** @param {unknown} value @returns {value is Cycle[]} */
function isCycleList(value) {
  return (
    Array.isArray(value) &&
    value.every(
      (entry) =>
        isRecord(entry) &&
        typeof entry.cycle === "string" &&
        ["string", "boolean"].includes(typeof entry.eol),
    )
  );
}

/** @param {string} api @param {string} name @returns {Promise<Cycle[]>} every release cycle of one product */
async function fetchCycles(api, name) {
  const response = await fetch(`${api}/${name}.json`, {
    signal: AbortSignal.timeout(FETCH_TIMEOUT_MS),
  });
  if (!response.ok) throw new Error(`${name}: the API answered ${response.status}`);
  /** @type {unknown} */
  const body = await response.json();
  if (!isCycleList(body)) throw new Error(`${name}: the API answer is not a list of cycles`);
  return body;
}

/** The only place that reads the clock, the files and the network. @param {string} api @returns {Promise<number>} the exit code */
async function main(api) {
  try {
    const products = readCycles({
      nvmrc: readOrEmpty(".nvmrc"),
      compose: readOrEmpty("compose.yml"),
      dockerfile: readOrEmpty("Dockerfile"),
    });
    if (products.length === 0)
      throw new Error("no product found in .nvmrc, compose.yml or Dockerfile");
    const names = [...new Set(products.map((product) => product.name))];
    const lists = await Promise.all(names.map((name) => fetchCycles(api, name)));
    const cycles = Object.fromEntries(names.map((name, i) => [name, lists[i] ?? []]));
    const unknown = unknownProducts(products, cycles);
    if (unknown.length > 0) throw new Error(`the API does not list: ${unknown.join(", ")}`);
    const today = systemClock.now().toISOString().slice(0, ISO_DATE_LENGTH);
    process.stdout.write(`${JSON.stringify(eolFindings(products, cycles, today))}\n`);
    return 0;
  } catch (error) {
    // Nothing is printed to stdout on failure, so the workflow opens no issue from a half answer.
    process.stderr.write(`check-eol: ${error instanceof Error ? error.message : String(error)}\n`);
    return FAILED_EXIT;
  }
}

const [, entry = ""] = process.argv;
if (import.meta.url === pathToFileURL(entry).href) {
  // eslint-disable-next-line no-restricted-properties -- CLI entry reads the API address, which a test overrides
  const { EOL_API_BASE: api = DEFAULT_API } = process.env;
  process.exitCode = await main(api);
}
