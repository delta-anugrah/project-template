import { describe, expect, it } from "vitest";
import { FIND_LEAKS, FIND_MANAGERS, HEALTH_TIMEOUT_MS, smokeImage } from "./smoke-image.mjs";

const IMAGE = "demo-api:local";
const OPTS = { expectRelease: "1.2.3+abc1234", healthUrl: "http://127.0.0.1:3000/health" };

type Answer = { code: number; stdout: string };
type Image = {
  user?: string;
  healthcheck?: boolean;
  managers?: string;
  leaks?: string;
  health?: string[];
  body?: string;
  failing?: "image inspect" | "managers" | "leaks";
};

function imageConfig(image: Image): string {
  const healthcheck = (image.healthcheck ?? true) ? { Test: ["CMD", "true"] } : null;
  return JSON.stringify({ User: image.user ?? "node", Healthcheck: healthcheck });
}

function fakeDocker(image: Image = {}) {
  const calls: string[][] = [];
  const health = [...(image.health ?? ["healthy"])];
  const nextHealth = () => (health.length > 1 ? health.shift() : health[0]) ?? "";
  const shell = (script: string) => (script === FIND_MANAGERS ? image.managers : image.leaks) ?? "";
  const failed = (args: string[]) =>
    args.slice(0, 2).join(" ") === image.failing ||
    (image.failing === "managers" && args.at(-1) === FIND_MANAGERS) ||
    (image.failing === "leaks" && args.at(-1) === FIND_LEAKS);
  const answers: Record<string, (args: string[]) => string> = {
    "image inspect": () => imageConfig(image),
    "run --rm": (args) => shell(args.at(-1) ?? ""),
    "run --detach": () => "c1\n",
    compose: () => "c1\n",
    inspect: () => `running ${nextHealth()}`,
    exec: () => image.body ?? '{"release":"1.2.3+abc1234"}',
    logs: () => "boom",
  };
  const docker = (args: string[]): Promise<Answer> => {
    calls.push(args);
    const answer = answers[args.slice(0, 2).join(" ")] ?? answers[args[0] ?? ""];
    if (failed(args)) return Promise.resolve({ code: 127, stdout: "" });
    return Promise.resolve({ code: 0, stdout: answer ? answer(args) : "" });
  };
  return { docker, calls };
}

function fakeClock() {
  let now = 0;
  return {
    now: () => new Date(now),
    sleep: (ms: number) => Promise.resolve(void (now += ms)),
  };
}

function smoke(image: Image, opts: Parameters<typeof smokeImage>[1] = OPTS) {
  const fake = fakeDocker(image);
  const clock = fakeClock();
  const result = smokeImage(IMAGE, opts, { docker: fake.docker, clock });
  return { result, calls: fake.calls, clock };
}

describe("smokeImage", () => {
  it("passes a good image and removes its container", async () => {
    const { result, calls } = smoke({ health: ["starting", "healthy"] });
    await expect(result).resolves.toEqual([]);
    expect(calls).toContainEqual(["run", "--detach", IMAGE]);
    expect(calls.at(-1)).toEqual(["rm", "--force", "c1"]);
  });

  it("smoke refuses a root image", async () => {
    for (const user of ["", "root", "0", "0:0"]) {
      const { result } = smoke({ user });
      expect(await result).toEqual([`runs as root (user "${user}")`]);
    }
  });

  it("smoke refuses a package manager", async () => {
    const { result } = smoke({ managers: "/usr/local/bin/npm\n/usr/local/bin/yarn" });
    expect(await result).toEqual([
      "package managers found: /usr/local/bin/npm, /usr/local/bin/yarn",
    ]);
  });

  it("looks up each package manager on its own, since dash stops at the first name", () => {
    expect(FIND_MANAGERS).toBe('for m in npm pnpm yarn; do command -v "$m" || true; done');
  });

  it("fails closed when the image cannot be inspected", async () => {
    const { result, calls } = smoke({ failing: "image inspect" });
    expect(await result).toEqual([`image ${IMAGE} not found: run make build first`]);
    expect(calls).toHaveLength(1);
  });

  it("fails closed when the package manager check cannot run", async () => {
    const { result } = smoke({ failing: "managers" });
    expect(await result).toEqual(["could not check for package managers (exit 127)"]);
  });

  it("fails closed when the repo-only file check cannot run", async () => {
    const { result } = smoke({ failing: "leaks" });
    expect(await result).toEqual(["could not check for repo-only files (exit 127)"]);
  });

  it("only scans /app when it exists", () => {
    expect(FIND_LEAKS.startsWith("test -d /app && find /app ")).toBe(true);
  });

  it("refuses an image that holds repo-only files", async () => {
    const { result } = smoke({ leaks: "/app/.env\n/app/docs" });
    expect(await result).toEqual(["repo-only files found: /app/.env, /app/docs"]);
  });

  it("smoke reports a wrong release", async () => {
    const { result } = smoke({ body: '{"status":"ok","release":"0.0.0+unknown"}' });
    expect(await result).toEqual(["release is 0.0.0+unknown, expected 1.2.3+abc1234"]);
  });

  it("smoke gives up after the health timeout", async () => {
    const { result, calls, clock } = smoke({ health: ["starting"] });
    const failures = await result;
    expect(failures).toHaveLength(1);
    expect(failures[0]).toMatch(/^not healthy within 60 s; last log lines:\nboom$/);
    expect(clock.now().getTime()).toBe(HEALTH_TIMEOUT_MS);
    expect(calls.at(-1)).toEqual(["rm", "--force", "c1"]);
  });

  it("stops waiting once the container turns unhealthy", async () => {
    const { result, clock } = smoke({ health: ["starting", "unhealthy"] });
    expect((await result)[0]).toMatch(/^container is running, unhealthy;/);
    expect(clock.now().getTime()).toBe(1000);
  });

  it("starts the container with the given command and skips the release without a health URL", async () => {
    const start = ["compose", "--profile", "full", "run", "--detach", "worker"];
    const { result, calls } = smoke(
      { body: "not json" },
      { expectRelease: OPTS.expectRelease, start },
    );
    await expect(result).resolves.toEqual([]);
    expect(calls).toContainEqual(start);
    expect(calls.some(([command]) => command === "exec")).toBe(false);
  });

  it("starts no container for an image without a HEALTHCHECK", async () => {
    const { result, calls } = smoke({ healthcheck: false });
    await expect(result).resolves.toEqual([]);
    expect(calls.some((args) => args[1] === "--detach")).toBe(false);
  });
});
