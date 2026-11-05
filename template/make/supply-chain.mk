# managed by project-template: change it upstream

.PHONY: check-renovate audit secrets-scan

OSV_SCANNER = ghcr.io/google/osv-scanner:v2.7.0@sha256:4f3b7e2c64b9d38a5febc5a7e4a3dfef1d1362f726dea7a2ef4762b46469fcd0
RENOVATE = ghcr.io/renovatebot/renovate:44.169.0@sha256:99c305024372fe8fc928a187dccfa276ebfd3e6911b967cb7b8667376ed6c046

# The image's entrypoint runs renovate itself, so the validator is named as the entrypoint.
check-renovate: ## Validate renovate.json with the renovate-config-validator (needs Docker)
	docker run --rm --entrypoint renovate-config-validator -v "$(CURDIR)":/repo -w /repo $(RENOVATE) --strict renovate.json

# osv-scanner exits 1 on any finding, so the judge decides; an empty report fails the judge too.
audit: ## Fail on a fixable high or critical vulnerability or a license off the allowlist (needs Docker and network)
	docker run --rm -v "$(CURDIR)":/repo:ro -w /repo $(OSV_SCANNER) scan source --lockfile pnpm-lock.yaml --format json --config osv-scanner.toml --licenses --all-packages | node scripts/check-osv.mjs

secrets-scan: ## Scan the commits in RANGE=<a>..<b> for secrets (needs gitleaks)
	@test -n "$(RANGE)" || { echo "usage: make secrets-scan RANGE=<a>..<b>" >&2; exit 1; }
	gitleaks git --log-opts="$(RANGE)" --redact --no-banner
