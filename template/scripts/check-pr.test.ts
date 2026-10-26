import { readFileSync } from "node:fs";
import { expect, it } from "vitest";
import { checkPr } from "./check-pr.mjs";

const TEMPLATE = readFileSync(".github/pull_request_template.md", "utf8");
const TITLE = "feat(api): add order idempotency";

const COMPLETE = TEMPLATE.replace(
  "What changed and why, in 1 to 3 lines.",
  "Orders can now be retried safely.",
).replace("| `make check` | |", "| `make check` | pass |");

const check = (body: string, title = TITLE, author = "alice") =>
  checkPr({ title, body, author }).join("\n");

it("accepts a complete body built from the real template", () => {
  expect(check(COMPLETE)).toBe("");
});
it("rejects a title that is not a Conventional Commit", () => {
  expect(check(COMPLETE, "Add stuff")).toContain("title must be a Conventional Commit");
});
it("flags a missing section", () => {
  expect(check(COMPLETE.replace("## Changes", "## Other"))).toContain("missing section: Changes");
});
it("flags a Changes section with no bullet", () => {
  const body = COMPLETE.replace(/- One line per change.*\n- Docs:.*\n/, "Some prose.\n");
  expect(check(body)).toContain("empty section: Changes");
});
it("flags an empty Summary", () => {
  const body = COMPLETE.replace("Orders can now be retried safely.", "");
  expect(check(body)).toContain("empty section: Summary");
});
it("flags a Verification table with only the header", () => {
  expect(check(COMPLETE.replace("| `make check` | pass |\n", ""))).toContain(
    "Verification needs at least one row",
  );
});
it("accepts a Prettier-padded Verification table", () => {
  const padded = COMPLETE.replace(
    "| Command | Result |\n| --- | --- |\n| `make check` | pass |",
    "| Command      | Result |\n| ------------ | ------ |\n| `make check` | pass   |",
  );
  expect(check(padded)).toBe("");
});
it("flags a missing Docs line", () => {
  expect(check(COMPLETE.replace(/- Docs:.*\n/, ""))).toContain("missing Docs line in Changes");
});
it("rejects AI attribution in the body", () => {
  const body = `${COMPLETE}\nCo-Authored-By: Claude Code <noreply@anthropic.com>\n`;
  expect(check(body)).toContain("AI attribution is not allowed");
});
it("rejects AI attribution in the title", () => {
  const title = "feat: add x Generated with Claude Code";
  expect(check(COMPLETE, title)).toContain("AI attribution is not allowed");
});
it("only checks title and attribution for bots", () => {
  const body = "Renovate's own body: bumps vitest.";
  expect(check(body, "chore(deps): update vitest to 3.2.4", "renovate[bot]")).toBe("");
  expect(check(body, "Update vitest", "renovate[bot]")).toContain("title must be");
});
