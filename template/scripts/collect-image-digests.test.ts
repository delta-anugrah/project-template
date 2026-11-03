import { spawnSync } from "node:child_process";
import { mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { collectDigests } from "./collect-image-digests.mjs";

const API = `sha256:${"a".repeat(64)}`;
const WEB = `sha256:${"b".repeat(64)}`;

describe("collectDigests", () => {
  it("maps each target to its digest in the order of the targets", () => {
    const result = collectDigests({ web: `${WEB}\n`, api: API }, ["api", "web"]);
    expect(result.failures).toEqual([]);
    expect(JSON.stringify(result.digests)).toBe(JSON.stringify({ api: API, web: WEB }));
  });

  it("fails on a target without a digest", () => {
    expect(collectDigests({ api: API }, ["api", "web"]).failures).toEqual([
      "web: no digest was recorded",
    ]);
  });

  it("fails on a digest that is not sha256 and 64 hex characters", () => {
    expect(collectDigests({ api: "latest" }, ["api"]).failures).toEqual([
      "api: not a sha256 digest",
    ]);
    expect(collectDigests({ api: `sha256:${"a".repeat(63)}` }, ["api"]).failures).toHaveLength(1);
  });

  it("fails on a digest for a target the build does not have", () => {
    expect(collectDigests({ api: API, extra: WEB }, ["api"]).failures).toEqual([
      "extra: not a target of this build",
    ]);
  });
});

describe("collect-image-digests CLI", () => {
  const run = (files: Record<string, string>, ...targets: string[]) => {
    const dir = mkdtempSync(join(tmpdir(), "digests-"));
    try {
      for (const [name, text] of Object.entries(files)) writeFileSync(join(dir, name), text);
      return spawnSync("node", ["scripts/collect-image-digests.mjs", dir, ...targets], {
        encoding: "utf8",
      });
    } finally {
      rmSync(dir, { recursive: true });
    }
  };

  it("prints one compact JSON object", () => {
    const done = run({ api: API, web: WEB }, "api", "web");
    expect(done.status).toBe(0);
    expect(done.stdout).toBe(`{"api":"${API}","web":"${WEB}"}\n`);
  });

  it("exits 1 and prints nothing on stdout when a digest is missing", () => {
    const done = run({ api: API }, "api", "web");
    expect(done.status).toBe(1);
    expect(done.stdout).toBe("");
    expect(done.stderr).toContain("web: no digest was recorded");
  });
});
