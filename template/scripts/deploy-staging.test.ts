import { describe, expect, it } from "vitest";
import { deployStaging, RUN_TITLE_PREFIX } from "./deploy-staging.mjs";
import { SERVER_DEPLOY_NOT_ACTIVE } from "./release-plan.mjs";

type Result = { code: number; stdout: string; stderr: string };
type Answer = [prefix: string, result: Result];

const SHA = "a".repeat(40);
const STAGING = "b".repeat(40);
const DISPATCHED_AT = new Date("2026-11-04T10:00:00Z");
const ok = (stdout = ""): Result => ({ code: 0, stdout, stderr: "" });
const fail = (code = 1, stderr = ""): Result => ({ code, stdout: "", stderr });
const RUN_URL = "https://github.com/acme/shop/actions/runs/42\n";

/** A runner that answers by the longest matching prefix of the joined args and logs each call. */
function table(answers: Answer[]) {
  const calls: string[][] = [];
  const run = (args: string[]) => {
    calls.push(args);
    const line = args.join(" ");
    const found = answers
      .filter(([prefix]) => line.startsWith(prefix))
      .sort(([a], [b]) => b.length - a.length)[0];
    return Promise.resolve(found === undefined ? fail(1, `no answer for: ${line}`) : found[1]);
  };
  return { run, calls };
}

const gitAnswers: Answer[] = [
  ["fetch", ok()],
  ["rev-parse --verify origin/dev^{commit}", ok(`${SHA}\n`)],
  [`rev-parse --verify ${SHA.slice(0, 12)}^{commit}`, ok(`${SHA}\n`)],
  ["rev-parse --verify --quiet refs/remotes/origin/staging", ok(`${STAGING}\n`)],
  ["merge-base --is-ancestor", ok()],
  ["log", ok("abc1234 feat: add orders (#1)\n")],
];

function setup(ghAnswers: Answer[], extraGit: Answer[] = []) {
  // Extra answers come first, so they win a tie on prefix length.
  const git = table([...extraGit, ...gitAnswers]);
  const gh = table(ghAnswers);
  const lines: string[] = [];
  const deps = {
    git: git.run,
    gh: gh.run,
    print: (line: string) => lines.push(line),
    now: () => DISPATCHED_AT,
    sleep: async () => {},
  };
  return { git, gh, lines, deps };
}

const dispatched: Answer = ["workflow run promote.yml", ok(RUN_URL)];

describe("deployStaging", () => {
  it("deploy-staging dispatches on dev with the sha", async () => {
    const { gh, lines, deps } = setup([dispatched, ["run watch 42", ok()]]);
    expect(await deployStaging({ sha: SHA.slice(0, 12) }, deps)).toBe(0);
    expect(gh.calls).toEqual([
      ["workflow", "run", "promote.yml", "--ref", "dev", "-f", `sha=${SHA}`],
      ["run", "watch", "42", "--exit-status"],
    ]);
    expect(lines).toContain("  abc1234 feat: add orders (#1)");
  });

  it("deploy-staging reports a failed run", async () => {
    const { lines, deps } = setup([dispatched, ["run watch 42", fail()]]);
    expect(await deployStaging({}, deps)).toBe(1);
    expect(lines.at(-1)).toContain("promote.yml run 42 failed");
    expect(lines).not.toContain(SERVER_DEPLOY_NOT_ACTIVE);
  });

  it("deploy-staging prints the not-active message", async () => {
    const { lines, deps } = setup([dispatched, ["run watch 42", ok()]]);
    expect(await deployStaging({}, deps)).toBe(0);
    expect(lines.slice(-2)).toEqual([`staging is at ${SHA}`, SERVER_DEPLOY_NOT_ACTIVE]);
  });

  it("finds the started run by its title when gh prints no url", async () => {
    const listed = [
      {
        databaseId: 7,
        createdAt: "2026-11-04T09:00:00Z",
        displayTitle: `${RUN_TITLE_PREFIX}${SHA}`,
      },
      {
        databaseId: 8,
        createdAt: "2026-11-04T10:00:05Z",
        displayTitle: `${RUN_TITLE_PREFIX}${STAGING}`,
      },
      {
        databaseId: 9,
        createdAt: "2026-11-04T10:00:03Z",
        displayTitle: `${RUN_TITLE_PREFIX}${SHA}`,
      },
    ];
    const { gh, deps } = setup([
      ["workflow run promote.yml", ok()],
      ["run list", ok(JSON.stringify(listed))],
      ["run watch 9", ok()],
    ]);
    expect(await deployStaging({}, deps)).toBe(0);
    expect(gh.calls.at(-1)).toEqual(["run", "watch", "9", "--exit-status"]);
  });

  it("gives up when the started run never shows up", async () => {
    const { gh, deps } = setup([
      ["workflow run promote.yml", ok()],
      ["run list", ok("[]")],
    ]);
    await expect(deployStaging({}, deps)).rejects.toThrow("could not find the promote.yml run");
    expect(gh.calls.some((call) => call[1] === "watch")).toBe(false);
  });

  it("refuses a sha that is not on dev before dispatching", async () => {
    const { gh, deps } = setup([dispatched], [["merge-base --is-ancestor", fail(1)]]);
    await expect(deployStaging({}, deps)).rejects.toThrow("is not on dev");
    expect(gh.calls).toEqual([]);
  });

  it("refuses a sha that is not hex before running git", async () => {
    const { git, deps } = setup([dispatched]);
    for (const sha of ["main", "--all", "abc"]) {
      await expect(deployStaging({ sha }, deps)).rejects.toThrow("usage: make deploy-staging");
    }
    expect(git.calls).toEqual([]);
  });

  it("says staging will be created when it does not exist", async () => {
    const { git, lines, deps } = setup(
      [dispatched, ["run watch 42", ok()]],
      [["rev-parse --verify --quiet refs/remotes/origin/staging", fail(1)]],
    );
    expect(await deployStaging({}, deps)).toBe(0);
    expect(lines[0]).toContain("staging does not exist yet");
    expect(git.calls).toContainEqual(["log", "--format=%h %s", SHA]);
  });
});
