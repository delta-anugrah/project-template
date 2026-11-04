import { describe, expect, it } from "vitest";
import { fetchOrigin, runWorkflow } from "./workflow-run.mjs";

type Result = { code: number; stdout: string; stderr: string };

const ok = (stdout = ""): Result => ({ code: 0, stdout, stderr: "" });
const fail = (code = 1): Result => ({ code, stdout: "", stderr: "" });
const TITLE = "promote abc";
const SPEC = { workflow: "promote.yml", ref: "dev", inputs: { sha: "abc" }, title: TITLE };

/** A gh that answers `run list` from a queue of listings (the last one repeats) and logs each call. */
function ghWith(listings: unknown[][], dispatched: Result, watched: Result = ok()) {
  const calls: string[][] = [];
  let listed = 0;
  const run = (args: string[]) => {
    calls.push(args);
    if (args[0] === "run" && args[1] === "list") {
      const listing = listings[Math.min(listed, listings.length - 1)] ?? [];
      listed += 1;
      return Promise.resolve(ok(JSON.stringify(listing)));
    }
    if (args[0] === "workflow") return Promise.resolve(dispatched);
    return Promise.resolve(watched);
  };
  return { run, calls };
}

function deps(gh: ReturnType<typeof ghWith>) {
  const lines: string[] = [];
  return {
    lines,
    deps: { gh: gh.run, print: (line: string) => lines.push(line), sleep: async () => {} },
  };
}

describe("runWorkflow", () => {
  it("reads the run id from the url gh prints", async () => {
    const gh = ghWith([[]], ok("https://github.com/acme/shop/actions/runs/42\n"));
    const { deps: d } = deps(gh);
    expect(await runWorkflow(SPEC, d)).toBe(true);
    expect(gh.calls.slice(1)).toEqual([
      ["workflow", "run", "promote.yml", "--ref", "dev", "-f", "sha=abc"],
      ["run", "watch", "42", "--exit-status"],
    ]);
  });

  it("the fallback accepts only a run that was not there before dispatch", async () => {
    const old = { databaseId: 9, displayTitle: TITLE };
    const other = { databaseId: 11, displayTitle: "promote def" };
    const fresh = { databaseId: 10, displayTitle: TITLE };
    const gh = ghWith([[old], [old, other], [old, other, fresh]], ok());
    const { deps: d } = deps(gh);
    expect(await runWorkflow(SPEC, d)).toBe(true);
    const listing = gh.calls[0] ?? [];
    expect(listing.slice(0, 6)).toEqual([
      "run",
      "list",
      "--workflow",
      "promote.yml",
      "--event",
      "workflow_dispatch",
    ]);
    expect(gh.calls[1]?.[0]).toBe("workflow");
    expect(gh.calls.at(-1)).toEqual(["run", "watch", "10", "--exit-status"]);
  });

  it("gives up when no new run shows up", async () => {
    const old = { databaseId: 9, displayTitle: TITLE };
    const gh = ghWith([[old]], ok());
    const { deps: d } = deps(gh);
    await expect(runWorkflow(SPEC, d)).rejects.toThrow("could not find the promote.yml run");
    expect(gh.calls.some((call) => call[1] === "watch")).toBe(false);
  });

  it("reports a failed run", async () => {
    const gh = ghWith([[]], ok("/actions/runs/42"), fail());
    const { lines, deps: d } = deps(gh);
    expect(await runWorkflow(SPEC, d)).toBe(false);
    expect(lines.at(-1)).toBe("promote.yml run 42 failed; see gh run view 42 --log-failed");
  });
});

describe("fetchOrigin", () => {
  it("prunes branches deleted on origin", async () => {
    const calls: string[][] = [];
    const git = (args: string[]) => {
      calls.push(args);
      return ok();
    };
    await fetchOrigin(git, ["--tags"]);
    expect(calls).toEqual([["fetch", "--quiet", "--prune", "--tags", "origin"]]);
  });
});
