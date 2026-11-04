# managed by project-template: change it upstream
from __future__ import annotations

import json
import pathlib
import subprocess
import sys
import unittest

import secret_notice

HOOK = pathlib.Path(__file__).resolve().parent / "secret_notice.py"
# Built from pieces so this file holds no token-shaped string for a secrets scanner to flag.
GITHUB = "ghp_" + "aB3dE5gH7jK9mN1pQ3sT5vW7yZ1bD3fH5jL7"
AWS = "AKIA" + "ABCDEFGHIJKLMNOP"
JWT = ".".join(["eyJ" + "aB3dE5gH7jK9mN1pQ3", "aB3dE5gH7jK9mN1pQ3sT5v", "aB3dE5gH7jK9mN1pQ3sT5v"])
PEM = "-----BEGIN RSA PRIVATE KEY-----\nMIIEowIBAAKCAQEA\n-----END RSA PRIVATE KEY-----"

SECRET_OUTPUTS = [
    f"GITHUB_TOKEN={GITHUB}",
    "DB_PASSWORD=hunter2hunter2",
    '{"password": "correct horse battery"}',
    "postgres://app:supersecretpw@db.internal:5432/app",
    "Authorization: Bearer abc123def456ghi789",
    f"key id {AWS}",
    f"jwt {JWT}",
    "https://discord.com/api/webhooks/123456789012345678/" + "aB3dE5gH7jK9mN1pQ3sT5vW7yZ",
    PEM,
    "docker login --password hunter2hunter2",
    "postgres://app:%21Xy9pass@db/x",
    "PASSWORD=$ecr3tValue",
    "API_KEY={noop}abcdef",
    "PASSWORD=example-prod-Zx9",
    "-----BEGIN RSA PRIVATE KEY-----\nMIIEowIBAAKCAQEAabcdefgh1234\nabcdefghij1234567890ABCD\n",
    "PASSWORD=ab,cd;efgh",
    "postgres://u:pa@ssword@host/db",
    "X-Auth-Token: Bearer abcdefghijkl",
    "GITHUB_TOKENS=abcdefghij",
    "apiKeys: abcdefghij",
]
CLEAN_OUTPUTS = [
    "",
    "On branch dev\nnothing to commit, working tree clean",
    "commit 4bdda1b87d134d5e0c2c1c1d0c6f1c3b9d2a7e10",
    "id: 3f2b8c1e-9d4a-4e6b-8a7c-1b2d3e4f5a6b",
    "node@sha256:621d56d1d68106b787022c81546f7e0a36202a25d1239f0c20195fab8c16f7ea",
    "The token is invalid, so ask for a new one. max_tokens: 4096",
    "API_KEY=changeme\nDB_PASSWORD=<your password>\nSESSION_SECRET=${SESSION_SECRET}",
    "GITHUB_TOKEN=ghp_****",
    "-----BEGIN RSA PRIVATE KEY----- **** -----END RSA PRIVATE KEY-----",
    "-----BEGIN RSA PRIVATE KEY----- **** ",
    "DB_PASSWORD=${DB_PASSWORD}\nAPI_TOKEN=<your-token>\nPASSWORD=$DB_PASSWORD\nPASSWORD=%DB_PASSWORD%",
    "password: {{ secrets.DB_PASSWORD }}\nAPI_KEY=your_api_key\nSECRET=changeme",
    "postgres://app:${DB_PASSWORD}@db/x",
    "a.pem:-----BEGIN PRIVATE KEY-----\nb.pem:-----BEGIN PRIVATE KEY-----\n",
    "max_tokens: 4096 input_tokens=12",
    "Authorization: Bearer ****\nX-Auth-Token: Bearer abcd****",
]


def bash_event(stdout: str, stderr: str = "") -> dict:
    return {"tool_name": "Bash", "tool_response": {"stdout": stdout, "stderr": stderr, "interrupted": False}}


def read_event(content: str) -> dict:
    return {"tool_name": "Read", "tool_response": {"type": "text", "file": {"filePath": "a.txt", "content": content}}}


class ReminderTest(unittest.TestCase):
    def test_a_secret_in_bash_output_gives_the_reminder(self) -> None:
        for text in SECRET_OUTPUTS:
            with self.subTest(text=text[:30]):
                self.assertTrue(secret_notice.notice(bash_event(text)))

    def test_a_secret_in_stderr_or_a_read_gives_the_reminder(self) -> None:
        self.assertTrue(secret_notice.notice(bash_event("ok", stderr=f"TOKEN={GITHUB}")))
        self.assertTrue(secret_notice.notice(read_event(f"GITHUB_TOKEN={GITHUB}")))

    def test_clean_output_gives_nothing(self) -> None:
        for text in CLEAN_OUTPUTS:
            with self.subTest(text=text[:30]):
                self.assertEqual(secret_notice.notice(bash_event(text)), "")

    def test_the_reminder_never_repeats_the_secret(self) -> None:
        message = secret_notice.notice(bash_event(f"GITHUB_TOKEN={GITHUB}\nDB_PASSWORD=hunter2hunter2"))
        for value in (GITHUB, "hunter2hunter2", "ghp_aB3d"):
            self.assertNotIn(value, message)
        self.assertIn("GitHub token", message)
        self.assertIn("****", message)
        self.assertIn("node scripts/mask-secrets.mjs", message)
        self.assertIn("credentials", message)

    def test_an_event_without_a_tool_response_gives_nothing(self) -> None:
        for event in ({}, {"tool_name": "Bash"}, {"tool_response": None}, {"tool_response": 5}, {"tool_response": []}):
            with self.subTest(event=event):
                self.assertEqual(secret_notice.notice(event), "")

    def test_a_missing_or_broken_catalog_gives_nothing(self) -> None:
        with self.assertRaises(OSError):
            secret_notice.load_rules(HOOK.parent / "no-such-file.json")
        self.assertEqual(secret_notice.notice(bash_event(f"TOKEN={GITHUB}"), HOOK.parent / "no-such-file.json"), "")


class MainTest(unittest.TestCase):
    def run_hook(self, payload: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(HOOK)], input=payload, text=True, capture_output=True, timeout=30)

    def test_main_prints_post_tool_use_context_for_a_secret(self) -> None:
        result = self.run_hook(json.dumps(bash_event(f"GITHUB_TOKEN={GITHUB}")))
        self.assertEqual(result.returncode, 0)
        output = json.loads(result.stdout)["hookSpecificOutput"]
        self.assertEqual(output["hookEventName"], "PostToolUse")
        self.assertNotIn(GITHUB, output["additionalContext"])

    def test_main_prints_nothing_for_clean_output(self) -> None:
        result = self.run_hook(json.dumps(bash_event("all good")))
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))

    def test_main_exits_0_quietly_on_malformed_input(self) -> None:
        for payload in ("{not json", "[]", "", '{"tool_response": {"stdout": 5}}'):
            with self.subTest(payload=payload):
                result = self.run_hook(payload)
                self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))


if __name__ == "__main__":
    unittest.main()
