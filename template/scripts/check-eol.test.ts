import { describe, expect, it } from "vitest";
import { eolFindings, readCycles, unknownProducts } from "./check-eol.mjs";

const TODAY = "2026-11-03";
const node20 = { name: "nodejs", cycle: "20" };

function cyclesOf(eol: string | boolean) {
  return { nodejs: [{ cycle: "20", eol }] };
}

describe("eolFindings", () => {
  it("flags a cycle past eol", () => {
    expect(eolFindings([node20], cyclesOf("2026-11-01"), TODAY)).toEqual([
      { name: "nodejs", cycle: "20", eol: "2026-11-01", daysLeft: -2 },
    ]);
  });

  it("flags a cycle 90 days out", () => {
    expect(eolFindings([node20], cyclesOf("2027-02-01"), TODAY)).toEqual([
      { name: "nodejs", cycle: "20", eol: "2027-02-01", daysLeft: 90 },
    ]);
    expect(eolFindings([node20], cyclesOf("2027-02-02"), TODAY)).toEqual([]);
  });

  it("flags a cycle that ends today", () => {
    expect(eolFindings([node20], cyclesOf(TODAY), TODAY)).toEqual([
      { name: "nodejs", cycle: "20", eol: TODAY, daysLeft: 0 },
    ]);
  });

  it("ignores eol false", () => {
    expect(eolFindings([node20], cyclesOf(false), TODAY)).toEqual([]);
  });

  it("flags eol true as already ended with no date", () => {
    expect(eolFindings([node20], cyclesOf(true), TODAY)).toEqual([
      { name: "nodejs", cycle: "20", eol: "unknown", daysLeft: 0 },
    ]);
  });

  it("honours a custom window", () => {
    expect(eolFindings([node20], cyclesOf("2026-12-03"), TODAY, 30)).toHaveLength(1);
    expect(eolFindings([node20], cyclesOf("2026-12-04"), TODAY, 30)).toEqual([]);
  });

  it("matches a debian codename and keeps the name the file uses", () => {
    const cycles = { debian: [{ cycle: "13", codename: "Trixie", eol: "2026-12-01" }] };
    expect(eolFindings([{ name: "debian", cycle: "trixie" }], cycles, TODAY)).toEqual([
      { name: "debian", cycle: "trixie", eol: "2026-12-01", daysLeft: 28 },
    ]);
  });

  it("checks every product and skips the ones far from eol", () => {
    const cycles = {
      nodejs: [{ cycle: "20", eol: "2026-11-10" }],
      postgresql: [{ cycle: "18", eol: "2030-11-14" }],
    };
    const products = [node20, { name: "postgresql", cycle: "18" }];
    expect(eolFindings(products, cycles, TODAY).map((f) => f.name)).toEqual(["nodejs"]);
  });
});

describe("unknownProducts", () => {
  it("names a product whose cycle the api does not list", () => {
    const cycles = { nodejs: [{ cycle: "26", eol: false }] };
    const products = [node20, { name: "debian", cycle: "trixie" }];
    expect(unknownProducts(products, cycles)).toEqual(["nodejs 20", "debian trixie"]);
    expect(unknownProducts([{ name: "nodejs", cycle: "26" }], cycles)).toEqual([]);
  });
});

describe("readCycles", () => {
  const compose = "services:\n  postgres:\n    image: postgres:18.6@sha256:abc\n";
  const dockerfile = "ARG NODE_IMAGE=node:26.12.1-trixie-slim@sha256:def\nFROM ${NODE_IMAGE}\n";

  it("reads node, postgres and debian cycles from the files", () => {
    expect(readCycles({ nvmrc: "26.12.1\n", compose, dockerfile })).toEqual([
      { name: "nodejs", cycle: "26" },
      { name: "postgresql", cycle: "18" },
      { name: "debian", cycle: "trixie" },
    ]);
  });

  it("reads the postgres major from a tag with a variant suffix", () => {
    for (const image of ["postgres:18-trixie", "postgres:18.6-alpine", "postgres:18@sha256:abc"]) {
      const compose = `services:\n  postgres:\n    image: ${image}\n`;
      expect(readCycles({ nvmrc: "", compose, dockerfile: "" })).toEqual([
        { name: "postgresql", cycle: "18" },
      ]);
    }
  });

  it("skips a product its file does not mention", () => {
    expect(readCycles({ nvmrc: "v26.12.1", compose: "services: {}\n", dockerfile: "" })).toEqual([
      { name: "nodejs", cycle: "26" },
    ]);
    expect(readCycles({ nvmrc: "", compose: "", dockerfile: "" })).toEqual([]);
  });

  it("does not take alpine or the default slim variant for a debian release", () => {
    for (const base of ["node:26.12.1-alpine3.22", "node:26.12.1-slim", "node:26.12.1"]) {
      const found = readCycles({ nvmrc: "", compose: "", dockerfile: `ARG NODE_IMAGE=${base}\n` });
      expect(found).toEqual([]);
    }
  });

  it("reads a bookworm base", () => {
    const dockerfile = "ARG NODE_IMAGE=node:24.21.0-bookworm@sha256:def\n";
    expect(readCycles({ nvmrc: "", compose: "", dockerfile })).toEqual([
      { name: "debian", cycle: "bookworm" },
    ]);
  });
});
