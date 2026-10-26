# managed by project-template: change it upstream

.PHONY: help doctor setup fmt fmt-check lint typecheck test dup-check check-docs check-comments check ci

.DEFAULT_GOAL := help

help: ## Show this list
	@grep -h -E '^[a-z][a-z0-9-]*:.*## ' $(MAKEFILE_LIST) | sed -e 's/:.*## /\t/' | sort

doctor: ## Check local tools and versions
	bash scripts/doctor.sh

setup: ## Install dependencies
	if [ -f pnpm-lock.yaml ]; then pnpm install --frozen-lockfile; else pnpm install; fi

fmt: ## Format all files
	pnpm run format

fmt-check: ## Check formatting
	pnpm run format:check

lint: ## Run ESLint
	pnpm run lint

typecheck: ## Run the TypeScript build check
	pnpm run typecheck

test: ## Run unit tests
	pnpm run test

dup-check: ## Find duplicated code
	pnpm exec jscpd .

check-docs: ## Check doc links and rule IDs
	node scripts/check-doc-links.mjs

check-comments: ## Check comments (one line, no dead code)
	node scripts/check-comments.mjs

check: fmt-check lint typecheck test dup-check check-docs check-comments ## Run every check

ci: check ## Run what CI runs

-include project.mk
