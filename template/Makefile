# managed by project-template: change it upstream

.PHONY: help doctor setup fmt fmt-check lint typecheck test dup-check check ci

.DEFAULT_GOAL := help

help: ## Show this list
	@grep -E '^[a-z][a-z0-9-]*:.*## ' $(MAKEFILE_LIST) | sed -e 's/^[^:]*://' -e 's/:.*## /\t/' | sort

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

check: fmt-check lint typecheck test dup-check ## Run every check

ci: check ## Run what CI runs

-include project.mk
