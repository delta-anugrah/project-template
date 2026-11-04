import { spawnSync } from "node:child_process";
import { mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { checkGrypeIgnores } from "./check-grype-ignores.mjs";

const TODAY = "2026-11-03";

function config(...reasons: string[]) {
  const entries = reasons.map(
    (reason, i) => `  - vulnerability: CVE-2026-000${i}\n    reason: ${JSON.stringify(reason)}`,
  );
  return `ignore:\n${entries.join("\n")}\n`;
}

const reasonFor = (date: string) => `expires=${date}; owner=@alice; why=no fix path yet`;

describe("checkGrypeIgnores", () => {
  it("grype ignores expire by utc date", () => {
    expect(checkGrypeIgnores(config(reasonFor("2026-11-03")), TODAY)).toEqual([]);
    expect(checkGrypeIgnores(config(reasonFor("2026-11-04")), TODAY)).toEqual([]);
    expect(checkGrypeIgnores(config(reasonFor("2026-11-02")), TODAY)).toEqual([
      "CVE-2026-0000: expired on 2026-11-02 (owner @alice)",
    ]);
  });

  it("compares dates across a month and year boundary", () => {
    expect(checkGrypeIgnores(config(reasonFor("2026-12-31")), "2027-01-01")).toHaveLength(1);
    expect(checkGrypeIgnores(config(reasonFor("2027-01-01")), "2026-12-31")).toEqual([]);
  });

  it("rejects a reason without owner or why", () => {
    for (const reason of [
      "waiting for upstream",
      "expires=2026-12-01; why=no fix",
      "expires=2026-12-01; owner=@alice",
      "expires=2026-12-01; owner=alice; why=no fix",
      "owner=@alice; why=no fix; expires=2026-12-01",
      "expires=2026-12-01; owner=@alice; why=",
    ]) {
      expect(checkGrypeIgnores(config(reason), TODAY)).toEqual([
        "CVE-2026-0000: reason must read expires=YYYY-MM-DD; owner=@handle; why=<text>",
      ]);
    }
  });

  it("rejects an entry with no reason", () => {
    expect(checkGrypeIgnores("ignore:\n  - vulnerability: CVE-2026-1\n", TODAY)).toEqual([
      "CVE-2026-1: reason must read expires=YYYY-MM-DD; owner=@handle; why=<text>",
    ]);
  });

  it("rejects an impossible date", () => {
    for (const date of ["2026-02-30", "2026-13-01", "2026-00-10", "2026-11-31"]) {
      expect(checkGrypeIgnores(config(reasonFor(date)), TODAY)).toEqual([
        `CVE-2026-0000: ${date} is not a real date`,
      ]);
    }
  });

  it("accepts an empty ignore list", () => {
    for (const text of [
      "",
      "# only a comment\n",
      "ignore: []\n",
      "ignore:\n",
      "log:\n  level: warn\n",
    ]) {
      expect(checkGrypeIgnores(text, TODAY)).toEqual([]);
    }
  });

  it("names an entry without a vulnerability by its position", () => {
    const text = `ignore:\n  - package:\n      name: busybox\n    reason: "free text"\n`;
    expect(checkGrypeIgnores(text, TODAY)).toEqual([
      "ignore entry 1: reason must read expires=YYYY-MM-DD; owner=@handle; why=<text>",
    ]);
  });

  it("reports every bad entry", () => {
    const failures = checkGrypeIgnores(
      config(reasonFor("2026-01-01"), "free text", reasonFor("2027-01-01")),
      TODAY,
    );
    expect(failures).toHaveLength(2);
  });

  it("fails closed on something that is not a grype config", () => {
    for (const bad of [
      "ignore: nope\n",
      "- a\n- b\n",
      "ignore:\n  - just text\n",
      "a: [unclosed\n",
    ]) {
      expect(checkGrypeIgnores(bad, TODAY)).toHaveLength(1);
    }
  });

  it("accepts a block-scalar reason that ends in a newline", () => {
    const text = `ignore:\n  - vulnerability: CVE-2026-1\n    reason: |\n      ${reasonFor("2026-12-01")}\n`;
    expect(checkGrypeIgnores(text, TODAY)).toEqual([]);
  });
});

describe("check-grype-ignores command", () => {
  const script = join(import.meta.dirname, "check-grype-ignores.mjs");

  function run(reason: string) {
    const dir = mkdtempSync(join(tmpdir(), "grype-ignores-"));
    try {
      const file = join(dir, ".grype.yaml");
      writeFileSync(file, config(reason));
      return spawnSync(process.execPath, [script, file], { encoding: "utf8" });
    } finally {
      rmSync(dir, { recursive: true, force: true });
    }
  }

  it("exits 1 and names an expired entry", () => {
    const result = run(reasonFor("2000-01-01"));
    expect(result.status).toBe(1);
    expect(result.stderr).toBe(
      "check-grype-ignores: CVE-2026-0000: expired on 2000-01-01 (owner @alice)\n",
    );
  });

  it("exits 0 for an entry that has not expired", () => {
    const result = run(reasonFor("2999-12-31"));
    expect(result.status).toBe(0);
    expect(result.stdout).toBe("check-grype-ignores: ok\n");
  });
});
