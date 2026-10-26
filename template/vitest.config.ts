import { defineConfig } from "vitest/config";
import { unitProject } from "./packages/tooling/vitest.mjs";

export default defineConfig({
  test: {
    passWithNoTests: false,
    projects: [
      unitProject("core", "packages/core"),
      unitProject("scripts", ".", ["scripts/**/*.test.ts"]),
      unitProject("tooling", "packages/tooling", ["*.test.mjs"]),
    ],
  },
});
