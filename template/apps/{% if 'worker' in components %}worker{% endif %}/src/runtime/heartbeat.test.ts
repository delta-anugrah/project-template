// managed by project-template: change it upstream
import { mkdtempSync, readFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { heartbeatIsFresh, startHeartbeat } from "./heartbeat.js";

const START = Date.parse("2026-11-02T00:00:00.000Z");
const clock = { now: () => new Date(Date.now()) };

describe("worker heartbeat", () => {
  beforeEach(() => vi.useFakeTimers({ now: START }));
  afterEach(() => vi.useRealTimers());

  it("heartbeat writes on the interval and stops", () => {
    const file = join(mkdtempSync(join(tmpdir(), "heartbeat-")), "beat");
    const beat = startHeartbeat(file, 10_000, clock);
    expect(readFileSync(file, "utf8")).toBe("2026-11-02T00:00:00.000Z");
    vi.advanceTimersByTime(10_000);
    expect(readFileSync(file, "utf8")).toBe("2026-11-02T00:00:10.000Z");
    beat.stop();
    vi.advanceTimersByTime(30_000);
    expect(readFileSync(file, "utf8")).toBe("2026-11-02T00:00:10.000Z");
  });

  it("a beat is fresh up to the max age and stale after it or when unreadable", () => {
    const now = new Date(START + 30_000);
    expect(heartbeatIsFresh("2026-11-02T00:00:00.000Z", now, 30_000)).toBe(true);
    expect(heartbeatIsFresh("2026-11-01T23:59:59.999Z", now, 30_000)).toBe(false);
    expect(heartbeatIsFresh("not a date", now, 30_000)).toBe(false);
  });
});
