// managed by project-template: change it upstream
import { z } from "zod";
import { PROJECT } from "./project.js";
import { projectEnvSchema } from "./project-schema.js";
import { coreEnvSchema } from "./schema.js";

// Core keys come last, so a project key can never weaken a core one.
export const envSchema = z.object({ ...projectEnvSchema.shape, ...coreEnvSchema.shape });

type Env = Record<string, string | undefined>;
type ParsedEnv = z.infer<typeof envSchema>;

export type AppConfig = ParsedEnv & { project: string; release: string };

const SHORT_SHA_LENGTH = 7;
const PLACEHOLDER_SECRET = "change-me";
const DEV_ONLY_FLAGS = ["AUTH_DEV_SESSIONS"];
const DEV_ENVS: readonly string[] = ["local", "test"];

export class ConfigError extends Error {
  readonly keys: readonly string[];

  constructor(keys: readonly string[]) {
    super(`invalid config, check these keys: ${keys.join(", ")}`);
    this.name = "ConfigError";
    this.keys = keys;
  }
}

function unsafeKeys(parsed: ParsedEnv): string[] {
  const devEnv = DEV_ENVS.includes(parsed.APP_ENV);
  const prod = parsed.APP_ENV === "prod";
  const entries: [string, unknown][] = Object.entries(parsed);
  return entries
    .filter(
      ([key, value]) =>
        (!devEnv && DEV_ONLY_FLAGS.includes(key) && value === true) ||
        (prod && typeof value === "string" && value.includes(PLACEHOLDER_SECRET)),
    )
    .map(([key]) => key);
}

export function loadConfig(env: Env): AppConfig {
  const result = envSchema.safeParse(env);
  if (!result.success) {
    throw new ConfigError([...new Set(result.error.issues.map((issue) => String(issue.path[0])))]);
  }
  const unsafe = unsafeKeys(result.data);
  if (unsafe.length > 0) throw new ConfigError(unsafe);
  const { APP_VERSION, GIT_SHA } = result.data;
  return {
    ...result.data,
    project: PROJECT,
    release: `${APP_VERSION}+${GIT_SHA.slice(0, SHORT_SHA_LENGTH)}`,
  };
}

export function loadProcessConfig(): AppConfig {
  return loadConfig(process.env);
}
