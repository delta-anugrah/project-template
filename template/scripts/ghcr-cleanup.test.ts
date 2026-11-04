import { describe, expect, it } from "vitest";
import { cleanupPlan, parseVersions } from "./ghcr-cleanup.mjs";

type Version = { id: number; tags: string[]; created: string };

function shaImages(count: number): Version[] {
  return Array.from({ length: count }, (_, i) => ({
    id: i + 1,
    tags: [`sha-${String(i + 1).padStart(40, "0")}`],
    created: new Date(Date.UTC(2026, 0, 1, 0, i)).toISOString(),
  }));
}

describe("cleanupPlan", () => {
  it("keeps v tags and the newest 20 sha images", () => {
    const old: Version = { id: 900, tags: ["sha-old", "v0.1.0"], created: "2020-01-01T00:00:00Z" };
    const versions = [old, ...shaImages(25)];
    const plan = cleanupPlan(versions, 20);
    expect(plan).toEqual([5, 4, 3, 2, 1]);
    expect(plan).not.toContain(900);
  });

  it("deletes nothing when there are 20 or fewer", () => {
    expect(cleanupPlan(shaImages(20))).toEqual([]);
    expect(cleanupPlan(shaImages(3))).toEqual([]);
    expect(cleanupPlan([])).toEqual([]);
  });

  it("does not count a released image against the 20", () => {
    const released = shaImages(2).map((v) => ({ ...v, tags: [...v.tags, "v1.0.0"] }));
    expect(cleanupPlan([...released, ...shaImages(22).slice(2)])).toEqual([]);
  });

  it("never deletes an untagged version, which may be a manifest an image still uses", () => {
    const untagged = { id: 700, tags: [], created: "2020-01-01T00:00:00Z" };
    expect(cleanupPlan([untagged, ...shaImages(21)])).toEqual([1]);
  });

  it("never deletes a version with a tag that is not sha-", () => {
    const other = { id: 800, tags: ["sha-abc", "latest"], created: "2020-01-01T00:00:00Z" };
    expect(cleanupPlan([other, ...shaImages(20)])).toEqual([]);
  });

  it("treats any v-prefixed tag as a release", () => {
    const tagged = { id: 801, tags: ["v2"], created: "2020-01-01T00:00:00Z" };
    expect(cleanupPlan([tagged, ...shaImages(20)])).toEqual([]);
  });

  it("orders by creation time, not by the order of the list", () => {
    const shuffled = [...shaImages(22)].reverse();
    expect(cleanupPlan(shuffled)).toEqual([2, 1]);
  });

  it("honours a custom keep and breaks a time tie by the higher id", () => {
    const same = "2026-01-01T00:00:00Z";
    const versions = [1, 2, 3].map((id) => ({ id, tags: [`sha-${id}`], created: same }));
    expect(cleanupPlan(versions, 1)).toEqual([2, 1]);
  });
});

describe("parseVersions", () => {
  it("reads one version per line and maps a missing tag list to none", () => {
    const text = [
      JSON.stringify({ id: 1, tags: ["sha-a"], created: "2026-01-01T00:00:00Z" }),
      JSON.stringify({ id: 2, tags: null, created: "2026-01-02T00:00:00Z" }),
      "",
    ].join("\n");
    expect(parseVersions(text)).toEqual([
      { id: 1, tags: ["sha-a"], created: "2026-01-01T00:00:00Z" },
      { id: 2, tags: [], created: "2026-01-02T00:00:00Z" },
    ]);
  });

  it("throws on a line that is not a version", () => {
    expect(() => parseVersions("not json\n")).toThrow();
    expect(() => parseVersions(JSON.stringify({ id: "x" }))).toThrow();
  });
});
