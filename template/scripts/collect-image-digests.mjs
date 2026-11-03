// managed by project-template: change it upstream
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

const DIGEST = /^sha256:[0-9a-f]{64}$/;
const FAILED_EXIT = 1;

/** One digest per target, in the order of `targets`; every target needs a well-formed digest and no other file may be there. @param {Record<string, string>} files digest text by target name @param {string[]} targets the targets this build has @returns {{ digests: Record<string, string>, failures: string[] }} the digests found and one line per problem */
export function collectDigests(files, targets) {
  /** @type {Record<string, string>} */
  const digests = {};
  const failures = [];
  for (const target of targets) {
    const text = files[target]?.trim();
    if (text === undefined) failures.push(`${target}: no digest was recorded`);
    else if (!DIGEST.test(text)) failures.push(`${target}: not a sha256 digest`);
    else digests[target] = text;
  }
  for (const name of Object.keys(files)) {
    if (!targets.includes(name)) failures.push(`${name}: not a target of this build`);
  }
  return { digests, failures };
}

/** @param {string} dir @param {string[]} targets @returns {number} the exit code */
function main(dir, targets) {
  /** @type {Record<string, string>} */
  const files = {};
  for (const name of readdirSync(dir)) files[name] = readFileSync(join(dir, name), "utf8");
  const { digests, failures } = collectDigests(files, targets);
  for (const failure of failures) process.stderr.write(`collect-image-digests: ${failure}\n`);
  if (failures.length > 0) return FAILED_EXIT;
  process.stdout.write(`${JSON.stringify(digests)}\n`);
  return 0;
}

const [, entry = "", dir = "", ...targets] = process.argv;
if (import.meta.url === pathToFileURL(entry).href) process.exitCode = main(dir, targets);
