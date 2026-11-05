import { describe, expect, it } from "vitest";
import { CONVENTIONAL_TITLE } from "./conventional.mjs";

describe("CONVENTIONAL_TITLE", () => {
  it("accepts a Conventional Commit title", () => {
    expect(CONVENTIONAL_TITLE.test("feat(api): add orders")).toBe(true);
    expect(CONVENTIONAL_TITLE.test("refactor!: drop v1")).toBe(true);
    expect(CONVENTIONAL_TITLE.test("chore(release): v1.0.0")).toBe(true);
  });

  it("rejects anything else", () => {
    expect(CONVENTIONAL_TITLE.test("feature: x")).toBe(false);
    expect(CONVENTIONAL_TITLE.test("feat: ")).toBe(false);
    expect(CONVENTIONAL_TITLE.test("Merge branch 'main' into dev")).toBe(false);
    expect(CONVENTIONAL_TITLE.test("")).toBe(false);
  });
});
