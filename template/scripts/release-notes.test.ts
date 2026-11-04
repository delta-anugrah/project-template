import { describe, expect, it } from "vitest";
import { UNREVIEWED } from "./release-plan.mjs";
import { composeNotes, unconventional, upgradeNotes } from "./release-notes.mjs";

const NO_UPGRADE = { envAdded: [], envRemoved: [], migrations: [] };
const BODY =
  "## v0.2.0 - 2026-11-04\n\n### Features\n\n- Add orders ([#3](https://github.com/a/b/pull/3))\n";

describe("unconventional", () => {
  it("lists every unconventional commit and skips merges", () => {
    const commits = [
      { sha: "1".repeat(40), subject: "feat: add orders (#3)" },
      { sha: "2".repeat(40), subject: "Update readme" },
      { sha: "3".repeat(40), subject: "Merge pull request #4 from a/b" },
      { sha: "4".repeat(40), subject: "fix:no space" },
      { sha: "5".repeat(40), subject: "chore!: drop node 22" },
    ];
    expect(unconventional(commits)).toEqual([
      `${"2".repeat(7)} Update readme`,
      `${"4".repeat(7)} fix:no space`,
    ]);
  });

  it("accepts a commit that is conventional by its subject alone", () => {
    expect(unconventional([{ sha: "a".repeat(40), subject: "perf(db): index orders" }])).toEqual(
      [],
    );
  });
});

describe("upgradeNotes", () => {
  it("upgrade notes find added and removed env vars and new migrations", () => {
    const before = "# comment\nAPP_ENV=local\nOLD_KEY=1\n\nKEEP=x\n";
    const after = "APP_ENV=local\nKEEP=y\nNEW_KEY=\n#COMMENTED=1\n";
    const added = ["db/migrations/20261104_orders.sql", "apps/api/src/a.ts", "db/other.sql"];
    expect(upgradeNotes(before, after, added)).toEqual({
      envAdded: ["NEW_KEY"],
      envRemoved: ["OLD_KEY"],
      migrations: ["db/migrations/20261104_orders.sql"],
    });
  });

  it("upgrade notes say None", () => {
    const notes = composeNotes({
      cliff: BODY,
      version: "0.2.0",
      upgrade: upgradeNotes("A=1\n", "A=2\n", ["README.md"]),
      unreviewed: false,
    });
    expect(notes.trimEnd().endsWith("## Upgrade notes\n\n- None.")).toBe(true);
  });
});

describe("composeNotes", () => {
  it("lists env and migration changes under the upgrade notes", () => {
    const notes = composeNotes({
      cliff: BODY,
      version: "0.2.0",
      upgrade: { envAdded: ["NEW"], envRemoved: ["OLD"], migrations: ["db/migrations/1.sql"] },
      unreviewed: false,
    });
    expect(notes).toBe(
      `${BODY}\n## Upgrade notes\n\n- Env var added: NEW\n- Env var removed: OLD\n- Migration added: db/migrations/1.sql\n`,
    );
  });

  it("unreviewed line comes first", () => {
    const notes = composeNotes({
      cliff: BODY,
      version: "0.2.0",
      upgrade: NO_UPGRADE,
      unreviewed: true,
    });
    expect(notes.startsWith(`${UNREVIEWED}\n\n## v0.2.0`)).toBe(true);
    const reviewed = composeNotes({
      cliff: BODY,
      version: "0.2.0",
      upgrade: NO_UPGRADE,
      unreviewed: false,
    });
    expect(reviewed).not.toContain(UNREVIEWED);
  });

  it("empty notes are refused", () => {
    const empty = { version: "0.2.0", upgrade: NO_UPGRADE, unreviewed: false };
    expect(() => composeNotes({ ...empty, cliff: "" })).toThrow("release notes are empty");
    expect(() => composeNotes({ ...empty, cliff: "## v0.2.0 - 2026-11-04\n\n" })).toThrow(
      "release notes are empty",
    );
  });

  it("notes keep shell metacharacters verbatim", () => {
    const hostile = '- Handle $(touch pwned) `id` <script>alert(1)</script> \\n & "q" ${HOME} (#3)';
    const notes = composeNotes({
      cliff: `### Fixes\n\n${hostile}\n`,
      version: "0.2.0",
      upgrade: { envAdded: ["A$(x)"], envRemoved: [], migrations: [] },
      unreviewed: false,
    });
    expect(notes).toContain(hostile);
    expect(notes).toContain("- Env var added: A$(x)");
  });
});
