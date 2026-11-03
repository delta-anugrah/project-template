// managed by project-template: change it upstream
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";

const KEEP = 4;
const MASK = "****";

/** @typedef {{ name: string; pattern: string; flags: string; group: number; literal?: string }} Rule */

/** @typedef {{ parts: Record<string, string>; ignoreValue: { pattern: string; flags: string }[]; patterns: Rule[] }} Catalog */

/** @param {string} text @param {Record<string, string>} parts @returns {string} the text with every <NAME> part filled in */
function expand(text, parts) {
  return Object.entries(parts).reduce(
    (out, [name, value]) => out.replaceAll(`<${name}>`, value),
    text,
  );
}

/** @returns {Catalog} */
function loadCatalog() {
  const file = new URL("./secret-patterns.json", import.meta.url);
  /** @type {unknown} */
  const parsed = JSON.parse(readFileSync(file, "utf8"));
  return /** @type {Catalog} */ (parsed);
}

const catalog = loadCatalog();
// A part may use the parts defined before it, so fill them in order.
const parts = Object.entries(catalog.parts).reduce(
  (done, [name, value]) => ({ ...done, [name]: expand(value, done) }),
  /** @type {Record<string, string>} */ ({}),
);
const ignoreValues = catalog.ignoreValue.map(({ pattern, flags }) => new RegExp(pattern, flags));
const rules = catalog.patterns.map((rule) => ({
  rule,
  regex: new RegExp(expand(rule.pattern, parts), `${rule.flags}gd`),
}));

/** @param {string} value @returns {string} at most the first 4 characters, then **** */
function mask(value) {
  return value.length <= KEEP ? MASK : `${value.slice(0, KEEP)}${MASK}`;
}

/** @param {string} value @returns {boolean} whether the whole value is a placeholder or already masked */
function isPlaceholder(value) {
  return ignoreValues.some((regex) => regex.test(value));
}

/** @param {string} text @param {{ rule: Rule; regex: RegExp }} entry @returns {string} */
function applyRule(text, { rule, regex }) {
  let out = "";
  let last = 0;
  for (const match of text.matchAll(regex)) {
    const span = match.indices?.[rule.group];
    if (!span || isPlaceholder(match[rule.group] ?? "")) continue;
    const [start = 0, end = 0] = span;
    out += text.slice(last, start) + (rule.literal ?? mask(text.slice(start, end)));
    last = end;
  }
  return out + text.slice(last);
}

/** @param {string} text @returns {string} the text with every secret-shaped value masked */
export function maskSecrets(text) {
  return rules.reduce(applyRule, text);
}

/** @returns {Promise<string>} everything on stdin */
async function readStdin() {
  const chunks = [];
  for await (const chunk of process.stdin) chunks.push(chunk);
  return Buffer.concat(chunks).toString("utf8");
}

const [, entry = ""] = process.argv;
if (import.meta.url === pathToFileURL(entry).href) {
  process.stdout.write(maskSecrets(await readStdin()));
}
