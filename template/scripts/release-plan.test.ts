import { describe, expect, it } from "vitest";
import {
  BLOCKED_BY_HOTFIX,
  SERVER_DEPLOY_NOT_ACTIVE,
  UNREVIEWED,
  releaseMode,
  versionProblems,
} from "./release-plan.mjs";

const TARGET = "a".repeat(40);
const OTHER = "b".repeat(40);

describe("releaseMode", () => {
  it("release mode normal, hotfix and blocked", () => {
    expect(releaseMode({ mainIsAncestorOfStaging: true, mainHeadTag: "v1.0.0" })).toBe("normal");
    expect(releaseMode({ mainIsAncestorOfStaging: true, mainHeadTag: null })).toBe("normal");
    expect(releaseMode({ mainIsAncestorOfStaging: false, mainHeadTag: null })).toBe("hotfix");
    expect(releaseMode({ mainIsAncestorOfStaging: false, mainHeadTag: "v1.0.0" })).toBe("blocked");
  });
});

describe("versionProblems", () => {
  const state = { latest: "v1.1.0", releaseExists: false, tagTarget: null, target: TARGET };

  it("accepts a new version above the latest", () => {
    expect(versionProblems("v1.2.0", state)).toEqual([]);
    expect(versionProblems("1.1.1", { ...state, latest: null })).toEqual([]);
  });

  it("a version not above the latest is refused", () => {
    expect(versionProblems("1.1.0", state)).toHaveLength(1);
    expect(versionProblems("1.0.9", state)).toHaveLength(1);
    expect(versionProblems("1.1.0", state)[0]).toContain("v1.1.0");
  });

  it("a version that is not x.y.z is refused with one line", () => {
    for (const bad of ["1.2", "1.2.0-rc.1", "01.2.0", ""]) {
      expect(versionProblems(bad, state)).toHaveLength(1);
    }
  });

  it("a version with a GitHub Release is refused", () => {
    expect(versionProblems("1.2.0", { ...state, releaseExists: true })).toHaveLength(1);
  });

  it("a tag at another commit is refused, at the target it is allowed", () => {
    expect(versionProblems("1.2.0", { ...state, tagTarget: OTHER })).toHaveLength(1);
    expect(versionProblems("1.2.0", { ...state, tagTarget: TARGET })).toEqual([]);
  });
});

describe("fixed copy", () => {
  it("keeps the exact strings", () => {
    expect(SERVER_DEPLOY_NOT_ACTIVE).toBe(
      "The server deploy is not active yet (phase 2): no server was changed.",
    );
    expect(BLOCKED_BY_HOTFIX).toBe(
      "main is not an ancestor of staging: merge the back-merge PR (main into dev), run make deploy-staging, then run make deploy-production again.",
    );
    expect(UNREVIEWED).toBe(
      "Unreviewed release: required_approvals is 0, so no commit in it needed an approval.",
    );
  });
});
