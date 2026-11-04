import { describe, expect, it } from "vitest";
import { deployProduction, NO_TERMINAL } from "./deploy-production.mjs";
import { BLOCKED_BY_HOTFIX, SERVER_DEPLOY_NOT_ACTIVE } from "./release-plan.mjs";

type Result = { code: number; stdout: string; stderr: string };
type Answer = [prefix: string, result: Result];

const MAIN = "a".repeat(40);
const STAGING = "b".repeat(40);
const TAGGED = "c".repeat(40);
const ok = (stdout = ""): Result => ({ code: 0, stdout, stderr: "" });
const fail = (code = 1, stderr = ""): Result => ({ code, stdout: "", stderr });
const notFound = fail(1, "release not found\n");
const RUN_URL = "https://github.com/acme/shop/actions/runs/42\n";
const RELEASE_URL = "https://github.com/acme/shop/releases/tag/v1.1.0";

/** Answers by the longest matching prefix of the joined args and logs each call. */
function table(answers: Answer[]) {
  const calls: string[][] = [];
  const run = (args: string[]) => {
    calls.push(args);
    const line = args.join(" ");
    const found = answers
      .filter(([prefix]) => line.startsWith(prefix))
      .sort(([a], [b]) => b.length - a.length)[0];
    return found === undefined ? fail(1, `no answer for: ${line}`) : found[1];
  };
  return { run, calls };
}

/** main at v1.0.0, staging one feat past it. */
const normalGit: Answer[] = [
  ["fetch", ok()],
  ["rev-parse --verify --quiet origin/main^{commit}", ok(`${MAIN}\n`)],
  ["rev-parse --verify --quiet origin/staging^{commit}", ok(`${STAGING}\n`)],
  ["rev-parse --verify --quiet refs/tags/v1.0.0^{commit}", ok(`${TAGGED}\n`)],
  ["rev-parse --verify --quiet refs/tags/", fail(1)],
  ["merge-base --is-ancestor origin/main origin/staging", ok()],
  ["tag --points-at", ok()],
  ["log --no-merges --format=%H", ok(`${STAGING}\u001ffeat: add orders\u001f\u001e`)],
  ["log --no-merges --format=%h %s", ok("abc1234 feat: add orders\n")],
];

const hotfixGit: Answer[] = [
  ["merge-base --is-ancestor origin/main origin/staging", fail(1)],
  ["log --no-merges --format=%H", ok(`${MAIN}\u001ffix: urgent\u001f\u001e`)],
];

const blockedGit: Answer[] = [
  ["merge-base --is-ancestor origin/main origin/staging", fail(1)],
  ["tag --points-at", ok("v1.0.0\n")],
];

const ghAnswers: Answer[] = [
  ["release view --json tagName", ok("v1.0.0\n")],
  ["release view v", notFound],
  ["release view v1.0.0", ok("v1.0.0\n")],
  ["release view v1.1.0 --json url", ok(`${RELEASE_URL}\n`)],
  ["release view v1.0.1 --json url", ok(`${RELEASE_URL}\n`)],
  ["run list", ok("[]")],
  ["workflow run release.yml", ok(RUN_URL)],
  ["run watch 42", ok()],
];

function setup(answers: string[], extraGit: Answer[] = []) {
  const git = table([...extraGit, ...normalGit]);
  const gh = table(ghAnswers);
  const lines: string[] = [];
  const questions: string[] = [];
  const deps = {
    git: git.run,
    gh: (args: string[]) => Promise.resolve(gh.run(args)),
    ask: (question: string) => {
      questions.push(question);
      return Promise.resolve(answers.shift() ?? "");
    },
    print: (line: string) => lines.push(line),
    sleep: async () => {},
  };
  return { git, gh, lines, questions, deps };
}

const dispatches = (calls: string[][]) => calls.filter((call) => call[0] === "workflow");

describe("deployProduction", () => {
  it("deploy-production accepts the suggestion on enter", async () => {
    const { git, gh, lines, questions, deps } = setup(["", "y"]);
    expect(await deployProduction({ interactive: true }, deps)).toBe(0);
    expect(git.calls[0]).toEqual(["fetch", "--quiet", "--prune", "--tags", "origin"]);
    expect(questions).toEqual(["Version [1.1.0]: ", "Release v1.1.0 to production? [y/N] "]);
    expect(dispatches(gh.calls)).toEqual([
      ["workflow", "run", "release.yml", "--ref", "staging", "-f", "version=1.1.0"],
    ]);
    expect(lines).toContain("  abc1234 feat: add orders");
    expect(lines.slice(-3)).toEqual([
      `Tagged v1.1.0 at ${STAGING}`,
      `Release: ${RELEASE_URL}`,
      SERVER_DEPLOY_NOT_ACTIVE,
    ]);
  });

  it("deploy-production stops on anything but y", async () => {
    for (const answer of ["", "n", "yes", "no"]) {
      const { gh, deps } = setup(["1.1.0", answer]);
      expect(await deployProduction({ interactive: true }, deps)).toBe(1);
      expect(dispatches(gh.calls)).toEqual([]);
    }
  });

  it("deploy-production needs V without a terminal", async () => {
    const { git, gh, deps } = setup([]);
    await expect(deployProduction({ interactive: false }, deps)).rejects.toThrow(NO_TERMINAL);
    expect(NO_TERMINAL).toBe("usage: make deploy-production V=<x.y.z> (no terminal to ask)");
    expect([...git.calls, ...gh.calls]).toEqual([]);
  });

  it("V is the typed confirmation, so nothing is asked", async () => {
    const { gh, questions, deps } = setup([]);
    expect(await deployProduction({ version: "v1.1.0", interactive: false }, deps)).toBe(0);
    expect(questions).toEqual([]);
    expect(dispatches(gh.calls)[0]?.at(-1)).toBe("version=1.1.0");
  });

  it("deploy-production dispatches hotfixes on main", async () => {
    const { gh, lines, deps } = setup([], hotfixGit);
    expect(await deployProduction({ version: "1.0.1", interactive: false }, deps)).toBe(0);
    expect(dispatches(gh.calls)).toEqual([
      ["workflow", "run", "release.yml", "--ref", "main", "-f", "version=1.0.1"],
    ]);
    expect(lines[0]).toContain("hotfix");
  });

  it("re-runs a hotfix whose tag is already at main HEAD but has no release", async () => {
    const rerun: Answer[] = [
      ...hotfixGit,
      ["tag --points-at", ok("v1.0.1\n")],
      ["rev-parse --verify --quiet refs/tags/v1.0.1^{commit}", ok(`${MAIN}\n`)],
    ];
    const { gh, deps } = setup([], rerun);
    expect(await deployProduction({ version: "1.0.1", interactive: false }, deps)).toBe(0);
    expect(dispatches(gh.calls)).toEqual([
      ["workflow", "run", "release.yml", "--ref", "main", "-f", "version=1.0.1"],
    ]);
  });

  it("deploy-production stops when blocked", async () => {
    const { gh, lines, deps } = setup([], blockedGit);
    expect(await deployProduction({ version: "1.1.0", interactive: false }, deps)).toBe(1);
    expect(lines).toEqual([BLOCKED_BY_HOTFIX]);
    expect(dispatches(gh.calls)).toEqual([]);
  });

  it("suggests the version of an unreleased tag at main HEAD when blocked without V", async () => {
    const tagged: Answer[] = [["tag --points-at", ok("v1.0.1\n")], ...blockedGit];
    const { gh, lines, deps } = setup([], tagged);
    expect(await deployProduction({ interactive: true }, deps)).toBe(1);
    expect(lines).toEqual([
      BLOCKED_BY_HOTFIX,
      "main HEAD carries v1.0.1, which has no GitHub Release yet: to finish that hotfix, run make deploy-production V=1.0.1",
    ]);
    expect(dispatches(gh.calls)).toEqual([]);
  });

  it("suggests nothing more when the tag at main HEAD is already released", async () => {
    const { lines, deps } = setup([], blockedGit);
    expect(await deployProduction({ interactive: true }, deps)).toBe(1);
    expect(lines).toEqual([BLOCKED_BY_HOTFIX]);
  });

  it("refuses locally when there is nothing to release", async () => {
    const empty: Answer[] = [["log --no-merges --format=%h %s", ok("")]];
    const { gh, lines, deps } = setup([], empty);
    expect(await deployProduction({ version: "1.1.0", interactive: false }, deps)).toBe(1);
    expect(lines.at(-1)).toBe("nothing to release since v1.0.0");
    expect(dispatches(gh.calls)).toEqual([]);
  });

  it("refuses a version that already has a GitHub Release", async () => {
    const { gh, lines, deps } = setup([]);
    gh.calls.length = 0;
    const released = (args: string[]) =>
      args.join(" ").startsWith("release view v1.0.5")
        ? Promise.resolve(ok("v1.0.5\n"))
        : deps.gh(args);
    const result = await deployProduction(
      { version: "1.0.5", interactive: false },
      { ...deps, gh: released },
    );
    expect(result).toBe(1);
    expect(lines).toContain("a GitHub Release for v1.0.5 already exists");
    expect(dispatches(gh.calls)).toEqual([]);
  });

  it("reports a failed release run", async () => {
    const { lines, deps } = setup([]);
    const failing = (args: string[]) =>
      args[1] === "watch" ? Promise.resolve(fail()) : deps.gh(args);
    expect(
      await deployProduction({ version: "1.1.0", interactive: false }, { ...deps, gh: failing }),
    ).toBe(1);
    expect(lines.at(-1)).toBe("release.yml run 42 failed; see gh run view 42 --log-failed");
  });
});
