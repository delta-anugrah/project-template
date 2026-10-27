// managed by project-template: change it upstream
import { ESLint } from "eslint";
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

const eslint = new ESLint({
  overrideConfigFile: true,
  overrideConfig: baseConfig({ tsconfigRootDir: process.cwd() }),
});

/** @param {string} file @returns {Promise<import("eslint").Linter.Config>} */
function configFor(file) {
  return eslint.calculateConfigForFile(file);
}

/** @param {string} file @param {string} rule */
async function severity(file, rule) {
  const config = await configFor(file);
  const entry = config.rules?.[rule];
  return Array.isArray(entry) ? entry[0] : entry;
}

describe("baseConfig clock and env bans", () => {
  it("bans the system clock outside clock.ts and tests", async () => {
    expect(await severity("apps/api/src/orders.ts", "no-restricted-syntax")).toBe(2);
    expect(await severity("packages/core/src/clock.ts", "no-restricted-syntax")).toBe(0);
    expect(await severity("apps/api/src/orders.test.ts", "no-restricted-syntax")).toBe(0);
  });
  it("allows process.env only in config/load.ts", async () => {
    expect(await severity("apps/api/src/main.ts", "no-restricted-properties")).toBe(2);
    expect(await severity("packages/core/src/config/load.ts", "no-restricted-properties")).toBe(0);
  });
});

describe("baseConfig fetch ban", () => {
  it("bans bare fetch in apps/api except tests", async () => {
    expect(await severity("apps/api/src/x.ts", "no-restricted-globals")).toBe(2);
    expect(await severity("apps/api/src/x.test.ts", "no-restricted-globals")).toBeUndefined();
    expect(
      await severity("packages/core/src/http/client.ts", "no-restricted-globals"),
    ).toBeUndefined();
  });
  it("keeps the process.env ban next to the globalThis.fetch ban in apps/api", async () => {
    const config = await configFor("apps/api/src/x.ts");
    expect(config.rules?.["no-restricted-properties"]).toMatchObject([
      2,
      { object: "process" },
      { object: "globalThis" },
    ]);
  });
});
