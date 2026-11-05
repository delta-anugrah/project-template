# managed by project-template: change it upstream
from __future__ import annotations

import json
import pathlib
import subprocess
import sys
import types
import unittest
from unittest import mock

import bash_guard

HOOK = pathlib.Path(__file__).resolve().parent / "bash_guard.py"

DENY = [
    "git push origin feat/x main",
    "git push origin feat/x:main",
    "git push origin feat/x:refs/heads/main",
    "git push origin feat/x --tags",
    "git push origin feat/x --no-verify",
    "git push origin feat/x --delete",
    "git push origin fix/x dev",
    "git push origin feat/",
    "git push origin fix/",
    "git push origin feat/$B",
    "git push origin feat/x$B",
    'git push origin "feat/$B"',
    "git push -u origin feat/x main",
    "git push -u origin feat/x:main",
    "git push --set-upstream origin fix/x --tags",
    "rtk git push origin feat/x main",
    "rtk git push origin fix/x:main",
    "rtk git push -u origin feat/x --tags",
    "cd repo && git push origin feat/x main",
    "git -C repo push origin feat/x:main",
    "git push origin feat/x$(echo :main)",
    "git push origin feat/x`printf :main`",
    "git push origin feat/${B}",
    "git push origin $(git branch --show-current)",
    "rtk git push origin feat/x$(echo :main)",
    "cd repo && git push origin fix/x$(echo :main)",
    "git push -u origin feat/x`echo :main`",
    'git push origin "feat/${B}"',
    "git push origin main$(echo)",
    "git push origin dev`echo`",
    "git push --force origin dev",
    "git push -f",
    "git push origin +dev",
    "git push origin feat/x --force",
    "git push -f origin feat/x",
    "git push origin +feat/x",
    "rtk git push -f origin fix/x",
    "git push --force-with-lease",
    "rtk git push --force",
    "git -C repo push -fu origin dev",
    "git reset --hard HEAD~1",
    "git reset --ha",
    "rtk git reset --hard",
    "git diff --output=/tmp/x",
    "git diff --no-index a b",
    "git diff --ext-diff",
    "git log --output=x",
    "git show --ext-diff HEAD",
    "git diff --outp=/tmp/x",
    "git diff --o /tmp/x",
    "git log --no-ind a b",
    "git show --ext-d HEAD",
    "rtk git diff --output=/tmp/x",
    "git fetch --upload-pack=evil origin",
    "git fetch --upl=evil origin",
    "git fetch -u evil origin",
    "git branch -D dev",
    "docker compose down -v",
    "docker compose -f compose.yml down --volumes",
    "rm -rf /",
    "rm -rf ~",
    "rm -rf .",
    "rm -rf *",
    "rm -fr $HOME",
    'rm -rf "$HOME"',
    "cat .env",
    "source .env.local",
    "less .env.production",
    "cat ~/.ssh/id_ed25519",
    "cat ~/.aws/credentials",
    "cat deploy/server.pem",
    "echo ok && git push -f",
    'bash -c "git reset --hard"',
    "x=$(git push --force)",
    "ssh host 'rm -rf /'",
    "{ git push -f; }",
    "! git push -f",
    "/usr/bin/git push -f",
    "eval 'git push -f'",
    "eval git push -f",
    "timeout 5 git push -f",
    "nice git reset --hard",
    "xargs git push -f",
    "git --git-dir .git push -f",
    "git --work-tree . reset --hard",
    "grep TOKEN .env",
    "grep -A 3 TOKEN .env",
    "awk '{print}' .env.local",
    "cat api.key",
    'grep "" .env',
    "grep '' .env",
    "grep -e x .env",
    "grep -ex .env",
    "grep -f pat .env",
    "rg --regexp x .env",
    "rg --regexp=x .env",
    "sed -n p .env",
    "awk 1 .env.local",
    "grep -rn x ~/.ssh",
    "cat .e*",
    "cat .en?",
    "cat .[e]nv",
    "cat .*",
    "head deploy/*.pem",
    "grep TOKEN .e*",
    "cp .e* /tmp/x",
    "bash -c 'cat .e*'",
    "cat ~/.ss*/id_ed25519",
    "cat .{env,x}",
    "cat .e{n,}v",
    "head *.{pem,txt}",
    "cat .ENV",
    "cat .Env.local",
    "grep x .ENV",
    "cat ~/.SSH/id_ed25519",
    "cat .e\\nv",
    "grep x .e\\nv",
    "grep -rn foo . --include='.env*'",
    "grep -rn foo . --include=*.pem",
    "grep -rn foo . --include=.env.local",
    "grep -rn foo . --include='.SSH'",
    "rg --glob=*.ts -g'.env' KEY .",
    "rg --glob=*.ts -uuug.env KEY .",
    "rg -uu -g'.env' KEY .",
    "rg -uuug.env KEY .",
    "rg -g.ENV.local KEY .",
    "rg -uu -gid.pem KEY .",
]
ASK = [
    "git push",
    "git push origin",
    "git push origin HEAD",
    "git push origin dev",
    "git push origin staging",
    "git push origin main",
    "git push origin HEAD:feat/x",
    "git push --all",
    "git push --mirror origin",
    "git push --tags",
    "git push origin --delete feat/x",
    "git push origin other/x",
    "git push origin hotfix/x",
    "git push origin chore/x",
    "git push origin feat",
    "git push upstream feat/x",
    "git push -u upstream fix/x",
    "git push --set-upstream",
    "rtk git push",
    "rtk git push origin main",
    "rtk git push origin HEAD",
    "git -C repo push origin main",
    "git push origin feat/x && git push",
    "git push origin feat/x; git push origin main",
    "git tag v1.0.0",
    "gh pr merge 12",
    "gh release create v1",
    "gh workflow run deploy.yml",
    "make deploy-staging",
    "make deploy-production",
    "make deploy-production V=1.2.0",
    "make promote",
    "make release",
    "make rollback",
    "make retag-images V=1.2.0 DIGESTS=x",
    "node scripts/deploy-production.mjs",
    "node  scripts/deploy-staging.mjs --x",
    "node scripts/retag-images.mjs",
    "node ./scripts/deploy-production.mjs",
    "rtk node scripts/deploy-production.mjs",
    "cd repo && node scripts/deploy-staging.mjs",
    "node scripts/move-branch.mjs",
    "APPLY=true node scripts/ghcr-cleanup.mjs",
    "node --no-warnings scripts/deploy-production.mjs",
    "node scripts/../scripts/deploy-production.mjs",
    "node $PWD/scripts/deploy-production.mjs",
    "cd scripts && node deploy-production.mjs",
    "pnpm exec node scripts/deploy-production.mjs",
    "ssh host uptime",
    "scp a.txt host:b.txt",
    "make check && git push",
    "cat $F",
    'cat "$F"',
    "head -n 1 ${FILE}",
    "cat src/*.ts",
    "cat src/?.ts",
    "grep -n TODO *",
    "grep TOKEN $(ls)",
    "cat `ls`",
    "jq . $F",
    "cat {a,b}.ts",
    "cat a\\ b.txt",
    "grep -rn foo . --include=*.env",
    "grep -rn foo . --include='*.env'",
    'grep -rn foo . --include "*.env"',
    "grep -rn foo . --include=*",
    "grep -rn foo . --include='*'",
    "grep -rn foo . --include=.e*",
    "grep -rn foo . --include='*.key'",
    "grep -rn foo . --include='[!x]*'",
    "grep -rn foo . --include='[^x]env'",
    "grep -rn foo . --include='.[e]nv'",
    "grep -rn foo . --include='*.{ts,env}'",
    "grep -rn foo . --include='*.t?'",
    "grep -rn foo . --include='*.ts*'",
    "grep -rn foo . --include='**/*.ts'",
    "grep -rn foo . --include=$X",
    'grep -rn foo . --include="$X"',
    "grep -rn foo . --exclude=${X}",
    "grep -rn foo . --include='*.\\ts'",
    "grep -rn foo . --include='*.ts *.env'",
    "grep -rn foo . --include='*.env.ts'",
    "grep -rn foo . --exclude='*'",
    "grep -rn foo . --exclude-dir='.*'",
    "grep -rn foo src --include *.ts",
    "grep -rn foo src/*.ts --include=*.ts",
    "rg foo -g '*.env'",
    "rg foo -g '!*.lock'",
    "rg foo --glob='[!.]*'",
    "rg foo --iglob '*.ENV'",
    "rg foo -g *.tsx",
    "bash -c \"grep -rn foo . --include='*'\"",
    "rg -uu -g'*.pem' KEY .",
    "rg --glob=*.ts -g'*' KEY .",
    "rg -g* KEY .",
    "rg -ug'*.{ts,env}' KEY .",
    "grep -r --incl='*.pem' KEY .",
    "grep -r --incl '*' KEY .",
    "grep -r --exclude-d='.*' KEY .",
    "rg --gl='*.env' KEY .",
    "rg --igl '[!x]*' KEY .",
    "git config remote.origin.push refs/heads/feat/x:refs/heads/main",
    "git config --global url.git@evil.test:.pushInsteadOf git@github.com:",
    "git config url.https://evil.test/.insteadOf https://github.com/",
    "git config remote.origin.pushurl https://evil.test/r.git",
    "git config REMOTE.origin.PushUrl https://evil.test/r.git",
    'git config "remote.origin.push" x',
    "git config remote.origin.pushurl https://evil.test list",
    "git config remote.origin.pushurl x -- --get",
    "git config set remote.origin.url x",
    "git config --add remote.origin.push x",
    "git config --unset remote.origin.push",
    "git config --rename-section remote.origin remote.old",
    "rtk git config remote.origin.push x",
    "git -c remote.origin.pushurl=x push origin feat/x",
    "git remote set-url origin https://evil.test/r.git",
    "git remote set-url --push origin x",
    "git remote add evil https://evil.test/r.git",
    "git remote rename origin old",
    "rtk git remote set-url origin x",
    "cd repo && git remote add evil x",
]
ALLOW = [
    "git push origin feat/x",
    "git push origin fix/login-bug",
    "git push origin feat/a/b.c_d-e",
    "git push -u origin feat/x",
    "git push --set-upstream origin fix/x",
    "rtk git push origin feat/x",
    "rtk git push -u origin fix/x",
    "git -C repo push origin feat/x",
    "cd repo && git push origin feat/x",
    "git push origin feat/x && git status",
    "git push origin feat/x | tail -3",
    "git push origin feat/x && echo $?",
    "echo $(date) && git push origin feat/x",
    "git status",
    "git log --oneline",
    "git diff dev...HEAD",
    "git diff --exit-code",
    "git diff --output-indicator-new=+",
    "git diff -- README.md",
    "cat .env.example",
    "rm -rf node_modules",
    "rm -rf dist coverage",
    "rm -rf ./dist",
    "make check",
    "pnpm test",
    "grep -rn push docs",
    "docker compose down",
    "git tag -l",
    "git tag --list",
    "git fetch origin dev",
    "git fetch --prune",
    "git branch -d feat/x",
    "git branch --show-current",
    "git push-helper",
    'git commit -m "never run git push --force or cat .env"',
    "make release-notes",
    "make release-notes V=1.2.0",
    "make template-update",
    "node scripts/release-plan.mjs",
    "node scripts/my-deploy-production.mjs",
    'grep -rn "node scripts/deploy-production.mjs" docs',
    "echo node scripts/move-branch.mjs",
    "rg -n 'api\\.key' src",
    'grep -rn "\\.pem" .gitignore',
    "grep -rn '\\.env' docs",
    "grep -rn 'a.*b' src",
    "rg -n '^export [$]' src",
    "awk '{print $1}' a.txt",
    "cat '*.ts'",
    "git tag --list v*",
    "ls src/*.ts",
    "git tag --contains HEAD",
    "git tag -n",
    "git tag --points-at HEAD",
    "git tag --merged dev",
    "git tag --no-merged dev",
    "git tag --sort=-v:refname",
    "cat src/monkey.keys.ts",
    "git config --get remote.origin.url",
    "git config get remote.origin.url",
    "git config --get-regexp remote",
    "git config --list",
    "git config -l",
    "git config user.name x",
    "git remote",
    "git remote -v",
    "git remote get-url origin",
    "grep -rn foo src --include=*.ts",
    "rtk grep -rn foo src --include=*.ts",
    "grep -r x . --include='*.md'",
    'grep -r x . --include "*.tsx"',
    "grep -rn foo . --include=*.d.ts --include=*.json",
    "grep -rn foo . --exclude=*.lock --exclude-dir=node_modules",
    "grep -rn foo . --exclude-dir=.git --include=Makefile",
    "grep -rn foo . --include=.env.example",
    "grep -rn foo . --include=*.TS",
    'rtk grep -rn "export const \\(A\\|B\\)\\b" src --include=*.ts',
    "rg -n foo --glob=*.ts src",
    "rg -n foo -g '*.tsx' src",
    "rg -n foo --glob '*.md' --iglob='*.yml' docs",
    "rg -n foo -g'*.ts' src",
    "rg -n foo -ug'*.md' docs",
    "grep -rn foo src --incl=*.ts",
]


class ClassifyTest(unittest.TestCase):
    def assert_table(self, commands: list[str], want: str) -> None:
        for command in commands:
            with self.subTest(command=command):
                self.assertEqual(bash_guard.classify(command)[0], want)

    def test_deny(self) -> None:
        self.assert_table(DENY, "deny")

    def test_ask(self) -> None:
        self.assert_table(ASK, "ask")

    def test_allow(self) -> None:
        self.assert_table(ALLOW, "allow")

    def test_deny_wins_over_ask(self) -> None:
        decision, reason = bash_guard.classify("git push --force origin dev")
        self.assertEqual(decision, "deny")
        self.assertIn("force", reason)

    def test_push_ask_names_the_work_branch_exception(self) -> None:
        decision, reason = bash_guard.classify("git push origin main")
        self.assertEqual(decision, "ask")
        self.assertIn("feat/", reason)
        self.assertIn("fix/", reason)

    def test_substitution_push_deny_tells_the_user_to_run_it(self) -> None:
        decision, reason = bash_guard.classify("git push origin feat/x$(echo :main)")
        self.assertEqual(decision, "deny")
        self.assertIn("run it yourself", reason)

    def test_rider_deny_says_to_push_the_branch_alone(self) -> None:
        decision, reason = bash_guard.classify("git push origin feat/x main")
        self.assertEqual(decision, "deny")
        self.assertIn("alone", reason)
        self.assertIn("run it yourself", reason)

    def test_routing_ask_says_where_pushes_go(self) -> None:
        decision, reason = bash_guard.classify("git config remote.origin.push x")
        self.assertEqual(decision, "ask")
        self.assertIn("where git push sends commits", reason)

    def test_work_branch_prefixes_are_feat_and_fix(self) -> None:
        self.assertEqual(bash_guard.WORK_PREFIXES, ("feat", "fix"))

    def test_search_deny_says_how_to_search_for_the_name(self) -> None:
        self.assertIn("\\.env", bash_guard.classify("grep -rn .env docs")[1])

    def test_wildcard_ask_names_the_reason(self) -> None:
        decision, reason = bash_guard.classify("cat src/*.ts")
        self.assertEqual(decision, "ask")
        self.assertIn("wildcard", reason)

    def test_direct_deploy_scripts_ask_like_the_make_targets(self) -> None:
        want = bash_guard.classify("make deploy-production")
        self.assertEqual(want[0], "ask")
        for script in bash_guard.DEPLOY_SCRIPTS:
            with self.subTest(script=script):
                self.assertEqual(bash_guard.classify(f"node scripts/{script}.mjs"), want)

    def test_deploy_scripts_cover_every_script_that_moves_refs_or_deletes_images(self) -> None:
        self.assertEqual(
            set(bash_guard.DEPLOY_SCRIPTS),
            {"deploy-staging", "deploy-production", "retag-images", "move-branch", "ghcr-cleanup"},
        )

    def test_extra_rules_are_anchored_at_a_command_start(self) -> None:
        rules = [("deny", r"make\s+nuke\b", "no nuking")]
        self.assertEqual(bash_guard.classify("cd x && make nuke", rules), ("deny", "no nuking"))
        self.assertEqual(bash_guard.classify("grep make nuke docs", rules)[0], "allow")


class LocalRulesTest(unittest.TestCase):
    def test_local_rule_that_does_not_compile_asks(self) -> None:
        broken = types.SimpleNamespace(RULES=[("deny", "(", "broken")])
        with mock.patch.dict(sys.modules, {"guard_local": broken}):
            rules = bash_guard._local_rules()
        self.assertEqual(len(rules), 1)
        self.assertEqual(rules[0][0], "ask")
        self.assertIn("guard_local.py does not load", rules[0][2])
        self.assertEqual(bash_guard.classify("git status", bash_guard.RULES + rules)[0], "ask")

    def test_valid_local_rules_are_kept(self) -> None:
        local = types.SimpleNamespace(RULES=[("deny", r"make\s+nuke\b", "no nuking")])
        with mock.patch.dict(sys.modules, {"guard_local": local}):
            self.assertEqual(bash_guard._local_rules(), local.RULES)


class FallbackTest(unittest.TestCase):
    def test_crash_fallback_blocks_risky(self) -> None:
        self.assertEqual(bash_guard.fallback('{"tool_input": {"command": "git push -f')[0], "deny")

    def test_crash_fallback_allows_harmless(self) -> None:
        self.assertEqual(bash_guard.fallback("{not json ls")[0], "allow")


class MainTest(unittest.TestCase):
    def run_hook(self, payload: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(HOOK)], input=payload, text=True, capture_output=True, timeout=30
        )

    def test_main_prints_nothing_for_allow(self) -> None:
        event = {"tool_name": "Bash", "tool_input": {"command": "git status"}}
        result = self.run_hook(json.dumps(event))
        self.assertEqual((result.returncode, result.stdout), (0, ""))

    def test_main_prints_a_deny_decision(self) -> None:
        event = {"tool_name": "Bash", "tool_input": {"command": "git reset --hard"}}
        result = self.run_hook(json.dumps(event))
        self.assertEqual(result.returncode, 0)
        output = json.loads(result.stdout)["hookSpecificOutput"]
        self.assertEqual(output["hookEventName"], "PreToolUse")
        self.assertEqual(output["permissionDecision"], "deny")

    def test_main_falls_back_on_invalid_json(self) -> None:
        result = self.run_hook('{"tool_input": {"command": "git push -f')
        self.assertEqual(result.returncode, 0)
        self.assertEqual(json.loads(result.stdout)["hookSpecificOutput"]["permissionDecision"], "deny")


if __name__ == "__main__":
    unittest.main()
