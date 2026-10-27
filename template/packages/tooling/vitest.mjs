// managed by project-template: change it upstream
import { defineProject } from "vitest/config";

/** @param {string} name @param {string} root @param {string[]} [include] */
export function unitProject(name, root, include = ["src/**/*.test.ts"]) {
  return defineProject({
    test: { name, root, include, environment: "node", allowOnly: false },
  });
}
