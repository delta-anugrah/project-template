// managed by project-template: change it upstream
import { spawn } from "node:child_process";
import { pathToFileURL } from "node:url";
import { parseArgs } from "node:util";
import { systemClock } from "../packages/core/src/clock.ts";
import { releaseOf } from "../packages/core/src/config/release.ts";

/** @typedef {(args: string[]) => Promise<{ code: number; stdout: string }>} DockerCli */

/** @typedef {import("../packages/core/src/clock.ts").Clock & { sleep: (ms: number) => Promise<void> }} SmokeClock */

/** @typedef {{ expectRelease: string; healthUrl?: string; start?: string[] }} SmokeOptions */

export const HEALTH_TIMEOUT_MS = 60_000;
const POLL_MS = 1000;
const MS_PER_SECOND = 1000;
const USAGE_EXIT = 2;
const ROOT_USERS = new Set(["", "root", "0"]);
// dash stops `command -v a b c` at the first name, so each manager gets its own lookup.
export const FIND_MANAGERS = 'for m in npm pnpm yarn; do command -v "$m" || true; done';
const NEVER_IN_APP = ["-name '.env*'", "-name .git", "-name .claude", "-name docs"].join(" -o ");
export const FIND_LEAKS = `test -d /app && find /app -path '*/node_modules' -prune -o \\( ${NEVER_IN_APP} \\) -print`;
const LOG_LINES = "20";
const FETCH_BODY =
  "fetch(process.argv[1]).then((r) => r.text()).then((t) => process.stdout.write(t), () => process.exit(1))";

/** @param {DockerCli} docker @param {string} image @param {string} script @returns {Promise<{ code: number; stdout: string }>} */
async function shellIn(docker, image, script) {
  const { code, stdout } = await docker(["run", "--rm", "--entrypoint", "sh", image, "-c", script]);
  return { code, stdout: stdout.trim() };
}

/** A script that did not run is a failure, never a pass. @param {DockerCli} docker @param {string} image @param {string} script @param {string} what @returns {Promise<string | null>} the failure, or null */
async function expectNothing(docker, image, script, what) {
  const { code, stdout } = await shellIn(docker, image, script);
  if (code !== 0) return `could not check for ${what} (exit ${code})`;
  return stdout ? `${what} found: ${stdout.split("\n").join(", ")}` : null;
}

/** @param {DockerCli} docker @param {string} image @returns {Promise<{ User?: string; Healthcheck?: unknown } | null>} */
async function imageConfig(docker, image) {
  const { code, stdout } = await docker([
    "image",
    "inspect",
    "--format",
    "{{json .Config}}",
    image,
  ]);
  return code === 0
    ? /** @type {{ User?: string; Healthcheck?: unknown }} */ (JSON.parse(stdout))
    : null;
}

/** @param {DockerCli} docker @param {string} id @returns {Promise<string[]>} [state, health] */
async function containerState(docker, id) {
  const format = "{{.State.Status}} {{if .State.Health}}{{.State.Health.Status}}{{end}}";
  const { stdout } = await docker(["inspect", "--format", format, id]);
  const [state = "missing", health = "none"] = stdout.trim().split(/\s+/);
  return [state, health];
}

/** @param {DockerCli} docker @param {string} id @param {SmokeClock} clock @returns {Promise<string | null>} why it is not healthy, or null */
async function waitHealthy(docker, id, clock) {
  const deadline = clock.now().getTime() + HEALTH_TIMEOUT_MS;
  for (;;) {
    const [state, health] = await containerState(docker, id);
    if (health === "healthy") return null;
    if (health === "unhealthy" || state !== "running") return `container is ${state}, ${health}`;
    if (clock.now().getTime() >= deadline)
      return `not healthy within ${HEALTH_TIMEOUT_MS / MS_PER_SECOND} s`;
    await clock.sleep(POLL_MS);
  }
}

/** @param {string} text @returns {unknown} the release field of a /health answer */
function releaseIn(text) {
  /** @type {unknown} */
  const body = JSON.parse(text);
  return typeof body === "object" && body !== null && "release" in body ? body.release : undefined;
}

/** @param {DockerCli} docker @param {string} id @param {string} url @param {string} expected @returns {Promise<string | null>} */
async function checkRelease(docker, id, url, expected) {
  const { code, stdout } = await docker(["exec", id, "node", "-e", FETCH_BODY, url]);
  if (code !== 0) return `GET ${url} failed inside the container`;
  try {
    const release = releaseIn(stdout);
    return release === expected ? null : `release is ${String(release)}, expected ${expected}`;
  } catch {
    return `GET ${url} did not answer JSON`;
  }
}

/** @param {DockerCli} docker @param {string[]} start @param {SmokeOptions} opts @param {SmokeClock} clock @returns {Promise<string[]>} */
async function checkContainer(docker, start, opts, clock) {
  const started = await docker(start);
  const id = started.stdout.trim().split("\n").pop() ?? "";
  if (started.code !== 0 || id === "") return ["the container did not start"];
  try {
    const unhealthy = await waitHealthy(docker, id, clock);
    if (unhealthy) {
      const logs = await docker(["logs", "--tail", LOG_LINES, id]);
      return [`${unhealthy}; last log lines:\n${logs.stdout.trim()}`];
    }
    const wrong = opts.healthUrl
      ? await checkRelease(docker, id, opts.healthUrl, opts.expectRelease)
      : null;
    return wrong ? [wrong] : [];
  } finally {
    await docker(["rm", "--force", id]);
  }
}

/** Non-root, no package manager, no repo-only files, healthy in time, right release. @param {string} image @param {SmokeOptions} opts @param {{ docker: DockerCli; clock: SmokeClock }} deps @returns {Promise<string[]>} the failures */
export async function smokeImage(image, opts, { docker, clock }) {
  const config = await imageConfig(docker, image);
  if (!config) return [`image ${image} not found: run make build first`];
  const failures = [];
  const user = (config.User ?? "").split(":")[0] ?? "";
  if (ROOT_USERS.has(user)) failures.push(`runs as root (user "${config.User ?? ""}")`);
  const managers = await expectNothing(docker, image, FIND_MANAGERS, "package managers");
  const leaks = await expectNothing(docker, image, FIND_LEAKS, "repo-only files");
  for (const failure of [managers, leaks]) if (failure) failures.push(failure);
  if (config.Healthcheck) {
    const start = opts.start ?? ["run", "--detach", image];
    failures.push(...(await checkContainer(docker, start, opts, clock)));
  }
  return failures;
}

/** @type {DockerCli} */
function dockerCli(args) {
  return new Promise((resolve, reject) => {
    const child = spawn("docker", args, { stdio: ["ignore", "pipe", "ignore"] });
    let stdout = "";
    child.stdout.on("data", (chunk) => (stdout += String(chunk)));
    child.on("error", reject);
    child.on("close", (code) => resolve({ code: code ?? 1, stdout }));
  });
}

/** @type {SmokeClock} */
const waitingClock = {
  now: () => systemClock.now(),
  sleep: (ms) => new Promise((resolve) => setTimeout(resolve, ms)),
};

/** @param {string[]} argv @returns {Promise<number>} */
async function main(argv) {
  const { values, positionals } = parseArgs({
    args: argv,
    allowPositionals: true,
    options: {
      "app-version": { type: "string", default: "0.0.0" },
      "git-sha": { type: "string", default: "unknown" },
      "health-url": { type: "string" },
      service: { type: "string" },
    },
  });
  const [image] = positionals;
  if (!image) {
    process.stderr.write("usage: smoke-image.mjs <image> [--service <compose service>] ...\n");
    return USAGE_EXIT;
  }
  const expectRelease = releaseOf({
    APP_VERSION: values["app-version"],
    GIT_SHA: values["git-sha"],
  });
  const start = values.service
    ? ["compose", "--profile", "full", "run", "--detach", values.service]
    : undefined;
  const healthUrl = values["health-url"];
  const failures = await smokeImage(
    image,
    { expectRelease, ...(healthUrl ? { healthUrl } : {}), ...(start ? { start } : {}) },
    { docker: dockerCli, clock: waitingClock },
  );
  for (const failure of failures) process.stderr.write(`smoke ${image}: ${failure}\n`);
  if (failures.length === 0) process.stdout.write(`smoke ${image}: ok\n`);
  return failures.length === 0 ? 0 : 1;
}

const [, entry = "", ...args] = process.argv;
if (import.meta.url === pathToFileURL(entry).href) process.exitCode = await main(args);
