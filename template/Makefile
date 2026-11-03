# managed by project-template: change it upstream

.PHONY: help doctor configure setup dev start format check-format fmt fmt-check lint typecheck test test-hooks mask dup-check check-docs check-comments check-workflows check-env-example check-grype-ignores ai-lint lint-workflows check ci

.DEFAULT_GOAL := help

help: ## Show this list
	@grep -h -E '^[a-z][a-z0-9-]*:.*## ' $(MAKEFILE_LIST) | sed -e 's/:.*## /\t/' | sort

doctor: ## Check local tools and versions
	bash scripts/doctor.sh

# Extra copier update flags, for example --defaults --data-file answers.yml when a script runs it.
COPIER_ARGS ?=

# The answers can add components and their dependencies, so the lockfile is refreshed, not frozen.
configure: ## Change the project answers (components, domains, deploy target, ...), then refresh the dependencies
	copier update --trust --vcs-ref=:current: $(COPIER_ARGS)
	pnpm install --no-frozen-lockfile

setup: ## Install dependencies
	if [ -f pnpm-lock.yaml ]; then pnpm install --frozen-lockfile; else pnpm install; fi

dev: ## Start every app (api, web) in watch mode at once
	@test -n "$(DEV_TARGETS)" || { echo "make dev: this project has no api or web app to start" >&2; exit 1; }
	@$(MAKE) --no-print-directory -j $(words $(DEV_TARGETS)) $(DEV_TARGETS)

# Each app's mk file adds its build target (START_BUILD_TARGETS) and its start target (START_TARGETS).
start: ## Build every app for production, then start them (no Docker)
	@test -n "$(START_TARGETS)" || { echo "make start: this project has no api, web or worker app to start" >&2; exit 1; }
	@$(MAKE) --no-print-directory $(START_BUILD_TARGETS)
	@$(MAKE) --no-print-directory -j $(words $(START_TARGETS)) $(START_TARGETS)

format: ## Format all files
	pnpm run format

check-format: ## Check formatting
	pnpm run format:check

# Old names, kept for one version.
fmt:
	@echo "make fmt is renamed: use make format" >&2
	@$(MAKE) --no-print-directory format

fmt-check:
	@echo "make fmt-check is renamed: use make check-format" >&2
	@$(MAKE) --no-print-directory check-format

lint: ## Run ESLint
	pnpm run lint

typecheck: ## Run the TypeScript build check
	pnpm run typecheck

test: ## Run unit tests
	pnpm run test

test-hooks: ## Run the Claude hook tests
	python3 -m unittest discover -s .claude/hooks -p 'test_*.py'

mask: ## Mask secrets in text piped to it: some-command | make mask
	@node scripts/mask-secrets.mjs

dup-check: ## Find duplicated code
	pnpm exec jscpd .

check-docs: ## Check doc links and rule IDs
	node scripts/check-doc-links.mjs

check-comments: ## Check comments (one line, no dead code)
	node scripts/check-comments.mjs

ACTIONLINT = rhysd/actionlint:1.7.12@sha256:b1934ee5f1c509618f2508e6eb47ee0d3520686341fec936f3b79331f9315667
ZIZMOR = ghcr.io/zizmorcore/zizmor:1.31.1@sha256:42d409dbb851d4c5d35a058cf042b828bea1e3f2884378c526eb0974780e18d9

# Without Docker the linters are skipped locally so make check stays Docker-optional, but CI must not skip them.
check-workflows: ## Check workflow policy, then actionlint and zizmor (those need Docker)
	node scripts/check-workflows.mjs
	@if docker info >/dev/null 2>&1; then \
		docker run --rm -v "$(CURDIR)":/repo -w /repo $(ACTIONLINT) && \
		docker run --rm -v "$(CURDIR)":/repo -w /repo $(ZIZMOR) --offline .github/workflows; \
	elif [ "$$CI" = true ]; then \
		echo "check-workflows: Docker is required in CI for actionlint and zizmor" >&2; exit 1; \
	else \
		echo "check-workflows: Docker is not running, so actionlint and zizmor were skipped" >&2; \
	fi

check-env-example: ## Check .env.example lists exactly the config keys
	node scripts/check-env-example.mjs

check-grype-ignores: ## Check .grype.yaml ignores: reason format, real date, not expired (UTC)
	node scripts/check-grype-ignores.mjs

ai-lint: ## Check the Claude layer (frontmatter, links, hooks, guard table)
	node scripts/ai-lint.mjs

# Old name, kept for one version.
lint-workflows:
	@echo "make lint-workflows is renamed: use make check-workflows" >&2
	@$(MAKE) --no-print-directory check-workflows

check: check-format lint typecheck test dup-check check-docs check-comments check-workflows check-env-example check-grype-ignores ai-lint ## Run every check

ci: check check-renovate audit ## Run what CI runs

-include make/*.mk
-include project.mk
