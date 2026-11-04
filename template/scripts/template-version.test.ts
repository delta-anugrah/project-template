import { describe, expect, it } from "vitest";
import {
  currentVersion,
  newerTag,
  parseAnswers,
  templateRepo,
  updateCheck,
} from "./template-version.mjs";

describe("templateRepo", () => {
  it("reads gh, https and ssh template sources", () => {
    expect(templateRepo("gh:acme/template")).toBe("acme/template");
    expect(templateRepo("https://github.com/acme/template")).toBe("acme/template");
    expect(templateRepo("https://github.com/acme/template.git")).toBe("acme/template");
    expect(templateRepo("git@github.com:acme/template.git")).toBe("acme/template");
    expect(templateRepo("ssh://git@github.com/acme/template.git")).toBe("acme/template");
  });

  it("ignores a local path", () => {
    expect(templateRepo("/Users/dev/project-template")).toBeNull();
    expect(templateRepo("../project-template")).toBeNull();
    expect(templateRepo("https://example.com/acme/template.git")).toBeNull();
    expect(templateRepo("gh:acme")).toBeNull();
    expect(templateRepo("")).toBeNull();
  });
});

describe("newerTag", () => {
  it("finds the newest higher tag and skips pre-releases", () => {
    const tags = ["v0.4.0", "v0.5.0", "v0.7.0-rc.1", "v0.6.1", "v0.6.0", "latest", "0.9.0"];
    expect(newerTag("v0.5.0", tags)).toBe("v0.6.1");
    expect(newerTag("0.6.0", tags)).toBe("v0.6.1");
    expect(newerTag("v0.9.0", ["v0.10.0", "v0.9.9"])).toBe("v0.10.0");
  });

  it("no newer tag prints nothing", () => {
    expect(newerTag("v0.6.1", ["v0.6.1", "v0.5.0", "v0.7.0-rc.1"])).toBeNull();
    expect(newerTag("v0.5.0", [])).toBeNull();
  });
});

describe("currentVersion", () => {
  it("reads a tag and a describe string", () => {
    expect(currentVersion("v0.5.0")).toBe("0.5.0");
    expect(currentVersion("v0.5.0-3-gabc1234")).toBe("0.5.0");
  });

  it("returns null for a bare commit hash", () => {
    expect(currentVersion("1907c3e")).toBeNull();
    expect(currentVersion("")).toBeNull();
  });
});

describe("parseAnswers", () => {
  it("reads the source and the commit, quoted or not", () => {
    const text =
      "# Changes here will be overwritten\n_commit: v0.5.0\n_src_path: gh:acme/template\nname: x\n";
    expect(parseAnswers(text)).toEqual({ srcPath: "gh:acme/template", commit: "v0.5.0" });
    const quoted = "_commit: 'v0.5.0'\n_src_path: \"gh:acme/template\"\n";
    expect(parseAnswers(quoted)).toEqual({ srcPath: "gh:acme/template", commit: "v0.5.0" });
  });

  it("returns empty strings for missing keys", () => {
    expect(parseAnswers("name: x\n")).toEqual({ srcPath: "", commit: "" });
  });
});

describe("updateCheck", () => {
  const listTags = () => ["v0.5.0", "v0.6.0"];

  it("returns the newer tag", () => {
    const result = updateCheck({ srcPath: "gh:acme/template", commit: "v0.5.0" }, listTags);
    expect(result).toEqual({ tag: "v0.6.0", notice: null });
  });

  it("returns nothing when the project is current", () => {
    const result = updateCheck({ srcPath: "gh:acme/template", commit: "v0.6.0" }, listTags);
    expect(result).toEqual({ tag: null, notice: null });
  });

  it("says why it cannot check, without asking for tags", () => {
    const fail = () => {
      throw new Error("must not list tags");
    };
    expect(updateCheck({ srcPath: "/tmp/tpl", commit: "v0.5.0" }, fail).notice).toContain(
      "not a GitHub repository",
    );
    expect(updateCheck({ srcPath: "gh:acme/template", commit: "1907c3e" }, fail).notice).toContain(
      "release tag",
    );
  });
});
