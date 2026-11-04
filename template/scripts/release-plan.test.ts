import { describe, expect, it } from "vitest";
import {
  BLOCKED_BY_HOTFIX,
  SERVER_DEPLOY_NOT_ACTIVE,
  UNREVIEWED,
  planRelease,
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

describe("planRelease with an injected git", () => {
  type Answer = { code: number; stdout?: string; stderr?: string };
  const SHA = "c".repeat(40);

  const gitWith = (answers: Record<string, Answer>) => (args: string[]) => {
    const key = Object.keys(answers).find((token) => args.includes(token));
    const answer: Answer = (key === undefined ? undefined : answers[key]) ?? { code: 0 };
    return { code: answer.code, stdout: answer.stdout ?? "", stderr: answer.stderr ?? "" };
  };

  it("refuses a missing staging and names make deploy-staging", () => {
    const git = (args: string[]) =>
      args.includes("origin/staging^{commit}")
        ? { code: 1, stdout: "" }
        : { code: 0, stdout: `${SHA}\n` };
    const { plan, problems } = planRelease({ git });
    expect(plan).toBeNull();
    expect(problems).toEqual(["origin/staging does not exist: run make deploy-staging first"]);
  });

  it("throws when merge-base answers neither 0 nor 1", () => {
    const git = gitWith({ "--is-ancestor": { code: 128, stderr: "fatal: bad" } });
    expect(() => planRelease({ git })).toThrow(/merge-base --is-ancestor.*128.*fatal: bad/s);
  });

  it("throws when git tag or git log fails instead of suggesting 0.1.0", () => {
    expect(() => planRelease({ git: gitWith({ "--merged": { code: 128 } }) })).toThrow(
      /git tag --merged/,
    );
    expect(() => planRelease({ git: gitWith({ log: { code: 128 } }) })).toThrow(/git log/);
  });

  it("rejects a --latest that is not a version before running git", () => {
    const git = (): never => {
      throw new Error("git must not run");
    };
    const { plan, problems } = planRelease({ git, latest: "vfoo" });
    expect(plan).toBeNull();
    expect(problems).toEqual(["--latest must be x.y.z or vx.y.z, got: vfoo"]);
  });

  it("hotfix re-run with the tag at main HEAD plans hotfix", () => {
    const MAIN = "d".repeat(40);
    const git = (args: string[]) => {
      const line = args.join(" ");
      if (line.includes("origin/main^{commit}")) return { code: 0, stdout: `${MAIN}\n` };
      if (line.includes("refs/tags/v1.0.1^{commit}")) return { code: 0, stdout: `${MAIN}\n` };
      if (line.includes("refs/tags/")) return { code: 0, stdout: `${SHA}\n` };
      if (args[0] === "rev-parse") return { code: 0, stdout: `${SHA}\n` };
      if (line.startsWith("merge-base")) return { code: 1, stdout: "" };
      if (line.startsWith("tag --points-at")) return { code: 0, stdout: "v1.0.1\n" };
      return { code: 0, stdout: "" };
    };
    const rerun = planRelease({ git, version: "1.0.1", latest: "v1.0.0" });
    expect(rerun.problems).toEqual([]);
    expect(rerun.plan?.mode).toBe("hotfix");
    expect(rerun.plan?.target).toBe(MAIN);
    const released = planRelease({ git, version: "1.0.1", latest: "v1.0.0", releaseExists: true });
    expect(released.problems).toEqual([BLOCKED_BY_HOTFIX]);
    expect(planRelease({ git, latest: "v1.0.0" }).problems).toEqual([BLOCKED_BY_HOTFIX]);
  });

  it("refuses a version that already has a GitHub Release", () => {
    const git = (args: string[]) =>
      args.some((arg) => arg.startsWith("refs/tags/"))
        ? { code: 1, stdout: "" }
        : { code: 0, stdout: args[0] === "rev-parse" ? `${SHA}\n` : "" };
    expect(planRelease({ git, version: "0.1.0" }).problems).toEqual([]);
    const { plan, problems } = planRelease({ git, version: "0.1.0", releaseExists: true });
    expect(plan).toBeNull();
    expect(problems).toEqual(["a GitHub Release for v0.1.0 already exists"]);
  });
});
