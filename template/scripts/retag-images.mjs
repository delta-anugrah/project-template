// managed by project-template: change it upstream
import { readFileSync } from "node:fs";
import { parseArgs } from "node:util";
import { FAILED_EXIT, outputOf, repoSlug, runCli, runDocker, runGh } from "./cli-tools.mjs";
import { normalizeVersion } from "./next-version.mjs";

const DIGEST = /^sha256:[0-9a-f]{64}$/;
const TARGET = /^[a-z0-9][a-z0-9-]*$/;
const USAGE = "usage: retag-images.mjs --version <x.y.z> --digests <digests.json>";

/** @typedef {import("./cli-tools.mjs").AsyncRun} Run */

/** @param {Record<string, string>} digests target to sha256 digest @param {string} image ghcr.io/<owner>/<repo> @param {string} version x.y.z @returns {string[][]} the docker args that tag each scanned digest v<version>; the source is always the digest, never a tag */
export function retagCommands(digests, image, version) {
  return Object.entries(digests).map(([target, digest]) => [
    "buildx",
    "imagetools",
    "create",
    "--tag",
    `${image}/${target}:v${version}`,
    `${image}/${target}@${digest}`,
  ]);
}

/** @param {Record<string, string>} digests @param {{ image: string; version: string }} opts @param {{ docker: Run }} deps @returns {Promise<string[]>} one line per new tag whose digest is not the scanned one */
export async function retagImages(digests, { image, version }, { docker }) {
  for (const args of retagCommands(digests, image, version)) {
    outputOf("docker", args, await docker(args));
  }
  const failures = [];
  for (const [target, digest] of Object.entries(digests)) {
    const ref = `${image}/${target}:v${version}`;
    const args = ["buildx", "imagetools", "inspect", ref, "--format", "{{json .Manifest}}"];
    const parsed = /** @type {unknown} */ (
      JSON.parse(outputOf("docker", args, await docker(args)))
    );
    const manifest = /** @type {{ digest?: string }} */ (parsed);
    if (manifest.digest !== digest)
      failures.push(`${ref} has digest ${manifest.digest}, not ${digest}`);
  }
  return failures;
}

/** @param {string} file @returns {Record<string, string>} the digests JSON, checked */
function readDigests(file) {
  const parsed = /** @type {unknown} */ (JSON.parse(readFileSync(file, "utf8")));
  const entries = parsed !== null && typeof parsed === "object" ? Object.entries(parsed) : [];
  const valid = entries.every(
    ([target, digest]) => TARGET.test(target) && typeof digest === "string" && DIGEST.test(digest),
  );
  if (entries.length === 0 || !valid) {
    throw new Error(`${file} must map each image target to a sha256 digest`);
  }
  return Object.fromEntries(entries);
}

/** @param {string[]} args the command line after the script name @returns {Promise<number>} the exit code */
async function main(args) {
  const { values } = parseArgs({
    args,
    options: { version: { type: "string" }, digests: { type: "string" } },
  });
  const version = normalizeVersion(values.version ?? "");
  if (version === null || values.digests === undefined) throw new Error(USAGE);
  const digests = readDigests(values.digests);
  // eslint-disable-next-line no-restricted-properties -- CLI entry reads the repository CI sets
  const { GH_REPO: fromEnv = "" } = process.env;
  const image = `ghcr.io/${repoSlug(runGh, fromEnv).toLowerCase()}`;
  const failures = await retagImages(digests, { image, version }, { docker: runDocker });
  for (const failure of failures) process.stderr.write(`retag-images: ${failure}\n`);
  if (failures.length > 0) return FAILED_EXIT;
  for (const target of Object.keys(digests)) {
    process.stdout.write(`${image}/${target}:v${version}\n`);
  }
  return 0;
}

runCli("retag-images", import.meta.url, main);
