import { expect, it } from "vitest";
import {
  checkAttribution,
  checkBacktickPaths,
  checkClaudeMd,
  checkFrontmatter,
  checkReferences,
  checkRepo,
  checkSettings,
  runHookTests,
} from "./ai-lint.mjs";

const AGENT = ".claude/agents/x.md";
const SKILL = ".claude/skills/x/SKILL.md";
const GOOD_DESCRIPTION = "Reviews the branch against the standard. Use before a PR.";
const doc = (fields: string) => `---\n${fields}\n---\n\nBody\n`;

it("flags an unquoted colon in frontmatter", () => {
  const bad = doc(`name: x\ndescription: use when: ${GOOD_DESCRIPTION}`);
  expect(checkFrontmatter(AGENT, bad).join()).toContain("unquoted colon");
  expect(
    checkFrontmatter(AGENT, doc(`name: x\ndescription: "use when: ${GOOD_DESCRIPTION}"`)),
  ).toEqual([]);
});
it("flags missing or invalid frontmatter", () => {
  expect(checkFrontmatter(AGENT, "# no frontmatter\n")).not.toEqual([]);
  expect(checkFrontmatter(AGENT, doc("name: [unclosed"))).not.toEqual([]);
});
it("flags a description that is too short", () => {
  expect(checkFrontmatter(AGENT, doc("name: x\ndescription: too short")).join()).toContain(
    "description",
  );
  expect(checkFrontmatter(AGENT, doc(`name: x\ndescription: ${GOOD_DESCRIPTION}`))).toEqual([]);
});
it("flags a skill name that differs from its folder", () => {
  const text = doc(`name: other\ndescription: ${GOOD_DESCRIPTION}`);
  expect(checkFrontmatter(SKILL, text).join()).toContain("folder");
  expect(checkFrontmatter(SKILL, text.replace("other", "x"))).toEqual([]);
});
it("accepts a comma-separated disallowedTools and a hooks key", () => {
  const text = doc(
    `name: x\ndescription: ${GOOD_DESCRIPTION}\ndisallowedTools: Edit, Write\nhooks:\n  PreToolUse:\n    - matcher: Bash\n      hooks:\n        - type: command\n          command: 'python3 "$CLAUDE_PROJECT_DIR/a.py"'`,
  );
  expect(checkFrontmatter(AGENT, text)).toEqual([]);
});
it("flags a CLAUDE.md over 150 lines", () => {
  expect(checkClaudeMd("x\n".repeat(151))).not.toEqual([]);
  expect(checkClaudeMd("x\n".repeat(150))).toEqual([]);
});
it("flags a backticked path that does not exist and skips globs and placeholders", () => {
  const exists = (p: string) => p === "docs/there.md";
  expect(checkBacktickPaths("CLAUDE.md", "See `docs/missing.md`.", exists)).toHaveLength(1);
  expect(checkBacktickPaths("CLAUDE.md", "See `docs/there.md`.", exists)).toEqual([]);
  expect(checkBacktickPaths("CLAUDE.md", "See `docs/*.md` and `<name>`.", exists)).toEqual([]);
});
it("flags a hook command without an interpreter and a missing hook file", () => {
  const hook = (command: string) => ({
    hooks: { Stop: [{ hooks: [{ type: "command", command }] }] },
  });
  const good = 'python3 "$CLAUDE_PROJECT_DIR/.claude/hooks/x.py"';
  expect(checkSettings(hook(".claude/hooks/x.py"), () => true)).not.toEqual([]);
  expect(checkSettings(hook(good), () => false)).not.toEqual([]);
  expect(checkSettings(hook(good), () => true)).toEqual([]);
});
it("flags enableAllProjectMcpServers", () => {
  expect(checkSettings({ enableAllProjectMcpServers: true }, () => true)).not.toEqual([]);
  expect(checkSettings({}, () => true)).toEqual([]);
});
it("flags a missing symlink and a tracked settings.local.json", () => {
  const git = (tracked: string, link: string) => (args: string[]) =>
    args[0] === "ls-files" && args.includes("AGENTS.md")
      ? { status: 0, stdout: link }
      : args[0] === "cat-file"
        ? { status: 0, stdout: "CLAUDE.md" }
        : { status: 0, stdout: tracked };
  const link = "120000 abc 0\tAGENTS.md\n";
  expect(checkRepo(git("", link))).toEqual([]);
  expect(checkRepo(git("", "100644 abc 0\tAGENTS.md\n"))).not.toEqual([]);
  expect(checkRepo(git(".claude/settings.local.json\n", link))).not.toEqual([]);
});
it("flags an agent or skill name missing from the corpus", () => {
  expect(checkReferences(["qa-runner"], "mentions verify only")).toHaveLength(1);
  expect(checkReferences(["qa-runner"], "run the qa-runner agent")).toEqual([]);
});
it("flags AI attribution in commit messages and the PR body", () => {
  const trailer = "Co-Authored-By: Claude <noreply@anthropic.com>";
  expect(checkAttribution(`feat: x\n\n${trailer}\n`, "")).not.toEqual([]);
  expect(checkAttribution("feat: x\n", trailer)).not.toEqual([]);
  expect(checkAttribution("feat: x\n", "")).toEqual([]);
});
it("reports hook tests that fail", () => {
  expect(runHookTests(() => ({ status: 1, stdout: "", stderr: "boom" }))).not.toEqual([]);
  expect(runHookTests(() => ({ status: 0, stdout: "", stderr: "" }))).toEqual([]);
});
