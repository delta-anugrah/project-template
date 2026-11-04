import { describe, expect, it } from "vitest";
import { UNREVIEWED } from "./release-plan.mjs";
import { checkApprovals, judgeApprovals } from "./approvals-check.mjs";

const SHA = "1234567".padEnd(40, "0");
const commits = [{ sha: SHA, subject: "feat: add orders (#7)" }];
const HEAD = "f".repeat(40);
const review = (user: string, state: string, submittedAt: string, extra = {}) => ({
  user,
  state,
  submittedAt,
  association: "MEMBER",
  commitId: HEAD,
  ...extra,
});
const pr = (reviews: ReturnType<typeof review>[], extra = {}) => ({
  number: 7,
  author: "dev-a",
  mergedAt: "2026-11-01T00:00:00Z",
  base: "dev",
  headSha: HEAD,
  reviews,
  ...extra,
});

describe("judgeApprovals", () => {
  it("approvals ignore author, bots and superseded reviews", () => {
    const reviews = [
      review("dev-a", "APPROVED", "2026-11-01T01:00:00Z"),
      review("ci[bot]", "APPROVED", "2026-11-01T01:00:00Z"),
      review("bob", "APPROVED", "2026-11-01T01:00:00Z"),
      review("bob", "CHANGES_REQUESTED", "2026-11-01T02:00:00Z"),
      review("eve", "CHANGES_REQUESTED", "2026-11-01T01:00:00Z"),
      review("eve", "APPROVED", "2026-11-01T02:00:00Z"),
    ];
    expect(judgeApprovals(commits, { [SHA]: [pr(reviews)] }, 1).failures).toEqual([]);
    expect(judgeApprovals(commits, { [SHA]: [pr(reviews)] }, 2).failures).toEqual([
      "1234567 feat: add orders (#7): PR #7 has 1 of 2 approvals",
    ]);
  });

  it("a comment after an approval does not withdraw it", () => {
    const reviews = [
      review("bob", "APPROVED", "2026-11-01T01:00:00Z"),
      review("bob", "COMMENTED", "2026-11-01T02:00:00Z"),
    ];
    expect(judgeApprovals(commits, { [SHA]: [pr(reviews)] }, 1).failures).toEqual([]);
  });

  it("an approval from a reader outside the team does not count", () => {
    for (const association of ["CONTRIBUTOR", "NONE", "FIRST_TIME_CONTRIBUTOR", "MANNEQUIN", ""]) {
      const reviews = [review("stranger", "APPROVED", "2026-11-01T01:00:00Z", { association })];
      expect(judgeApprovals(commits, { [SHA]: [pr(reviews)] }, 1).failures).toEqual([
        "1234567 feat: add orders (#7): PR #7 has 0 of 1 approvals",
      ]);
    }
    for (const association of ["OWNER", "MEMBER", "COLLABORATOR"]) {
      const reviews = [review("friend", "APPROVED", "2026-11-01T01:00:00Z", { association })];
      expect(judgeApprovals(commits, { [SHA]: [pr(reviews)] }, 1).failures).toEqual([]);
    }
  });

  it("an approval on an older commit does not count", () => {
    const old = "e".repeat(40);
    const reviews = [review("bob", "APPROVED", "2026-11-01T01:00:00Z", { commitId: old })];
    expect(judgeApprovals(commits, { [SHA]: [pr(reviews)] }, 1).failures).toEqual([
      "1234567 feat: add orders (#7): PR #7 has 0 of 1 approvals",
    ]);
    const renewed = [...reviews, review("bob", "APPROVED", "2026-11-01T02:00:00Z")];
    expect(judgeApprovals(commits, { [SHA]: [pr(renewed)] }, 1).failures).toEqual([]);
  });

  it("an approval does not count when the head sha and the review commit are both missing", () => {
    for (const missing of [undefined, ""]) {
      const reviews = [review("bob", "APPROVED", "2026-11-01T01:00:00Z", { commitId: missing })];
      const pull = pr(reviews, { headSha: missing });
      expect(judgeApprovals(commits, { [SHA]: [pull] }, 1).failures).toEqual([
        "1234567 feat: add orders (#7): PR #7 has 0 of 1 approvals",
      ]);
    }
  });

  it("a direct push fails", () => {
    const missing = judgeApprovals(commits, {}, 1);
    expect(missing).toEqual({
      failures: ["1234567 feat: add orders (#7): no merged PR into dev or main"],
      unreviewed: false,
    });
    const unmerged = [pr([], { mergedAt: null }), pr([], { base: "staging" })];
    expect(judgeApprovals(commits, { [SHA]: unmerged }, 1).failures).toHaveLength(1);
  });

  it("bot prs need a human approval", () => {
    const botPr = pr([review("ci[bot]", "APPROVED", "2026-11-01T01:00:00Z")], {
      author: "renovate[bot]",
    });
    expect(judgeApprovals(commits, { [SHA]: [botPr] }, 1).failures).toEqual([
      "1234567 feat: add orders (#7): PR #7 has 0 of 1 approvals",
    ]);
    const approved = pr([review("bob", "APPROVED", "2026-11-01T01:00:00Z")], {
      author: "renovate[bot]",
    });
    expect(judgeApprovals(commits, { [SHA]: [approved] }, 1).failures).toEqual([]);
  });

  it("two approvals from one reviewer count once", () => {
    const reviews = [
      review("Bob", "APPROVED", "2026-11-01T01:00:00Z"),
      review("bob", "APPROVED", "2026-11-01T02:00:00Z"),
    ];
    expect(judgeApprovals(commits, { [SHA]: [pr(reviews)] }, 2).failures).toEqual([
      "1234567 feat: add orders (#7): PR #7 has 1 of 2 approvals",
    ]);
  });

  it("one passing pr is enough when a commit has several", () => {
    const good = pr([review("bob", "APPROVED", "2026-11-01T01:00:00Z")], { number: 9 });
    expect(judgeApprovals(commits, { [SHA]: [pr([]), good] }, 1).failures).toEqual([]);
  });

  it("zero required approvals is unreviewed and looks nothing up", () => {
    expect(judgeApprovals(commits, {}, 0)).toEqual({ failures: [], unreviewed: true });
    const gh = () => {
      throw new Error("gh must not run");
    };
    const git = () => {
      throw new Error("git must not run");
    };
    expect(checkApprovals({ git, gh, repo: "o/r", range: "a..b", required: 0 })).toEqual({
      failures: [],
      unreviewed: true,
      checked: 0,
    });
    expect(UNREVIEWED).toContain("required_approvals is 0");
  });
});
