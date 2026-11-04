// managed by project-template: change it upstream
import { EventEmitter } from "node:events";
import { describe, expect, it } from "vitest";
import { installShutdown } from "./shutdown.js";

function setup(stop: () => Promise<void>) {
  const events: string[] = [];
  const proc = new EventEmitter();
  installShutdown(proc, {
    heartbeat: { stop: () => void events.push("heartbeat stopped") },
    worker: { stop: () => stop().then(() => void events.push("worker stopped")) },
    db: { destroy: () => Promise.resolve(void events.push("db closed")) },
    logger: { info: () => undefined, error: () => void events.push("logged error") },
    exit: (code) => void events.push(`exit ${code}`),
  });
  return { events, proc };
}

describe("worker shutdown", () => {
  it("stops the worker, then closes the pool, and exits 0", async () => {
    const { events, proc } = setup(() => Promise.resolve());
    proc.emit("SIGTERM");
    await expect.poll(() => events.includes("exit 0")).toBe(true);
    expect(events).toEqual(["heartbeat stopped", "worker stopped", "db closed", "exit 0"]);
  });

  it("exits 1 when the worker cannot stop, still closing the pool", async () => {
    const { events, proc } = setup(() => Promise.reject(new Error("job stuck")));
    proc.emit("SIGINT");
    await expect.poll(() => events.includes("exit 1")).toBe(true);
    expect(events).toEqual(["heartbeat stopped", "logged error", "db closed", "exit 1"]);
  });
});
