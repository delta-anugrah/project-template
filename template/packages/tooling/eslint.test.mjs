// managed by project-template: change it upstream
import { describe, expect, it } from "vitest";
import { baseConfig } from "./eslint.mjs";

/** @type {import("eslint").Linter.RulesRecord} */
const rules = {};
for (const entry of baseConfig({ tsconfigRootDir: process.cwd() })) {
  if (!entry.files) Object.assign(rules, entry.rules);
}

describe("baseConfig size and complexity limits", () => {
  it("caps complexity and parameters", () => {
    expect(rules["complexity"]).toEqual(["error", 10]);
    expect(rules["max-params"]).toEqual(["error", 4]);
  });
  it("caps file and function length", () => {
    expect(rules["max-lines"]).toMatchObject(["error", { max: 300 }]);
    expect(rules["max-lines-per-function"]).toMatchObject(["error", { max: 50 }]);
  });
});
