import { describe, expect, it } from "vitest";
import { CI_CHECK, ciGreen } from "./ci-status.mjs";

const run = (
  status: string,
  conclusion: string | null,
  completedAt: string | null,
  { name = CI_CHECK, slug = "github-actions" }: { name?: string; slug?: string | null } = {},
) => ({
  name,
  status,
  conclusion,
  completed_at: completedAt,
  app: slug === null ? null : { slug },
});

describe("ciGreen", () => {
  it("names the verify check", () => {
    expect(CI_CHECK).toBe("verify / verify");
  });

  it("a completed success is green", () => {
    expect(ciGreen([run("completed", "success", "2026-11-01T01:00:00Z")]).green).toBe(true);
  });

  it("pending ci is not green", () => {
    for (const [status, conclusion] of [
      ["queued", null],
      ["in_progress", null],
    ] as const) {
      const result = ciGreen([run(status, conclusion, null)]);
      expect(result.green).toBe(false);
      expect(result.reason).toContain(status);
    }
  });

  it("the newest verify run decides", () => {
    const old = run("completed", "success", "2026-11-01T01:00:00Z");
    const failed = run("completed", "failure", "2026-11-01T02:00:00Z");
    expect(ciGreen([old, failed]).green).toBe(false);
    expect(ciGreen([failed, old]).green).toBe(false);
    expect(ciGreen([failed, run("completed", "success", "2026-11-01T03:00:00Z")]).green).toBe(true);
    expect(ciGreen([old, run("in_progress", null, null)]).green).toBe(false);
  });

  it("a missing verify run is not green", () => {
    expect(ciGreen([]).green).toBe(false);
    const other = [run("completed", "success", "2026-11-01T01:00:00Z", { name: "lint" })];
    const result = ciGreen(other);
    expect(result.green).toBe(false);
    expect(result.reason).toContain(CI_CHECK);
  });

  it("a skipped or cancelled run is not green", () => {
    expect(ciGreen([run("completed", "skipped", "2026-11-01T01:00:00Z")]).green).toBe(false);
    expect(ciGreen([run("completed", "cancelled", "2026-11-01T01:00:00Z")]).green).toBe(false);
  });

  it("a same-named run from another app is ignored", () => {
    const forged = run("completed", "success", "2026-11-01T01:00:00Z", { slug: "evil-app" });
    const result = ciGreen([forged]);
    expect(result.green).toBe(false);
    expect(result.reason).toContain(CI_CHECK);
    expect(
      ciGreen([run("completed", "success", "2026-11-01T01:00:00Z", { slug: null })]).green,
    ).toBe(false);
    const real = run("completed", "failure", "2026-11-01T01:00:00Z");
    const late = run("completed", "success", "2026-11-01T09:00:00Z", { slug: "evil-app" });
    expect(ciGreen([real, late]).green).toBe(false);
    expect(ciGreen([run("completed", "success", "2026-11-01T01:00:00Z"), late]).green).toBe(true);
  });
});
