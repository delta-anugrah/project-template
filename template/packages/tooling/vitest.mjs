// managed by project-template: change it upstream
import { configDefaults, defineProject } from "vitest/config";

const INTEGRATION_TESTS = "**/*.int.test.ts";

/** @param {string} name @param {string} root @param {string[]} [include] */
export function unitProject(name, root, include = ["src/**/*.test.ts"]) {
  return defineProject({
    test: {
      name,
      root,
      include,
      exclude: [...configDefaults.exclude, INTEGRATION_TESTS],
      environment: "node",
      allowOnly: false,
    },
  });
}
