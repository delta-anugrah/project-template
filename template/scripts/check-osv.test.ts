import { describe, expect, it } from "vitest";
import { LICENSE_ALLOWLIST, judgeOsv } from "./check-osv.mjs";

const V3 = "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H";
const V4 = "CVSS:4.0/AV:N/AC:L/AT:N/PR:N/UI:N/VC:H/VI:H/VA:H/SC:N/SI:N/SA:N";

type Finding = {
  id: string;
  score?: string;
  vector?: string;
  type?: string;
  fixed?: string[];
  label?: string;
};
type Pkg = { name?: string; version?: string; licenses?: string[]; findings?: Finding[] };

// The shape osv-scanner v2.7.0 prints for `scan source --format json --all-packages --licenses`.
function pkg({ name = "left-pad", version = "1.0.0", licenses = ["MIT"], findings = [] }: Pkg) {
  const events = (fixed: string[] = []) => [
    { introduced: "0" },
    ...fixed.map((version) => ({ fixed: version })),
  ];
  return {
    package: { name, version, ecosystem: "npm" },
    licenses,
    groups: findings.map((f) => ({
      ids: [f.id],
      aliases: [f.id],
      ...(f.score === undefined ? {} : { max_severity: f.score }),
    })),
    vulnerabilities: findings.map((f) => ({
      id: f.id,
      severity: f.vector ? [{ type: f.type ?? "CVSS_V3", score: f.vector }] : [],
      database_specific: f.label ? { severity: f.label } : {},
      affected: [
        {
          package: { name, ecosystem: "npm" },
          ranges: [{ type: "SEMVER", events: events(f.fixed) }],
        },
        { package: { name: "other", ecosystem: "npm" }, ranges: [{ events: events(["99.0.0"]) }] },
      ],
    })),
  };
}

function report(...packages: Pkg[]) {
  return { results: [{ source: { path: "/repo/pnpm-lock.yaml" }, packages: packages.map(pkg) }] };
}

const judge = (...packages: Pkg[]) => judgeOsv(report(...packages), LICENSE_ALLOWLIST);

describe("judgeOsv vulnerabilities", () => {
  it("fails on a high finding with a fix", () => {
    const finding = { id: "GHSA-aaaa", score: "7.5", vector: V3, fixed: ["1.0.1"] };
    expect(judge({ findings: [finding] })).toEqual([
      "left-pad@1.0.0: GHSA-aaaa (CVSS 7.5, fixed in 1.0.1)",
    ]);
  });

  it("passes a critical finding without a fix", () => {
    expect(judge({ findings: [{ id: "GHSA-bbbb", score: "9.8", vector: V3 }] })).toEqual([]);
  });

  it("passes a finding below 7.0 even with a fix", () => {
    const finding = {
      id: "GHSA-cccc",
      score: "6.9",
      vector: V4,
      type: "CVSS_V4",
      fixed: ["2.0.0"],
    };
    expect(judge({ findings: [finding] })).toEqual([]);
  });

  it("uses the osv-scanner score for CVSS v3 and v4 findings", () => {
    const v3 = { id: "GHSA-v3v3", score: "9.8", vector: V3, fixed: ["1.0.1"] };
    const v4 = { id: "GHSA-v4v4", score: "8.7", vector: V4, type: "CVSS_V4", fixed: ["1.0.2"] };
    expect(judge({ findings: [v3] }, { name: "other-pkg", findings: [v4] })).toEqual([
      "left-pad@1.0.0: GHSA-v3v3 (CVSS 9.8, fixed in 1.0.1)",
      "other-pkg@1.0.0: GHSA-v4v4 (CVSS 8.7, fixed in 1.0.2)",
    ]);
  });

  it("falls back to the advisory label when a finding has no score", () => {
    const high = { id: "GHSA-hhhh", label: "HIGH", fixed: ["1.0.1"] };
    const moderate = { id: "GHSA-mmmm", label: "MODERATE", fixed: ["1.0.1"] };
    expect(judge({ findings: [high, moderate] })).toEqual([
      "left-pad@1.0.0: GHSA-hhhh (CVSS 7.0, fixed in 1.0.1)",
    ]);
  });

  it("fails a finding with a fix and no severity at all", () => {
    const unscored = { id: "GHSA-uuuu", fixed: ["1.0.1"] };
    expect(judge({ findings: [unscored] })).toEqual([
      "left-pad@1.0.0: GHSA-uuuu has no severity score (fixed in 1.0.1)",
    ]);
    expect(judge({ findings: [{ id: "GHSA-nnnn" }] })).toEqual([]);
  });

  it("treats a fix at or below the installed version as no fix", () => {
    const finding = { id: "GHSA-eeee", score: "9.8", fixed: ["1.0.0", "0.9.0"] };
    expect(judge({ findings: [finding] })).toEqual([]);
  });

  it("orders prerelease versions the way semver does", () => {
    const beta = {
      id: "GHSA-pppp",
      score: "8.0",
      fixed: ["2.0.0", "2.0.0-beta.10", "2.0.0-beta.1"],
    };
    expect(judge({ version: "2.0.0-beta.2", findings: [beta] })).toEqual([
      "left-pad@2.0.0-beta.2: GHSA-pppp (CVSS 8.0, fixed in 2.0.0-beta.10)",
    ]);
    const older = { id: "GHSA-qqqq", score: "8.0", fixed: ["2.0.0-rc.1"] };
    expect(judge({ version: "2.0.0", findings: [older] })).toEqual([]);
    const build = { id: "GHSA-rrrr", score: "8.0", fixed: ["1.0.0+build.5"] };
    expect(judge({ version: "1.0.0", findings: [build] })).toEqual([]);
  });

  it("names the lowest fix above the installed version", () => {
    const finding = { id: "GHSA-dddd", score: "8.0", fixed: ["5.1.10", "1.2.4", "6.0.2"] };
    expect(judge({ version: "5.1.9", findings: [finding] })).toEqual([
      "left-pad@5.1.9: GHSA-dddd (CVSS 8.0, fixed in 5.1.10)",
    ]);
  });
});

describe("judgeOsv licenses", () => {
  it("fails on GPL-3.0-only and AGPL-3.0-or-later", () => {
    expect(
      judge(
        { name: "gpl-lib", licenses: ["GPL-3.0-only"] },
        { name: "agpl-lib", licenses: ["AGPL-3.0-or-later"] },
      ),
    ).toEqual([
      "gpl-lib@1.0.0: license GPL-3.0-only is not allowed",
      "agpl-lib@1.0.0: license AGPL-3.0-or-later is not allowed",
    ]);
  });

  it("passes LGPL-3.0-or-later", () => {
    expect(judge({ licenses: ["LGPL-3.0-or-later"] })).toEqual([]);
  });

  it("fails on an unknown license", () => {
    expect(judge({ licenses: ["UNKNOWN"] })).toEqual([
      "left-pad@1.0.0: license UNKNOWN is not allowed",
    ]);
    expect(judge({ licenses: [] })).toEqual(["left-pad@1.0.0: license UNKNOWN is not allowed"]);
  });

  it("needs every side of an AND expression and one side of an OR expression", () => {
    expect(judge({ licenses: ["Apache-2.0 AND LGPL-3.0-or-later AND MIT"] })).toEqual([]);
    expect(judge({ licenses: ["CC0-1.0 OR GPL-3.0-only"] })).toEqual([]);
    expect(judge({ licenses: ["MIT AND GPL-3.0-only"] })).toEqual([
      "left-pad@1.0.0: license MIT AND GPL-3.0-only is not allowed",
    ]);
    expect(judge({ licenses: ["(MIT OR GPL-3.0-only) AND ISC"] })).toEqual([]);
  });

  it("fails an expression it cannot read", () => {
    expect(judge({ licenses: ["GPL-2.0-only WITH Classpath-exception-2.0"] })).toHaveLength(1);
    expect(judge({ licenses: ["MIT AND"] })).toHaveLength(1);
  });

  it("holds the allowlist from the decision, with no copyleft family but LGPL-3.0-or-later and MPL-2.0", () => {
    expect([...LICENSE_ALLOWLIST]).toEqual([
      "MIT",
      "MIT-0",
      "ISC",
      "Apache-2.0",
      "BSD-2-Clause",
      "BSD-3-Clause",
      "0BSD",
      "BlueOak-1.0.0",
      "CC0-1.0",
      "CC-BY-4.0",
      "Unlicense",
      "Python-2.0",
      "MPL-2.0",
      "LGPL-3.0-or-later",
    ]);
  });
});

describe("judgeOsv report shape", () => {
  it("fails closed on something that is not a report", () => {
    for (const bad of [null, "text", {}, { results: "x" }, { results: [{}] }]) {
      expect(judgeOsv(bad, LICENSE_ALLOWLIST)).toEqual(["not an osv-scanner report"]);
    }
  });

  it("passes a clean report with packages", () => {
    expect(judge({})).toEqual([]);
  });

  it("fails a report with no packages, so an unreadable lockfile is never green", () => {
    for (const empty of [{ results: [] }, { results: [{ packages: [] }] }]) {
      expect(judgeOsv(empty, LICENSE_ALLOWLIST)).toEqual(["osv-scanner found no packages"]);
    }
  });
});
