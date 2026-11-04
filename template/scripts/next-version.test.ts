import { describe, expect, it } from "vitest";
import { compareVersions, nextVersion, normalizeVersion } from "./next-version.mjs";

const commit = (subject: string, body = "") => ({ subject, body });

describe("normalizeVersion", () => {
  it("version input rules", () => {
    expect(normalizeVersion("v1.2.0")).toBe("1.2.0");
    expect(normalizeVersion("1.2.0")).toBe("1.2.0");
    expect(normalizeVersion(" 1.2.0 ")).toBe("1.2.0");
    expect(normalizeVersion("1.2")).toBeNull();
    expect(normalizeVersion("1.2.0-rc.1")).toBeNull();
    expect(normalizeVersion("1.2.0+build.5")).toBeNull();
    expect(normalizeVersion("01.2.0")).toBeNull();
    expect(normalizeVersion("vv1.2.0")).toBeNull();
    expect(normalizeVersion("")).toBeNull();
  });
});

describe("compareVersions", () => {
  it("orders by number, not by text", () => {
    expect(compareVersions("1.10.0", "1.9.0")).toBeGreaterThan(0);
    expect(compareVersions("1.2.3", "v1.2.3")).toBe(0);
    expect(compareVersions("0.9.9", "1.0.0")).toBeLessThan(0);
  });
});

describe("nextVersion", () => {
  it("suggests major, minor or patch", () => {
    expect(nextVersion("1.2.3", [commit("feat!: drop v1")])).toBe("2.0.0");
    expect(nextVersion("1.2.3", [commit("fix: x", "BREAKING CHANGE: y")])).toBe("2.0.0");
    expect(nextVersion("1.2.3", [commit("fix: a"), commit("feat(web): b")])).toBe("1.3.0");
    expect(nextVersion("v1.2.3", [commit("fix: a"), commit("docs: b")])).toBe("1.2.4");
    expect(nextVersion("1.2.3", [commit("not conventional")])).toBe("1.2.4");
    expect(nextVersion("1.2.3", [])).toBe("1.2.4");
  });

  it("a breaking change below 1.0 bumps minor", () => {
    expect(nextVersion("0.4.1", [commit("feat!: drop v1")])).toBe("0.5.0");
    expect(nextVersion("0.4.1", [commit("feat: add")])).toBe("0.5.0");
    expect(nextVersion("0.4.1", [commit("fix: add")])).toBe("0.4.2");
  });

  it("first release is 0.1.0", () => {
    expect(nextVersion(null, [commit("feat!: first")])).toBe("0.1.0");
    expect(nextVersion(null, [])).toBe("0.1.0");
  });

  it("refuses a previous version that is not x.y.z", () => {
    expect(() => nextVersion("1.2", [])).toThrow("not a version");
  });
});
