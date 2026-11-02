import { describe, expect, it } from "vitest";
import { HEALTH_TIMEOUT_MS, smokeImage } from "./smoke-image.mjs";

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
};

function imageConfig(image: Image): string {
  const healthcheck = (image.healthcheck ?? true) ? { Test: ["CMD", "true"] } : null;
  return JSON.stringify({ User: image.user ?? "node", Healthcheck: healthcheck });
}

function fakeDocker(image: Image = {}) {
  const calls: string[][] = [];
  const health = [...(image.health ?? ["healthy"])];
  const nextHealth = () => (health.length > 1 ? health.shift() : health[0]) ?? "";
  const shell = (script: string) =>
    script.startsWith("command -v") ? (image.managers ?? "") : (image.leaks ?? "");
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
      "has a package manager: /usr/local/bin/npm, /usr/local/bin/yarn",
    ]);
  });

  it("refuses an image that holds repo-only files", async () => {
    const { result } = smoke({ leaks: "/app/.env\n/app/docs" });
    expect(await result).toEqual(["holds repo-only files: /app/.env, /app/docs"]);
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
