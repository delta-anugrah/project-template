import { describe, expect, it } from "vitest";
import { CONVENTIONAL_TITLE, parseCommit } from "./conventional.mjs";

describe("parseCommit", () => {
  it("parses type, scope, bang and footer", () => {
    expect(parseCommit("feat(api): add orders")).toEqual({
      type: "feat",
      scope: "api",
      breaking: false,
      security: false,
    });
    expect(parseCommit("fix: stop the crash")).toMatchObject({ type: "fix", scope: null });
    expect(parseCommit("feat(web)!: rename the variable")?.breaking).toBe(true);
    expect(parseCommit("refactor!: drop v1")?.breaking).toBe(true);
    expect(parseCommit("fix: x", "Why.\n\nBREAKING CHANGE: the flag is gone")?.breaking).toBe(true);
    expect(parseCommit("fix: x", "BREAKING-CHANGE: the flag is gone")?.breaking).toBe(true);
    expect(parseCommit("fix: x", "mentions BREAKING CHANGE: in the middle")?.breaking).toBe(false);
  });

  it("marks renovate security titles", () => {
    expect(parseCommit("fix(deps): update hono to v4.1.2 [SECURITY]")?.security).toBe(true);
    expect(parseCommit("fix(security): reject a bad token")?.security).toBe(true);
    expect(parseCommit("fix(deps): update hono to v4.1.2")?.security).toBe(false);
  });

  it("rejects a non-conventional subject", () => {
    expect(parseCommit("Add stuff")).toBeNull();
    expect(parseCommit("feat: ")).toBeNull();
    expect(parseCommit("Merge branch 'main' into dev")).toBeNull();
    expect(parseCommit("")).toBeNull();
  });

  it("shares one title pattern with check-pr", () => {
    expect(CONVENTIONAL_TITLE.test("chore(release): v1.0.0")).toBe(true);
    expect(CONVENTIONAL_TITLE.test("feature: x")).toBe(false);
  });
});
