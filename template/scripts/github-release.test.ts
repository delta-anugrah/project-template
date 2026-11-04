import { describe, expect, it } from "vitest";
import { latestRelease, releaseExists } from "./github-release.mjs";

const notFound = { code: 1, stdout: "", stderr: "release not found\n" };

describe("github releases", () => {
  it("reads the latest release tag, or none", async () => {
    const calls: string[][] = [];
    const found = (args: string[]) => {
      calls.push(args);
      return { code: 0, stdout: "v1.2.0\n" };
    };
    expect(await latestRelease(found)).toBe("v1.2.0");
    expect(calls).toEqual([["release", "view", "--json", "tagName", "--jq", ".tagName"]]);
    expect(await latestRelease(() => notFound)).toBeNull();
  });

  it("a release counts as existing only when gh finds its tag", async () => {
    const calls: string[][] = [];
    const gh = (args: string[]) => {
      calls.push(args);
      return args[2] === "v1.0.0" ? { code: 0, stdout: "v1.0.0\n" } : notFound;
    };
    expect(await releaseExists(gh, "1.0.0")).toBe(true);
    expect(await releaseExists(gh, "1.1.0")).toBe(false);
    expect(calls[1]).toEqual([
      "release",
      "view",
      "v1.1.0",
      "--json",
      "tagName",
      "--jq",
      ".tagName",
    ]);
  });

  it("any other gh failure throws instead of meaning no release", async () => {
    const broken = () => ({ code: 1, stdout: "", stderr: "HTTP 401: Bad credentials" });
    await expect(latestRelease(broken)).rejects.toThrow("Bad credentials");
    await expect(releaseExists(broken, "1.0.0")).rejects.toThrow("Bad credentials");
  });
});
