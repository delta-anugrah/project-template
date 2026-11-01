// managed by project-template: change it upstream
import { EventEmitter } from "node:events";
import { describe, expect, it } from "vitest";
import { startWorker, type WorkerDeps } from "./start-worker.js";

describe("startWorker", () => {
  it("logs pg-boss warnings at warn", async () => {
    const boss = Object.assign(new EventEmitter(), {
      start: () => Promise.resolve(),
      stop: () => Promise.resolve(),
    });
    const warned: { obj: object; msg: string }[] = [];
    const logger = {
      error: () => undefined,
      warn: (obj: object, msg: string) => void warned.push({ obj, msg }),
    };
    await startWorker({ boss, db: {}, logger, jobs: [] } as unknown as WorkerDeps);
    const warning = { message: "slow query", data: { elapsed: 31 } };
    boss.emit("warning", warning);
    expect(warned).toEqual([{ obj: { warning }, msg: "pg-boss warning" }]);
  });
});
