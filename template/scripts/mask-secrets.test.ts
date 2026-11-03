import { spawnSync } from "node:child_process";
import { expect, it } from "vitest";
import { maskSecrets } from "./mask-secrets.mjs";

// Fixtures are built from pieces so this file holds no token-shaped string for a secrets scanner to flag.
const alnum = (length: number) => "aB3dE5gH7jK9mN1pQ3sT5vW7yZ".repeat(2).slice(0, length);
const github = `ghp_${alnum(36)}`;

it("keeps the first 4 characters of a KEY=value pair and appends ****", () => {
  expect(maskSecrets(`GITHUB_TOKEN=${github}`)).toBe("GITHUB_TOKEN=ghp_****");
  expect(maskSecrets("DB_PASSWORD=hunter2hunter2")).toBe("DB_PASSWORD=hunt****");
});

it("turns a value of 4 characters or fewer into just ****", () => {
  expect(maskSecrets("API_KEY=abcd")).toBe("API_KEY=****");
  expect(maskSecrets("api_key: ab")).toBe("api_key: ****");
});

it("masks KEY: value pairs and quoted JSON pairs", () => {
  expect(maskSecrets("client_secret: s3cr3t-value-123")).toBe("client_secret: s3cr****");
  expect(maskSecrets('{"password": "correct horse battery"}')).toBe('{"password": "corr****"}');
  expect(maskSecrets("{'accessKey': 'AbCdEfGhIj'}")).toBe("{'accessKey': 'AbCd****'}");
  expect(maskSecrets('echo "{\\"token\\":\\"abcdefghij\\"}"')).toBe(
    'echo "{\\"token\\":\\"abcd****\\"}"',
  );
});

it("matches every key name, in any letter case, inside a longer name", () => {
  const keys = [
    "token",
    "secret",
    "password",
    "passwd",
    "pwd",
    "api_key",
    "apikey",
    "private_key",
    "access_key",
    "client_secret",
    "auth",
    "credential",
    "dsn",
    "session",
    "cookie",
  ];
  for (const key of keys) {
    for (const name of [key, key.toUpperCase(), `MY_${key.toUpperCase()}_X`, `x-${key}`]) {
      expect(maskSecrets(`${name}=abcdefghij`), name).toBe(`${name}=abcd****`);
    }
  }
});

it("masks a bare flag value", () => {
  expect(maskSecrets("docker login --password hunter2hunter2 -u me")).toBe(
    "docker login --password hunt**** -u me",
  );
});

it("keeps the user and host of a URL and masks the password", () => {
  expect(maskSecrets("postgres://app:supersecretpw@db.internal:5432/app")).toBe(
    "postgres://app:supe****@db.internal:5432/app",
  );
  expect(maskSecrets("redis://:pw@cache")).toBe("redis://:****@cache");
  expect(maskSecrets("git clone https://github.com/org/repo.git git@github.com:org/repo.git")).toBe(
    "git clone https://github.com/org/repo.git git@github.com:org/repo.git",
  );
});

it("masks Authorization Bearer and Basic headers", () => {
  expect(maskSecrets("Authorization: Bearer abc123def456ghi789")).toBe(
    "Authorization: Bearer abc1****",
  );
  expect(maskSecrets("curl -H 'authorization: Basic dXNlcjpwYXNzd29yZA=='")).toBe(
    "curl -H 'authorization: Basic dXNl****'",
  );
});

it("masks each known token shape and keeps the prefix", () => {
  const cases: [string, string][] = [
    [`ghp_${alnum(36)}`, "ghp_****"],
    [`gho_${alnum(36)}`, "gho_****"],
    [`ghs_${alnum(36)}`, "ghs_****"],
    [`ghu_${alnum(36)}`, "ghu_****"],
    [`github_pat_${alnum(22)}_${alnum(30)}`, "gith****"],
    [`sk-${alnum(30)}`, "sk-a****"],
    [`sk_live_${alnum(24)}`, "sk_l****"],
    [`sk_test_${alnum(24)}`, "sk_t****"],
    [`rk_live_${alnum(24)}`, "rk_l****"],
    [`xoxb-${alnum(12)}-${alnum(24)}`, "xoxb****"],
    [`xoxp-${alnum(12)}`, "xoxp****"],
    [`AKIA${"ABCDEFGHIJKLMNOP"}`, "AKIA****"],
    [`eyJ${alnum(20)}.${alnum(24)}.${alnum(24)}`, "eyJa****"],
    [`AIza${alnum(35)}`, "AIza****"],
    [`npm_${alnum(36)}`, "npm_****"],
  ];
  for (const [secret, masked] of cases) {
    expect(maskSecrets(`see ${secret} here`), secret).toBe(`see ${masked} here`);
  }
});

it("masks the token part of a Discord webhook URL", () => {
  const url = `https://discord.com/api/webhooks/123456789012345678/${alnum(40)}`;
  expect(maskSecrets(`post to ${url}`)).toBe(
    "post to https://discord.com/api/webhooks/123456789012345678/aB3d****",
  );
});

it("collapses a PEM private key block to one line", () => {
  const pem = [
    "-----BEGIN OPENSSH PRIVATE KEY-----",
    alnum(64),
    alnum(64),
    "-----END OPENSSH PRIVATE KEY-----",
  ].join("\n");
  const masked = maskSecrets(`before\n${pem}\nafter`);
  expect(masked).toBe(
    "before\n-----BEGIN OPENSSH PRIVATE KEY----- **** -----END OPENSSH PRIVATE KEY-----\nafter",
  );
});

it("leaves ordinary text, SHAs, UUIDs, digests and the word token alone", () => {
  const text = [
    "commit 4bdda1b87d134d5e0c2c1c1d0c6f1c3b9d2a7e10 fixed the token prose",
    "id: 3f2b8c1e-9d4a-4e6b-8a7c-1b2d3e4f5a6b",
    "image: node@sha256:621d56d1d68106b787022c81546f7e0a36202a25d1239f0c20195fab8c16f7ea",
    "The token is invalid, so ask for a new one. The author wrote max_tokens: 4096.",
    "const auth = true; session: false; token: string; password: ${DB_PASSWORD}",
    "task-force-delta, risk-assessment-framework-for-the-whole-company",
  ].join("\n");
  expect(maskSecrets(text)).toBe(text);
});

it("does not mask a value that is already masked, so running twice changes nothing", () => {
  const once = maskSecrets(`GITHUB_TOKEN=${github} postgres://u:longpassword@h/db`);
  expect(maskSecrets(once)).toBe(once);
  const pem = "-----BEGIN PRIVATE KEY-----\nabc\n-----END PRIVATE KEY-----";
  expect(maskSecrets(maskSecrets(pem))).toBe(
    "-----BEGIN PRIVATE KEY----- **** -----END PRIVATE KEY-----",
  );
});

it("round-trips stdin to stdout through the CLI", () => {
  const result = spawnSync("node", ["scripts/mask-secrets.mjs"], {
    input: `line one\nDB_PASSWORD=hunter2hunter2\nline three\n`,
    encoding: "utf8",
  });
  expect(result.status).toBe(0);
  expect(result.stdout).toBe("line one\nDB_PASSWORD=hunt****\nline three\n");
});
