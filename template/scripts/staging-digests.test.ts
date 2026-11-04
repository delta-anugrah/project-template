import { describe, expect, it } from "vitest";
import { pickDigestRun } from "./staging-digests.mjs";

const SHA = "a".repeat(40);
const NAME = `staging-digests-${SHA}`;
const PROMOTE = ".github/workflows/promote.yml";

const artifact = (id: number, name = NAME, expired = false) => ({
  name,
  expired,
  workflow_run: { id, head_sha: "d".repeat(40) },
});

describe("pickDigestRun", () => {
  it("promotes only from a successful promote run", () => {
    const artifacts = [
      artifact(1),
      artifact(2),
      artifact(3),
      artifact(4, `staging-digests-${"b".repeat(40)}`),
    ];
    const runs = {
      1: { path: PROMOTE, conclusion: "success" },
      2: { path: ".github/workflows/_image.yml", conclusion: "success" },
      3: { path: PROMOTE, conclusion: "failure" },
      4: { path: PROMOTE, conclusion: "success" },
    };
    expect(pickDigestRun(artifacts, runs, SHA)).toBe(1);
    expect(pickDigestRun([artifact(3)], runs, SHA)).toBeNull();
    expect(
      pickDigestRun(
        [artifact(5)],
        { 5: { path: `${PROMOTE}@refs/heads/dev`, conclusion: "success" } },
        SHA,
      ),
    ).toBe(5);
  });

  it("picks the newest successful run when there are several", () => {
    const runs = {
      7: { path: PROMOTE, conclusion: "success" },
      9: { path: PROMOTE, conclusion: "success" },
    };
    expect(pickDigestRun([artifact(9), artifact(7)], runs, SHA)).toBe(9);
  });

  it("an expired digest artifact is refused", () => {
    const runs = { 1: { path: PROMOTE, conclusion: "success" } };
    expect(pickDigestRun([artifact(1, NAME, true)], runs, SHA)).toBeNull();
  });

  it("a run that is still going is refused", () => {
    const runs = { 1: { path: PROMOTE, conclusion: null } };
    expect(pickDigestRun([artifact(1)], runs, SHA)).toBeNull();
  });
});
