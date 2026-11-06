# managed by project-template: change it upstream

.PHONY: check-renovate audit secrets-scan

OSV_SCANNER = ghcr.io/google/osv-scanner:v2.7.0@sha256:4f3b7e2c64b9d38a5febc5a7e4a3dfef1d1362f726dea7a2ef4762b46469fcd0
RENOVATE = ghcr.io/renovatebot/renovate:44.169.0@sha256:99c305024372fe8fc928a187dccfa276ebfd3e6911b967cb7b8667376ed6c046
# The one license allowlist; docs/security.md lists the same ids in the same order.
OSV_LICENSES = MIT,ISC,Apache-2.0,BSD-2-Clause,BSD-3-Clause,0BSD,BlueOak-1.0.0,CC0-1.0,CC-BY-4.0,Unlicense,Python-2.0,MPL-2.0,LGPL-3.0-or-later

# The image's entrypoint runs renovate itself, so the validator is named as the entrypoint. Not part of make ci: the image is over 1 GB.
check-renovate: ## Validate renovate.json with the renovate-config-validator (needs Docker)
	docker run --rm --entrypoint renovate-config-validator -v "$(CURDIR)":/repo -w /repo $(RENOVATE) --strict renovate.json

# osv-scanner exits 1 on any vulnerability or any license off the allowlist, and 128 when it finds no packages.
audit: ## Fail on a vulnerability or a license off the allowlist (needs Docker and network)
	docker run --rm -v "$(CURDIR)":/repo:ro -w /repo $(OSV_SCANNER) scan source --lockfile pnpm-lock.yaml --config osv-scanner.toml --licenses=$(OSV_LICENSES)

# CI passes BASE_SHA and HEAD_SHA in the environment; a base that is empty, all zeros or gone starts no range, so the scan covers the history up to HEAD_SHA.
secrets-scan: ## Scan commits for secrets: BASE_SHA..HEAD_SHA, or all history up to HEAD_SHA (default HEAD); needs gitleaks
	@range="$${HEAD_SHA:-HEAD}"; \
	if [ -n "$$BASE_SHA" ] && git cat-file -e "$$BASE_SHA^{commit}" 2>/dev/null; then range="$$BASE_SHA..$$range"; fi; \
	gitleaks git --log-opts="$$range" --redact --no-banner
