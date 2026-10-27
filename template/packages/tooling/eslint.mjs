// managed by project-template: change it upstream
import js from "@eslint/js";
import eslintComments from "@eslint-community/eslint-plugin-eslint-comments";
import tseslint from "typescript-eslint";

const MAX_LINES = 300;
const MAX_LINES_PER_FUNCTION = 50;
const MAX_COMPLEXITY = 10;
const MAX_PARAMS = 4;
const TEST_FILES = ["**/*.test.ts", "**/*.test.mjs"];
const CLOCK_FILE = "packages/core/src/clock.ts";
const CONFIG_LOADER_FILE = "packages/core/src/config/load.ts";
const API_FILES = ["apps/api/**/*.ts"];
const FETCH_MESSAGE =
  "call outbound services through createHttpClient from packages/core (SEC-7, PROD-3)";
const SKIP_BLANK_AND_COMMENTS = { skipBlankLines: true, skipComments: true };

const PROCESS_ENV_BAN = {
  object: "process",
  property: "env",
  message: "read config through packages/core config (PROD-5)",
};

/** @type {import("eslint").Linter.RulesRecord} */
const rules = {
  "no-undef": "off",
  "@typescript-eslint/no-explicit-any": "error",
  "@typescript-eslint/ban-ts-comment": "error",
  "@typescript-eslint/no-floating-promises": "error",
  "@typescript-eslint/switch-exhaustiveness-check": "error",
  "@typescript-eslint/consistent-type-imports": "error",
  "no-console": "error",
  "@typescript-eslint/no-magic-numbers": [
    "error",
    {
      ignore: [0, 1, -1],
      ignoreEnums: true,
      ignoreNumericLiteralTypes: true,
      ignoreReadonlyClassProperties: true,
    },
  ],
  "no-restricted-properties": ["error", PROCESS_ENV_BAN],
  "no-restricted-syntax": [
    "error",
    {
      selector: "NewExpression[callee.name='Date'][arguments.length=0]",
      message: "inject the Clock from packages/core (DATA-5)",
    },
    {
      selector: "CallExpression[callee.object.name='Date'][callee.property.name='now']",
      message: "inject the Clock from packages/core (DATA-5)",
    },
  ],
  "@eslint-community/eslint-comments/require-description": "error",
  "max-lines": ["error", { max: MAX_LINES, ...SKIP_BLANK_AND_COMMENTS }],
  "max-lines-per-function": ["error", { max: MAX_LINES_PER_FUNCTION, ...SKIP_BLANK_AND_COMMENTS }],
  complexity: ["error", MAX_COMPLEXITY],
  "max-params": ["error", MAX_PARAMS],
};

/** @param {{ tsconfigRootDir: string }} options @returns {import("eslint").Linter.Config[]} */
export function baseConfig({ tsconfigRootDir }) {
  return [
    { ignores: ["**/dist/", "**/coverage/", "**/.next/"] },
    { linterOptions: { reportUnusedDisableDirectives: "error" } },
    js.configs.recommended,
    ...tseslint.configs.recommendedTypeChecked,
    {
      languageOptions: { parserOptions: { projectService: true, tsconfigRootDir } },
      plugins: { "@eslint-community/eslint-comments": eslintComments },
      rules,
    },
    {
      files: TEST_FILES,
      rules: {
        "@typescript-eslint/no-magic-numbers": "off",
        "max-lines-per-function": "off",
        "no-restricted-syntax": "off",
      },
    },
    { files: [CLOCK_FILE], rules: { "no-restricted-syntax": "off" } },
    { files: [CONFIG_LOADER_FILE], rules: { "no-restricted-properties": "off" } },
    {
      files: API_FILES,
      ignores: TEST_FILES,
      rules: {
        "no-restricted-globals": ["error", { name: "fetch", message: FETCH_MESSAGE }],
        "no-restricted-properties": [
          "error",
          PROCESS_ENV_BAN,
          { object: "globalThis", property: "fetch", message: FETCH_MESSAGE },
        ],
      },
    },
  ];
}
