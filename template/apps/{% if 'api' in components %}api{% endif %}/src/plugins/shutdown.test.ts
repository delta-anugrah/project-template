// managed by project-template: change it upstream
import { EventEmitter } from "node:events";
import { describe, expect, it } from "vitest";
import { installShutdown, type ShutdownDeps } from "./shutdown.js";

function fakes(close: () => Promise<void>, destroy: () => Promise<void> = () => Promise.resolve()) {
  const steps: string[] = [];
  const deps: ShutdownDeps = {
    app: { close: () => close().then(() => void steps.push("app closed")) },
    db: { destroy: () => destroy().then(() => void steps.push("db closed")) },
    logger: { info: () => undefined, error: () => void steps.push("logged error") },
    exit: (code) => void steps.push(`exit ${code}`),
    graceMs: 20,
  };
  return { steps, deps };
}

async function signal(proc: EventEmitter, name: string, steps: string[]) {
  proc.emit(name);
  await expect.poll(() => steps.some((step) => step.startsWith("exit"))).toBe(true);
}

describe("shutdown", () => {
  it("closes the server, then the pool, and exits 0", async () => {
    for (const name of ["SIGTERM", "SIGINT"]) {
      const proc = new EventEmitter();
      const { steps, deps } = fakes(() => Promise.resolve());
      installShutdown(proc, deps);
      await signal(proc, name, steps);
      expect(steps).toEqual(["app closed", "db closed", "exit 0"]);
    }
  });

  it("exits 1 when requests outlast the grace period, still closing the pool", async () => {
    const proc = new EventEmitter();
    const { steps, deps } = fakes(() => new Promise(() => undefined));
    installShutdown(proc, deps);
    await signal(proc, "SIGTERM", steps);
    expect(steps).toEqual(["logged error", "db closed", "exit 1"]);
  });

  it("exits 1 and logs when closing the pool fails", async () => {
    const proc = new EventEmitter();
    const { steps, deps } = fakes(
      () => Promise.resolve(),
      () => Promise.reject(new Error("pool stuck")),
    );
    installShutdown(proc, deps);
    await signal(proc, "SIGTERM", steps);
    expect(steps).toEqual(["app closed", "logged error", "exit 1"]);
  });

  it("a second signal does not start a second shutdown", async () => {
    const proc = new EventEmitter();
    const { steps, deps } = fakes(() => Promise.resolve());
    installShutdown(proc, deps);
    proc.emit("SIGTERM");
    await signal(proc, "SIGINT", steps);
    expect(steps.filter((step) => step === "db closed")).toHaveLength(1);
  });
});
